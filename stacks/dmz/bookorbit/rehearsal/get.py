"""One book, the librarian's way, as rehearsed on fourteen in January 2027: order it, choose the post by its name, fetch it, look
inside, take the next one if it's no good. Not run from here: bo.call(method, path, body) -> (status, answer) and bo.raw(method, path)
-> (status, bytes) are BookOrbit's API under /api/v1 with a key, and want is {title, author, series, subtitles, pages, blurb, isbn13},
all but the first two from the book sites' entries of that title and author (the English ones, if there are any)."""
import html
import re
import tempfile
import time

from choose import choose
from epub_look import english, look
from inside import found

OVER = ("available", "needs_review", "failed", "rejected")


def order(bo, want, library, folder):
    body = {"mediaKind": "ebook", "title": want["title"], "authors": [want["author"]], "language": "en", "preferredFormats": ["epub"],
            "targetLibraryId": library, "targetFolderId": folder, "selfServe": True}  # whoever orders picks the post; ten such orders at a time
    if want.get("isbn13"):
        body["isbn13"] = want["isbn13"]
    status, r = bo.call("POST", "/book-requests", body)  # an open order for the same book is joined, not doubled
    if status != 201:
        raise RuntimeError(str(r)[:200])
    return r["request"]["id"]


def posts(bo, request, want):
    """With the author, then by the title alone: many posts leave the author out. A grab takes only what was found under its own order."""
    seen = {}
    for authors in ([want["author"]], []):
        _, r = bo.call("POST", f"/admin/book-requests/{request}/releases/search", {"title": want["title"], "authors": authors})
        seen |= {(p["guid"], p["indexerId"]): p for p in (r.get("releases") or [] if isinstance(r, dict) else [])}
        fit, _ = choose(list(seen.values()), want["title"], want["author"], want.get("series") or "", want.get("subtitles") or ())
        if fit:
            return fit
    return []


def get(bo, want, library, folder, shelf, tries=4):
    """-> (book id or None, what was tried). shelf: for a word, in how many books here it is, and how many those are (inside.py)."""
    request, log = order(bo, want, library, folder), []
    for post in posts(bo, request, want)[:tries]:
        name = html.unescape(post["title"])
        if request is None:  # the last one was filed, and was no good: a new order, and its own search
            request = order(bo, want, library, folder)
            again = {(p["guid"], p["indexerId"]) for p in posts(bo, request, want)}
            if (post["guid"], post["indexerId"]) not in again:
                continue
        status, r = bo.call("POST", f"/admin/book-requests/{request}/grab", {"indexerId": post["indexerId"], "releaseGuid": post["guid"]})
        if status not in (200, 201):
            log.append((name, f"refused: {str(r)[:120]}"))
            continue
        end = time.time() + 120
        while True:
            time.sleep(1.5)
            r = bo.call("GET", f"/book-requests/{request}")[1]
            if r["status"] in OVER or (r.get("download") or {}).get("status") == "failed" or time.time() > end:
                break
        if r["status"] == "needs_review":
            why = ((bo.call("GET", f"/admin/book-requests/{request}/review")[1] or {}).get("verification") or {}).get("reason")
            if why in ("no_title", "author_mismatch"):  # likely damaged, or someone else's book
                bo.call("POST", f"/admin/book-requests/{request}/discard-import", {})
                log.append((name, f"turned away: {why}"))
                continue
            # Another edition, or a name the book sites know for another book: here the librarian decides. "already exists": that name is taken.
            bo.call("POST", f"/admin/book-requests/{request}/force-file", {})
            time.sleep(2)
            r = bo.call("GET", f"/book-requests/{request}")[1]
        if r["status"] != "available":
            log.append((name, f'{r["status"]}: {(r.get("download") or {}).get("errorMessage") or r.get("statusReason")}'))
            continue
        book, request = r["matchedBookId"], None
        file = next((f for f in bo.call("GET", f"/books/{book}")[1]["files"] if f["format"] == "epub"), None)
        if not file:
            log.append((name, f"no EPUB: {book}"))
            continue
        with tempfile.NamedTemporaryFile(suffix=".epub") as t:
            t.write(bo.raw("GET", f"/books/files/{file['id']}/download")[1])
            t.flush()
            inside = look(t.name)
        words = inside.pop("words")
        wrong = found(inside | {"english": english(words)}, words, want, shelf)
        log.append((name, "; ".join(w[2] for w in wrong) or "good"))
        if not any(sure for _, sure, _ in wrong):
            return book, log  # what isn't sure, the librarian looks at: the first page and the contents
        # No proper copy: it goes before the next one comes, as the two would have one name.
    return None, log


def main_title(title):
    """Without its subtitle and what's in brackets: the name a post is likely to have."""
    return re.split(r"\s*[:/]\s+|\s+:\s*|\s+-\s+", re.sub(r"\s*[(\[][^)\]]*[)\]]", "", title), maxsplit=1)[0].strip()
