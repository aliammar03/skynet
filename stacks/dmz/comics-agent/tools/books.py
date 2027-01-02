"""The books: the librarian's verbs over BookOrbit, beside the comics' (`comics_tools.py`, whose desk, news and pictures they share).

BookOrbit searches its sources, fetches and files. Here is what it leaves open: which copy to take (`copies.py`), whether what came is that
book and whole (`epubs.py`), and what a copy costs. A post on Usenet costs nothing, so those are taken and tried without asking anyone. One
source gives only so many downloads a day, and a tracker, Ali's last resort, wants each torrent seeded for days: neither is asked for
anything until the librarian has laid the copies side by side and chosen.
An order runs here while the agent talks, and it's woken when it has ended. A book is taken out on Ali's word alone, and its file kept 30
days; Calibre's library is only read.
"""
import concurrent.futures
import contextlib
import datetime
import html
import itertools
import json
import os
import re
import secrets
import shutil
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # which `python3 -I` leaves out
import comics_tools as T  # noqa: E402
import copies  # noqa: E402
import epubs  # noqa: E402
import eyes  # noqa: E402

BO = "http://bookorbit:3000"  # by name, on edge
T.AUTH[BO] = {"Authorization": "Bearer " + T.E.get("BOOKORBIT_API_KEY", "")}
AT, OUT = "/state/books.json", "/state/books"  # what's kept here, and the files of the books taken out
KEPT = 30 * T.DAY
TRIES = 4  # free copies tried for one order
AGAIN = 20  # seconds, and three times as long each time: how soon what failed is tried again
PASSING = ("it couldn't be fetched", "a book of that name", "still not here")  # why a copy was no good that day, not for good
STALE = 45 * 60  # a search's copies can be fetched for an hour
IDLE = 4  # orders open at BookOrbit that wait for somebody to choose; it allows ten at a time, all told
A_DAY = {"Z-Library": 10}  # the downloads a source gives in a day, to an account that pays nothing
PATIENCE = {False: 2 * T.HOUR, True: 12 * T.HOUR}  # a download still going after this is stuck; an audiobook's
OPEN, HERE = ("next", "coming"), ("in", "pick", "none", "stuck")  # where an order is while it runs, and where it ends
# The orders, by their code: each one book, where it is, the copies seen and those tried. The jobs: the orders he asked for at once, where
# he did, and which of them the agent has heard the end of. What was taken out: each book as it was, and its files.
BOOKS = {"orders": {}, "jobs": {}, "out": {}}
HANDS, WAKE, WATCHED = threading.Lock(), threading.Event(), {}
SITES, COVERS, PLACE = {}, {}, {}  # what the book sites said of a title; the covers last shown of a book; the two libraries
ADULT = {"erotica", "erotic romance", "smut", "bdsm"}  # the sites' genres of what nobody here looks into


def bo(method, path, body=None, **more):
    return T.call(method, f"{BO}/api/v1{path}", body, **more)


def pull(path, to):
    """A file of BookOrbit's, to disk."""
    with urllib.request.urlopen(urllib.request.Request(f"{BO}/api/v1{path}", headers=T.AUTH[BO]), timeout=600) as r, open(to, "wb") as f:
        shutil.copyfileobj(r, f)


def push(path, file, name, kind="application/octet-stream"):
    """A file from disk, to BookOrbit."""
    edge = secrets.token_hex(16)
    name = re.sub(r'[\x00-\x1f"\\/]', "_", name)
    head = f'--{edge}\r\nContent-Disposition: form-data; name="file"; filename="{name}"\r\nContent-Type: {kind}\r\n\r\n'.encode()
    tail = f"\r\n--{edge}--\r\n".encode()
    with open(file, "rb") as f:
        body = itertools.chain([head], iter(lambda: f.read(1 << 16), b""), [tail])
        q = urllib.request.Request(f"{BO}/api/v1{path}", body, {**T.AUTH[BO], "Content-Type": f"multipart/form-data; boundary={edge}",
                                                               "Content-Length": str(len(head) + os.path.getsize(file) + len(tail))}, method="POST")
        try:
            with urllib.request.urlopen(q, timeout=600) as r:
                return json.loads(r.read() or b"null")
        except urllib.error.HTTPError as e:
            raise T.Refused(e.code, e.read().decode("utf-8", "replace")[:400]) from None


def keep():
    with HANDS:
        T.write(AT, BOOKS)


def remember():
    try:
        with open(AT, encoding="utf-8") as f:
            BOOKS.update(json.load(f))
    except (OSError, ValueError) as e:  # none yet, or unreadable
        print(f"no books read: {e}", flush=True)


def since(iso):
    """BookOrbit's times, in seconds."""
    return datetime.datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp()


# --- the shelf -----------------------------------------------------------------------------------------------------------------------

def places():
    """His two libraries: Calibre's, and the one BookOrbit fills, with its two folders."""
    if PLACE.get("until", 0) < time.time():
        found = {x["name"]: x for x in bo("GET", "/libraries")}
        own = found["Books"]
        PLACE.update(until=time.time() + 600, own=own["id"], calibre=(found.get("Calibre") or {}).get("id"),
                     folders={os.path.basename(f["path"]): f["id"] for f in own["folders"]})
    return PLACE


def library(lid):
    """Every book of a library."""
    out, page = [], 0
    while lid is not None:
        r = bo("POST", f"/libraries/{lid}/books", {"pagination": {"page": page, "size": 200}})
        out, page = out + r["items"], page + 1
        if len(out) >= r["total"] or not r["items"]:
            break
    return [b for b in out if b.get("status") != "missing"]


def number(n):
    """A book's number in its series, as one says it: "2", "2.5"."""
    return "" if n in (None, "") else re.sub(r"\.0+$", "", str(n))


def called(b):
    """A book in words: its title, its author, its series and number."""
    of = b.get("seriesName") and f" ({b['seriesName']}{' ' + number(b.get('seriesIndex')) if number(b.get('seriesIndex')) else ''})"
    who = [a["name"] if isinstance(a, dict) else a for a in b.get("authors") or []]
    return f"{b.get('title')}{' by ' + ', '.join(who) if who else ''}{of or ''}"


def year(b):
    """The year a book first came out; its edition's where that's all there is."""
    return b.get("originalPublishedYear") or b.get("publishedYear")


def stars(b):
    """His stars; BookOrbit rounds them, and keeps a half beside."""
    return b.get("ratingExact") or b.get("rating")


def stands(b):
    """How he stands with a book, or nothing when he hasn't touched it."""
    status, out = (b.get("readStatus") or {}).get("status"), []
    done = b.get("readingProgress")
    done = done.get("percentage") if isinstance(done, dict) else done
    if status and status != "unread":
        out.append(status.replace("_", " "))
    if done and status not in ("read", "skimmed"):
        out.append(f"{round(float(done))}% in")
    if when := (b.get("readStatus") or {}).get("finishedAt"):
        out.append("finished " + when[:10])
    if stars(b):
        out.append(f"{stars(b):g} stars")
    return ", ".join(out)


@T.verb("GET", "/books/shelf", "[q: words of a title, an author or a series] → every book he has, a line each: [id] title by author (series and number), year · how he stands with it · anything but an EPUB. Calibre's are his older ones, which you can't change or take out")
def books_shelf(a):
    want, out = T.plain(a.get("q") or ""), {}
    for name, lid in (("Books", places()["own"]), ("Calibre", places()["calibre"])):
        lines = []
        for b in sorted(library(lid), key=lambda b: ((b.get("authors") or [""])[0], b.get("seriesName") or "", eyes.natural(number(b.get("seriesIndex"))), b.get("title") or "")):
            if want not in T.plain(called(b)):
                continue
            kinds = {f.get("format") for f in b.get("files") or []} - {"epub"}
            lines.append(" · ".join(filter(None, (f"[{b['id']}] {called(b)}" + (f", {year(b)}" if year(b) else ""), stands(b), ", ".join(sorted(filter(None, kinds)))))))
        out[name] = lines
    return out


def record(book):
    """One book, all BookOrbit knows of it."""
    try:
        return bo("GET", f"/books/{int(book)}")
    except ValueError:
        raise T.Refused(400, "book: its number, from books/shelf") from None


def his_own(b):
    """Only what BookOrbit fetched can be changed on disk; Calibre's library is Calibre's."""
    if b["libraryId"] != places()["own"]:
        raise T.Refused(409, f"{b['title']} is in Calibre, which you can only read: tell Ali it has to go there, in Calibre itself")
    return b


def closed(b):
    """Why nobody looks inside, or None."""
    return "its genres say it's erotica: nobody looks inside" if {g.lower() for g in b.get("genres") or []} & ADULT else None


# --- what the book sites know ---------------------------------------------------------------------------------------------------------

def sites(title, author=""):
    """What the book sites say of a title: {title, authors, seriesName, seriesIndex, publishedYear, pageCount, isbn13, description, …}."""
    key = T.plain(title), T.plain(author)
    if key not in SITES or SITES[key][0] < time.time() - T.HOUR:
        found = []
        answer = bo("GET", "/metadata-fetch/stream?" + urllib.parse.urlencode({"title": title, **({"author": author} if author else {}), "mediaKind": "ebook"}), raw=True, timeout=90)
        for line in answer.splitlines():
            with contextlib.suppress(ValueError):
                found += [json.loads(line[5:])] if line.startswith("data:") else []
        found = [c for c in found if isinstance(c, dict) and c.get("title")]
        if not found:
            return []
        for old in [k for k, (at, _) in SITES.items() if at < time.time() - T.HOUR]:
            del SITES[old]
        SITES[key] = time.time(), found
    return SITES[key][1]


def text(description):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", description or ""))).strip()


def english(c):
    return (c.get("language") or "english").lower()[:2] == "en"


@T.verb("GET", "/books/find", "title, [author] → what the book sites know of it: each edition's title, author, series and number, year, pages, language, ISBN, what it's about; `here`: he has it. Takes up to 15 seconds")
def books_find(a):
    title = T.need(a, "title")[0]
    found = sites(title, a.get("author") or "")
    seen, out = {}, []
    for c in sorted(found, key=lambda c: (not english(c), -(c.get("communityRatingCount") or 0))):
        key = tuple(copies.bare(copies.plain(copies.main(c["title"])))), tuple(copies.plain((c.get("authors") or [""])[0]))[-1:], english(c)
        if key in seen:
            one = seen[key]
            for k, v in (("series", c.get("seriesName")), ("number", number(c.get("seriesIndex"))), ("pages", c.get("pageCount")), ("isbn", c.get("isbn13")), ("about", text(c.get("description"))[:300])):
                if v and not one.get(k):
                    one[k] = v
            continue
        one = {"title": c["title"], "author": ", ".join(c.get("authors") or []), "series": c.get("seriesName"), "number": number(c.get("seriesIndex")),
               "year": year(c), "pages": c.get("pageCount"), "language": None if english(c) else c.get("language"),
               "isbn": c.get("isbn13"), "about": text(c.get("description"))[:300]}
        seen[key] = one
        out.append(one)
    out = [{k: v for k, v in x.items() if v} for x in out[:12]]
    for x, have in zip(out, owned([(x["title"], x.get("author", "").split(", ")[0]) for x in out])):
        if have:
            x["here"] = have
    return out or {"nothing": "the book sites know no such title, or don't answer: try another spelling, or the web"}


def owned(books, sound=False):
    """For each (title, author), the book he has of it, or None."""
    if not books:
        return []
    r = bo("POST", "/book-requests/availability", {"items": [{"title": t, "author": who, "mediaKind": "audiobook" if sound else "ebook"} for t, who in books]})
    return [x.get("ownedBookId") for x in (r if isinstance(r, list) else r["items"])]


# --- an order: its copies ---------------------------------------------------------------------------------------------------------------

def wanted(b, his=None):
    """An order, from the agent's words for a book and from what the book sites know of it. Of an earlier one for the same book, the copies
    tried aren't taken again. No ISBN but the agent's: the sites' are as often a graphic novel's, or another language's."""
    title, author = T.need(b, "title", "author")
    full, title, author = str(title), copies.main(str(title)) or str(title), str(author)
    sound = T.yes(b, "audiobook") or False
    with contextlib.suppress(T.Refused, OSError, ValueError):  # the sites are a help, no more
        sites(title, author)
    mine = [c for c in (SITES.get((T.plain(title), T.plain(author))) or (0, []))[1]
            if copies.bare(copies.plain(c["title"]))[:len(copies.bare(copies.plain(title)))] == copies.bare(copies.plain(title)) and any(copies.same_author(copies.plain(x), author) for x in c.get("authors") or [])
            and (not copies.NOT_IT.search(c["title"]) or copies.NOT_IT.search(title))]
    ours, tried = [c for c in mine if english(c)] or mine, {}
    for x in sorted((x for x in list(BOOKS["orders"].values()) if same(x, title, author, sound)), key=lambda x: x["made"]):
        tried.update({**{k: why for k, why in x["tried"].items() if not why.startswith(PASSING)}, **({key(x["copy"]): "the one that came before"} if x["state"] == "in" else {})})
    return {"title": title, "full": full, "author": author, "also": [str(x) for x in b.get("also") or []], "kind": "audiobook" if sound else "ebook",
            "series": str(b["series"]) if b.get("series") else None, "number": number(b.get("number")) or None,
            "isbn": re.sub(r"[^\dX]", "", str(b.get("isbn") or "").upper()),
            "pages": [c["pageCount"] for c in ours if c.get("pageCount")], "blurb": max((text(c.get("description")) for c in ours), key=len, default="")[:3000],
            "sites": sorted({c["seriesName"] for c in mine if c.get("seriesName")} | ({str(b["series"])} if b.get("series") else set())),
            "subtitles": sorted({x for c in mine for x in (c.get("subtitle") or "", re.split(r"[:(]| - ", c["title"], maxsplit=1)[-1]) if x}),
            "state": "next", "request": None, "tried": tried, "tries": 0, "picks": [], "list": [], "book": None, "made": time.time(), "after": 0, "shut": {}, "fails": 0, "his": his}


def same(it, title, author, sound):
    """Whether an order is for that book."""
    return (T.plain(it["title"]), T.plain(it["author"]), it["kind"]) == (T.plain(title), T.plain(author), "audiobook" if sound else "ebook")


def key(c):
    return f"{c['indexerId']} {c['guid']}"


def free(c):
    return c.get("delivery") == "usenet"


def last_resort(c):
    """A tracker's copy: one of those is for what nobody else has, or has only in a copy that's no good (ADR-0031)."""
    return c.get("delivery") == "torrent"


def dear(c):
    """What a copy costs, as the order to take them in: nothing, one of the day's downloads, a place among those being seeded."""
    return 0 if free(c) else 2 if last_resort(c) else 1


def waiting(it):
    """Whether an order only waits for a source to give more again. Another copy can be picked for it meanwhile."""
    return it["state"] == "next" and it["after"] > time.time() and bool(it.get("waits"))


def ask_for(it):
    """BookOrbit's own order, under which it searches and fetches. Whoever makes it picks the copy, so it takes none by itself. It closes
    one by itself that nobody touched for six hours, and makes one order of two for the same book: of his own in the app, a copy may be on
    its way or held, and that one is followed."""
    if it["request"]:
        with contextlib.suppress(T.Refused):
            if bo("GET", f"/book-requests/{it['request']}")["status"] in ("approved", "searching", "failed"):
                return
    for x in sorted((x for x in list(BOOKS["orders"].values()) if x["request"] and x["state"] == "pick" and x is not it), key=lambda x: -x.get("looked", 0))[IDLE:]:
        drop(x)
    at, sound = places(), it["kind"] == "audiobook"
    r = bo("POST", "/book-requests", {"mediaKind": it["kind"], "title": it["title"], "authors": [it["author"]], "language": "en", "targetLibraryId": at["own"],
                                      "targetFolderId": at["folders"]["audiobooks" if sound else "ebooks"], "selfServe": True,
                                      **({} if sound else {"preferredFormats": ["epub"]}), **({"isbn13": it["isbn"]} if len(it["isbn"] or "") == 13 else {})})["request"]
    it["request"], d = r["id"], r.get("download")
    if d and r["status"] in ("grabbed", "downloading", "importing", "needs_review"):
        it.update(state="coming", since=time.time(), held=None, waits=None, copy={"indexerId": d["indexerId"], "indexerName": d["indexerName"], "guid": d["releaseTitle"],
                                                                               "title": d["releaseTitle"], "delivery": {"nzb_file": "usenet", "direct_url": "file"}.get(d["source"], "torrent")})


def search(it):
    """Every copy its sources have, each with `rank`, or with `why` it's none. First with the author; then by the title alone, as many
    posts leave the author out; then under its other names."""
    ask_for(it)
    if it["state"] == "coming":
        return []
    seen, it["away"] = {}, {}
    for title, authors in itertools.chain.from_iterable(((t, [it["author"]]), (t, [])) for t in [it["title"], *it["also"]]):
        r = bo("POST", f"/admin/book-requests/{it['request']}/releases/search", {"title": title, "authors": authors}, timeout=180)
        how = {s["indexerId"]: s.get("delivery") for s in r.get("indexers") or []}
        it["away"].update({s["indexerName"]: s.get("error") or s.get("failure") or "no answer" for s in r.get("indexers") or [] if not s["ok"]})
        for c in r["releases"]:
            seen.setdefault(key(c), {**{k: c.get(k) for k in ("indexerId", "indexerName", "guid", "title", "sizeBytes", "format", "formats", "language", "publishedAt", "hasCover", "reasons",
                                                              "narrators", "abridged", "seeders", "series", "vipOnly")}, "delivery": how.get(c["indexerId"])})
        fit, others = {}, {}
        for name in [it["title"], *it["also"]]:
            good, bad = copies.choose(seen.values(), {**it, "title": name, "full": it["full"] if name == it["title"] else name, "series": " ".join(it["sites"])})
            for c in good:
                if c["rank"] > fit.get(key(c), c)["rank"] or key(c) not in fit:
                    fit[key(c)] = c
            others.update({key(c): c for c in bad if others.get(key(c), c)["why"] == copies.OTHER or key(c) not in others})
        if fit and any(free(c) for c in fit.values()):
            break
    fit = sorted(fit.values(), key=lambda c: (dear(c), -c["rank"] - (0 if free(c) else copies.edition(c))))  # what costs least first
    rest = sorted((c for k, c in others.items() if k not in {key(x) for x in fit}), key=nearness)
    it["list"] = [{"n": n, **c} for n, c in enumerate([*fit, *rest], 1)][:150]
    it["looked"] = time.time()
    return it["list"]


def nearness(c):
    """How near a copy that doesn't fit comes: what a librarian can settle first (0, 1), what's another book last."""
    return next((i for i, x in enumerate(("its name", copies.LIKE, "only for", "nobody", "several", "no ", "its size", "not the", "in another")) if c["why"].startswith(x)), 9)


def used(source):
    """When a source gave a download since yesterday at this time, by BookOrbit's own list: his in the app count too. What the source
    refused has no `clientKey`, and used up none."""
    got, lately = [], time.time() - T.DAY
    for r in bo("GET", "/admin/book-requests?limit=100&sortBy=createdAt&sortDir=desc")["items"]:
        if r.get("download") and since(r["download"]["createdAt"]) > lately:
            got += [since(x["createdAt"]) for x in bo("GET", f"/admin/book-requests/{r['id']}/attempts") if x.get("indexerName") == source and x.get("clientKey") and since(x["createdAt"]) > lately]
    return sorted(got)


def cost(c, left):
    """What a copy costs to fetch."""
    if free(c):
        return "nothing"
    if last_resort(c):
        return "three days of seeding, which goes by itself; only so many can wait for that at a time"
    n = left.get(c["indexerName"])
    return "a download" if n is None else "a download, and today's are used up: it would come tomorrow" if not n else "the last download left there today" if n == 1 else f"one of the {n} downloads left there today"


def left_today(listed):
    """{a source that counts its downloads: how many are left}, for those with a copy in the list."""
    return {s: max(0, A_DAY[s] - len(used(s))) for s in {c["indexerName"] for c in listed} & set(A_DAY)}


def seen_as(c):
    """A copy in a line, as the agent compares it with the others."""
    mb = (c.get("sizeBytes") or 0) / 1e6
    codes = {r.get("code") for r in c.get("reasons") or []}
    return " | ".join(filter(None, (
        str(c["n"]), c["indexerName"], html.unescape(c["title"]), ", ".join(c.get("formats") or [c["format"]] if c.get("format") else []) or "no format given",
        f"{mb:.1f} MB" if mb >= 1 else f"{mb:.2f} MB" if mb else "no size given", f"posted {c['publishedAt'][:4]}" if c.get("publishedAt") else "",
        f"read by {', '.join(c['narrators'])}" if c.get("narrators") else "", f"{c['seeders']} seeders" if c.get("seeders") is not None else "",
        ", ".join(f"{s['name']} {s.get('position') or ''}".strip() for s in c.get("series") or []),
        "" if free(c) or c.get("hasCover") else "no cover", "the very edition asked for, by its ISBN" if "isbnMatch" in codes else "")))


def compared(it, everything=False):
    """An order's copies side by side: those that fit, best first, and the last resort's apart; those that may be it under another name;
    what was tried; and how many more there are, and why not. What nobody could use is shown only when nothing else is there."""
    there = {key(c): c for c in it["list"]}
    fit, others = [c for k, c in there.items() if "rank" in c and k not in it["tried"]], [c for k, c in there.items() if "why" in c and k not in it["tried"]]
    some, last = [*[c for c in fit if free(c)][:15], *[c for c in fit if dear(c) == 1][:60 if everything else 15]], [c for c in fit if last_resort(c)][:15]
    near = others if everything else [c for c in others if nearness(c) < 2][:8] or ([] if some or last else [c for c in others if nearness(c) < 9][:12])
    left, maybe, no = left_today([*some, *near]), {}, {}
    for c in near:
        maybe.setdefault(c["why"], []).append(seen_as(c))
    for c in [*fit, *others]:
        if c not in some and c not in last and c not in near:
            why = re.split("[:,]", c["why"])[0] if "why" in c else "more that fit"
            no[why] = no.get(why, 0) + 1
    out = {"fit, best first": [seen_as(c) for c in some], "last resort, when nobody else has the right one": [seen_as(c) for c in last], "not sure": maybe,
           "tried": [f"{seen_as(there[k])} → {why}" if k in there else why for k, why in it["tried"].items()], "not shown": no,
           "what one costs": {c["indexerName"]: cost(c, left) for c in [*some, *last, *near]}, "didn't answer": it.get("away")}
    return {k: v for k, v in out.items() if v}


def drop(it):
    """BookOrbit's order, over."""
    if it.get("request"):
        with contextlib.suppress(T.Refused, OSError):
            bo("POST", f"/book-requests/{it['request']}/cancel", {})
        it["request"] = None


# --- an order: fetched, checked, in its place ---------------------------------------------------------------------------------------------

def begin(it):
    """The next copy: of those the agent picked, or else the best of the free ones. What costs something is only ever picked."""
    if not it["list"] or it.get("looked", 0) < time.time() - STALE or not it["request"]:
        search(it)
        if it["state"] == "coming":
            return
    there = {key(c): c for c in it["list"]}
    todo = [there[k] for k in it["picks"] if k in there and k not in it["tried"]]
    if not todo:
        todo = [c for c in it["list"] if "rank" in c and free(c) and key(c) not in it["tried"]] if it["tries"] < TRIES else []
    if not todo:
        if it.get("away") and it["fails"] < 3 and not any("rank" in c and not last_resort(c) and key(c) not in it["tried"] for c in it["list"]):  # a source is away: again in a while
            it.update(fails=it["fails"] + 1, after=time.time() + AGAIN * 6 * 4 ** it["fails"], list=[])
            return
        it["state"] = "pick" if any("rank" in c and key(c) not in it["tried"] and not free(c) for c in it["list"]) else "none"
        it["picks"] = []
        if it["state"] == "none":
            drop(it)
        return
    it["shut"] = {source: x for source, x in it["shut"].items() if x[0] > time.time()}
    for c in todo:
        source = c["indexerName"]
        if last_resort(c) and not last_resort(todo[0]):
            break  # those picked before it are only used up for today: they're waited for
        if source not in it["shut"] and len(gone := used(source) if source in A_DAY else []) >= A_DAY.get(source, 1):
            shut(it, c, gone)
        if source in it["shut"]:
            continue  # the next of them may be another's
        try:
            bo("POST", f"/admin/book-requests/{it['request']}/grab", {"indexerId": c["indexerId"], "releaseGuid": c["guid"]}, timeout=180)
        except T.Refused as e:
            if full(str(e)):
                shut(it, c)
                continue
            if "GRAB_CLIENT_UNAVAILABLE" in str(e):  # what downloads is away: nothing wrong with the copy
                raise
            it["tried"][key(c)] = f"it couldn't be fetched: {said(e)}"
        else:
            it.update(state="coming", copy={k: c.get(k) for k in ("indexerId", "indexerName", "guid", "title", "delivery")}, since=time.time(), held=None, waits=None)
        it["tries"] += free(c)
        return
    back, why = min(it["shut"][c["indexerName"]] for c in todo if c["indexerName"] in it["shut"])
    it.update(after=back, waits=why)


def full(why):
    """Whether it's the source that gives nothing more for now, and not something about the copy: in Z-Library's words, or the tracker's."""
    return any(x in why.lower() for x in ("limit", "unsatisfied"))


def shut(it, c, gone=()):
    """A copy's source gives nothing more for now: until one of the day's downloads is back, a day after the first of them (`gone`); else it's asked again in some hours."""
    back = max(time.time() + 900, gone[0] + T.DAY + 300) if gone else time.time() + 3 * T.HOUR
    it["shut"][c["indexerName"]] = [back, f"{c['indexerName']} gives no more for now, as too much of what came still has to be seeded: it's asked again {T.pkt(back)}" if c["delivery"] == "torrent"
                                    else f"{c['indexerName']}'s downloads for today are used up: it's fetched {T.pkt(back)}"]


def said(e):
    """BookOrbit's reason, without its JSON."""
    try:
        return str(json.loads(str(e)).get("message"))[:200]
    except (ValueError, AttributeError):
        return str(e)[:200]


def follow(it):
    """What became of the copy on its way."""
    r, no = bo("GET", f"/book-requests/{it['request']}"), None
    d, k = r.get("download") or {}, f"{it['copy']['indexerId']} {it['copy']['guid']}"
    if r["status"] == "available":
        return arrived(it, r["matchedBookId"], k)
    if r["status"] == "needs_review":
        why = ((bo("GET", f"/admin/book-requests/{it['request']}/review") or {}).get("verification") or {}).get("reason")
        if why in ("no_title", "author_mismatch"):  # damaged, as good as always, or someone else's book
            no = "what came has no title inside: most likely damaged" if why == "no_title" else "what came is by someone else"
        elif "already exists" in (r.get("statusReason") or ""):
            no = "a book of that name is on the shelf already"
        elif it.get("held"):  # let in a moment ago, and still held
            no = f"BookOrbit won't file it: {r.get('statusReason')}"
        else:  # another edition, or a name the sites know for another book: that's for the librarian, who reads its first page
            it["held"] = r.get("statusReason") or "BookOrbit wasn't sure of it"
            return bo("POST", f"/admin/book-requests/{it['request']}/force-file", {}, timeout=180)
        bo("POST", f"/admin/book-requests/{it['request']}/discard-import", {})
    elif r["status"] in ("failed", "rejected", "cancelled") or d.get("status") == "failed":
        no = d.get("errorMessage") or r.get("statusReason") or r["status"]
        if full(no) and not free(it["copy"]):
            it["state"] = "next"
            return shut(it, it["copy"])
        if r["status"] in ("rejected", "cancelled"):
            it["request"] = None
    elif time.time() - it["since"] > PATIENCE[it["kind"] == "audiobook"]:
        no = f"still not here after {round((time.time() - it['since']) / T.HOUR)} hours"
        drop(it)
    if no:
        it["tried"][k] = no
        it["state"] = "next"


def arrived(it, book, k):
    """It's filed: read through, kept or thrown out again, its series and number set as they were ordered."""
    b = record(book)
    wrong, inside = opened(b, it)
    if sure := [x for bad, x in wrong if bad]:  # it goes before the next one comes, as the two would have one name
        bo("DELETE", "/books", {"bookIds": [b["id"]]})
        it["tried"][k] = "; ".join(sure)
        it.update(state="next", request=None, book=None)
        return
    right = {}
    if it["series"] and (T.plain(b.get("seriesName") or "") != T.plain(it["series"]) or number(b.get("seriesIndex")) != (it["number"] or "")):
        right = {"seriesName": it["series"], "seriesIndex": it["number"]}
    if it["kind"] == "ebook" and not english({"language": b.get("language")}):
        right["language"] = "English"
    if right:
        bo("PATCH", f"/books/{b['id']}/metadata", right)
        file_under(b)
    it.update(state="in", book=b["id"], request=None, came=time.time(), wrong=[x for _, x in wrong], inside=inside)
    T.note("book came", it["title"], [it["number"]] if it["number"] else [])


def file_under(b):
    """A book's folder is named after its record: again, once that has changed."""
    with contextlib.suppress(T.Refused, OSError):
        bo("POST", f"/books/{b['id']}/write-and-rename", {})


def opened(b, want):
    """What's wrong with a book that came, and what the librarian reads of it."""
    if want["kind"] == "audiobook":
        long = [f.get("durationSeconds") or 0 for f in b["files"]]
        return copies.lasts(sum(long), len(long), want), {"lasts": f"{sum(long) / 3600:.1f} hours", "files": len(long)}
    file = next((f for f in b["files"] if f["format"] == "epub"), None)
    if not file:
        return [(False, f"it's no EPUB but {', '.join(f['format'] for f in b['files'])}, which I can't read")], {}
    look = read(file)
    return copies.found(look, want), {} if closed(b) else pages(look)


def read(file):
    """A book's file, looked through; one at a time, for its memory."""
    with T.LOOKING, tempfile.NamedTemporaryFile(suffix=".epub") as f:
        pull(f"/books/files/{file['id']}/download", f.name)
        return epubs.look(f.name)


def pages(look, more=False):
    """What a librarian reads of a book to know it: its first pages, how its story begins, how it ends, its contents."""
    size = 1500 if more else 700
    return {"words": look["count"], "first pages": look["front"][:size], "begins": look["begins"][:500 if more else 300], "ends": look["ends"][-300 if more else -150:],
            **({"translation": look["translated"]} if look["translated"] else {}), "chapters": len(look["contents"]), "contents": look["contents"][:60 if more else 12]}


def over(it):
    return it["state"] in HERE


def step(it):
    """An order one step further. What fails is tried again, later each time, and is stuck in the end."""
    if it["state"] not in OPEN or it["after"] > time.time():
        return
    try:
        begin(it) if it["state"] == "next" else follow(it)
        it.pop("trouble", None)
    except Exception as e:  # noqa: BLE001 - BookOrbit is away, or it's a fault of ours: it mustn't stop the others
        why = f"{type(e).__name__}: {T.scrub(said(e))}"
        print(f"books: {it['title']}: {why}", flush=True)
        it["fails"] += 1
        it.update(after=time.time() + min(AGAIN * 3 ** it["fails"], T.HOUR), trouble=why)
        if it["fails"] > 6:
            it["state"] = "stuck"


def tend():
    """A step of every order."""
    todo = [it for it in list(BOOKS["orders"].values()) if it["state"] in OPEN and it["after"] <= time.time()]
    if todo:
        with concurrent.futures.ThreadPoolExecutor(3) as pool:
            list(pool.map(step, todo))
    now = time.time()
    for code, it in list(BOOKS["orders"].items()):  # one only looked at lasts a day, the others a month: what was tried for a book isn't tried again
        if now - it["made"] > (T.DAY if not any(code in j["orders"] for j in BOOKS["jobs"].values()) else 30 * T.DAY) and over(it):
            drop(it)
            del BOOKS["orders"][code]
    for code, j in list(BOOKS["jobs"].items()):
        if not any(c in BOOKS["orders"] for c in j["orders"]):
            del BOOKS["jobs"][code]
    for code, x in list(BOOKS["out"].items()):
        if now - x["at"] > KEPT:
            shutil.rmtree(f"{OUT}/{code}", ignore_errors=True)
            del BOOKS["out"][code]
    keep()
    return todo


def work():
    """The orders' own thread, for as long as comics-tools runs."""
    while True:
        busy = False
        try:
            busy = bool(tend())
        except Exception as e:  # noqa: BLE001 - whatever it was, the orders go on
            print(f"books: {type(e).__name__}: {T.scrub(str(e))[:300]}", flush=True)
        T.BEAT[1:] = [time.time()]
        WAKE.wait(2 if busy else 30)
        WAKE.clear()


# --- an order: what the agent sees of it --------------------------------------------------------------------------------------------------

def told(code, it):
    """Where an order is, in words; of one that's here, what the librarian needs to judge it."""
    head = {"order": code, "book": called({"title": it["title"], "authors": [it["author"]], "seriesName": it["series"], "seriesIndex": it["number"]}), **({"audiobook": True} if it["kind"] == "audiobook" else {})}
    tried = {"tried": list(it["tried"].values())} if it["tried"] else {}
    if it["state"] == "in":
        return {**head, "is": "on the shelf", "id": it["book"], "from": it["copy"]["indexerName"], "copy": html.unescape(it["copy"]["title"]), **tried,
                **({"BookOrbit wasn't sure": it["held"]} if it.get("held") else {}), "check": it["wrong"] or "whole, and by its text the right book", **it["inside"]}
    if it["state"] == "pick":
        return {**head, "is": "yours to choose: nothing free fits, and these cost something. Compare them, then books/grab", **compared(it)}
    if it["state"] == "none":
        return {**head, "is": "nowhere to be had", **compared(it)}
    if it["state"] == "stuck":
        return {**head, "is": "stuck", "why": it.get("trouble"), **tried}
    return {**head, "is": "being fetched" if it["state"] == "coming" else "being looked for", **({"from": it["copy"]["indexerName"]} if it["state"] == "coming" else {}),
            **({"waits": it["waits"]} if it.get("waits") else {}), **({"trouble": it["trouble"]} if it.get("trouble") else {}), **tried}


def told_of(job, codes, wait):
    """What the agent hears at once: each order that ends while it waits, and the others as they stand."""
    end = time.time() + wait
    WATCHED.update({c: end + 30 for c in codes})  # it's about to hear of these: no news for it
    while time.time() < end and not all(over(BOOKS["orders"][c]) for c in codes) and not all(BOOKS["orders"][c]["after"] > time.time() + 20 for c in codes if not over(BOOKS["orders"][c])):
        time.sleep(0.5)
    done = [c for c in codes if over(BOOKS["orders"][c])]
    with HANDS:
        job["told"] = sorted({*job["told"], *done})
    for c in codes:
        WATCHED.pop(c, None)
    keep()
    out = {"ended": [told(c, BOOKS["orders"][c]) for c in done], "on its way": [told(c, BOOKS["orders"][c]) for c in codes if c not in done]}
    return {k: v for k, v in out.items() if v}


def asked(a):
    """Ali's message that asked for it: nothing is fetched that he didn't ask for."""
    h = T.heard(a)
    if h["sign"] == "no" or T.when(h["id"]) < time.time() - T.WEEK:
        raise T.Refused(403, "that isn't Ali asking for it: his message's ids, from the last week")
    return h


def job_of(code):
    return next((j for j in BOOKS["jobs"].values() if code in j["orders"]), None)


@T.verb("POST", "/books/get", "books: [{title (its own, without the series), author, [series, number: as the series' list has them], [also: other names it goes by], [isbn], [audiobook: true]}], " + T.HIS + " → looked for, fetched, checked and on the shelf. Free copies only; where there's none, the ones that cost something come back side by side, for you to choose. One book: it answers once it's here, in a minute or two; several: at once, and you're woken when they've ended")
def books_get(a):
    want, h = T.need(a, "books")[0], asked(a)
    if not isinstance(want, list) or not all(isinstance(b, dict) for b in want) or len(want) > 40:
        raise T.Refused(400, "books: a list of up to 40, each {title, author, …}")
    for b in want:
        T.need(b, "title", "author")
    out, here = {}, {}
    for sound in (False, True):
        some = [b for b in want if (T.yes(b, "audiobook") or False) == sound]
        here.update({id(b): x for b, x in zip(some, owned([(copies.main(str(b["title"])) or b["title"], b["author"]) for b in some], sound)) if x})
    have = {id(b): x for b, x in ((b, here[id(b)]) for b in want if id(b) in here)}
    going = {(T.plain(it["title"]), T.plain(it["author"]), it["kind"]): c for c, it in BOOKS["orders"].items() if it["state"] in OPEN}
    todo = []
    for b in want:
        same = going.get((T.plain(copies.main(str(b["title"]))), T.plain(b["author"]), "audiobook" if T.yes(b, "audiobook") else "ebook"))
        if id(b) in have:
            out.setdefault("he has it already", []).append({"title": b["title"], "id": have[id(b)]})
        elif same:
            out.setdefault("on its way already", []).append(told(same, BOOKS["orders"][same]))
        else:
            todo.append(b)
    if not todo:
        return out
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        its = {secrets.token_hex(2): it for it in pool.map(lambda b: wanted(b, h["id"]), todo)}
    job = {"made": time.time(), "at": h["at"], "orders": list(its), "told": []}
    with HANDS:
        BOOKS["orders"].update(its)
        BOOKS["jobs"][secrets.token_hex(3)] = job
    keep()
    WAKE.set()
    return {**told_of(job, list(its), float(a.get("wait", 100 if len(its) == 1 else 0))), **out}


def order_of(a):
    """An order, by its code, or by the book that came of it."""
    code = str(a.get("order") or "").lower()
    if a.get("book"):
        code = next((c for c, it in sorted(BOOKS["orders"].items(), key=lambda x: -x[1]["made"]) if str(it.get("book")) == str(a["book"])), "")
    if code not in BOOKS["orders"]:
        raise T.Refused(404, "no such order: GET /books/jobs lists them")
    return code, BOOKS["orders"][code]


@T.verb("GET", "/books/posts", "title, author, [series, number], [also: another name to look under], [isbn], [audiobook=true]; or order: one you have → every copy its sources have, side by side, a line each (number | source | name | format | size …), and what one of each source's costs. Nothing is fetched and nothing used up. all=true: also those left out. Their covers: books/covers with the order")
def books_posts(a):
    if a.get("order"):
        code, it = order_of(a)
        if it["state"] not in ("pick", "none", "stuck") and not waiting(it):
            raise T.Refused(409, "it's on his shelf: give title and author to see what else there is" if it["state"] == "in" else "it's on its way: GET /books/jobs")
        it["also"] = list(dict.fromkeys([*it["also"], *([a["also"]] if a.get("also") else [])]))
    else:
        code, it = secrets.token_hex(2), wanted({**a, "also": [a["also"]] if a.get("also") else []})
        BOOKS["orders"][code] = it
    if not waiting(it):
        it["state"] = "pick"  # nothing is fetched until one is picked
    search(it)
    keep()
    if it["state"] == "coming":
        WAKE.set()
        raise T.Refused(409, "a copy of it is on its way already, ordered in BookOrbit itself")
    return {"order": code, **({"he has it": have} if (have := owned([(it["title"], it["author"])], it["kind"] == "audiobook")[0]) else {}), **compared(it, T.yes(a, "all"))}


@T.verb("POST", "/books/grab", "order, copies: [their n in its list, best first], [" + T.HIS + ": for an order he hasn't asked for, and for a copy that's no EPUB or in another language, to which he said yes] → those are tried, one after another, until one is good, the last resort's after all others; it answers once the book is here. What costs something is spent here: compare first (books/posts, books/covers). An order that waits for tomorrow's downloads takes another pick too")
def books_grab(a):
    code, it = order_of(a)
    if it["state"] in OPEN and not waiting(it):
        raise T.Refused(409, "it's being fetched already")
    ns, h = T.need(a, "copies")[0], asked(a) if a.get("message_id") or not it["his"] else None
    chosen = sorted((c for n in (ns if isinstance(ns, list) else [ns]) for c in it["list"] if str(c["n"]) == str(n)), key=last_resort)
    if not chosen:
        raise T.Refused(400, "copies: the n of copies in that order's list")
    if (odd := [c for c in chosen if c.get("why", "").startswith(("no ", "in another"))]) and not T.his_word(h, it["title"], []):
        raise T.Refused(403, f"number {odd[0]['n']} is {odd[0]['why']}, and Ali hasn't said yes to that: ask him, naming {it['title']}")
    job = job_of(code)
    with HANDS:
        if not job:
            job = BOOKS["jobs"][secrets.token_hex(3)] = {"made": time.time(), "at": h["at"], "orders": [code], "told": []}
            it["his"] = h["id"]
        job["told"] = [c for c in job["told"] if c != code]
        it.update(state="next", picks=[key(c) for c in chosen], after=0, waits=None, shut={}, fails=0, tried={k: v for k, v in it["tried"].items() if k not in {key(c) for c in chosen}})
    keep()
    WAKE.set()
    return told_of(job, [code], float(a.get("wait", 100)))


@T.verb("POST", "/books/wrong", "order, or book: one that has just come, why: in a few words, [next: false] → out again, and the next copy is tried: of those you grabbed, else the next free one (next: false: none); it answers once that's here. For a book that isn't the one he asked for, a poor translation, or a broken copy, before he has opened it; later it's books/trash, on his word")
def books_wrong(a):
    code, it = order_of(a)
    why = T.need(a, "why")[0]
    if it["state"] != "in":
        raise T.Refused(409, "nothing has come of that order")
    b = his_own(record(it["book"]))
    if it["came"] < time.time() - 2 * T.DAY or stands(b):
        raise T.Refused(409, "it's his now: books/trash, on his word")
    bo("DELETE", "/books", {"bookIds": [b["id"]]})
    more, job = T.yes(a, "next") is not False, job_of(code)
    with HANDS:
        it["tried"][f"{it['copy']['indexerId']} {it['copy']['guid']}"] = f"not it: {str(why)[:200]}"
        it.update(state="next" if more else "none", book=None, request=None, after=0, tries=0)
        job["told"] = sorted({*job["told"], code}) if not more else [c for c in job["told"] if c != code]
    T.note("book taken out", it["title"], [it["number"]] if it["number"] else [])
    keep()
    WAKE.set()
    return told_of(job, [code], float(a.get("wait", 100))) if more else {"out": called(b)}


@T.verb("GET", "/books/jobs", "→ every order of the last week: on its way, here, yours to choose, or nowhere, what was tried, and where he asked")
def books_jobs(a):
    return [{"asked": T.pkt(j["made"]), "thread_id": j["at"], "books": [told(c, BOOKS["orders"][c]) for c in j["orders"] if c in BOOKS["orders"]]}
            for j in sorted(list(BOOKS["jobs"].values()), key=lambda j: -j["made"]) if j["made"] > time.time() - T.WEEK]


@T.news("books", 20, now=True)
def ended():
    """An order of his that ended while nobody was waiting: the agent looks at what came, and tells him."""
    out, now = {}, time.time()
    for code, j in list(BOOKS["jobs"].items()):
        its = {c: BOOKS["orders"][c] for c in j["orders"] if c in BOOKS["orders"]}
        new = [c for c, it in its.items() if c not in j["told"] and over(it)]
        # All at once, when the last has ended; one that waits for tomorrow's downloads keeps him from none of the others.
        if new and not any(it["state"] in OPEN and it["after"] < now + T.HOUR or WATCHED.get(c, 0) > now for c, it in its.items()):
            out[f"{code} {' '.join(new)}"] = {"thread_id": j["at"], "asked": T.pkt(j["made"]), "books": [told(c, its[c]) for c in new]}
            j["told"] = sorted({*j["told"], *new})  # once: it stays his news until the agent has seen to it
    return out


# --- looking at a book ---------------------------------------------------------------------------------------------------------------------

@T.verb("GET", "/books/look", "book → its record, its first pages, how it begins and ends, its contents, and what the check says of its file")
def books_look(a):
    b = record(T.need(a, "book")[0])
    want = next((it for it in BOOKS["orders"].values() if it.get("book") == b["id"]), None) or {
        "title": b["title"], "author": (b.get("authors") or [{"name": ""}])[0]["name"], "kind": "ebook", "pages": [b.get("pageCount")], "blurb": text(b.get("description"))}
    file = next((f for f in b["files"] if f["format"] == "epub"), None)
    out = {"book": called(b), "id": b["id"], "library": b.get("libraryName"), "subtitle": b.get("subtitle"), "year": year(b), "publisher": b.get("publisher"),
           "language": b.get("language"), "pages": b.get("pageCount"), "isbn": b.get("isbn13"), "stands": stands(b), "about": text(b.get("description"))[:400],
           "files": [f"{f['format']}, {(f.get('sizeBytes') or 0) / 1e6:.1f} MB" for f in b["files"]], "cover": "{width}×{height}".format(**x) if (x := (b.get("covers") or {}).get("ebook")) and x.get("width") else None}
    if file and not closed(b):
        look = read(file)
        out.update(pages(look, more=True), check=[x for _, x in copies.found(look, want)] or "whole, and by its text the right book")
    elif file:
        out["inside"] = closed(b)
    return {k: v for k, v in out.items() if v}


@T.verb("GET", "/books/upto", "book, who: a name (or a place, a thing), [percent: how far he is, when he reads it elsewhere] → what the book says of them up to his place and not a word further, with the chapter. A book he has finished: all of it. Nothing there? They may be from an earlier book of the series: ask that one")
def books_upto(a):
    b, who = record(T.need(a, "book")[0]), str(T.need(a, "who")[0])
    if why := closed(b):
        raise T.Refused(403, why)
    file = next((f for f in b["files"] if f["format"] == "epub"), None)
    if not file:
        raise T.Refused(409, "it's no EPUB: I can't read along in it")
    at = bo("GET", f"/books/files/{file['id']}/progress") or {}
    done = (b.get("readStatus") or {}).get("status") in ("read", "skimmed")
    percent, cfi = (100.5, None) if done else (float(a["percent"]), None) if a.get("percent") else (float(at.get("percentage") or 0), at.get("cfi"))
    if not percent and not cfi:
        raise T.Refused(409, "he hasn't begun it in BookOrbit: ask him how far he is, and give it as percent")
    with T.LOOKING, tempfile.NamedTemporaryFile(suffix=".epub") as f:
        pull(f"/books/files/{file['id']}/download", f.name)
        said_ = epubs.passages(epubs.upto(f.name, cfi, percent), who)
    return {"book": called(b), "his place": "finished" if done else f"{percent:.0f}%", "passages": said_ or "no one of that name up to there"}


def image(path):
    """A picture of BookOrbit's, or None."""
    try:
        return bo("GET", path, raw="bytes", timeout=60)
    except (T.Refused, OSError):
        return None


@T.verb("GET", "/books/covers", "order: the covers of its copies, numbered as in its list; or book: covers to choose from for it, numbered, after the ones of its series as they are (or=: look for them under this title); or books: 12,13,14: those as they are, with their series' → one picture. JPEG: curl -sf -o /tmp/covers.jpg, then open that with view_image")
def books_covers(a):
    tiles = []
    if a.get("order"):
        code, it = order_of(a)
        if not it["request"] or it.get("looked", 0) < time.time() - 600:
            if it["state"] in OPEN or it["state"] == "in":
                raise T.Refused(409, "its copies are gone from the list: books/posts first")
            search(it)
        some = [c for c in it["list"] if c.get("hasCover") and ("rank" in c or T.yes(a, "all"))]
        some = [*[c for c in some if not last_resort(c)][:15], *[c for c in some if last_resort(c)][:5]]
        with concurrent.futures.ThreadPoolExecutor(3) as pool:
            got = pool.map(lambda c: image(f"/admin/book-requests/{it['request']}/releases/cover?" + urllib.parse.urlencode({"indexerId": c["indexerId"], "releaseGuid": c["guid"], "size": "large"})), some)
        tiles = [(im, f"{c['n']}  {(c.get('sizeBytes') or 0) / 1e6:.1f} MB", True) for c, im in zip(some, got) if im]
    elif a.get("books"):
        ids = [int(x) for x in re.findall(r"\d+", str(a["books"]))][:20]
        tiles = as_they_are([record(i) for i in ids])
    else:
        b = record(T.need(a, "book")[0])
        tiles = as_they_are([b])
        found = bo("GET", "/books/cover/search?" + urllib.parse.urlencode({"title": a.get("or") or copies.main(b["title"]), "author": (b.get("authors") or [{"name": ""}])[0]["name"]}), timeout=90)
        found = [c for c in found if (c.get("width") or 0) >= 400 and 1.2 <= (c.get("height") or 0) / c["width"] <= 1.8][:15]
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            got = list(pool.map(lambda c: image(c["previewUrl"].removeprefix("/api/v1")), found))
        shown = [(c, im) for c, im in zip(found, got) if im]
        COVERS[b["id"]] = [c["url"] for c, _ in shown]
        tiles += [(im, f"{n}  {c['width']}×{c['height']}", True) for n, (c, im) in enumerate(shown, 1)]
    if not tiles:
        raise T.Refused(404, "no covers to be had")
    with T.LOOKING:
        return eyes.jpeg(eyes.faces(tiles))


def as_they_are(some):
    """The covers of books as they stand, with those of their series beside them, in its order: what a new one should match."""
    names = {T.plain(b["seriesName"]) for b in some if b.get("seriesName")}
    beside = {b["id"]: b for lid in (places()["own"], places()["calibre"]) for b in (library(lid) if names else ()) if T.plain(b.get("seriesName") or "") in names}
    every = sorted({**beside, **{b["id"]: b for b in some}}.values(), key=lambda b: (b.get("seriesName") or "", eyes.natural(number(b.get("seriesIndex"))), b["id"]))[:24]
    ask = {b["id"] for b in some}
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        got = pool.map(lambda b: image(f"/books/{b['id']}/cover"), every)
    return [(im or "no cover", f"[{b['id']}] {number(b.get('seriesIndex')) + '. ' if b.get('seriesName') else ''}{b['title']}", b["id"] in ask) for b, im in zip(every, got)]


# --- cards (comics_tools.py → cards) ------------------------------------------------------------------------------------------------------

READER = "https://bookorbit.aliammar.net/book/"  # where he reads


def link(b):
    return f"[{b['title']}](<{READER}{b['id']}>)"


def long(*counts):
    """How long a book is, or some, for somebody who reads a page in some 70 seconds; nothing when a count can't be one of pages (of CDs, say)."""
    pages = sum(counts) if min(x or 0 for x in counts) >= 40 else 0
    hours = round(pages * 1.2 / 60)
    return f"{pages} pages" + (f", about {hours} hours" if hours > 1 else "") if pages else None


def writers(some):
    return ", ".join(list(dict.fromkeys(a["name"] if isinstance(a, dict) else a for b in some for a in (b.get("authors") or [])[:2]))[:3])


@T.face("books")
def of_books(c):
    """Books he has: one of them, or several, a line each, in a series' order."""
    some = [record(i) for i in (c["books"] if isinstance(c["books"], list) else [c["books"]])][:20]
    covers = {"covers": [lambda b=b: image(f"/books/{b['id']}/cover") for b in some[:eyes.BANNER]], "more": max(len(some) - eyes.BANNER, 0), "url": f"{READER}{some[0]['id']}"}
    name = lambda b: f"{b['seriesName']} {number(b.get('seriesIndex'))}".strip()  # noqa: E731
    if len(some) == 1:
        b = some[0]
        return {**covers, "title": b["title"], "line": name(b) if b.get("seriesName") else None, "about": text(b.get("description")), "facts": [writers(some), str(year(b) or ""), long(b.get("pageCount")), stands(b)]}
    one = len({b.get("seriesName") for b in some}) == 1 and some[0].get("seriesName")
    lines = "\n".join(f"{number(b.get('seriesIndex')) + '. ' if one and number(b.get('seriesIndex')) else ''}{link(b)}" + ("" if one else f", {writers([b])}") for b in some)
    return {**covers, "title": one or f"{T.count(len(some)).capitalize()} books", "list": lines, "button": "Start with the first" if one else None, "url": covers["url"] if one else None,
            "facts": [writers(some) if one else None, f"{len(some)} books", long(*(b.get("pageCount") for b in some))]}


@T.face("book")
def of_book(c):
    """A book he hasn't got, as the book sites have it: what most readers know it by, and its cover."""
    title, author = T.need(c["book"] if isinstance(c["book"], dict) else {}, "title", "author")
    known = next((found for (t, _), (_, found) in list(SITES.items()) if t == T.plain(title)), None) or sites(title, author)
    mine = sorted((x for x in known if copies.bare(copies.plain(copies.main(x["title"]))) == copies.bare(copies.plain(copies.main(title))) and any(copies.same_author(copies.plain(w), author) for w in x.get("authors") or [])),
                  key=lambda x: (not english(x), -(x.get("communityRatingCount") or 0)))
    first = lambda *names: next((x[k] for k in names for x in mine if x.get(k)), None)  # noqa: E731
    cover = next((x["coverUrl"] for x in mine if x.get("coverUrl") and x.get("coverShape") != "square"), None)
    years = sorted(int(year(x)) for x in mine if year(x))  # the first, when two agree on it: many give an edition's, and some a wrong one
    counts = sorted(x["pageCount"] for x in mine if (x.get("pageCount") or 0) >= 40)
    at = [x["sourceUrl"] for x in mine if (x.get("sourceUrl") or "").startswith("https://")]
    return {"title": title, "url": next((u for u in at if "//www.goodreads.com/" in u), at[0] if at else None), "button": T.ABOUT, "about": text(first("description")), "facts": [author, str(years[0]) if years[:1] == years[1:2] != [] else None, long(counts[len(counts) // 2] if counts else 0)],
            "line": f"{first('seriesName')} {number(first('seriesIndex'))}".strip() if first("seriesName") else None,
            "covers": [lambda: image("/books/cover/proxy?" + urllib.parse.urlencode({"url": cover}))] if cover else []}


@T.verb("POST", "/books/cover", "book, n: a cover's number on the picture books/covers last gave you of that book → it's the book's cover now")
def books_cover(a):
    b, n = record(T.need(a, "book")[0]), int(T.need(a, "n")[0])
    there = COVERS.get(b["id"]) or []
    if not 1 <= n <= len(there):
        raise T.Refused(400, "n: a number on the picture of GET /books/covers?book=…, looked at just before")
    bo("POST", f"/books/{b['id']}/cover/from-url", {"url": there[n - 1]}, timeout=90)
    return {"cover of": called(b), "is now": "{width}×{height}".format(**(record(b["id"]).get("covers") or {}).get("ebook") or {"width": "?", "height": "?"})}


# --- what's written of a book, and his place in it ------------------------------------------------------------------------------------------

@T.verb("POST", "/books/fix", "book, and what's wrong in its record: [title], [subtitle], [author], [series, number] (series: \"\" takes it out of one), [year], [language] → put right, in BookOrbit alone for one of Calibre's")
def books_fix(a):
    b = record(T.need(a, "book")[0])
    right = {**{k: str(a[k]) or None for k in ("title", "subtitle", "language") if k in a}, **({"authors": [str(a["author"])]} if a.get("author") else {}), **({"publishedYear": int(a["year"])} if a.get("year") else {})}
    if "series" in a or "number" in a:
        name = a.get("series", b.get("seriesName"))
        right.update(seriesName=name or None, seriesIndex=number(a.get("number", b.get("seriesIndex") if name else None)) or None if name else None)
    if not right:
        raise T.Refused(400, "missing: what to put right")
    bo("PATCH", f"/books/{b['id']}/metadata", right)
    if b["libraryId"] == places()["own"]:
        file_under(b)
    return {"was": called(b), "is": called(record(b["id"]))}


@T.verb("POST", "/books/read", "book, " + T.HIS + ", and what he said: [status: read | reading | unread | want_to_read | on_hold | abandoned], [stars: 0.5 to 5; 0 takes them off], [percent: how far he is, reading it elsewhere] or [chapter: its name in the contents] → marked in his own account, on his word")
def books_read(a):
    b = record(T.need(a, "book")[0])
    h = T.heard(a)
    if not any(T.his_word(h, name, []) for name in (b["title"], b.get("seriesName")) if name):
        raise T.Refused(403, f"neither his words nor the post they answer name {b['title']}: ask him")
    did, file = [], next((f for f in b["files"] if f["format"] == "epub"), b["files"][0] if b["files"] else None)
    if a.get("chapter") or a.get("percent") not in (None, ""):
        percent = float(a["percent"]) if a.get("percent") not in (None, "") else begins_at(file, str(a["chapter"]))
        bo("POST", f"/books/files/{file['id']}/progress", {"percentage": max(0.0, min(100.0, percent)), "cfi": None})
        did.append(f"at {percent:.0f}%")
    if a.get("status"):
        bo("PATCH", f"/books/{b['id']}/status", {"status": a["status"]})
        did.append(a["status"].replace("_", " "))
    if a.get("stars") not in (None, ""):
        bo("PATCH", f"/books/{b['id']}/personal-rating", {"rating": float(a["stars"]) or None})
        did.append(f"{float(a['stars']):g} stars")
    if not did:
        raise T.Refused(400, "missing: status, stars, percent or chapter")
    return {"book": called(b), "marked": did, "before": stands(b) or "nothing"}


def begins_at(file, chapter):
    """How far into a book a chapter begins, in percent of its text."""
    with T.LOOKING, tempfile.NamedTemporaryFile(suffix=".epub") as f:
        pull(f"/books/files/{file['id']}/download", f.name)
        e = epubs.Epub(f.name)
        toc = [(name, e.at(link, os.path.dirname(e.toc))) for name, link in e.contents()]
        part = next((p for name, p in toc if T.plain(name) == T.plain(chapter)), None) or next((p for name, p in toc if T.plain(chapter) in T.plain(name)), None)
        if part not in e.spine:
            raise T.Refused(404, f"no chapter of that name: {', '.join(name for name, _ in toc[:40])}")
        long = [len(e.text(n)) if n else 0 for n in e.spine]
    return 100 * sum(long[:e.spine.index(part)]) / max(1, sum(long))


# --- out, and back ---------------------------------------------------------------------------------------------------------------------------

def take_out(book):
    """A book off the shelf: its files and all that's known of it are kept here 30 days."""
    b = his_own(record(book))
    code = secrets.token_hex(3)
    os.makedirs(f"{OUT}/{code}")
    files = []
    for f in b["files"]:
        pull(f"/books/files/{f['id']}/download", f"{OUT}/{code}/{f['id']}")
        files.append({"at": str(f["id"]), "name": f.get("filename") or f"{b['title']}.{f['format']}", "format": f["format"]})
    spot = bo("GET", f"/books/files/{b['files'][0]['id']}/progress") if b["files"] else None
    if im := image(f"/books/{b['id']}/cover"):
        with open(f"{OUT}/{code}/cover.jpg", "wb") as f:
            f.write(im)
    bo("DELETE", "/books", {"bookIds": [b["id"]]})
    with HANDS:
        BOOKS["out"][code] = {"at": time.time(), "files": files, "percent": (spot or {}).get("percentage"), "cover": bool(im), "status": (b.get("readStatus") or {}).get("status"), "rating": stars(b),
                              "book": {**{k: b.get(k) for k in ("title", "subtitle", "seriesName", "language", "publishedYear", "isbn13")}, "seriesIndex": number(b.get("seriesIndex")) or None, "authors": [x["name"] for x in b.get("authors") or []]}}
    keep()
    return {"out": called(b), "kept": "30 days"}


T.STEPS["book-out"] = take_out


@T.verb("POST", "/books/trash", "book, " + T.HIS + " → off his shelf, kept 30 days: at once when he asked for it himself, else a question for him, as with comics. Not Calibre's")
def books_trash(a):
    b = his_own(record(T.need(a, "book")[0]))
    return T.propose(a, b["title"], f"{called(b)}, off his shelf (kept 30 days)", [{"name": None, "target": f"book {b['id']}", "said": stands(b) or "he hasn't opened it", "steps": [["book-out", b["id"]]]}])


@T.verb("GET", "/books/trash", "→ the books taken out in the last 30 days")
def books_trashed(a):
    return [{"out": code, "book": called(x["book"]), "since": T.pkt(x["at"])} for code, x in sorted(BOOKS["out"].items(), key=lambda y: -y[1]["at"])]


@T.verb("POST", "/books/undo", "out: one of GET /books/trash → back on the shelf as it was: its place, his stars, its cover")
def books_undo(a):
    code = str(T.need(a, "out")[0])
    x = BOOKS["out"].get(code)
    if not x:
        raise T.Refused(404, "no such book: GET /books/trash")
    at = places()
    sound = not any(f["format"] in copies.TEXT for f in x["files"])
    got = push(f"/libraries/{at['own']}/upload?folderId={at['folders']['audiobooks' if sound else 'ebooks']}", f"{OUT}/{code}/{x['files'][0]['at']}", x["files"][0]["name"])
    book = landed(got)
    for f in x["files"][1:]:
        push(f"/books/{book}/files", f"{OUT}/{code}/{f['at']}", f["name"])
    bo("PATCH", f"/books/{book}/metadata", {k: v for k, v in x["book"].items() if v})
    lost = {}
    if x.get("cover"):
        try:
            push(f"/books/{book}/cover", f"{OUT}/{code}/cover.jpg", "cover.jpg", "image/jpeg")
        except (T.Refused, OSError) as e:
            lost = {"cover": f"not put back: {said(e)}"}
    if x.get("percent"):
        bo("POST", f"/books/files/{record(book)['files'][0]['id']}/progress", {"percentage": float(x["percent"]), "cfi": None})
    if x.get("status"):
        bo("PATCH", f"/books/{book}/status", {"status": x["status"]})
    if x.get("rating"):
        bo("PATCH", f"/books/{book}/personal-rating", {"rating": x["rating"]})
    with HANDS:
        del BOOKS["out"][code]
    shutil.rmtree(f"{OUT}/{code}", ignore_errors=True)
    T.note("book put back", x["book"]["title"], [])
    keep()
    return {"back": called(record(book)), "id": book, **lost}


def landed(got):
    """The book an upload became, once BookOrbit has read the file."""
    for _ in range(30):
        time.sleep(1)
        if (b := record(got["bookId"])).get("title") and b.get("authors"):
            break
    return got["bookId"]


@T.verb("POST", "/books/add", "message_id + thread_id of Ali's message with a book file on it → on his shelf, checked")
def books_add(a):
    at = T.in_ours(T.need(a, "thread_id")[0])
    m = T.chat(f"{T.q(at)}/messages/{T.q(T.need(a, 'message_id')[0])}")
    if m["author"]["id"] != T.E["COMICS_ALI"]:
        raise T.Refused(403, "message_id must be a message of Ali's")
    mine = [f for f in m.get("attachments") or [] if f["filename"].lower().endswith((".epub", ".pdf"))]
    if not mine:
        raise T.Refused(404, "no EPUB or PDF on that message")
    out = []
    for f in mine:
        if urllib.parse.urlsplit(f["url"]).hostname not in ("cdn.discordapp.com", "media.discordapp.net"):
            raise T.Refused(400, "that file isn't on Discord")
        with tempfile.NamedTemporaryFile(suffix=os.path.splitext(f["filename"])[1]) as t:
            t.write(T.call("GET", f["url"], raw="bytes", timeout=300))
            t.flush()
            got = push(f"/libraries/{places()['own']}/upload?folderId={places()['folders']['ebooks']}", t.name, f["filename"])
        b = record(landed(got))
        T.note("book came", b["title"], [])
        out.append(books_look({"book": b["id"]}))
    return out
