"""komga-wiki: a manga chapter's own title, summary and release date in Komga,
from the series' fan wiki, and from Wikipedia where the fan wiki has none. Komga's manga sources
describe series, not chapters; fan wikis have a page per chapter. A series is linked when it has a
link labelled "Wiki" in Komga, to its wiki's page for chapter 1, and one labelled "Chapters", to the
Wikipedia page that lists its chapters by volume (the comics agent sets both: comics-tools'
manga/wiki). The Wiki page's name gives the rest: "Chapter_1" → "Chapter_1126". For each chapter, the
job reads its page through the wiki's MediaWiki API, takes the title from the infobox, the short
summary as plain text and the release date, and writes them into Komga, locked: nothing overwrites
them, and a chapter with all three is never read again. A chapter the fan wiki gives no date gets the day its volume came out in
Japan, and one it gives no title its English title, from the Wikipedia list, read at each start and
weekly; an exact date found later replaces the volume's. A chapter whose page, title, summary or
date isn't written yet is read again a week later (a day later in its first two weeks), and one
whose number isn't its file's (Komf's reset numbers them 1, 2, 3…) once it is again. Links a later
match dropped (Komf replaces links that aren't locked) are put back, locked. Every chapter in the
library, linked or not, loses the series' description that mangarr writes into each one: a chapter
shows its own summary or none. Hourly, a request a second to a wiki. Python's standard library
only."""
import base64
import datetime
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request

E = os.environ
KOMGA = E.get("KOMGA_URL", "http://komga:25600")
LIBRARY = E.get("KOMGA_LIBRARY", "0S2GKXTMMD47G")  # Manga
STATE = E.get("STATE", "/data/state.json")
EVERY, AGAIN, PAUSE = 3600, 7 * 86400, 1.0  # a pass an hour; what's missing a week later
NEW = 14 * 86400  # … or a day later, for a chapter this new: its page is filled in over its first days
UA = "komga-wiki/1.0 (a home library's chapter titles and dates; a request a second)"
SUMMARIES = ("short summary", "summary", "synopsis", "plot summary", "plot", "blurb")
UNWRITTEN = ("", "TBA", "TBD", "N/A", "?", "???", "TO BE ADDED", "COMING SOON")  # what stands where nobody has written yet
DATES = ("date", "release date", "release_date", "released", "jdate", "publication date")  # a chapter's infobox
MONTHS = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1)}
LABELS = {"wikis": "Wiki", "lists": "Chapters"}  # state's key for each link, and its label in Komga


def komga(method, path, body=None):
    token = base64.b64encode(f"{E['KOMGA_USER']}:{E['KOMF_KOMGA_PASSWORD']}".encode()).decode()
    req = urllib.request.Request(KOMGA + path, None if body is None else json.dumps(body).encode(),
                                 {"Authorization": "Basic " + token, "Content-Type": "application/json"}, method=method)
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read()
    return json.loads(data) if data.strip() else None


def wiki_of(link):
    """(the wiki's APIs to try, a chapter's page name from its number) from a link to the wiki's
    page for chapter 1 ("…/wiki/Chapter_1", "…/wiki/Chapter_001": the same zeros, or
    "…/wiki/Chapter_1_(webtoon)"), or None. comics-tools' manga/wiki takes the same."""
    u = urllib.parse.urlsplit(link)
    m = re.fullmatch(r"(.*?)/wiki/(.*?)(?<!\d)(0*1)((?:[ _]\([^()]*\))?)", urllib.parse.unquote(u.path))
    if u.scheme != "https" or not m:
        return None
    base, stem, width, tail = f"https://{u.netloc}{m.group(1)}", m.group(2), len(m.group(3)), m.group(4)
    name = lambda n: (stem + (n.zfill(width) if n.isdigit() else n) + tail).replace(" ", "_")  # noqa: E731
    return [f"{base}/api.php", f"{base}/w/api.php"], name  # Fandom's, then MediaWiki's own


APIS = {}  # a wiki's API that answered


def page(apis, name, props="wikitext"):
    """A page as the wiki parses it: its wikitext, and with props "wikitext|text" its HTML too (where
    an infobox shows what its template looks up elsewhere); None when the wiki has no such page."""
    q = urllib.parse.urlencode({"action": "parse", "page": name, "prop": props, "format": "json",
                                "formatversion": 2, "redirects": 1})
    for api in [APIS[apis[0]]] if apis[0] in APIS else apis:
        try:
            with urllib.request.urlopen(urllib.request.Request(f"{api}?{q}", headers={"User-Agent": UA}), timeout=30) as r:
                d = json.loads(r.read())
        except (urllib.error.HTTPError, ValueError):
            continue
        APIS[apis[0]] = api
        return None if "error" in d else d["parse"]
    raise urllib.error.URLError(f"no MediaWiki API at {apis[0]}")


def plain(text):
    """Wikitext as plain text: no templates, references, files or markup; links as their words."""
    text = re.sub(r"<!--.*?-->|<ref[^>]*/>|<ref[^>]*>.*?</ref>", "", text, flags=re.S)
    while True:  # templates, innermost first
        text, n = re.subn(r"\{\{[^{}]*\}\}", "", text)
        if not n:
            break
    text = re.sub(r"\[\[(?:File|Image):[^\[\]]*(?:\[\[[^\]]*\]\][^\[\]]*)*\]\]", "", text, flags=re.I)
    text = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", text)
    text = re.sub(r"\[https?://\S+\s+([^\]]*)\]|\[https?://\S+\]", r"\1", text)
    text = re.sub(r"<br\s*/?>", "\n", text)
    text = re.sub(r"<[^>]+>|'{2,}", "", text)
    paragraphs = [re.sub(r"[ \t]+", " ", p).strip() for p in re.split(r"\n\s*\n", text)]
    return "\n\n".join(p for p in paragraphs if p)


def day(text):
    """A whole date in wikitext ("2024-09-16", "September 16, 2024", "16 Sep 2024", {{Start date|2024|9|16}})
    as YYYY-MM-DD; None for anything less (a year, a magazine's issue)."""
    text = re.sub(r"<!--.*?-->|<ref[^>]*/>|<ref[^>]*>.*?</ref>", "", text or "", flags=re.S)
    if m := re.search(r"\{\{\s*(?:start date|dts)\s*\|\s*(\d{4})\s*\|\s*(\d{1,2})\s*\|\s*(\d{1,2})", text, re.I):
        y, mo, d = map(int, m.groups())
    elif m := re.search(r"\b(\d{4})-(\d{2})-(\d{2})\b", text):
        y, mo, d = map(int, m.groups())
    elif m := re.search(r"\b([A-Za-z]{3,9})\.? (\d{1,2}),? (\d{4})\b", text):
        y, mo, d = int(m.group(3)), MONTHS.get(m.group(1)[:3].lower()), int(m.group(2))
    elif m := re.search(r"\b(\d{1,2}) ([A-Za-z]{3,9})\.?,? (\d{4})\b", text):
        y, mo, d = int(m.group(3)), MONTHS.get(m.group(2)[:3].lower()), int(m.group(1))
    else:
        return None
    try:
        return datetime.date(y, mo, d).isoformat() if mo and 1900 < y < 2100 else None
    except ValueError:
        return None


def infobox(html):
    """(source, label, value) for each field of a page's rendered infobox (Fandom's portable one)."""
    text = lambda h: " ".join(re.sub(r"<[^>]+>", " ", h or "").split())  # noqa: E731
    out = []
    for m in re.finditer(r'data-source="([^"]*)"(.*?)</div>\s*</div>', html or "", re.S):
        label = re.search(r'class="pi-data-label[^"]*"[^>]*>(.*?)</h3>', m.group(2), re.S)
        value = re.search(r'class="pi-data-value[^"]*"[^>]*>(.*)', m.group(2), re.S)
        out.append((m.group(1), text(label and label.group(1)), text(value and value.group(1))))
    return out


def chapter(wikitext, html=None, limit=1500):
    """(title, summary, date) from a chapter's page: the infobox's title (or its English one), the
    first of its summary sections that has any text, cut at a sentence near `limit`, and the day it
    came out: from the rendered infobox's date field, else from one in the wikitext's infobox.
    Bulbapedia has the title in its first line ("'''Volume 1: Desperado Pikachu'''") and a date for each
    edition in a {{publications}}, Japan's first."""
    title = date = None
    written = lambda text: text.strip(" .").upper() not in UNWRITTEN  # noqa: E731
    for key in ("title", "ename", "ep_name"):  # a page made on release day has them empty, or "TBA", for a few days
        m = re.search(rf"^\s*\|\s*{key}\s*=[ \t]*(.*?)[ \t]*$", wikitext[:4000], re.M)
        if m and written(plain(m.group(1))):
            title = plain(m.group(1))
            break
    if not title and (m := re.search(r"^'''(?:volume|chapter|episode) [\d.]+: *(.+?)'''", wikitext, re.M | re.I)):
        title = plain(m.group(1))
    for source, label, value in infobox(html):
        if re.search(r"date|release|publish", f"{source} {label}", re.I) and (date := day(value)):
            break
    for key in DATES if not date else ():
        m = re.search(rf"^\s*\|\s*{key}\s*=[ \t]*(.*?)[ \t]*$", wikitext[:4000], re.M | re.I)
        if m and (date := day(m.group(1))):
            break
    for edition in templates(wikitext, "publications") if not date else ():
        if date := day(params(edition)[0].get("date")):
            break
    sections = {}
    for m in re.finditer(r"^==\s*([^=].*?)\s*==\s*$(.*?)(?=^==[^=]|\Z)", wikitext, re.M | re.S):
        sections.setdefault(m.group(1).strip().lower(), plain(m.group(2)))
    summary = next((sections[s] for s in SUMMARIES if written(sections.get(s, ""))), None)
    if not summary and written(sections.get("long summary", "")):
        summary = sections["long summary"].split("\n\n")[0]
    if summary and len(summary) > limit:
        cut = summary.rfind(". ", 0, limit)
        summary = summary[:cut + 1] if cut > limit // 2 else summary[:limit].rstrip() + "…"
    return title, summary, date


def templates(text, name):
    """The insides of each {{name …}} in `text`, nested templates and all."""
    out = []
    for m in re.finditer(r"\{\{\s*" + re.escape(name) + r"\s*(?=[|}])", text, re.I):
        depth, i = 1, m.end()
        while i < len(text) and depth:
            if text.startswith("{{", i):
                depth, i = depth + 1, i + 2
            elif text.startswith("}}", i):
                depth, i = depth - 1, i + 2
            else:
                i += 1
        out.append(text[m.end():i - 2])
    return out


def split(inside):
    """A template's insides at its top-level |s: what comes before the first is the name's own line."""
    parts, depth, start, i = [], 0, 0, 0
    while i < len(inside):
        pair = inside[i:i + 2]
        if pair in ("{{", "[["):
            depth, i = depth + 1, i + 2
            continue
        if pair in ("}}", "]]"):
            depth, i = depth - 1, i + 2
            continue
        if inside[i] == "|" and depth == 0:
            parts.append(inside[start:i])
            start = i + 1
        i += 1
    return parts + [inside[start:]]


def params(inside):
    """({name: value}, [unnamed values]) of a template's insides: its top-level | and = only."""
    named, unnamed = {}, []
    for p in split(inside)[1:]:
        key, eq, value = p.partition("=")
        if eq and "{{" not in key and "[[" not in key:
            named[key.strip().lower()] = value.strip()
        elif p.strip():
            unnamed.append(p.strip())
    return named, unnamed


def english(entry):
    """A chapter's English title from its entry in a list: {{nihongo|"English"|日本語|rōmaji}}'s first
    part, or the entry's own words; without quotes, None when it has none."""
    found = templates(entry, "nihongo")
    if found:
        parts = split(found[0])
        entry = parts[1] if len(parts) > 1 else ""
    return plain(entry).strip().strip('"“”').strip() or None


def volumes(wikitext):
    """({chapter number: (the day its volume came out in Japan, its English title)}, [sub-pages]) from
    a Wikipedia list of chapters: each {{Graphic novel list}}'s date and the chapters it holds,
    numbered as the page shows them: by a {{Numbered list}} (from its start=, else on from the list
    before it in the volume, else from 1) or at the line's start ("*001.", "* Chapter 001:", "* Act 1 :",
    or "*008–011." for a run of chapters under one title, which none of them gets). A volume the page
    numbers from 1 itself (its first list has no start=: 20th Century Boys') is counted on from the
    volumes before it in its table (a sequel's table starts again). A volume whose chapters aren't
    numbered is skipped, not guessed, and so is one numbered from 1 after it, the count lost. A long
    series' list is split into sub-pages, "(1–186)" and on, which the page links to or shows as its own."""
    text, out = re.sub(r"<!--.*?-->", "", wikitext, flags=re.S), {}
    for table in re.split(r"\{\{\s*Graphic novel list/header", text, flags=re.I):
        before = 0  # the chapters in the table's volumes so far; None after one that isn't numbered
        for inside in templates(table, "Graphic novel list"):
            fields, _ = params(inside)
            when, held, from_1 = day(fields.get("originalreldate") or fields.get("reldate")), [], False
            for key, value in fields.items():
                if not key.startswith("chapterlist"):
                    continue
                for a, b, e in re.findall(r"^\s*[*#]+\s*(?:(?:Chapter|Act|Episode|Story)\s+)?0*(\d+)(?:\s*[–-]\s*0*(\d+))?\s*[.:]\s*(.*)$", value, re.M):
                    held += [(n, english(e) if not b else None) for n in range(int(a), int(b or a) + 1)]  # "008–011.": one entry
                for numbered_list in templates(value, "Numbered list"):
                    start, entries = params(numbered_list)
                    if start.get("start", "").isdigit():
                        first = int(start["start"])
                    else:
                        first, from_1 = (held[-1][0] + 1, from_1) if held else (1, True)
                    held += [(first + i, english(e)) for i, e in enumerate(entries)]
            if from_1 and before != 0:  # each volume numbered from 1
                if before is None:
                    continue
                held = [(before + n, title) for n, title in held]
            before = max((n for n, _ in held), default=None)
            for n, title in held:
                out.setdefault(n, (when, title))
    return out, sorted(set(re.findall(r"(?:\[\[|[:|])\s*(List of (?:(?!'')[^][{}|#\n])*? (?:chapters|volumes) \([^][{}|)]*\))", text)))


def list_chapters(link, sleep):
    """{chapter number: (its volume's date, its English title)} from a link to a Wikipedia list of
    chapters, sub-pages and all."""
    u = urllib.parse.urlsplit(link)
    apis, name = [f"https://{u.netloc}/w/api.php"], urllib.parse.unquote(u.path.partition("/wiki/")[2])
    chapters, subs = volumes((page(apis, name) or {}).get("wikitext", ""))
    for sub in subs:
        sleep(PAUSE)
        more, _ = volumes((page(apis, sub) or {}).get("wikitext", ""))
        for n, found in more.items():
            chapters.setdefault(n, found)
    return chapters


def load():
    try:
        return json.load(open(STATE))
    except (OSError, ValueError):
        return {}


def save(state):
    with open(STATE + ".new", "w") as f:
        json.dump(state, f)
    os.replace(STATE + ".new", STATE)


def linked(s, state):
    """(its Wiki link, its Chapters link): one a later match dropped is put back."""
    have = {(x.get("label") or "").lower(): x["url"] for x in s["metadata"].get("links") or []}
    back = []
    for key, label in LABELS.items():
        if label.lower() in have:
            state[key][s["id"]] = have[label.lower()]
        elif s["id"] in state[key]:
            back.append({"label": label, "url": state[key][s["id"]]})
    if back:  # locked: Komf's next match leaves them
        komga("PATCH", f"/api/v1/series/{s['id']}/metadata", {"links": (s["metadata"].get("links") or []) + back, "linksLock": True})
    return state["wikis"].get(s["id"]), state["lists"].get(s["id"])


def rested(book, state, now):
    """Whether a chapter with something missing may be read again: a day after the last time while it's
    new, else a week."""
    added = datetime.datetime.fromisoformat(book["created"]).timestamp()
    return now - state["checked"].get(book["id"], 0) >= (86400 if now - added < NEW else AGAIN)


def titled_by(m):
    """Whether a chapter has its own title, locked. One that starts with "|" isn't: until 2026-12 the
    line after an empty title was taken for it ("| jname = TBA"), so it's read again."""
    return m.get("titleLock") and not (m.get("title") or "").startswith("|")


def numbered(book):
    """Whether a chapter's number in Komga is the one its file's name ends with, when it ends with one:
    renumbered chapters' pages would be other chapters'."""
    f = re.search(r"(\d+(?:\.\d+)?)\s*$", book["name"])
    try:
        return not f or float(f.group(1)) == float(book["metadata"]["number"])
    except ValueError:
        return False


def run(state, now=None, sleep=time.sleep):
    """A pass over the library: the series' description off every chapter, and every linked series'
    chapters still to fill. Returns what it read."""
    now, done = now or time.time(), []
    for key in ("wikis", "lists", "checked", "listed", "approx"):  # approx: dated by its volume
        state.setdefault(key, {})
    series = komga("GET", f"/api/v1/series?library_id={LIBRARY}&unpaged=true")["content"]
    for s in series:
        books = komga("GET", f"/api/v1/series/{s['id']}/books?unpaged=true")["content"]
        cleared = 0
        for b in books:  # unlocked: from the file's ComicInfo, where mangarr puts the series' description
            if b["metadata"].get("summary") and not b["metadata"].get("summaryLock"):
                komga("PATCH", f"/api/v1/books/{b['id']}/metadata", {"summary": ""})
                cleared += 1
        if cleared:
            print(f"{s['name']}: the series' description cleared from {cleared} chapters", flush=True)
        link, listing = linked(s, state)
        wiki = link and wiki_of(link)
        dated = {b["id"] for b in books if b["metadata"].get("releaseDateLock")}
        titled = {b["id"] for b in books if titled_by(b["metadata"])}
        if wiki:
            apis, name = wiki
            filled = waiting = renumbered = 0
            for b in books:
                m = b["metadata"]
                need_date = not m.get("releaseDateLock") or b["id"] in state["approx"]
                if (titled_by(m) and m.get("summaryLock") and not need_date) or not rested(b, state, now):
                    continue
                if not numbered(b):
                    renumbered += 1
                    continue
                try:
                    parsed = page(apis, name(m["number"]), "wikitext|text")
                except (urllib.error.URLError, OSError, ValueError) as e:
                    print(f"{s['name']}: the wiki didn't answer ({e}); next pass", flush=True)
                    break
                sleep(PAUSE)
                title, summary, date = chapter(parsed["wikitext"], parsed.get("text")) if parsed else (None, None, None)
                patch = {}
                if title and not titled_by(m):
                    patch.update(title=title, titleLock=True)
                    titled.add(b["id"])
                if summary and not m.get("summaryLock"):
                    patch.update(summary=summary, summaryLock=True)
                if date and need_date:
                    patch.update(releaseDate=date, releaseDateLock=True)
                    state["approx"].pop(b["id"], None)
                    dated.add(b["id"])
                if patch:
                    komga("PATCH", f"/api/v1/books/{b['id']}/metadata", patch)
                    filled += 1
                if not summary or (need_date and not date) or not (title or titled_by(m)):
                    state["checked"][b["id"]] = now
                    waiting += 1
                done.append((s["name"], m["number"], bool(title), bool(summary), date))
            if filled or waiting:
                print(f"{s['name']}: {filled} chapters filled, {waiting} without a page, summary or date yet", flush=True)
            if renumbered:
                print(f"{s['name']}: {renumbered} chapters left alone: their number isn't their file's "
                      "(a metadata refresh of the series in Komga reads it back)", flush=True)
        # what the list can still give: a date (where none is locked, or only a volume's) or a title
        wanted = [b for b in books if b["metadata"]["number"].isdigit() and numbered(b)
                  and (b["id"] not in dated or b["id"] in state["approx"] or b["id"] not in titled)]
        if listing and wanted and now - state["listed"].get(s["id"], 0) >= AGAIN:
            try:
                chapters = list_chapters(listing, sleep)
            except (urllib.error.URLError, OSError, ValueError) as e:
                print(f"{s['name']}: Wikipedia didn't answer ({e}); next pass", flush=True)
                chapters = None
            if chapters is not None:
                state["listed"][s["id"]] = now
                n, today = 0, datetime.date.fromtimestamp(now).isoformat()
                for b in wanted:
                    m, patch = b["metadata"], {}
                    when, title = chapters.get(int(m["number"]), (None, None))
                    # a volume's date replaces only a volume's (the list corrected, or read better);
                    # a volume announced for later isn't out yet
                    if when and when <= today and when != m.get("releaseDate") and (b["id"] not in dated or b["id"] in state["approx"]):
                        patch.update(releaseDate=when, releaseDateLock=True)
                        state["approx"][b["id"]] = 1
                    if title and b["id"] not in titled:
                        patch.update(title=title, titleLock=True)
                    if patch:
                        komga("PATCH", f"/api/v1/books/{b['id']}/metadata", patch)
                        n += 1
                print(f"{s['name']}: {n} chapters given their volume's date or their English title, from Wikipedia", flush=True)
        save(state)
    return done


def main():
    state = load()
    state.pop("listed", None)  # each start reads Wikipedia's lists again: how they're read may have changed
    while True:
        open("/tmp/alive", "w").close()
        try:
            run(state)
        except (urllib.error.URLError, OSError, ValueError, KeyError) as e:
            print(f"pass failed: {e}; next hour", flush=True)
        open("/tmp/alive", "w").close()
        time.sleep(EVERY)


if __name__ == "__main__":
    main()
