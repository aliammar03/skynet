"""comics-tools (ADR-0027): the comics agent's hands, its ears and its eyes.

A fixed list of verbs over CLU, SABnzbd, Komga, mangarr and the desk, for the agent in `comics-agent`,
which reaches this on the stack's `backend` and holds no key: every key is here. `GET /` lists the verbs;
anything else is refused. Grabs are capped at 360 an hour. A file of the library is removed, or replaced
by another edition or a copy that lacks some of it, on Ali's word alone: the agent reads what he meant,
and this reads his words back from Discord, checks that he asked for it or was asked about it by name,
and does that much. A copy proven better goes in without him (`weigh`). What takes time runs here while
the agent talks: comics fetched, checked and put in place, and the library looked over each morning. So
does the routine, with no model: what's missing sought, what came told, and the agent woken only when
something has changed that needs it (`NEWS`).
Answers carry no URL (an indexer's NZB link holds its API key) and no key. Python's standard library, and
eyes.py beside this file, whose pictures take Pillow (./Dockerfile). The books' verbs are books.py's, which
uses this one's desk, news and pictures; serve.py starts both.
"""
import collections
import concurrent.futures
import contextlib
import datetime
import http.server
import itertools
import json
import os
import re
import secrets
import socket
import struct
import sys
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # which `python3 -I` leaves out
import eyes  # noqa: E402

E = os.environ
CLU, SAB, MANGARR = "http://clu:5577", "http://sabnzbd:8080", "http://mangarr:8787"
KOMGA = "https://komga.aliammar.net"  # through caddy-apps on edge
DISCORD = "https://discord.com/api/v10"
AUTH = {
    KOMGA: {"X-API-Key": E.get("KOMGA_API_KEY", "")},
    DISCORD: {"Authorization": "Bot " + E.get("DISCORD_BOT_TOKEN", ""), "User-Agent": "DiscordBot (https://github.com/aliammar03/skynet, 1)"},
}
GRABS_PER_HOUR = 360
LOCK, SWAPS, OPENING = threading.Lock(), threading.Lock(), threading.Lock()
LOOKING = threading.Lock()  # one picture at a time, for its memory
WIDTHS = {}  # (a manga site, a series' id there): each sampled chapter's width in pixels, when manga/compare last looked
SERIES, RESULTS, QUESTIONS, RULINGS, SPENT, GRABS, ME = {}, {}, {}, [], set(), collections.deque(), {}
URLS = re.compile(r"\b(?:https?|nntps?)://[^\s\"'<>]+")
IMAGES = eyes.IMAGES


class Refused(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def call(method, url, body=None, timeout=120, raw=False, pictures=()):
    base = next((b for b in AUTH if url.startswith(b)), None)
    headers = {"User-Agent": "comics-tools/1.0 (a home library)", **AUTH.get(base, {})}
    data = None if body is None else json.dumps(body).encode()
    if body is not None:
        headers["Content-Type"] = "application/json"
    if pictures:  # Discord's way: the message as one part of a form, each file as another
        edge = secrets.token_hex(16)
        part = lambda head, content: f"--{edge}\r\nContent-Disposition: form-data; {head}\r\n\r\n".encode() + content + b"\r\n"  # noqa: E731
        data = part('name="payload_json"\r\nContent-Type: application/json', data) + b"".join(
            part(f'name="files[{i}]"; filename="{i + 1}.jpg"\r\nContent-Type: image/jpeg', p) for i, p in enumerate(pictures)) + f"--{edge}--\r\n".encode()
        headers["Content-Type"] = f"multipart/form-data; boundary={edge}"
    req = urllib.request.Request(url, data, headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = r.read()
    except urllib.error.HTTPError as e:
        raise Refused(e.code, e.read().decode("utf-8", "replace")[:400]) from None
    if raw == "bytes":  # an image
        return data
    return data.decode("utf-8", "replace") if raw else (json.loads(data) if data.strip() else None)


def sab_key():
    """SABnzbd's API key, from its own settings (mounted read-only); a line precedes its first section."""
    section = None
    for line in open("/sabnzbd/sabnzbd.ini", encoding="utf-8", errors="replace"):
        line = line.strip()
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1]
        elif section == "misc" and line.partition("=")[0].strip() == "api_key":
            return line.partition("=")[2].strip()
    raise Refused(500, "no api_key in sabnzbd.ini")


def scrub(text):
    keys = [E.get(k) for k in ("KOMGA_API_KEY", "DISCORD_BOT_TOKEN", "BOOKORBIT_API_KEY")]
    try:
        keys.append(sab_key())
    except (OSError, Refused):
        pass
    for key in filter(None, keys):
        text = text.replace(key, "<key>")
    return URLS.sub("<url>", text)


VERBS = {}


def verb(method, path, doc):
    def add(fn):
        VERBS[(method, path)] = (fn, doc)
        return fn
    return add


def need(a, *names):
    missing = [n for n in names if a.get(n) in (None, "", [])]
    if missing:
        raise Refused(400, "missing: " + ", ".join(missing))
    return [a[n] for n in names]


def q(text):
    return urllib.parse.quote(str(text), safe="")


# --- comics: CLU -----------------------------------------------------------------------------------

@verb("GET", "/comics/find", "q → Metron's series of that name (id, name, year_began, publisher, issue_count, subscribed)")
def comics_find(a):
    found = call("GET", f"{CLU}/api/series/search?q={q(need(a, 'q')[0])}")["series"]
    with LOCK:
        SERIES.update({s["id"]: s for s in found})
    keys = ("id", "name", "volume", "year_began", "publisher", "issue_count", "status", "subscribed")
    return [{k: s.get(k) for k in keys} for s in found]


@verb("POST", "/comics/subscribe", "series_id (from find) → CLU follows it, filed in <publisher>/<name> (<year>)")
def comics_subscribe(a):
    sid = int(need(a, "series_id")[0])
    s = SERIES.get(sid) or {}
    if not s:
        raise Refused(400, "find the series first")
    call("GET", f"{CLU}/series/s-{sid}", raw=True)  # CLU caches the series and its issues from Metron
    # Its folder pattern (CLU's README → Setup), {publisher}/{series_name} ({start_year}), from CLU's own
    # record of the name: Metron's search answers "Watchmen (1986)". CLU cleans each folder name itself.
    name = call("GET", f"{CLU}/api/series/{sid}/search-aliases")["series_name"]
    folder = re.sub(r"\s*\(\s*\)", "", f"{name} ({s.get('year_began') or ''})")
    lib = call("GET", f"{CLU}/api/libraries")["libraries"][0]["path"]
    return call("POST", f"{CLU}/api/series/{sid}/subscribe", {"path": f"{lib}/{s.get('publisher') or 'Unknown'}/{folder}"})


@verb("GET", "/comics/aliases", "series_id → the names CLU searches Usenet under, besides the series' own")
def comics_aliases(a):
    r = call("GET", f"{CLU}/api/series/{int(need(a, 'series_id')[0])}/search-aliases")
    cur = r.get("current_aliases") or ""
    return {"series": r["series_name"], "aliases": [x.strip() for x in (cur.split(",") if isinstance(cur, str) else cur) if x.strip()],
            "candidates": r.get("candidate_aliases")}


@verb("POST", "/comics/aliases", "series_id, aliases: [names] → replaces the series' aliases")
def comics_set_aliases(a):
    sid, names = need(a, "series_id", "aliases")
    return call("PUT", f"{CLU}/api/series/{int(sid)}/search-aliases", {"aliases": ",".join(n.replace(",", " ") for n in names)})


@verb("POST", "/comics/skip", "series_id, issues: [numbers], [undo] → CLU skips those issues (off the wanted list: an arc's edges), or wants them again")
def comics_skip(a):
    sid, issues = int(need(a, "series_id")[0]), [str(n) for n in need(a, "issues")[0]]
    if a.get("undo"):
        return call("DELETE", f"{CLU}/api/series/{sid}/bulk-manual-status", {"issue_numbers": issues})
    return call("POST", f"{CLU}/api/series/{sid}/bulk-manual-status", {"issue_numbers": issues, "status": "skipped", "notes": "outside an arc (comics agent)"})


@verb("POST", "/comics/follow", "series_id, follow: true|false → whether CLU's nightly search looks for the series' new and missing issues")
def comics_follow(a):
    sid, follow = int(need(a, "series_id")[0]), yes(a, "follow")
    if follow is None:
        raise Refused(400, "follow: true or false")
    r = call("POST", f"{CLU}/api/series/{sid}/monitored", {"enabled": follow})
    JOBS["until"] = [s for s in JOBS["until"] if s != sid]
    return r


def collection(sid):
    try:
        return call("GET", f"{CLU}/api/series/{sid}/check-collection")
    except Refused as e:  # its folder is gone, say
        raise Refused(e.status, f"series {sid}: {e}") from e


@verb("GET", "/comics/wanted", "[series_id] → issues on sale, not in the library, not marked by hand (CLU's own rule)")
def comics_wanted(a):
    issues = call("GET", f"{CLU}/api/wanted")["issues"]  # every issue on sale of a followed series
    out = []
    for sid in sorted({i["series_id"] for i in issues if not a.get("series_id") or i["series_id"] == int(a["series_id"])}):
        c = collection(sid)
        for i in (i for i in issues if i["series_id"] == sid):
            n = str(i["number"])
            if not c["issue_status"].get(n, {}).get("found") and n not in c["manual_status"]:
                out.append({k: i[k] for k in ("series_id", "series_name", "series_volume", "number", "name", "cover_date", "store_date")})
    return out


@verb("GET", "/comics/series", "series_id → each issue: its file in the library, or missing")
def comics_series(a):
    c = collection(int(need(a, "series_id")[0]))
    st = c["issue_status"]
    return {"found": c["found_count"], "total": c["total_count"], "manual": c["manual_status"],
            "issues": {n: (v.get("file_path") if v.get("found") else None) for n, v in st.items()}}


@verb("POST", "/comics/search", "series, issue, [year (cover year)], [volume], [limit 25] → Usenet posts, scored by CLU (ids, for comics/get's `posts`)")
def comics_search(a):
    series, issue = need(a, "series", "issue")
    r = call("POST", f"{CLU}/api/usenet/search", {"series": series, "issue": str(issue), "issue_year": a.get("year"),
                                                  "series_volume": a.get("volume")}, timeout=300)
    ranked = sorted(r["results"], key=lambda x: (-(x.get("score") or 0), -(x.get("size") or 0)))
    out = []
    with LOCK:
        for x in ranked[: int(a.get("limit") or 25)]:
            rid = "r" + secrets.token_hex(3)
            RESULTS[rid] = {**x, "series": series, "issue": str(issue)}
            out.append({"id": rid, "title": x["title"], "mb": round((x.get("size") or 0) / 1e6, 1), "score": x.get("score"),
                        "decision": x.get("decision"), "indexer": x.get("indexer_name")})
        while len(RESULTS) > 5000:
            RESULTS.pop(next(iter(RESULTS)))
    return {"total": len(ranked), "errors": r.get("errors"), "results": out}


def grab(x):
    """A post (one of RESULTS) to SABnzbd for CLU, named as the issue; the id of its download in CLU."""
    with LOCK:
        now = time.time()
        while GRABS and GRABS[0] < now - 3600:
            GRABS.popleft()
        if len(GRABS) >= GRABS_PER_HOUR:
            raise Refused(429, f"{GRABS_PER_HOUR} grabs in the last hour; wait")
        GRABS.append(now)
    name = re.sub(r"[/\\#]", " ", f"{x['series']} {x['issue']}").strip() + ".cbz"
    return call("POST", f"{CLU}/api/usenet/grab", {"nzb_url": x["nzb_url"], "filename": name, "series": x["series"], "issue": x["issue"]})["download_id"]


@verb("GET", "/comics/downloads", "→ CLU's latest Usenet downloads (each with the post it took), and the files waiting in processed/: to be filed, or strays; `spoken_for`: a job's or a question's")
def comics_downloads(a):
    d = call("GET", f"{CLU}/api/usenet/downloads")["downloads"][-int(a.get("limit") or 30):]
    keys = ("filename", "series", "issue", "status", "stage", "percent", "error")
    # skynet_post: the post's title and size, kept by our fix `failover` in CLU; the release a report names.
    return {"downloads": [{**{k: x.get(k) for k in keys}, "post": (x.get("skynet_post") or [None])[0]} for x in d],
            "processed": sorted(set(os.listdir(PROCESSED)) - (mine := {os.path.basename(p) for p in spoken_for()})), "spoken_for": sorted(mine),
            "temp": sorted(os.listdir(TEMP))}


@verb("POST", "/comics/file", "→ CLU files what waits in processed/ now, for issues it still wants")
def comics_file(a):
    return call("POST", f"{CLU}/api/scan-downloads", timeout=600)


@verb("POST", "/comics/cover", "series_id → CLU makes the series' cover, folder.png beside its issues: its first issue's cover (or the one Ali pinned in CLU); Komga shows it after /rescan")
def comics_cover(a):
    st = collection(int(need(a, "series_id")[0]))["issue_status"]
    files = [v["file_path"] for v in st.values() if v.get("found") and v.get("file_path")]
    if not files:
        raise Refused(409, "no issue of that series is filed yet")
    folder = os.path.dirname(files[0])
    r = call("POST", f"{CLU}/api/generate-folder-thumbnail", {"folder_path": folder}, timeout=120)
    return {"success": bool(r.get("success")), "cover": r.get("thumbnail_path") or f"{folder}/folder.png"}


PROCESSED = "/downloads/processed"  # where CLU leaves what it has unpacked and named: a wanted issue goes on into the library
KOMGA_CLU, KOMGA_MANGA = "/books/Comics/clu/", "/books/Manga/"  # CLU's library (/data here) and the manga (/manga) as Komga sees them


def komga_books(what, value):
    """Komga's books in a library (libraryId) or a series (seriesId)."""
    return call("POST", f"{KOMGA}/api/v1/books/list?unpaged=true", {"condition": {what: {"operator": "is", "value": value}}})["content"]


def komga_comics():
    return komga_books("libraryId", next(x["id"] for x in call("GET", f"{KOMGA}/api/v1/libraries") if x["name"] == "Comics"))


@verb("POST", "/comics/dates", "→ each filed issue's release date in Komga set to the day it went on sale (Metron's, through CLU) and locked; an issue Metron has no such day for keeps its cover month, and a date already locked (set before, or by hand) stays")
def comics_dates(a):
    days = {d["path"]: d["store_date"] for d in call("GET", f"{CLU}/api/skynet/issue-dates") if d.get("store_date")}
    out = collections.Counter()
    for b in komga_comics():
        day = days.get("/data/" + b["url"][len(KOMGA_CLU):]) if b["url"].startswith(KOMGA_CLU) else None
        if b["metadata"].get("releaseDateLock"):
            out["locked"] += 1
        elif not day:
            out["cover month"] += 1
        else:
            call("PATCH", f"{KOMGA}/api/v1/books/{q(b['id'])}/metadata", {"releaseDate": day, "releaseDateLock": True})
            out["set"] += 1
    return dict(out)


def inside(path):
    real = os.path.realpath(path)
    if not real.startswith(("/data/", "/downloads/", "/manga/")):
        raise Refused(403, "only CLU's library (/data) and downloads (/downloads), and the manga (/manga)")
    return real


def dims(head):
    """(width, height) from an image's first bytes: JPEG, PNG, GIF, WebP or AVIF."""
    if head[:8] == b"\x89PNG\r\n\x1a\n":
        return struct.unpack(">II", head[16:24])
    if head[:6] in (b"GIF87a", b"GIF89a"):
        return struct.unpack("<HH", head[6:10])
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        kind = head[12:16]
        if kind == b"VP8 ":
            return tuple(v & 0x3FFF for v in struct.unpack("<HH", head[26:30]))
        if kind == b"VP8L":
            b = int.from_bytes(head[21:25], "little")
            return (b & 0x3FFF) + 1, ((b >> 14) & 0x3FFF) + 1
        if kind == b"VP8X":
            return int.from_bytes(head[24:27], "little") + 1, int.from_bytes(head[27:30], "little") + 1
    if head[4:10] == b"ftypav":  # AVIF: its largest `ispe` box; a tiled page has one for its tiles too
        return max((struct.unpack(">II", head[m.end() + 4:m.end() + 12]) for m in re.finditer(b"ispe", head[:4096])),
                   key=lambda wh: wh[0] * wh[1], default=None)
    i = 2 if head[:2] == b"\xff\xd8" else len(head)
    while i + 9 < len(head):  # JPEG: walk its segments to the frame header
        marker = head[i + 1]
        if head[i] != 0xFF or marker == 0xFF:
            i += 1
        elif marker in (0x01, 0xD8) or 0xD0 <= marker <= 0xD7:
            i += 2
        elif 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            h, w = struct.unpack(">HH", head[i + 5:i + 9])
            return w, h
        else:
            i += 2 + int.from_bytes(head[i + 2:i + 4], "big")
    return None


@verb("GET", "/comics/inspect", "path (a file from series or downloads, or a chapter in manga/status' folder) → format, pages, those missing from their numbering, page sizes, ComicInfo")
def comics_inspect(a):
    path = inside(need(a, "path")[0])
    out = {"path": path, "mb": round(os.path.getsize(path) / 1e6, 1)}
    with open(path, "rb") as f:
        magic = f.read(4)
    if magic[:2] != b"PK":
        return {**out, "format": "rar" if magic == b"Rar!" else magic.hex(), "note": "not a CBZ: CLU converts every CBR as it comes, so one that's still one is damaged"}
    with zipfile.ZipFile(path) as z:
        names = [n for n in z.namelist() if not n.endswith("/")]
        pages = sorted(n for n in names if n.lower().endswith(IMAGES))
        sample = sorted({0, 1, len(pages) // 2, len(pages) - 1} & set(range(len(pages))))
        sizes = {}
        for i in sample:
            with z.open(pages[i]) as f:
                sizes[f"{i + 1}: {pages[i]}"] = dims(f.read(262144))
        info = next((n for n in names if n.lower().endswith("comicinfo.xml")), None)
        tags = "Series|Number|Volume|Year|Month|Title|Format|Notes|PageCount|Publisher|ScanInformation"
        ci = dict(re.findall(rf"<({tags})>([^<]*)</", z.read(info).decode("utf-8", "replace"))) if info else None
        gone = eyes.numbered(z)[1]
    return {**out, "format": "zip", "pages": len(pages), "missing_pages": eyes.together(eyes.runs(gone)) or None, "page_sizes": sizes, "other_files": [n for n in names if n not in pages][:10],
            "comicinfo": ci}


def as_komga(path):
    """A file or a folder of the library, as Komga names it."""
    return path.replace("/data/", KOMGA_CLU, 1) if path.startswith("/data/") else path.replace("/manga/", KOMGA_MANGA, 1)


def as_here(url):
    return url.replace(KOMGA_CLU, "/data/", 1) if url.startswith(KOMGA_CLU) else url.replace(KOMGA_MANGA, "/manga/", 1)


def on_shelf(path):
    """The series in Komga that a file or a folder of the library is, or None."""
    return next((s for s in call("GET", f"{KOMGA}/api/v1/series?unpaged=true")["content"] if (as_komga(path) + "/").startswith(s["url"] + "/")), None)


def closed(path):
    """Why nobody looks inside a comic (what's looked at goes to OpenAI, or to Discord), or None: it's rated 18+, by Komga or
    in its own ComicInfo; or it's a manga Komga has no rating for, since many are."""
    age, said = ((on_shelf(path) or {}).get("metadata") or {}).get("ageRating"), ""
    if os.path.isfile(path):
        with zipfile.ZipFile(path) as z:
            info = next((n for n in z.namelist() if n.lower().endswith("comicinfo.xml")), None)
            said = (re.findall(r"<AgeRating>([^<]*)", z.read(info).decode("utf-8", "replace")) or [""])[0] if info else ""
    if (age or 0) >= 18 or re.search(r"18\+|adult|explicit", said, re.I):
        return "it's rated 18+: nobody looks inside it"
    if path.startswith("/manga/") and age is None:
        return "Komga has no age rating for that manga, and many are 18+: nobody looks inside it"
    return None


def looked(path, page=None, other=None):
    """A picture (JPEG) of a comic: every page, one page large, or two copies one above the other; of a folder, its covers."""
    paths = [inside(p) for p in (path, other) if p]
    for p in paths:
        if why := closed(p):
            raise Refused(403, why)
    try:
        with LOOKING:
            if os.path.isdir(paths[0]):
                files = sorted((f for f in os.listdir(paths[0]) if f.lower().endswith(".cbz")), key=eyes.natural)
                im = eyes.shelf([(f"{paths[0]}/{f}", (re.search(r"#0*([^#]+)\.cbz$", f, re.I) or [f, f[:-4]])[1]) for f in files]) if files else None
            else:
                im = eyes.one(paths[0], int(page)) if page not in (None, "") else eyes.both(*paths) if other else eyes.sheet(paths[0])
            if im is None:
                raise Refused(404, "no comic there" if os.path.isdir(paths[0]) else f"no page {page} in it: it may be missing (look at the whole comic)")
            return eyes.jpeg(im)
    except zipfile.BadZipFile as e:
        raise Refused(409, f"damaged, it can't be opened: {e}") from None


@verb("GET", "/comics/look", "path (a comic in the library or in processed/) → a picture of every page, numbered as the file numbers them, a missing one an empty frame; page: one page, large; with: another copy of it → both, the pages only one of them has framed; path of a series' folder → its issues' covers; came: 1 instead → the covers of the comics that came (`changes`), each under what it's filed as, twelve to a picture (came: 2, the next). JPEG: curl -sf -o /tmp/look.jpg, then open that with view_image. Not for a title rated 18+")
def comics_look(a):
    return came(int(a["came"])) if a.get("came") else looked(need(a, "path")[0], a.get("page"), a.get("with"))


def came(part):
    """What the agent is woken to look at: every cover beside what the file is called."""
    with LOCK:
        new = [(p, f"{what['issue']} {what['series']}") for p, what in (CHANGES["due"].get("comics") or {}).items()]
    new = [(p, name) for p, name in new if os.path.exists(p) and not closed(p)][12 * (part - 1):12 * part]
    if not new:
        raise Refused(404, "no more of them, or none that can be shown (gone since, or rated 18+)")
    with LOOKING:
        return eyes.jpeg(eyes.shelf(new))


# --- cards: how what Ali hears of looks -----------------------------------------------------------------------

AMBER = 0xF2A93B  # a question's colour; any other card has its cover's
ABOUT = "More about it"  # where the link of what he hasn't got leads
FACES = {}  # what a card can be of, by the word it's named with: a function of the card that answers its face
WORKS = {}  # what AniList has said of a manga, by its number there


def face(of):
    """Makes the face of a card of a kind: {title, line (a second one below it), list (what's in it), facts, url, about (what it tells,
    for the agent alone), covers (files, or functions that fetch one), more (how many there are besides), picture (one that's drawn
    already), color}."""
    def add(fn):
        FACES[of] = fn
        return fn
    return add


def faced(c):
    """The face of a card, with what the card itself says of it."""
    kind = next((k for k in FACES if c.get(k)), None)
    f = FACES[kind](c) if kind else {}
    return {**f, **{k: c[k] for k in ("title", "line", "url", "button", "done", "color") if k in c}, "facts": [x for x in (*f.get("facts", ()), unmarked(c.get("foot"))) if x]}


def no_links(x):
    """Words without the links in them."""
    return re.sub(r"\[([^\]]+)\]\((?:<[^>]*>|[^)\s]*)\)", r"\1", str(x or "")).strip()


def unmarked(x):
    """Words for where Discord shows a link or bold type as they're written: a card's label and its small print."""
    return re.sub(r"(\*\*|\|\||`)(.+?)\1", r"\2", no_links(x))


@face("files")
def of_files(c):
    """Comics or chapters by their files: some of one series, or of several."""
    paths = [p for p in c["files"] if os.path.isfile(p)]
    if len({os.path.dirname(p) for p in paths}) != 1:
        many = [(sum(p.startswith(at) for p in paths), what) for at, what in (("/data/", "issue"), ("/manga/", "chapter"))]
        return {"facts": [", ".join(counted(n, what) for n, what in many if n)], **fronts(paths)} if paths else {}
    home = on_shelf(os.path.dirname(paths[0]))
    read = {b["url"]: b for b in komga_books("seriesId", home["id"])} if home else {}
    return of_books(home, [read.get(as_komga(p)) or {"url": as_komga(p), "metadata": {"number": nth(p)}} for p in paths])


@face("series")
def of_series(c):
    """What he has of a series, or some issues or chapters of it."""
    home = call("GET", f"{KOMGA}/api/v1/series/{q(c['series'])}")
    some, want = komga_books("seriesId", home["id"]), {num(n) for n in c.get("issues") or ()}
    if want and not (some := [b for b in some if num(b["metadata"]["number"]) in want]):
        raise Refused(404, f"none of those issues of {home['name']} is in Komga")
    if want:
        return of_books(home, sorted(some, key=lambda b: eyes.natural(b["metadata"]["number"])))
    of, manga = home["metadata"], home["url"].startswith(KOMGA_MANGA)
    return {"title": of.get("title") or home["name"], "url": f"{KOMGA}/series/{home['id']}", "covers": [lambda: poster(home)], "about": of.get("summary"),
            "facts": [makers(some[:1]), counted(len(some), "chapter" if manga else "issue") + " here", has_read(home)]}


def fronts(paths):
    """The covers of comics, none of a title rated 18+, and of manga as Komga shows them; and how many there are besides."""
    of = lambda p: (lambda: poster(on_shelf(os.path.dirname(p)))) if p.startswith("/manga/") else None if closed(p) else p  # noqa: E731
    shown = list(itertools.islice(filter(None, map(of, paths)), eyes.BANNER))
    return {"covers": shown, "more": len(paths) - len(shown)}


def of_books(home, some):
    """The face of issues or chapters that are here: Komga's series (None: not there yet), and Komga's record of each."""
    one, manga, paths = some[0]["metadata"] if len(some) == 1 else {}, some[0]["url"].startswith(KOMGA_MANGA), [as_here(b["url"]) for b in some]
    name = (home["metadata"].get("title") or home["name"]) if home else os.path.basename(os.path.dirname(paths[0]))
    ns, title = listed([{"n": b["metadata"]["number"]} for b in some]), one.get("title") or ""
    told = re.sub(r"(?i)chapter|issue|vol(ume)?|ch\b|[\W\d_]", "", title.replace(name, ""))  # "Chapter 12" and "Saga #2" are no titles
    pages = (some[0].get("media") or {}).get("pagesCount") if one else None
    return {"title": f"{name}, chapter{'s' * (not one)} {ns}" if manga else f"{name} {'#' * (ns[:1].isdigit() or ns[:1] == '½')}{ns}", "line": title if told else None,
            "url": f"{KOMGA}/series/{home['id']}" if home else None, "about": one.get("summary"),
            "facts": [makers(some[:1]), f"{pages} pages" if pages else None, day(one.get("releaseDate")) if one else counted(len(some), "chapter" if manga else "issue"), has_read(home)],
            **({"covers": [lambda: poster(home)] * bool(home)} if manga else fronts(paths))}


def counted(n, what):
    return f"{n} {what}{'s' * (n != 1)}"


def makers(some):
    """Who wrote and who drew it."""
    by = [a["name"] for b in some for role in ("writer", "penciller") for a in [a for a in b["metadata"].get("authors") or () if a["role"] == role][:2]]
    return ", ".join(list(dict.fromkeys(by))[:3])


def day(iso):
    """A date in words, the year with one that's past: "28 October"."""
    with contextlib.suppress(TypeError, ValueError):
        at = datetime.date.fromisoformat(iso[:10])
        return f"{at.day} {at:%B}" + (f" {at.year}" if at.year != time.gmtime(time.time()).tm_year else "")


def has_read(home):
    n = (home or {}).get("booksReadCount") or 0
    return f"you've read {'all' if n == home['booksCount'] else n}" if n else None


def poster(home):
    return call("GET", f"{KOMGA}/api/v1/series/{q(home['id'])}/thumbnail", raw="bytes")


@face("comic")
def of_comic(c):
    """A series of comics he may not have, as Metron has it. CLU's page of it, which reads it there, shows its first cover and the
    address of its page."""
    s = SERIES.get(int(c["comic"]))
    if not s:
        raise Refused(400, "comic: a series' id from comics/find, looked up before")
    page, n = attempt(call, "GET", f"{CLU}/series/s-{s['id']}", None, 60, True) or "", s.get("issue_count") or 0
    at, there = (re.search(f"https://{x}", page) for x in (r"static\.metron\.cloud/media/[\w./-]+", r"metron\.cloud/series/[\w-]*[a-z][\w-]*/"))
    return {"title": re.sub(r"\s*\(\d{4}\)$", "", s["name"]), "facts": [s.get("publisher"), s.get("year_began") and str(s["year_began"]), counted(n, "issue") if n else None],
            "url": there and there[0], "button": ABOUT, "covers": [lambda: call("GET", at[0], timeout=20, raw="bytes")] if at else []}


@face("manga")
def of_manga(c):
    """A manga he may not have, as AniList has it."""
    w = WORKS.get(int(c["manga"]))
    if not w:
        raise Refused(400, "manga: its `anilist` number from manga/search, looked up before")
    n, at = w.get("totalChapters"), w.get("coverUrl") or ""
    return {"title": w["title"], "facts": [", ".join((w.get("authors") or [])[:2]), w.get("year") and str(w["year"]), counted(n, "chapter") if n else None, {"completed": "finished", "ongoing": "still running"}.get(w.get("status"))],
            "url": f"https://anilist.co/manga/{w['id']}", "button": ABOUT, "about": w.get("description"), "covers": [lambda: call("GET", at, timeout=20, raw="bytes")] * at.startswith("https://s4.anilist.co/")}


@face("path")
def of_page(c):
    """A page of a comic, or two copies of one beside each other."""
    if not c.get("with"):
        return {"picture": looked(c["path"], c.get("page"))}
    old, new = inside(c["path"]), inside(c["with"])
    if why := closed(old) or closed(new):
        raise Refused(403, why)
    with LOOKING:
        return {"picture": eyes.jpeg(eyes.beside(old, new)), "color": AMBER}


def dressed(c, large):
    """A card as Discord takes it, its picture, and whether that's a large one."""
    f = faced(c)
    im, color, got = f.get("picture"), f.get("color"), [x if isinstance(x, str) else attempt(x) for x in f.get("covers", ())[:eyes.BANNER if large else 1]]
    if any(got) and not im and eyes.Image:
        with LOOKING:
            got = [x for x in (attempt(eyes.cover, x, 660) if isinstance(x, str) else eyes.face(x, 660) for x in got if x) if x]
            if got:
                im, color = eyes.jpeg(eyes.banner(got, f.get("more", 0), f.get("done")) if large else eyes.small(got[0])), color or eyes.tint(got[0])
    e = {"color": color, "author": {"name": unmarked(c["label"])[:200]} if c.get("label") else None, "title": str(f.get("title") or "")[:250], "url": f.get("url"),
         "description": "\n".join(filter(None, (f"*{f['line']}*" if f.get("line") else None, no_links(c.get("says")) if f.get("url") else str(c.get("says") or "").strip(), f.get("list")))), "footer": {"text": " · ".join(map(str, f["facts"]))[:500]} if f["facts"] else None}
    return {k: v for k, v in e.items() if v}, im, large or bool(f.get("picture")), f.get("button") or "Read it"


def texts(e):
    """All that's written on a card: its label, its title, its words, its facts."""
    return [x for x in ((e.get("author") or {}).get("name"), e.get("title"), e.get("description"), (e.get("footer") or {}).get("text")) if x]


def words(e):
    """What a card says, as text: without its facts and the title's second line, whose numbers are no issue's."""
    return "\n".join(texts({**e, "footer": None, "description": re.sub(r"^\*[^*\n]+\*(\n|$)", "", e.get("description") or "")}))


IDLE = 24  # hours an unpacked issue sits untouched before it's put back: before that, Ali may be editing it


def unpacked_at(folder):
    """The issue CLU's editor left unpacked into `folder`, or None. Its Edit renames <issue>.cbz to
    <issue>.zip and unpacks the pages into <issue>_folder; only its Save packs them back, and it has no
    Cancel. `edited`: the pages there differ from the issue's (a crop, a page deleted)."""
    base = folder[: -len("_folder")]
    if not folder.endswith("_folder") or not os.path.isdir(folder) or not os.path.isfile(base + ".zip") \
            or os.path.exists(base + ".cbz"):
        return None
    touched, pages = [], {}
    for root, _, files in os.walk(folder):
        touched.append(os.path.getmtime(root))
        for f in files:
            p = os.path.join(root, f)
            touched.append(os.path.getmtime(p))
            if f.lower().endswith(IMAGES):
                pages[os.path.relpath(p, folder)] = os.path.getsize(p)
    with zipfile.ZipFile(base + ".zip") as z:
        original = {i.filename: i.file_size for i in z.infolist() if i.filename.lower().endswith(IMAGES)}
    return {"issue": base + ".cbz", "path": folder, "idle_hours": round((time.time() - max(touched)) / 3600, 1),
            "edited": pages != original}


@verb("GET", "/comics/unpacked", "→ issues CLU's editor left unpacked in the library (Ali opened Edit and never saved): each one's path, how many hours it has sat untouched, whether its pages were edited")
def comics_unpacked(a):
    out = []
    for root, dirs, _ in os.walk("/data"):
        out += filter(None, (unpacked_at(os.path.join(root, d)) for d in dirs if d.endswith("_folder")))
        dirs[:] = [d for d in dirs if not d.endswith("_folder")]  # not into the pages
    return out


@verb("POST", "/comics/unpacked", f"path (from GET) → the issue back as it was (CLU renames it back to .cbz), the unpacked pages, edits and all, in CLU's trash; only one untouched for {IDLE} hours. Then /rescan")
def comics_put_back(a):
    folder = os.path.realpath(need(a, "path")[0])
    u = unpacked_at(folder) if folder.startswith("/data/") else None
    if not u:
        raise Refused(404, "not an issue CLU's editor left unpacked in the library: GET /comics/unpacked")
    if u["idle_hours"] < IDLE:
        raise Refused(409, f"touched {u['idle_hours']} hours ago: Ali may still be editing it")
    call("POST", f"{CLU}/rename", {"old": folder[: -len("_folder")] + ".zip", "new": u["issue"]})  # the issue first
    trashed = call("POST", f"{CLU}/api/delete-multiple", {"targets": [folder]})["results"][0]
    return {"issue": u["issue"], "edited": u["edited"], "pages": "in CLU's trash" if trashed.get("success") else trashed.get("error")}


def series_of(path):
    """A library file's series, from its folder: …/Saga (2012)/Saga (2012) #001.cbz is Saga's."""
    return re.sub(r"\s*\(\d{4}\)$", "", os.path.basename(os.path.dirname(path)))


def clu_name(sid):
    return call("GET", f"{CLU}/api/series/{int(sid)}/search-aliases")["series_name"]


def yes(a, key):
    """A true or false the agent gives, or None."""
    if a.get(key) in (None, ""):
        return None
    if a[key] not in (True, False, "true", "false"):
        raise Refused(400, f"{key}: true or false")
    return a[key] in (True, "true")


HIS = "message_id + thread_id (from the sender context, when Ali asked for it himself)"


@verb("POST", "/comics/trash", f"paths: [strays in /downloads/processed] → CLU's trash now; series_id + issues: [numbers] | paths: [library files], [{HIS}] → done, if he asked for it; else a question for him (/answer). An issue goes back on the wanted list")
def comics_trash(a):
    parts, about, files, strays = [], [], [], []
    for path in a.get("paths") or []:
        real = inside(path)
        if real.startswith(PROCESSED + "/"):  # a stray CLU won't file: nobody's asked
            if real in spoken_for():
                raise Refused(409, f"{os.path.basename(real)} is no stray: a job is at it, or Ali has been asked about it (/comics/jobs, /desk)")
            strays.append(real)
        else:
            about.append(series_of(real))
            files.append(real)
            parts.append({"name": os.path.basename(real), "said": real, "steps": [["clu-file", real]], "target": f"trash {real}"})
    if a.get("issues"):
        sid = int(need(a, "series_id")[0])
        st = collection(sid)["issue_status"]
        about.append(clu_name(sid))
        for n in map(str, a["issues"]):
            path = (st.get(n) or {}).get("file_path")
            if not path:
                raise Refused(404, f"#{n} has no file in the library")
            files.append(path)
            parts.append({"name": n, "said": path, "steps": [["clu-issue", sid, n, path]], "target": f"trash {path}"})
    if not parts and not strays:
        raise Refused(400, "missing: paths, or series_id and issues")
    if len({plain(x) for x in about}) > 1:
        raise Refused(400, "one series at a time")
    trashed = [{"path": real, "result": step(["clu-file", real])} for real in strays]  # after every check above
    if not parts:
        return {"trashed": trashed}
    final = too_much(files)
    return {**propose(a, about[0], "removed for good, more than CLU's trash holds" if final else "to CLU's trash", parts, final), **({"trashed": trashed} if trashed else {})}


def too_much(files):
    """Whether these library files are more than CLU's trash holds at once, so that not all of them could come back."""
    return sum(os.path.getsize(f) for f in files if os.path.isfile(f)) > call("GET", f"{CLU}/api/trash/info")["max_size"]


def trash():
    """What CLU's trash holds, the latest first, each with the path it came from."""
    return call("GET", f"{CLU}/api/trash/list").get("items") or []


@verb("GET", "/comics/trash", "q (a series) → what CLU's trash holds of it: name, the library file it was, MB (for /comics/undo)")
def comics_trashed(a):
    want = plain(need(a, "q")[0])
    return [{"name": i["name"], "was": i.get("original_path"), "mb": round((i.get("size") or 0) / 1e6, 1)}
            for i in trash() if want in plain(i.get("original_path") or i["name"])]


@verb("POST", "/comics/undo", "name (from GET /comics/trash), message_id + thread_id (Ali asking for it) → that file back in the library, where it was; the copy in its place now goes to the trash, and isn't offered again")
def comics_undo(a):
    name, h = need(a, "name")[0], heard(a)
    path = next((i.get("original_path") or "" for i in trash() if i["name"] == name), "")
    if not path.startswith("/data/"):
        raise Refused(404, "no library file of that name in CLU's trash: GET /comics/trash")
    issue = (re.search(r"#(\S+)\.\w+$", path) or [None, None])[1]
    if not covers(h, series_of(path), [issue]):
        raise Refused(403, "neither his words nor the post they answer name it: ask him which one")
    with SWAPS:
        there = os.path.isfile(path)
        if there:  # to the trash first, where CLU makes room from the list's end: never with the copy wanted back
            room, items = call("GET", f"{CLU}/api/trash/info"), trash()
            older = sum(i.get("size") or 0 for i in items[[i["name"] for i in items].index(name) + 1:])
            if room["size"] - older + os.path.getsize(path) > room["max_size"]:
                raise Refused(409, "CLU's trash is too full to do this safely; tell Ali")
            gone = call("POST", f"{CLU}/api/delete-multiple", {"targets": [path]})["results"][0]
            if not gone.get("success"):
                raise Refused(409, f"nothing changed: {gone.get('error')}")
        try:
            call("POST", f"{CLU}/api/trash/restore", {"name": name})
        except Refused as e:
            for i in trash() if there else []:  # the copy that was in its place, back again
                if i.get("original_path") == path and i["name"] != name:
                    call("POST", f"{CLU}/api/trash/restore", {"name": i["name"]})
                    break
            raise Refused(409, f"not put back, the library is as it was: {e}") from None
    note("put back", series_of(path), [issue])
    rule(h, f"{series_of(path)} {issue or ''}".strip(), [f"replace {path}"])
    return {"back": path, "the other copy": "in CLU's trash" if there else None, "rescan": look_again()}


def damaged(path):
    """What's wrong with an archive: the first file in it whose checksum fails, or why it can't be read; else None."""
    try:
        with zipfile.ZipFile(path) as z:
            return z.testzip()
    except Exception as e:  # noqa: BLE001 - an archive cut short fails in many ways
        return str(e) or type(e).__name__


def brief(path):
    """A copy in a few words, for the proposal: its pages, their usual size, its weight."""
    if damaged(path):
        return f"a damaged file, {round(os.path.getsize(path) / 1e6, 1)} MB"
    i = comics_inspect({"path": path})
    px = sorted(filter(None, (i.get("page_sizes") or {}).values()))
    w, h = px[len(px) // 2] if px else ("?", "?")
    gone = f", without {i['missing_pages']}" if i.get("missing_pages") else ""
    return f"{i.get('pages', '?')} pages of {w}×{h}{gone}, {i['mb']} MB"


@verb("POST", "/comics/replace", f"series_id, swaps: [{{issue, path (a better copy waiting in /downloads/processed)}}], [{HIS}] → done, if he asked for it; else a question for him (/answer). The swap: the new file in the old one's place, tagged, the old one in CLU's trash, the issue never missing, Komga told")
def comics_replace(a):
    sid, swaps = need(a, "series_id", "swaps")
    return swap(int(sid), swaps, a)


def swap(sid, swaps, a, proven=False):
    """Better copies for the library files of a series: `propose` does it or asks. `proven`: `weigh` found nothing lost."""
    st, series, parts, olds = collection(sid)["issue_status"], clu_name(sid), [], []
    for s in swaps:
        n, new = str(need(s, "issue")[0]), inside(need(s, "path")[0])
        old = (st.get(n) or {}).get("file_path")
        if not old:
            raise Refused(404, f"#{n} has no file in the library: POST /comics/file files the copy")
        if not (new.startswith(PROCESSED + "/") and new.lower().endswith(".cbz") and os.path.isfile(new)):
            raise Refused(400, f"#{n}: path must be a .cbz waiting in /downloads/processed")
        if damaged(new):
            raise Refused(409, f"#{n}: the new copy is damaged ({damaged(new)}): take another post")
        olds.append(old)
        parts.append({"name": n, "said": f"{brief(old)} → {brief(new)}", "steps": [["clu-replace", series, n, old, new]], "target": f"replace {old}"})
    final = too_much(olds)
    return propose(a, series, "a better copy in place of yours" + (", the old ones gone for good: more than CLU's trash holds" if final else ""), parts, final, proven)


def clu_replace(series, n, old, new):
    """CLU's own swap: it checks the copy waiting in processed/, puts it in the library file's place and the old
    file in its trash. It tags what it files, but not what it swaps in, so its folder tagger follows."""
    claim = {"path": old, "series": series, "issue": n}
    with SWAPS:  # the desk and the back room may both be at it, and `apply` runs every claim
        call("POST", f"{CLU}/api/problem-files/replace", claim)
        after = call("POST", f"{CLU}/api/problem-files/replacements/apply", {}, timeout=600)["replacements"]
        r = next((x for x in after if x["target_path"] == old), {})
        call("POST", f"{CLU}/api/problem-files/replacements/ack", {"path": old, "cancel": r.get("status") != "applied"})
    if r.get("status") != "applied":
        raise Refused(409, f"not swapped, nothing changed: {r.get('detail') or 'CLU found no copy of it in processed/'}")
    call("POST", f"{CLU}/api/batch-metadata", {"directory": os.path.dirname(old)}, timeout=900, raw=True)
    took = r.get("new_filename")
    return {"swapped in": took, "old copy": "in CLU's trash", **({} if took == os.path.basename(new) else {"note": f"CLU took {took}, not {new}"})}


# --- the desk: what Ali says ------------------------------------------------------------------------

STATE, WRITTEN = "/state/desk.json", {}  # in a folder of comics-tools' own, which the agent can't reach
HOUR, DAY, WEEK = 3600, 86400, 7 * 86400
SIGNS = {"✅": "yes", "👍": "yes", "❌": "no", "👎": "no"}  # the reactions config.toml passes on to the agent
TONES = re.compile("[\U0001f3fb-\U0001f3ff\ufe0f]")  # a hand's skin tones
HALF = re.compile(r"½|\b1[/⁄]2\b|\bhalf\b", re.I)
VAGUE = set("""that this with from your have them they then there here what when will were been just like good best back over into only very
    more most some much last first year years time world story book books deluxe edition comic comics manga chapter chapters volume volumes
    issue issues copy copies""".split())  # words of a name that say nothing about which series
FOR_GOOD = re.compile(r"for good|for ?ever|permanent|(?:can.?t|can ?not|never|no way to) (?:be )?(?:undo|undone|get|bring|restore)", re.I)
STEPS = {  # what an answer carries out, kept as data ([kind, its arguments…]) so it outlives a restart
    "clu-file": lambda path: call("POST", f"{CLU}/api/delete-multiple", {"targets": [path]}),
    "clu-replace": lambda series, n, old, new: clu_replace(series, n, old, new),
    "clu-issue": lambda sid, n, path: call("POST", f"{CLU}/api/series/{sid}/issue/{q(n)}/delete-file", {"path": path}),
    "mangarr-chapters": lambda ids: mangarr("POST", "chapters/delete", {"chapterIds": ids}),
    "mangarr-series": lambda sid: mangarr("DELETE", f"series/{q(sid)}?deleteFiles=true"),
}


def step(s):
    try:
        return STEPS[s[0]](*s[1:]) or "done"
    except (Refused, OSError) as e:
        return {"error": str(e)}


def look_again():
    """Komga reads its folders, after a change to the library."""
    try:
        rescan({})
        return "done"
    except (Refused, OSError, KeyError) as e:
        return f"failed ({e}): POST /rescan"


def komgas(parts):
    """Whether what was carried out changed the comics or the manga: Komga doesn't have the books."""
    return any(s[0] != "book-out" for x in parts for s in x["steps"])


def write(path, what):
    """To disk, whole or not at all, when it has changed. With no folder (the arena's world) it stays in memory."""
    text = what if isinstance(what, str) else json.dumps(what, ensure_ascii=False)
    if WRITTEN.get(path) != text and os.path.isdir(os.path.dirname(path)):
        with open(path + ".new", "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(path + ".new", path)
        WRITTEN[path] = text


LEDGER = "/state/ledger.jsonl"  # what came, was swapped, taken out or put back: a line each, for good


def note(what, series, issues, files=()):
    """A line in the ledger, with up to eight of the files that came. Without it the library is no worse off, so nothing fails for it."""
    try:
        with LOCK, open(LEDGER, "a", encoding="utf-8") as f:
            f.write(json.dumps({"at": round(time.time()), "what": what, "series": series, "issues": [n for n in issues if n], **({"files": files[:eyes.BANNER]} if files else {})}, ensure_ascii=False) + "\n")
    except OSError as e:
        print(f"ledger: {e}", flush=True)


def noted(since=0):
    """The ledger's lines from a time on, oldest first; one cut short by a power cut is left out."""
    out = []
    with contextlib.suppress(FileNotFoundError), open(LEDGER, encoding="utf-8") as f:
        for line in f:
            with contextlib.suppress(ValueError):
                out.append(json.loads(line))
    return [x for x in out if x["at"] >= since]


@verb("GET", "/ledger", "[q: a series], [days; else with q all there is, without it 7] → what came, was swapped (official: for the official translation), taken out or put back, and when, the latest first")
def ledger(a):
    since = time.time() - float(a["days"]) * DAY if a.get("days") else 0 if a.get("q") else time.time() - WEEK
    return [{"on": pkt(x["at"]), "what": x["what"], "series": x["series"], **({"issues": listed([{"n": n} for n in x["issues"]])} if x["issues"] else {})}
            for x in noted(since)[::-1] if plain(a.get("q") or "") in plain(x["series"])][:200]


def keep():
    """What waits, his rulings and the messages that said yes, to disk; the caller holds LOCK."""
    write(STATE, {"questions": QUESTIONS, "rulings": RULINGS, "spent": [i for i in SPENT if when(i) > time.time() - WEEK]})


def remember():
    """What keep() and keep_jobs() kept, at the start."""
    try:
        with open(STATE, encoding="utf-8") as f:
            kept = json.load(f)
        QUESTIONS.update(kept["questions"])
        RULINGS.extend(kept["rulings"])
        SPENT.update(kept["spent"])
    except (OSError, ValueError, KeyError) as e:  # none yet, or unreadable: the agent asks again
        print(f"no questions or rulings read: {e}", flush=True)
    try:
        with open(JOBS_AT, encoding="utf-8") as f:
            JOBS.update(json.load(f))
    except (OSError, ValueError) as e:  # none yet, or unreadable: the morning's look finds again what's broken
        print(f"no jobs read: {e}", flush=True)
    try:
        with open(CHANGES_AT, encoding="utf-8") as f:
            CHANGES.update(json.load(f))
    except (OSError, ValueError) as e:  # none yet, or unreadable: what there is now is where it begins
        print(f"no news read: {e}", flush=True)


SAID = (0, 19)  # the kinds of message that are somebody's words. The rest are Discord's notes, in the name of who did it: "Ali started a thread: desk"


def chat(path, body=None, pictures=()):
    got = call("GET" if body is None else "POST", f"{DISCORD}/channels/{path}", body, **({"pictures": pictures} if pictures else {}))
    return [whole_of(m) for m in got if m.get("type", 0) in SAID] if isinstance(got, list) else whole_of(got) if got else got


def whole_of(m):
    """A message, and of the agent's own all he reads there: the words of its cards too."""
    to = {"referenced_message": whole_of(m["referenced_message"])} if m.get("referenced_message") else {}
    mine = m.get("embeds") and m["author"]["id"] == me()
    return {**m, **to, **({"content": "\n".join(filter(None, (m["content"], *map(words, m["embeds"]))))} if mine else {})}


def desks():
    """Where Ali talks to the agent: his standing thread in each of its channels."""
    return {name: E[at] for name, at in (("comics", "COMICS_DESK"), ("books", "BOOKS_DESK")) if E.get(at)}


def in_ours(channel):
    """The channel, if it's #comics or #books, or a thread in one of them; or a desk, by its channel's name."""
    if channel in desks():
        return desks()[channel]
    where = chat(q(channel))
    if not {E["COMICS_CHANNEL"], E.get("BOOKS_CHANNEL") or E["COMICS_CHANNEL"]} & {where.get("id"), where.get("parent_id")}:
        raise Refused(403, "not in #comics" + (" or #books" if E.get("BOOKS_CHANNEL") else ""))
    return where["id"]


def me():
    if not ME:
        ME.update(call("GET", f"{DISCORD}/users/@me"))
    return ME["id"]


def when(message):
    """The time in a Discord message's id."""
    return ((int(message) >> 22) + 1420070400000) / 1000


def pkt(t):
    return time.strftime("%d %b %H:%M", time.gmtime(t + 5 * HOUR))


def channels():
    return list(dict.fromkeys((E["COMICS_CHANNEL"], E.get("BOOKS_CHANNEL") or E["COMICS_CHANNEL"])))


def places():
    """Everywhere Ali may write to the agent, the liveliest first, with when something was last said there (None: a thread gone
    quiet): its channels themselves, and the threads in them, his own too."""
    there = [chat(q(c)) for c in channels()]
    there += [x for x in call("GET", f"{DISCORD}/guilds/{q(there[0]['guild_id'])}/threads/active")["threads"] if x.get("parent_id") in channels()]
    last = {x["id"]: when(x["last_message_id"]) if x.get("last_message_id") else 0 for x in there}
    return {**dict(sorted(last.items(), key=lambda x: -x[1])), **{at: None for at in desks().values() if at not in last}}


def open_words(page):
    """What of a place's latest messages, the newest first, is Ali's and has no answer: all since the agent last spoke there."""
    out = []
    for m in page:
        if m["author"]["id"] == me() and m["id"] not in CHANGES["posts"] and not FAILED.match(m["content"]) or signed(m):
            break
        if m["author"]["id"] == E["COMICS_ALI"]:
            out.append(m)
    return out


def signed(m):
    """Whether the agent has put an emoji on it, which answers it and what came before. OpenAB puts some there of its own while it's
    at work on a message, which answer nothing, and stay when a restart cuts it short."""
    return m["id"] in CHANGES["signed"]


CALLS = {"now": 0, "last": 0}  # the agent's calls: how many run, and when the last one ended
HEARD, TYPING = {}, {}  # when the agent last looked at a place; where Discord shows that it's writing, and what was the last message there
UNTAGGED = set()  # the places it has come to by `here`, where its last words needn't be its answer
THOUGHT = 300  # seconds the agent may think between two calls: longer, and it's no longer at it


def at_work():
    return CALLS["now"] > 0 or time.time() - CALLS["last"] < THOUGHT


def writing(at, last):
    """Discord shows that the agent is writing, until its answer to the last message there has come or it's no longer at it:
    OpenAB says nothing of a message it hands over without ids. A sign lasts ten seconds."""
    def go():
        end = time.time() + 1200
        try:
            while at_work() and time.time() < end and not any(
                    m["author"]["id"] == me() and m["id"] not in CHANGES["posts"] and int(m["id"]) > int(TYPING[at]) or signed(m) and int(m["id"]) >= int(TYPING[at])
                    for m in chat(f"{q(at)}/messages?limit=10")):
                chat(f"{q(at)}/typing", {})
                time.sleep(8)
        finally:
            del TYPING[at]
    new, TYPING[at] = at not in TYPING, last
    if new:
        threading.Thread(target=attempt, args=(go,), daemon=True).start()


def asleep():
    """Between 23:00 and 08:00 in Pakistan: what Ali didn't ask for waits."""
    return not 8 <= time.gmtime(time.time() + 5 * HOUR).tm_hour < 23


def posts(at, before, since=0):
    """The agent's own posts in a thread before a message, newest first, back to a time."""
    while True:
        page = chat(f"{q(at)}/messages?before={q(before)}&limit=100")
        if not page:
            return
        for m in page:
            if when(m["id"]) < since:
                return
            if m["author"]["id"] == me():
                yield m
        before = page[-1]["id"]


def plain(text):
    """A name without case, accents, spaces or punctuation: "Spider-Man" and "spiderman" are one."""
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKD", str(text)).casefold())


def named(about, text, whole=False):
    """Whether a text names a series: by a word of its name that says something, or (whole) by all of it up to
    a subtitle."""
    there, name = plain(text), plain(about)
    if whole:
        short = plain(re.split(r"\s*[:(\[]|\s[-–—]\s", about.strip())[0])
        return bool(name) and (short if len(short) > 2 else name) in there
    words = {plain(w) for w in re.findall(r"[^\W_]{4,}", about)} - VAGUE
    return any(w in there for w in words) or bool(name) and name in there


def numbers(text):
    """The issue numbers in a text, a range's every one ("13 to 15"), ½ as 0.5, years left out."""
    out = set()
    for a, b in re.findall(r"(\d+(?:\.\d+)?)(?:\s*(?:[-–—]|to|through)\s*#?(\d+)(?!\d|\.\d))?", HALF.sub(" 0.5 ", str(text))):
        out.add(float(a))
        if b:
            out |= {float(b), *(range(int(float(a)), int(b)) if 0 < int(b) - float(a) <= 500 else ())}
    return {float(n) for n in out if not 1900 <= n <= 2099}


def of_issue(n, series, f):
    """Whether a file's name is an issue's: its number, and the series' name, all of it. In an event half the files have a word in
    common, and "House of M - Avengers (2008) #004" isn't House of M's fourth. Nor is the 5 of "03 (of 5)" a number of its own."""
    f, n = re.sub(r"(?i)\bof \d+|\.\w+$", "", re.sub(r" \(\d\)(?=\.\w+$)", "", f)), num(n)
    name = lambda t: plain(re.sub(r"(?i)\b(the|and)\b", "", t))  # noqa: E731
    head = re.split(r"[(\[#]", f)[0]
    return (n in numbers(f) if isinstance(n, float) else n in plain(f)) and name(series) in {name(head), "#" not in f and name(re.sub(r"\s\d+(\.\d+)?\s*$", "", head))}


def num(n):
    """An issue's number, as numbers() reads it; another name ("Annual 1") as plain text."""
    try:
        return float(HALF.sub("0.5", str(n)))
    except ValueError:
        return plain(n)


def heard(a):
    """What Ali said, read back from Discord: his message, or his reaction to a post of the agent's. `post` is
    what it answers: the post he replied or reacted to, else the agent's last one before it."""
    at = in_ours(a.get("thread_id") or need(a, "channel_id")[0])
    m = chat(f"{q(at)}/messages/{q(need(a, 'message_id')[0])}")
    if m["author"]["id"] == E["COMICS_ALI"]:
        to = m.get("referenced_message")
        return {"id": int(m["id"]), "at": at, "words": m["content"], "sign": None, "reply": bool(to), "post": to or next(posts(at, m["id"]), None)}
    signs = set()
    for name in (r["emoji"].get("name") or "" for r in m.get("reactions") or []):
        sign = SIGNS.get(TONES.sub("", name))
        if sign and E["COMICS_ALI"] in {u["id"] for u in chat(f"{q(at)}/messages/{q(m['id'])}/reactions/{q(name)}?limit=100")}:
            signs.add(sign)
    if m["author"]["id"] != me() or len(signs) != 1:
        raise Refused(403, "message_id must be a message of Ali's, or a post of yours he reacted to with one of " + " ".join(SIGNS))
    return {"id": int(m["id"]), "at": at, "words": "", "sign": signs.pop(), "reply": True, "post": m}


def covers(h, about, names):
    """Whether Ali asked for this himself: his words, or else the post they answer, name the series; and where
    they give issue numbers, these are among them. A reaction asks for something only on a post that offered it."""
    post = (h["post"] or {}).get("content") or ""
    said = next((t for t in (h["words"], post) if t and named(about, t)), None)
    if said is None or h["sign"] and "?" not in post:
        return False
    given = numbers(h["words"]) or (numbers(post) if said is post else set())
    of = lambda n: num((re.search(r"#([\d.]*\d|½)", n) or [n, n])[1])  # noqa: E731 - a file's issue, from its name
    return not given or all(of(n) in given for n in names if n is not None)


def his_word(h, about, names):
    """Whether what `heard` read is Ali asking for this himself, in the last week."""
    return bool(h) and h["sign"] != "no" and when(h["id"]) > time.time() - WEEK and covers(h, about, names)


def asks(post, p):
    """Whether a post of the agent's, made since, asked Ali about a question: by the series' name; for what can't
    be undone by its whole name, and saying so."""
    text = (post or {}).get("content") or ""
    return "?" in text and post["author"]["id"] == me() and when(post["id"]) > p["made"] - 60 \
        and named(p["about"], text, whole=p["final"]) and (not p["final"] or bool(FOR_GOOD.search(text)))


def unsettled(p, h, alone):
    """Why Ali's answer can't carry out a question, or None. What he answers asked about it, or an earlier post did;
    what can't be undone is what he answers, and all he answers ("do them all" doesn't cover it), or is named in his
    words."""
    if h["post"] and (h["post"]["id"] in p["messages"] or asks(h["post"], p)) and (not p["final"] or h["reply"] or alone):
        return None
    names = named(p["about"], h["words"], whole=p["final"])
    if h["reply"] and not names:
        return "he was answering another post, which doesn't ask about it"
    if not names and p.get("at") != h["at"] and {p.get("at"), h["at"]} <= set(desks().values()):
        return "he was asked that in his other channel, and doesn't name it here"
    if p["final"] and not names:
        return "it can't be undone, and his words neither name it nor answer it directly: ask him about just this one"
    if any(int(i) < h["id"] for i in p["messages"]) or any(asks(m, p) for at in {h["at"], *desks().values()} for m in posts(at, h["id"], p["made"] - 60)):
        return None
    return f"he hasn't been asked about it yet: ask him now, naming {p['about']}" + (" in full, and that it's for good" if p["final"] else "")


def view(code, p):
    copies = {x["name"]: {"path": s[3], "with": s[4]} for x in p["parts"] for s in x["steps"] if s[0] == "clu-replace"}  # for comics/look
    return {"question": code, "about": p["about"], "what": p["what"], "parts": {x["name"] or "all of it": x["said"] for x in p["parts"]}, **({"both copies": copies} if copies else {}),
            "can be undone": not p["final"], "asked": (pkt(when(p["messages"][0])) + next((f" in #{k}" for k, at in desks().items() if at == p.get("at") and len(desks()) > 1), "")) if p["messages"] else "not yet",
            "days left": round((p["until"] - time.time()) / 86400, 1)}


def open_questions():
    """What waits for Ali; the caller holds LOCK. A question lasts a week."""
    for code in [c for c, p in QUESTIONS.items() if p["until"] < time.time()]:
        del QUESTIONS[code]
    return QUESTIONS


def take(code, only=None, yes=None):
    """A question's parts (or those named) off what waits, for one caller alone; `yes`: the message that said so."""
    with LOCK:
        p = open_questions().get(code)
        if not p:
            return []
        mine = [x for x in p["parts"] if only is None or num(x["name"]) in only]
        p["parts"] = [x for x in p["parts"] if x not in mine]
        if not p["parts"]:
            del QUESTIONS[code]
        if mine and yes:
            SPENT.add(yes)
        keep()
    return mine


def carry_out(about, parts):
    out, did = [], {}
    for x in parts:
        r = [step(s) for s in x["steps"]]
        out.append({"part": x["name"] or "all of it", "result": r[0] if len(r) == 1 else r})
        if not any(isinstance(y, dict) and "error" in y for y in r):
            did.setdefault({"clu-replace": "swapped", "book-out": "book taken out"}.get(x["steps"][0][0], "taken out"), []).append(x["name"])
    for what, names in did.items():
        note(what, about, names)
    return out


def rule(h, about, keeps=()):
    """What Ali said, kept in his words; `keeps`: what he isn't asked about again."""
    words = h["words"] or (f"{'👎' if h['sign'] == 'no' else '👍'} on “{h['post']['content'][:150]}”" if h["sign"] else "(no words)")
    with LOCK:
        RULINGS.append({"n": max((r["n"] for r in RULINGS), default=0) + 1, "at": time.time(), "about": about, "words": words[:400], "keeps": list(keeps)})
        keep()
        return RULINGS[-1]["n"]


def lift(h, targets):
    """What he asks for himself, he's no longer said no to; the caller holds LOCK."""
    for r in RULINGS:
        r["keeps"] = [t for t in r["keeps"] if r["at"] > when(h["id"]) or t not in targets]


def propose(a, about, what, parts, final=False, proven=False):
    """Files of the library replaced or removed: now, when it can be undone and Ali asked for it himself, or it's a swap
    with nothing to lose (`proven`, which only a job says, never the agent); else as a question, which the agent puts to
    him in its own words. Kept a week, across restarts. What he said no to stays as it is, proven or not."""
    h = heard(a) if a.get("message_id") else None
    his = his_word(h, about, [x["name"] for x in parts])
    now, out = (his or proven) and not final, {}
    with LOCK:
        if his:
            lift(h, {x["target"] for x in parts})
        noes = {t: r for r in RULINGS for t in r["keeps"]}
        if no := [x for x in parts if x["target"] in noes]:
            out["he said no"] = [{"part": x["name"] or "all of it", "on": pkt(noes[x["target"]]["at"]), "words": noes[x["target"]]["words"]} for x in no]
        waiting = {json.dumps(x["steps"]): c for c, p in open_questions().items() for x in p["parts"]}
        if not now and (old := {waiting[k] for x in parts if (k := json.dumps(x["steps"])) in waiting}):
            out["already waiting"] = [view(c, QUESTIONS[c]) for c in sorted(old)]
        parts = [x for x in parts if x["target"] not in noes and (now or json.dumps(x["steps"]) not in waiting)]
        if not parts and "already waiting" not in out:
            raise Refused(409, f"Ali said no to that on {out['he said no'][0]['on']}: “{out['he said no'][0]['words']}”. Don't ask again")
        for code, p in list(QUESTIONS.items()):  # an older question about the same file gives way
            p["parts"] = [x for x in p["parts"] if x["target"] not in {y["target"] for y in parts}]
            if not p["parts"]:
                del QUESTIONS[code]
        if parts and not now:
            code = secrets.token_hex(3).upper()
            QUESTIONS[code] = {"made": time.time(), "until": time.time() + WEEK, "about": about, "what": what, "final": final, "parts": parts, "messages": []}
            out.update(view(code, QUESTIONS[code]), next=f"nothing is done, and Ali hasn't seen this: ask him, in your own words, as a question that names {about}"
                       + (" in full, how much goes, and that it's for good" if final else ""))
        keep()
    return {**out, "done": carry_out(about, parts), **({"rescan": look_again()} if komgas(parts) else {})} if now else out


@verb("GET", "/desk", "[thread_id; or books, for the desk in #books], [limit 12] → what waits for Ali's answer, his rulings, and the latest messages there (oldest first): who, when, what it answers, his reactions. The desk is where he talks to you; other posts of yours land there too")
def desk(a):
    at = in_ours(a["thread_id"]) if a.get("thread_id") else E["COMICS_DESK"]
    HEARD[at] = time.time()
    UNTAGGED.discard(at)
    page = chat(f"{q(at)}/messages?limit=100")
    with LOCK:
        for p in open_questions().values() if at != E.get("COMICS_BACK") else ():
            if not p["messages"] and (asked := [m["id"] for m in page if asks(m, p)][-1:]):
                p.update(messages=asked, at=at)
        keep()
        out = {"waiting": [view(c, p) for c, p in QUESTIONS.items()],
               "rulings": [{"n": r["n"], "on": pkt(r["at"]), "about": r["about"], "words": r["words"]} for r in RULINGS]}

    def shown(m):
        r, to = {"id": m["id"], "at": pkt(when(m["id"])), "who": {E["COMICS_ALI"]: "Ali", me(): "you"}.get(m["author"]["id"], m["author"].get("username")), "says": m["content"][:800]}, m.get("referenced_message")
        if to:
            r["answers"] = {"id": to["id"], "says": to["content"][:150]}
        his = [x["emoji"].get("name") for x in m.get("reactions") or [] if x.get("count", 0) > bool(x.get("me"))]
        return {**r, **({"his reactions": his} if his else {}), **({"attached": [f["filename"] for f in m["attachments"]]} if m.get("attachments") else {})}
    return {**out, "messages": [shown(m) for m in page[:int(a.get("limit") or 12)][::-1]]}


@verb("GET", "/here", "[said: his first words, as they came] → for a message that came without ids: the place he has just written in, as GET /desk shows it, its `thread_id`, and the ids of those words of his, and of any before them that have no answer (`his`)")
def here(a):
    words, near = plain(a.get("said") or ""), None
    for at, last in places().items():
        if last is not None and last < time.time() - DAY:
            continue
        page = [m for m in chat(f"{q(at)}/messages?limit=50") if when(m["id"]) > time.time() - DAY]
        these = open_words(page)
        ids = {m["id"] for m in these}
        said = next((i for i, m in enumerate(page) if words and m["author"]["id"] == E["COMICS_ALI"] and words in plain(m["content"])), None)
        if said is not None:  # those from there on, though an answer to what he said before them has come since
            ids |= {m["id"] for m in page[:said + 1] if m["author"]["id"] == E["COMICS_ALI"]}
        if said is not None or near is None and these:
            near = at, page[0]["id"], sorted(ids, key=int)
        if said is not None:
            break
    if near is None:
        return {"nothing": "no word of Ali's waits for an answer: reply exactly [NO_REPLY]"}
    at, last, his = near
    writing(at, last)
    home = at if at in channels() else chat(q(at))["parent_id"]
    out = {"channel": "#books" if home == E.get("BOOKS_CHANNEL") else "#comics", "thread_id": at, "his": his, **desk({**a, "thread_id": at})}
    if not any(m["id"] in his and f"<@{me()}>" in m["says"] for m in out["messages"]):  # with its name on it, OpenAB posts the last words whatever they are
        UNTAGGED.add(at)
    return out


@verb("GET", "/desk/picture", "message_id + thread_id of a message of Ali's with a picture `attached`, [n 1: which of them] → that picture, a JPEG")
def his_picture(a):
    at, i = in_ours(need(a, "thread_id")[0]), need(a, "message_id")[0]
    m = chat(f"{q(at)}/messages/{q(i)}")
    if m["author"]["id"] != E["COMICS_ALI"]:
        raise Refused(403, "message_id must be a message of Ali's")
    some, n = [f for f in m.get("attachments") or [] if f["filename"].lower().endswith(IMAGES) or (f.get("content_type") or "").startswith("image/")], int(a.get("n") or 1)
    if not 1 <= n <= len(some):
        raise Refused(404, f"{len(some) or 'no'} picture{'s' * (len(some) != 1)} on that message")
    if urllib.parse.urlsplit(some[n - 1]["url"]).hostname not in ("cdn.discordapp.com", "media.discordapp.net"):
        raise Refused(400, "that picture isn't on Discord")
    try:
        with LOOKING:
            return eyes.jpeg(eyes.photo(call("GET", some[n - 1]["url"], raw="bytes")))
    except OSError as e:
        raise Refused(415, f"it can't be opened: {e}") from None


@verb("POST", "/desk", "text (your words: what his phone shows), [cards: up to 10, below it], [thread_id: the thread he asked in; or books, for the desk in #books; else that in #comics], [tell: [what `changes` gave you to tell him]: each has its card and its place already], [more: true, a first word before your answer] → posted there for Ali. A card: what it's of, which brings its cover, its facts and its link by itself: {series: Komga's id, [issues]}, {files: [comics]} or {books: [their numbers]}, which he has; {comic: a series' id from comics/find}, {manga: its anilist number} or {book: {title, author}}, which he hasn't; {path, [page]} or {path, with: another copy of it}, a look at it; or none of these. And [says: your words on it], [label: a few above it], [title], [foot: one more fact, in small print]. No links, on it or in `text`: a card leads to the thing's own page by itself. One or two cards are large, more of them small")
def desk_post(a):
    text, cards, keys = str(a.get("text") or "").strip(), a.get("cards") or [], [str(k).upper() for k in a.get("tell") or []]
    if not isinstance(cards, list) or not all(isinstance(c, dict) for c in cards) or len(cards) > 10:
        raise Refused(400, "cards: a list of up to ten, each {…} (GET / has what goes in one)")
    with LOCK:
        told = {k: CHANGES["tell"].pop(k) for k in keys if k in CHANGES["tell"]}
    try:
        if gone := [k for k in keys if k not in told]:
            raise Refused(409, f"{', '.join(gone)}: he has heard of it already")
        if len({t["at"] for t in told.values()}) > 1:
            raise Refused(400, "those are for different places (`in`): a post for each")
        at = next(iter(told.values()))["at"] if told else in_ours(a["thread_id"]) if a.get("thread_id") else E["COMICS_DESK"]
        if at == E.get("COMICS_BACK"):
            raise Refused(400, "Ali doesn't read the back room: give the thread he asked in, or none for the desk")
        if not text:
            raise Refused(400, "missing: text, which is what his phone shows")
        if any(c in json.dumps([text, cards], ensure_ascii=False) for c in list(QUESTIONS)):
            raise Refused(400, "leave the question's id out: it means nothing to Ali")
        if bare := [i for i, c in enumerate(cards, 1) if not any(c.get(k) for k in (*FACES, "title", "says"))]:
            raise Refused(400, f"cards, number {bare[0]}: nothing on it. It's of one of {', '.join(FACES)}, or has a title or says")
        cards = [*(c for t in told.values() for c in t["cards"]), *({**c, **({"files": [inside(p) for p in c["files"]]} if c.get("files") else {})} for c in cards)]
        if len(cards) > 10:
            raise Refused(400, "more than ten cards: tell of fewer at once")
        out = post(at, text, cards, his=not told and not yes(a, "more"))
    except BaseException:
        with LOCK:
            CHANGES["tell"].update(told)
        raise
    if told:
        with LOCK:
            for k in told:
                over("tell", k)
        keep_changes()
    return {**out, **({"next": "that was your answer: end with exactly [NO_REPLY]"} if at in UNTAGGED and not told and not yes(a, "more") else {})}


@verb("POST", "/desk/react", "message_id + thread_id of a message of Ali's, emoji → that emoji on it, from you: where a look says it all, it's the whole answer")
def react(a):
    at, i, sign = in_ours(need(a, "thread_id")[0]), *need(a, "message_id", "emoji")
    if chat(f"{q(at)}/messages/{q(i)}")["author"]["id"] != E["COMICS_ALI"]:
        raise Refused(403, "message_id must be a message of Ali's")
    call("PUT", f"{DISCORD}/channels/{q(at)}/messages/{q(i)}/reactions/{q(sign)}/@me", {})
    with LOCK:
        CHANGES["signed"] = [*CHANGES["signed"], str(i)][-100:]
    keep_changes()
    return {"on it": sign, **({"next": "if that's your answer, end with exactly [NO_REPLY]"} if at in UNTAGGED else {})}


def post(at, text, cards=(), his=False):
    """A post for Ali: words, in as many messages as their length takes, and with the last of them its cards. A question it asks is
    kept as asked. `his`: the agent's answer to something of his; what's posted here by itself is none."""
    embeds, files, button = [], [], None
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        for e, im, large, button in pool.map(lambda c: dressed(c, len(cards) < 3), cards):
            if not im and not e.get("title") and not e.get("description"):  # what it was of is gone
                continue
            if im:
                files.append(im)
                e["image" if large else "thumbnail"] = {"url": f"attachment://{len(files)}.jpg"}
            while e.get("url") and e["url"] in {x.get("url") for x in embeds}:  # Discord shows cards of one link as one
                e["url"] += "#"
            embeds.append(e)
    chunks, text = [""], no_links(text) if any(e.get("url") for e in embeds) else text  # the links are on the cards
    for line in re.findall(r"[^\n]{1,1900}\n?|\n", text):  # Discord takes 2,000 characters a message
        if len(chunks[-1]) + len(line) > 1950:
            chunks.append("")
        chunks[-1] += line
    chunks, said = [c for c in chunks if c.strip()] or [""], "\n".join((text, *map(words, embeds)))
    if sum(len(x) for e in embeds for x in texts(e)) > 6000:
        raise Refused(400, "too long: the cards of a post hold 6,000 characters in all")
    link = len(embeds) == 1 and embeds[0].get("url")
    last = {"embeds": embeds, **({"components": [{"type": 1, "components": [{"type": 2, "style": 5, "label": button, "url": link}]}]} if link else {})} if embeds else {}
    ids = [send(at, c, last if i == len(chunks) else {}, files if i == len(chunks) else ()) for i, c in enumerate(chunks, 1)]
    with LOCK:
        CHANGES["posts"] = [*CHANGES["posts"], *(() if his else ids)][-100:]
        for p in open_questions().values():
            if asks({"id": ids[0], "author": {"id": me()}, "content": said}, p):
                p["messages"] += ids
                p["at"] = at
        keep()
        silent = [c for c, p in QUESTIONS.items() if not p["messages"]]
    return {"posted": ids, **({"not asked yet": silent} if silent else {})}


def send(at, text, more, files):
    """One message, and its id. Cards that Discord won't have go as words, so that what's in them still reaches him."""
    body = {"content": text, "allowed_mentions": {"parse": []}}
    try:
        return chat(f"{q(at)}/messages", {**body, **more}, files)["id"]
    except Refused as e:
        if e.status != 400 or not more:
            raise
        print(f"desk: cards refused: {scrub(str(e))[:300]}", flush=True)
        return chat(f"{q(at)}/messages", {**body, "content": "\n\n".join((text, *("\n".join(texts(e)) for e in more["embeds"])))[:1990]}, files)["id"]


def say(at, text, cards=(), his=False, now=False):
    """Something for Ali to hear, put by for the agent, which tells him in its own words (`to_tell`); what it leaves lying goes out as
    it stands (`tell`). `his`: he asked for it; `now`: without the agent."""
    news = [x for x in (attempt(in_words, c) for c in cards) if x]
    with LOCK:
        CHANGES["tell"][secrets.token_hex(3).upper()] = {"at": at, "text": text, "cards": list(cards), "news": news, "his": his, "let": now, "since": time.time()}
    keep_changes()


def in_words(c):
    """A card, for who is to speak of it."""
    f = faced(c)
    return {k: v for k, v in {"card": f.get("title"), "called": f.get("line"), "facts": " · ".join(f["facts"]), "about": (f.get("about") or "")[:500]}.items() if v}


@verb("POST", "/answer", "message_id + thread_id (from the sender context: Ali's message, or your post he reacted to), yes: [questions], no: [questions], one part of one as \"<question>/<part>\" → a yes is carried out, all of it, Komga told; a no is kept in his words, the spare copy trashed, and he isn't asked again; what's in neither keeps waiting. `refused` says why a yes didn't count")
def answer(a):
    h, yes, no = heard(a), picked(a.get("yes")), picked(a.get("no"))
    if not yes and not no:
        raise Refused(400, "missing: yes or no")
    if h["sign"] == "yes" and no or h["sign"] == "no" and yes:
        raise Refused(409, f"his reaction says {h['sign']}")
    if any(yes[c] is None or no[c] is None or set(yes[c]) & set(no[c]) for c in yes.keys() & no.keys()):
        raise Refused(400, "the same thing in yes and in no")
    out, alone, moved = {"done": [], "kept": [], "refused": []}, len(yes) == 1 and h["id"] not in SPENT, []
    for code, only in yes.items():
        with LOCK:
            p = open_questions().get(code)
        why = unsettled(p, h, alone) if p else "no such question waits: GET /desk"
        parts = [] if why else take(code, only, h["id"])
        if parts:
            out["done"].append({"about": p["about"], "results": carry_out(p["about"], parts)})
            moved += parts
        else:
            out["refused"].append({"question": code, "why": why or "no such part waits"})
    for code, only in no.items():
        with LOCK:
            about = (open_questions().get(code) or {}).get("about")
        parts = take(code, only)
        if not parts:
            out["refused"].append({"question": code, "why": "no such question waits: GET /desk"})
            continue
        names = ", ".join(x["name"] for x in parts if x["name"])
        rule(h, f"{about} {names}".strip(), [x["target"] for x in parts])
        spare = [step(["clu-file", s[4]]) for x in parts for s in x["steps"] if s[0] == "clu-replace"]
        out["kept"].append({"about": about, "parts": names or "all of it", **({"spare copies": "in CLU's trash"} if spare else {})})
    if komgas(moved):
        out["rescan"] = look_again()
    with LOCK:
        out["still waiting"] = [view(c, p) for c, p in open_questions().items()]
    return {k: v for k, v in out.items() if v}


def picked(names):
    """{question: the parts named, or None for all of it}."""
    out = {}
    for name in names or []:
        code, _, part = str(name).strip().partition("/")
        out.setdefault(code.upper(), []).append(num(part) if part else None)
    return {code: None if None in parts else parts for code, parts in out.items()}


@verb("POST", "/rulings", "message_id + thread_id (Ali's message), and words (his, from it) [, about] → kept, for every conversation; or strike: n → that one forgotten")
def rulings(a):
    h = heard(a)
    if a.get("strike"):
        with LOCK:
            gone = [r for r in RULINGS if r["n"] == int(a["strike"])]
            RULINGS[:] = [r for r in RULINGS if r not in gone]
            keep()
        return {"forgotten": [r["words"] for r in gone]}
    words = need(a, "words")[0]
    if not plain(words) or plain(words) not in plain(h["words"]):
        raise Refused(400, "words: his own, as he wrote them in that message")
    return {"kept": rule({**h, "words": words}, a.get("about") or "")}


@verb("GET", "/sab/queue", "→ SABnzbd's queue")
def sab_queue(a):
    r = call("GET", f"{SAB}/api?mode=queue&output=json&apikey={sab_key()}")["queue"]
    keys = ("filename", "status", "percentage", "mb", "mbleft", "timeleft", "cat")
    return {"status": r.get("status"), "speed": r.get("speed"), "slots": [{k: s.get(k) for k in keys} for s in r.get("slots", [])]}


@verb("GET", "/sab/history", "[limit 20], [failed=1] → SABnzbd's finished jobs; a failed one says why")
def sab_history(a):
    extra = f"&limit={int(a.get('limit') or 20)}" + ("&status=Failed" if a.get("failed") else "")
    r = call("GET", f"{SAB}/api?mode=history&output=json&apikey={sab_key()}{extra}")["history"]
    keys = ("name", "status", "fail_message", "size", "completed", "category", "storage")
    return [{k: s.get(k) for k in keys} for s in r.get("slots", [])]


# --- manga: mangarr -------------------------------------------------------------------------------

ACTIVE = ("queued", "paused", "downloading", "processing", "importing")  # a chapter's download, while mangarr is at it


def mangarr(method, path, body=None, **how):
    return call(method, f"{MANGARR}/api/v1/{path}", body, **how)


def number(n):
    return str(int(n)) if n == int(n) else str(n)


def named_numbers(given):
    """The chapters the agent names, as numbers."""
    ns = [num(n) for n in (given if isinstance(given, list) else str(given).split(","))]
    if not all(isinstance(n, float) for n in ns):
        raise Refused(400, "chapters go by number: [1, 2, 7.5]")
    return set(ns)


def sites():
    """The sites mangarr reads, by the name the agent knows each by, as mangarr's calls want one."""
    return {s["name"]: {"moduleId": s["moduleId"], "sourceId": s["id"], "sourceName": s["name"], "lang": s["lang"]} for s in mangarr("GET", "sources") if s["enabled"]}


def links(a):
    """The agent's `sources`, as mangarr's calls want them."""
    known = sites()
    try:
        return [{**known[name], "url": at} for name, at in need(a, "sources")[0]]
    except (KeyError, TypeError, ValueError):
        raise Refused(400, f"sources: [[source, source_id], …], as manga/compare or manga/search gives them; the sites are {', '.join(known)}") from None


def works(term):
    """What AniList has under a name."""
    found = mangarr("GET", f"series/lookup?q={q(term)}")["results"][:5]
    WORKS.update({int(w["id"]): w for w in found})
    return [{"anilist": w["id"], **{k: w.get(k) for k in ("title", "year", "authors", "status", "format")}, "also": [x for x in w.get("altTitles") or [] if x.isascii()][:4],
             **({"series_id": w["existingSeriesId"]} if w.get("existingSeriesId") else {})} for w in found]


def nearest(term):
    """What each site has under a name, the nearest titles first; and the sites that don't answer, with why."""
    like, found = plain(term), mangarr("GET", f"sources/search?q={q(term)}", timeout=90)
    return ({s["sourceName"]: sorted(s.get("results") or [], key=lambda r: (plain(r["title"]) != like, like not in plain(r["title"])))[:3] for s in found},
            [{"source": s["sourceName"], "error": str(s["error"])[:160]} for s in found if s.get("error")])


@verb("GET", "/manga/search", "q → `works`: what AniList has under that name (anilist: its number; series_id: mangarr has it already), and `copies`: the titles nearest to it on each site (source, source_id)")
def manga_search(a):
    term = need(a, "q")[0]
    near, away = nearest(term)
    return {"works": works(term), "copies": [{"source": name, "source_id": r["url"], "title": r["title"]} for name, found in near.items() for r in found] + away}


def failed(e):
    return f"{getattr(e, 'status', type(e).__name__)} {str(e)[:120]}"


def copy_on(link, title):
    """A site's copy of a work: its author and status there, its chapters, and who translates which."""
    out = {"source": link["sourceName"], "source_id": link["url"], "title": title}
    try:
        d = mangarr("GET", f"sources/{link['moduleId']}/{q(link['sourceId'])}/manga?url={q(link['url'])}", timeout=90)
    except (Refused, OSError) as e:
        return {**out, "error": failed(e)}
    listed_there, by = [c for c in d.get("chapters") or [] if c.get("number") is not None], {}
    for c in listed_there:
        r = by.setdefault(c.get("scanlator") or "?", [c["number"], c["number"]])
        r[:] = [min(r[0], c["number"]), max(r[1], c["number"])]
    nums = {c["number"] for c in listed_there}
    out |= {**{k: d["details"].get(k) for k in ("author", "status")}, "chapters": len(nums), "first": min(nums, default=None), "last": max(nums, default=None), "translators": by}
    if link["sourceName"] == WEEB and (there := attempt(published, link["url"])) is not None:
        out["official"] = listed([{"n": number(n)} for n in sorted({c["number"] for c in listed_there if c["url"] in there})]) or "none"
    return out


def pages_on(link, title, sample):
    """Two inside pages of each of those chapters, read from the site: pixel size and KB. mangarr opens the title as a preview,
    which goes again: nothing is added."""
    with OPENING:  # two of one name at once would get the same folder, which mangarr refuses
        p, out, there = mangarr("POST", "previews", {"title": title, "source": link}), {}, {}
    if p.get("inLibrary"):
        return "mangarr has the series from here, and shows its own pages: to compare a chapter, take this site's (manga/fill with source), then manga/status with its number, and manga/undo if his was better"
    try:
        for _ in range(60):
            if there := {c["numberSort"]: c["id"] for c in mangarr("GET", f"series/{p['seriesId']}/chapters")}:
                break
            time.sleep(1)
        for n in sample:
            if n not in there:
                out[number(n)] = "not listed"
                continue
            try:
                count, shown = len(mangarr("GET", f"read/chapters/{there[n]}", timeout=90)["pages"]), []
                for i in sorted({count // 3, 2 * count // 3}):
                    data = mangarr("GET", f"read/chapters/{there[n]}/pages/{i + 1}", timeout=90, raw="bytes")
                    shown.append({"px": dims(data[:262144]), "kb": len(data) // 1024})
                out[number(n)] = {"of": count, "sampled": shown}
            except (Refused, OSError) as e:
                out[number(n)] = failed(e)
    finally:
        if p.get("created"):
            attempt(mangarr, "DELETE", f"series/{p['seriesId']}")
    return out


@verb("GET", "/manga/compare", "q, [numbers: chapters to sample, comma-separated; default the run's middle and last] → `works` (as manga/search), and each site's nearest copy side by side: the work (title, author, status), its chapters and who translates which (official: those Weeb Central has in the official translation), and two pages of each sampled chapter read straight from the site (pixel size, KB); nothing is added")
def manga_compare(a):
    term, known, sample = need(a, "q")[0], sites(), sorted(named_numbers(a["numbers"])) if a.get("numbers") else []
    near, away = nearest(term)
    hits = [({**known[name], "url": found[0]["url"]}, found[0]["title"]) for name, found in near.items() if found and name in known]
    if not hits:
        return {"works": works(term), "copies": away}
    with concurrent.futures.ThreadPoolExecutor(len(hits)) as pool:
        copies = list(pool.map(lambda h: copy_on(*h), hits))
        if not sample:  # the middle and the last of the run, as most sites list it
            lasts = sorted(c["last"] for c in copies if c.get("last"))
            last = lasts[len(lasts) // 2] if lasts else 1
            sample = sorted({float(max(int(last) // 2, 1)), float(last)})
        pages = list(pool.map(lambda h: attempt(pages_on, *h[0], sample) if h[1].get("chapters") else None, zip(hits, copies)))
    for (link, _), p in zip(hits, pages):
        if isinstance(p, dict):  # a spread counts by its halves, as with mangarr
            WIDTHS[link["sourceName"], link["url"]] = {n: max(w // 2 if w > h else w for w, h in px) for n, c in p.items() if isinstance(c, dict) and (px := [x["px"] for x in c["sampled"] if x["px"]])}
    return {"works": works(term), "copies": [{**c, **({"pages": p} if p else {})} for c, p in zip(copies, pages)] + away}


def manga_of(sid):
    """A series as mangarr has it, its sites best first: none, when it was taken out whole and put back."""
    s = mangarr("GET", f"series/{q(sid)}")
    return {**s, "sources": sorted(s.get("sources") or [], key=lambda x: x["effectivePriority"])}


def chapters_of(sid):
    """A series' chapters as mangarr has them, in order: each one's file, the copies the sites have, and its last download."""
    return sorted(mangarr("GET", f"series/{q(sid)}/chapters"), key=lambda c: c["numberSort"])


def said(chapters):
    """Chapters in words: "1 to 5 and 7.5"."""
    return listed([{"n": number(c["numberSort"])} for c in chapters])


def busy(c):
    return (c.get("job") or {}).get("status") in ACTIVE


WEEB = "WeebCentral"  # the site that says which of its chapters are in the publisher's own translation


def published(at):
    """The chapters of a series (by its address there) that Weeb Central has in the official translation, by their addresses. Some
    weeks after a volume is out in English, its pages take the place of what was there, at the same address, and the chapter gets
    its mark: mangarr goes by addresses, and sees nothing of it."""
    series = re.search(r"/series/(\w+)", at)[1]
    page = call("GET", f"https://weebcentral.com/series/{series}/full-chapter-list", timeout=60, raw=True)
    marks = {row.partition('"')[0]: re.search(r"/chapter-badge(-official)?\.svg", row) for row in re.split(r'href="[^"]*(?=/chapters/\w)', page)[1:]}
    if not marks or None in marks.values():
        raise Refused(502, "Weeb Central no longer says which of its chapters are official, or says it otherwise")
    return {chapter for chapter, mark in marks.items() if mark[1]}


def in_official(s, chapters):
    """A series' link at Weeb Central, if it has one, and those of these chapters it has in the official translation."""
    link = next((x for x in s["sources"] if x["sourceName"] == WEEB), None)
    there = published(link["mangaUrl"]) if link else ()
    return link, [c for c in chapters if any(r["seriesSourceId"] == link["id"] and r["chapterUrl"] in there for r in c["releases"])] if link else []


def wanted(c):
    """A chapter mangarr is to have, whether it has it or not: one it follows, that nobody took out."""
    return c["monitored"] and c["state"] != "cleaned"


def ran(job):
    """Whether one of mangarr's own jobs has ended, which this waits for."""
    for _ in range(120):
        if job["status"] not in ("queued", "started"):
            return True
        time.sleep(1)
        job = mangarr("GET", f"commands/{job['id']}")
    return False


def search(sid, chapters=(), site=None):
    """mangarr looks for these chapters (none: all it's to have), among the copies it had given up on too (with `site`, by its link:
    that one's). What it found is queued when this returns."""
    theirs = {(r["seriesSourceId"], r["chapterUrl"]) for c in chapters for r in c["releases"] if site in (None, r["seriesSourceId"])}
    for b in mangarr("GET", f"blocklist?seriesId={q(sid)}") if theirs else ():
        if (b["seriesSourceId"], b["chapterUrl"]) in theirs:
            mangarr("DELETE", f"blocklist/{b['id']}")
    if not ran(mangarr("POST", f"series/{q(sid)}/search", {"chapterIds": [c["id"] for c in chapters]} if chapters else {})):
        raise Refused(504, "mangarr is busy with something else: again in a few minutes")
    return True


# Whose copies are the publisher's own, as the sites have them: the official translation. A weekly manga's is out within days of
# the fans', in small pages (784 px). mangarr knows translators by patterns, and its patterns have no "not": FANS spells out every
# name that begins otherwise. Its profiles: the narrowest pages each takes while another site has the chapter (0: any), and whose
# copy goes before the others of the same site.
PUBLISHERS = ("manga plus", "viz media", "official")
PUBLISHER = f"^({'|'.join(PUBLISHERS)})"
FANS = "^(" + "|".join(sorted({f"{x[:i]}[^{''.join(sorted(y[i] for y in PUBLISHERS if y[:i] == x[:i]))}]" for x in PUBLISHERS for i in range(len(x))}, key=len)) + ")"
PROFILES = {"Default": (750, [PUBLISHER, "TCB"]), "Sharp": (1000, ["TCB", FANS]), "Webtoon": (800, ["Asura"]), "Narrow": (0, [PUBLISHER, "TCB", "Asura"])}


def published_by(x):
    """Whether a copy, or his file, is the publisher's own."""
    return bool(re.search(PUBLISHER, x.get("scanlator") or "", re.I))


def stage(s, c, full=()):
    """How far what he has of a chapter is in the official translation: False: it's the fans'; "small": the publisher's own copy, as
    it's out before the book's pages; True: full-size (`full`: those Weeb Central has so, by their numbers in mangarr)."""
    if published_by(c["file"]):  # mangarr's average is no measure: a double page counts whole there
        return "small" if (attempt(width, f"{MANGA}/{s['path']}/{c['file']['relativePath']}") or 0) < 1000 else True
    return str(c["id"]) in full


def in_small(s, chapters):
    """Those of these chapters he has in the publisher's small pages."""
    known = {k: v for k, v in CHANGES["official"].get(str(s["id"]), {}).items() if v in (True, "small")}
    return [c for c in chapters if c.get("file") and published_by(c["file"]) and (known.get(str(c["id"])) or stage(s, c)) == "small"]


def profiles():
    """mangarr's profiles by name, each made first, or put as it's to be."""
    there = {p["name"]: p for p in mangarr("GET", "profiles")}
    base = next(p for p in there.values() if p["isDefault"])
    for name, (wide, first) in PROFILES.items():
        p = there.get(name) or {**base, "id": 0, "name": name, "isDefault": False}
        config = {**p["config"], "allowUpgrades": True, "preferredScanlators": first, "lowRes": {"width": wide, "action": "retry" if wide else "keep"}}
        if not p["id"]:
            there[name] = mangarr("POST", "profiles", {**p, "config": config})
        elif config != p["config"]:
            there[name] = mangarr("PUT", f"profiles/{p['id']}", {**p, "config": config})
    return there


def profile(strip, at):
    """The profile a series gets: a strip's pages are made narrower. A chapter narrower than the profile wants is taken from the last
    site that has it, so a series with such chapters on every site gets one without that rule."""
    kind, best = "Webtoon" if strip else "Default", {}
    for x in at:
        for n, w in WIDTHS.get((x["sourceName"], x["url"]), {}).items():
            best[n] = max(w, best.get(n, 0))
    if best and min(best.values()) < PROFILES[kind][0]:
        kind = "Narrow"
    return {"profileId": profiles()[kind]["id"]}


def in_order(s, wanted):
    """A series' sites in this order, each by the site and its id there; those not named come last."""
    ids = {(x["sourceId"], x["mangaUrl"]): x["id"] for x in s["sources"]}
    first = [ids[w] for w in wanted if w in ids]
    mangarr("PUT", f"series/{s['id']}/sources/order", {"linkIds": first + [i for i in ids.values() if i not in first]})


def came_by(c, link):
    """Whether a chapter's file came by this link of the series."""
    return bool(c.get("file")) and any(r["seriesSourceId"] == link["id"] and r["id"] == c["file"].get("releaseId") for r in c["releases"])


def anew(s, link, picked):
    """A site's link to a series, made new, with these chapters listed again. mangarr asks no address again that its own copy came
    from, though the pages behind it may be others by now; to a new link they're all new. What came by the old one is no longer
    followed: each would be fetched again."""
    sid, chapters = s["id"], chapters_of(s["id"])
    if any(busy(c) for c in chapters):  # by the old link, maybe: they'd fail
        raise Refused(409, "mangarr is still fetching chapters of it: again when that has ended")
    mangarr("PUT", "chapters/monitor", {"chapterIds": [c["id"] for c in chapters if came_by(c, link)], "monitored": False})
    link = mangarr("POST", f"series/{sid}/sources/{link['id']}/replace", {**{k: link[k] for k in ("moduleId", "sourceId", "sourceName", "lang", "title")}, "url": link["mangaUrl"]})
    for _ in range(60):
        if {c["id"] for c in picked} <= {c["id"] for c in chapters_of(sid) if any(r["seriesSourceId"] == link["id"] for r in c["releases"])}:
            return link
        time.sleep(2)
    raise Refused(504, f"{link['sourceName']} doesn't answer: again in a few minutes")


def take_from(s, link, picked, again=True):
    """mangarr looks for these chapters at one of the series' sites, whatever their order, also in place of those he has (`again`:
    and of the site's own)."""
    if again and any(came_by(c, link) for c in picked):
        link, s = anew(s, link, picked), manga_of(s["id"])
    # no longer followed, each: else the first site's copy would take its place again
    mangarr("PUT", "chapters/monitor", {"chapterIds": [c["id"] for c in picked], "monitored": False})
    in_order(s, [(link["sourceId"], link["mangaUrl"])])
    try:
        search(s["id"], picked, link["id"])
    finally:
        in_order(s, [(x["sourceId"], x["mangaUrl"]) for x in s["sources"]])


def ask_for(s, picked):
    """mangarr looks for these chapters: those Weeb Central has in the official translation there, whatever the order of the
    series' sites, the rest at each site in turn. → by number, the one site a chapter is to come from, if any."""
    found = attempt(in_official, s, picked) if picked else None
    link, there = found or (None, [])
    if there:
        take_from(s, link, there)
    if rest := [c for c in picked if c not in there]:
        search(s["id"], rest)
    with LOCK:  # when it doesn't answer, each is still to be looked up (`official`)
        CHANGES["official"].setdefault(str(s["id"]), {}).update({str(c["id"]): c in there for c in (there if found else picked)})
    return {number(c["numberSort"]): WEEB if c in there else None for c in picked}


@verb("POST", "/manga/add", "anilist (its number, from `works`; \"none\" if AniList hasn't it, and then a title), sources: [[source, source_id], …] (every site that has this work, best first: the first that has a chapter gives it, the others stand in; but what WeebCentral has in the official translation comes from there, wherever it stands), [chapters: [numbers] for an arc, or \"new\" for what comes out from now on; else all], [follow: false], [thread_id: where he asked, for its card] → mangarr adds the series, downloads it, and follows its new chapters; you're woken when that has ended")
def manga_add(a):
    work, at, which = str(need(a, "anilist")[0]), links(a), a.get("chapters")
    arc = {number(n): None for n in which and which != "new" and named_numbers(which) or ()}
    body = {"sources": at, "monitor": "none" if which else "all", "monitorNew": "none" if yes(a, "follow") is False or arc else "all", "searchMissing": False}
    if work == "none":
        body["title"], strip = need(a, "title")[0], False
    else:
        m = next(x["id"] for x in mangarr("GET", "modules") if x["implementation"] == "anilist")
        body["metadata"] = {"moduleId": m, "provider": "anilist", "id": work}
        strip = mangarr("GET", f"series/lookup/{m}/{q(work)}").get("format") in ("manhwa", "manhua")
    s = mangarr("POST", "series", {**body, **profile(strip, at)})
    in_order(s, [(x["sourceId"], x["url"]) for x in at])
    if which == "new":
        return {"series_id": s["id"], "series": s["title"], "next": "nothing to fetch: its new chapters come as they're out"}
    return begun(a, s, arc or None, sought=False)


# A fan wiki's page for chapter 1: "Chapter_1", "Chapter_001" or "Chapter_1_(webtoon)"; komga-wiki reads
# the others' names from it (stacks/dmz/komga/wiki/wiki.py).
# A volume's numbered chapters on Wikipedia, as komga-wiki reads them (../../komga/wiki/wiki.py: volumes).
NUMBERED = re.compile(r"\{\{\s*Numbered list\s*[|}]|^\s*[*#]+\s*(?:(?:Chapter|Act|Episode|Story)\s+)?\d+(?:\s*[–-]\s*\d+)?\s*[.:]", re.M | re.I)
CHAPTER_1 = re.compile(r"(.*?/wiki/)(.*?)(?<!\d)(0*1)((?:[ _]\([^()]*\))?)")


def wiki_api(url, **ask):
    """What a MediaWiki's API answers, from one of the wiki's /wiki/ links: at Fandom's path, then MediaWiki's own."""
    u = urllib.parse.urlsplit(url)
    base = urllib.parse.unquote(u.path).partition("/wiki/")[0]
    ask = urllib.parse.urlencode({**ask, "format": "json", "formatversion": 2})
    for api in (f"https://{u.netloc}{base}/api.php", f"https://{u.netloc}{base}/w/api.php"):
        try:
            found = call("GET", f"{api}?{ask}", timeout=30)
        except (Refused, OSError, ValueError):
            continue
        if isinstance(found, dict):
            return found
    return {}


def wiki_page(url, prop):
    """A wiki page's parse (its `prop`), from its link; a page that only points at another is that other."""
    name = urllib.parse.unquote(urllib.parse.urlsplit(url).path).partition("/wiki/")[2]
    found = wiki_api(url, action="parse", page=name, prop=prop, redirects=1)
    if "parse" not in found:
        raise Refused(404, f"no such page: {url}")
    return found["parse"]


def wiki_chapters(url):
    """How many of a series' first 50 chapters have a page named as `url`'s, its page for chapter 1, is."""
    _, stem, one, tail = CHAPTER_1.fullmatch(urllib.parse.unquote(urllib.parse.urlsplit(url).path)).groups()
    names = "|".join(f"{stem}{str(n).zfill(len(one))}{tail}" for n in range(1, 51))
    return sum(not p.get("missing") for p in (wiki_api(url, action="query", titles=names).get("query") or {}).get("pages") or [])


def wiki_link(url, title):
    """(the link for a series' wiki, how many of its first 50 chapters have a page there): `url`, or the
    page it only points at (`title`: "Episode_1_(webtoon)" may point at "Chapter_1_(webtoon)") when more
    chapters have a page under that name."""
    root = url.partition("/wiki/")[0] + "/wiki/"
    real = root + urllib.parse.quote(title.replace(" ", "_"), safe="/:()'!,")
    links = [url] + [real] * bool(CHAPTER_1.fullmatch("/wiki/" + title))
    return max(((link, wiki_chapters(link)) for link in dict.fromkeys(links)), key=lambda x: x[1])


def by_volume(wiki):
    """Whether a manga is filed by volume: its fan wiki's link is to the page of volume 1."""
    return bool(re.search("volume", urllib.parse.unquote(wiki or "").partition("/wiki/")[2], re.I))


@verb("POST", "/manga/wiki", "komga_id (a manga series in Komga, from library/find), and url (its fan wiki's page for chapter 1, or for volume 1 when it's filed by volume: …/wiki/Chapter_1, …/wiki/Chapter_1_(webtoon)) and/or chapters (the Wikipedia page that lists its chapters by volume: …/wiki/List_of_…_chapters, or its own article) → linked in Komga (Wiki, Chapters), and locked once Komf has matched the series (locked: true), so its later matches keep them (locked: false: Komf hasn't matched it yet, and its match would drop them: link again after it has): within the hour komga-wiki fills each chapter's title, summary and release date from the fan wiki, and a chapter it has none for gets its volume's date and its English title from Wikipedia; answers what each page holds")
def manga_wiki(a):
    sid = need(a, "komga_id")[0]
    url, listing = a.get("url"), a.get("chapters")
    if not url and not listing:
        raise Refused(400, "missing: url or chapters")
    if url and (urllib.parse.urlsplit(url).scheme != "https" or not CHAPTER_1.fullmatch(urllib.parse.unquote(urllib.parse.urlsplit(url).path))):
        raise Refused(400, "url: the wiki's page for chapter 1, https://<wiki>/wiki/<its name>1, or …1_(webtoon)")
    if listing and not re.fullmatch(r"https://[a-z-]+\.wikipedia\.org/wiki/.+", listing):
        raise Refused(400, "chapters: Wikipedia's page that lists them, https://en.wikipedia.org/wiki/List_of_<series>_chapters or its own article")
    s = call("GET", f"{KOMGA}/api/v1/series/{q(sid)}")
    if call("GET", f"{KOMGA}/api/v1/libraries/{q(s['libraryId'])}").get("name") != "Manga":
        raise Refused(400, "komga_id: a series in Komga's Manga library")
    if listing and by_volume(url or next((x.get("url") for x in s["metadata"].get("links") or [] if (x.get("label") or "").lower() == "wiki"), None)):
        raise Refused(409, "it's filed by volume, and that list counts chapters: the fan wiki's pages are all it needs")
    out, add = {"success": True, "series": s["metadata"].get("title") or s.get("name")}, {}
    if url:
        first = wiki_page(url, "sections")
        out["sections"] = [x.get("line") for x in first.get("sections") or []][:8]
        url, pages = wiki_link(url, first.get("title") or "")
        out.update(page=urllib.parse.unquote(url.partition("/wiki/")[2]), chapters_with_a_page=f"{pages} of the first 50")
        add["wiki"] = {"label": "Wiki", "url": url}
    if listing:
        text = wiki_page(listing, "wikitext")["wikitext"]
        out["volumes"] = len(re.findall(r"\{\{\s*Graphic novel list\s*[|}]", text, re.I))
        out["sub_pages"] = len(set(re.findall(r"(?:\[\[|[:|])\s*(List of (?:(?!'')[^][{}|#\n])*? (?:chapters|volumes) \([^][{}|)]*\))", text)))
        if not out["sub_pages"] and not (out["volumes"] and NUMBERED.search(text)):
            raise Refused(404, "that page doesn't say which chapters are in which volume: nothing there to link")
        add["chapters"] = {"label": "Chapters", "url": listing}
    links = [x for x in s["metadata"].get("links") or [] if (x.get("label") or "").lower() not in add]
    # Komf matches a series again whenever Komga's scan adds chapters to it, and replaces its links
    # unless they're locked: locked once Komf's own are in, so its first match still brings them.
    out["locked"] = bool(s["metadata"].get("linksLock")) or any((x.get("label") or "").lower() not in ("wiki", "chapters") for x in links)
    call("PATCH", f"{KOMGA}/api/v1/series/{q(sid)}/metadata", {"links": links + list(add.values()), "linksLock": out["locked"]})
    return out


@verb("GET", "/manga/library", "[q] → the series mangarr has: id, name, how many chapters he has of it, whether its new ones are followed")
def manga_library(a):
    return [{"id": s["id"], "name": s["title"], "chapters": s["stats"]["fileCount"], "following": s["monitorNew"] == "all", "status": s["status"]}
            for s in mangarr("GET", "series") if plain(a.get("q") or "") in "".join(plain(x) for x in [s["title"], s["path"], *(s["metadata"].get("altTitles") or [])])]


def given_up(sid):
    """The copies of a series' chapters that mangarr won't take, each by its site's link and its own there, with why."""
    return {(b["seriesSourceId"], b["chapterUrl"]): b["reason"].removesuffix("; trying another source") for b in mangarr("GET", f"blocklist?seriesId={q(sid)}")}


def why_not(c, site=None, ruled=()):
    """Why a chapter that's asked for isn't here (from that `site`; `ruled`: `given_up`)."""
    if c.get("file"):  # not the copy that was asked for
        why = next((f"; {site}'s: {ruled[r['seriesSourceId'], r['chapterUrl']]}" for r in c["releases"] if r["sourceName"] == site and (r["seriesSourceId"], r["chapterUrl"]) in ruled), "")
        return ("his old copy is still there" if c["file"]["sourceName"] in ("", site) else f"the copy there is {c['file']['sourceName']}'s") + why
    job = c.get("job") or {}
    if busy(c):
        return "on its way" + (f", after this: {job['error']}" if job.get("error") else "")
    if job.get("status") == "failed":
        return job.get("error") or "its download failed"
    return "no site has a copy that will do" if all(r["blocklisted"] or r["removed"] for r in c["releases"]) else "not fetched yet"


@verb("GET", "/manga/status", "series_id (from library), [numbers: comma-separated] → which chapters he has, which it lacks and why, which nobody asked for, which aren't in the official translation yet or only in its small pages, its sites in order, its folder here (for look and inspect); with numbers, each of those: which site his copy is from, its translator and its pages' width, and every site's copy")
def manga_status(a):
    sid = need(a, "series_id")[0]
    s, chapters, lacks = manga_of(sid), chapters_of(sid), {}
    known = CHANGES["official"].get(str(s["id"]), {})
    for c in chapters:
        if not c.get("file") and (wanted(c) or busy(c)):
            lacks.setdefault(why_not(c), []).append(c)
    out = {"name": s["title"], "following": s["monitorNew"] == "all", "folder": f"{MANGA}/{s['path']}", "has": said([c for c in chapters if c.get("file")]),
           "lacks": [{"chapters": said(cs), "why": why} for why, cs in lacks.items()], "nobody asked for": said([c for c in chapters if not c.get("file") and not wanted(c) and not busy(c)]),
           **({"not in the official translation yet": said(fans)} if (fans := [c for c in chapters if c.get("file") and known.get(str(c["id"]), True) is not True and not published_by(c["file"])]) else {}),
           **({"official, in small pages till the book's are out": said(its)} if (its := in_small(s, chapters)) else {}),
           "sites": [{"source": x["sourceName"], "source_id": x["mangaUrl"], "title": x["title"], "chapters": x["chapters"], **({"failing": x["lastError"]} if x["consecutiveFailures"] else {})}
                     for x in s["sources"]]}
    if not a.get("numbers"):
        return out
    ns, why = named_numbers(a["numbers"]), given_up(sid)
    return {**out, "chapters": {number(c["numberSort"]): {
        **({"his": {"source": c["file"]["sourceName"] or "from before mangarr", "translator": c["file"]["scanlator"], "pages": c["file"]["pageCount"], "width": c["file"]["avgWidth"]}} if c.get("file") else {"why not": why_not(c)}),
        "copies": [{"source": r["sourceName"], "translator": r["scanlator"], **({"ruled out": why.get((r["seriesSourceId"], r["chapterUrl"]), True)} if r["blocklisted"] else {})} for r in c["releases"] if not r["removed"]]}
        for c in chapters if c["numberSort"] in ns}}


@verb("GET", "/manga/jobs", "→ mangarr's downloads in progress, by series, and the failed ones with why")
def manga_jobs(a):
    out = {}
    for j in mangarr("GET", "queue?pageSize=500")["items"]:
        r = out.setdefault(j["seriesId"], {"series": j["seriesTitle"], "series_id": j["seriesId"], "on their way": [], "failed": {}})
        (r["failed"].setdefault(j["error"], []) if j["status"] == "failed" else r["on their way"]).append({"n": j["chapter"]})
    return [{**r, "on their way": listed(r["on their way"]), "failed": [{"chapters": listed(ns), "why": why} for why, ns in r["failed"].items()]} for r in out.values()]


@verb("POST", "/manga/fill", "series_id, [numbers; else every chapter it's to have and hasn't], [source: a site's name, for its copy and no other: also in place of one he has, whose old file mangarr keeps for a week], [thread_id: where he asked, for its card] → fetched; you're woken when that has ended")
def manga_fill(a):
    sid, source = need(a, "series_id")[0], a.get("source")
    s, chapters, ns, out = manga_of(sid), chapters_of(sid), named_numbers(a["numbers"]) if a.get("numbers") else set(), {}
    picked = [c for c in chapters if (c["numberSort"] in ns if ns else wanted(c) and not c.get("file"))]
    if none := ns - {c["numberSort"] for c in picked}:
        out["no site lists"] = listed([{"n": number(n)} for n in sorted(none)])
    if source:
        link = next((x for x in s["sources"] if x["sourceName"] == source), None)
        if not link:
            raise Refused(400, f"source: one of its sites ({', '.join(x['sourceName'] for x in s['sources'])}); manga/sources gives it another")
        if away := [c for c in picked if not any(r["seriesSourceId"] == link["id"] and not r["removed"] for r in c["releases"])]:
            out[f"not on {source}"] = said(away)
            picked = [c for c in picked if c not in away]
    elif here := [c for c in picked if c.get("file")]:
        out["he has"] = f"{said(here)}: name a source for another copy"
        picked = [c for c in picked if c not in here]
    if not picked:
        return {**out, "note": "nothing to fetch"}
    if source:
        take_from(s, link, picked)
        at = dict.fromkeys((number(c["numberSort"]) for c in picked), source)
    else:
        at = ask_for(s, picked)
    return begun(a, s, at, picked, **out, fetching=said(picked))


@verb("POST", "/manga/sources", "series_id, sources: [[source, source_id], …], best first → the sites it comes from, these and no others: the first that has a chapter gives it, the others stand in. A chapter that's followed is fetched again where a better one has it, and what only a new site has comes by itself (`not read yet`: a new site that doesn't answer now, and why; mangarr asks it again)")
def manga_sources(a):
    sid, at = need(a, "series_id")[0], links(a)
    had, wanted = {(x["sourceId"], x["mangaUrl"]): x["id"] for x in manga_of(sid)["sources"]}, [(x["sourceId"], x["url"]) for x in at]
    for x in at:
        if (x["sourceId"], x["url"]) not in had:
            mangarr("POST", f"series/{q(sid)}/sources", x)
    for k, i in had.items():
        if k not in wanted:
            mangarr("DELETE", f"series/{q(sid)}/sources/{i}")
    in_order(manga_of(sid), wanted)
    # It reads a new site's list in a job of its own; till that's done no site has what only the new one has (`manga/fill`). A site
    # that came when the job had begun isn't in it: hence the second.
    for _ in range(2):
        ran(mangarr("POST", f"series/{q(sid)}/refresh"))
        unread = {x["sourceName"]: x.get("lastError") for x in manga_of(sid)["sources"] if not x.get("lastSuccessAt")}
        if all(unread.values()):
            break
    return {"sites": [x["sourceName"] for x in at], **({"not read yet": {site: why or "mangarr is busy: in a few minutes" for site, why in unread.items()}} if unread else {})}


@verb("POST", "/manga/stop", "series_id → its downloads stop, and what hasn't come isn't asked for any more; what landed stays")
def manga_stop(a):
    sid = need(a, "series_id")[0]
    going = [c for c in chapters_of(sid) if busy(c)]
    if going:
        mangarr("PUT", "chapters/monitor", {"chapterIds": [c["id"] for c in going], "monitored": False})
        mangarr("POST", "queue/bulk", {"action": "remove", "ids": [c["job"]["id"] for c in going]})
    with LOCK:
        CHANGES["going"].pop(str(sid), None)
    return {"stopped": said(going)}


@verb("POST", "/manga/follow", "series_id, follow: true|false → whether mangarr fetches the series' new chapters")
def manga_follow(a):
    sid, follow = need(a, "series_id")[0], yes(a, "follow")
    if follow is None:
        raise Refused(400, "follow: true or false")
    mangarr("PUT", f"series/{q(sid)}", {"monitorNew": "all" if follow else "none"})
    return {"following": follow}


@verb("POST", "/manga/official", "series_id, soon: true|false, [thread_id: where he asked, for its card] → when the official translation takes the fans' place. true (how a series starts): as soon as it's out, a weekly manga's within days, in small pages till the book's are; false: only in the book's full-size pages, and till then the fans' sharper ones, which come back for what he has in the small")
def manga_official(a):
    sid, soon = need(a, "series_id")[0], yes(a, "soon")
    if soon is None:
        raise Refused(400, "soon: true or false")
    s, there = manga_of(sid), profiles()
    if s["profileId"] not in (there["Default"]["id"], there["Sharp"]["id"]):
        raise Refused(409, "there's nothing to choose: it's a strip, or its pages are small on every site")
    mangarr("PUT", f"series/{q(sid)}", {"profileId": there["Default" if soon else "Sharp"]["id"]})
    if soon:
        his = [str(c["id"]) for c in chapters_of(sid) if c.get("file") and not published_by(c["file"])]
        with LOCK:  # what went back to the fans' is sent for once more
            known = CHANGES["official"].setdefault(str(s["id"]), {})
            known.update({k: False for k in his if known.get(k) in ("small", "sent")})
            CHANGES["at"]["official"] = 0
        return {"soon": True, "next": "what's out takes the fans' place by itself, from now on too"}
    back = in_small(s, chapters_of(sid))
    if not back:
        return {"soon": False, "note": "he has none in the small pages"}
    search(sid, back)
    return begun(a, s, {number(c["numberSort"]): None for c in back}, back, soon=False, fetching=said(back))


@verb("POST", "/manga/trash", f"series_id + numbers: [chapters] | whole: true, [{HIS}] → done, if he asked for it; else a question for him (/answer): those chapters out of the library (whole: the series, and no longer followed). mangarr keeps them for a week (manga/undo)")
def manga_trash(a):
    sid = need(a, "series_id")[0]
    s, has = mangarr("GET", f"series/{q(sid)}"), [c for c in chapters_of(sid) if c.get("file")]
    if a.get("whole"):
        parts = [{"name": None, "said": f"the series and its {len(has)} chapters", "steps": [["mangarr-series", s["id"]]], "target": f"delete {sid}"}]
    else:
        ns = named_numbers(need(a, "numbers")[0])
        parts = [{"name": number(c["numberSort"]), "said": "out of the library", "steps": [["mangarr-chapters", [c["id"]]]], "target": f"delete {sid} {c['id']}"} for c in has if c["numberSort"] in ns]
        if not parts:
            raise Refused(404, "none of those chapters is in the series")
    return propose(a, s["title"], "out of the library; mangarr keeps it for a week", parts)


@verb("GET", "/manga/trash", "[q: a series] → what mangarr keeps of what was taken out or replaced: id, series, chapter (none: all of it), why, until when")
def manga_trashed(a):
    return [{"id": r["id"], "series": r["seriesTitle"], "chapter": r.get("chapter") or None, "why": r["reason"], "until": (r.get("purgeAt") or "")[:10]}
            for r in mangarr("GET", f"recycle-bin?pageSize=200&q={q(a.get('q') or '')}")["items"]]


@verb("POST", "/manga/undo", "ids: [from GET /manga/trash] → back in the library as they were, each in place of what took its place. A series that was taken out whole has no sites then: manga/sources")
def manga_undo(a):
    ids, were = need(a, "ids")[0], {x["id"]: x for x in manga_trashed({})}
    r = mangarr("POST", "recycle-bin/restore", {"ids": ids}, timeout=600)
    for x in [were[x["id"]] for x in r if not x.get("error") and x["id"] in were]:
        note("put back", x["series"], [x["chapter"]])
    return {"back": len([x for x in r if not x.get("error")]), **({"not": wrong} if (wrong := [x for x in r if x.get("error")]) else {}), "rescan": look_again()}


# --- what Ali has, and reads ---------------------------------------------------------------------

@verb("GET", "/library/find", "q → that series in Komga (id, books, how many Ali has read), whose id makes his link, and in mangarr (id, for manga/…)")
def library_find(a):
    term = need(a, "q")[0]
    komga = call("GET", f"{KOMGA}/api/v1/series?search={q(term)}&size=10")["content"]
    return {"komga": [{"id": s["id"], "name": s["name"], "books": s["booksCount"], "read": s["booksReadCount"]} for s in komga],
            "mangarr": manga_library({"q": term})}


@verb("GET", "/library/shelf", "[library: Comics | Manga] → everything on the NAS, from Komga: each series, its books, how many Ali read, its status, publisher and genres; a manga's Komga id and whether its fan wiki and its Wikipedia list of chapters are linked")
def library_shelf(a):
    libraries = {lib["id"]: lib["name"] for lib in call("GET", f"{KOMGA}/api/v1/libraries")}
    want = [i for i, n in libraries.items() if not a.get("library") or n.lower() == str(a["library"]).lower()]
    series = call("GET", f"{KOMGA}/api/v1/series?unpaged=true&deleted=false" + "".join(f"&library_id={q(i)}" for i in want))["content"]

    def row(s):
        r = {"library": libraries.get(s["libraryId"]), "name": s["name"], "books": s["booksCount"],
             "read": s["booksReadCount"], "reading": s["booksInProgressCount"], "status": s["metadata"].get("status"),
             "publisher": s["metadata"].get("publisher") or None, "genres": s["metadata"].get("genres", [])[:3]}
        if r["library"] == "Manga":  # for manga/wiki
            links = {(x.get("label") or "").lower(): x.get("url") for x in s["metadata"].get("links") or []}
            r.update(komga_id=s["id"], wiki="wiki" in links, chapters="filed by volume" if by_volume(links.get("wiki")) else "chapters" in links)
        return r
    return sorted(map(row, series), key=lambda r: (r["library"] or "", r["name"].lower()))


@verb("GET", "/library/reading","→ what Ali reads, from Komga: the books he read last, and each series he has started with how far he is")
def library_reading(a):
    books = call("GET", f"{KOMGA}/api/v1/books?read_status=READ&read_status=IN_PROGRESS&sort=readProgress.readDate,desc&size=30")["content"]
    series = call("GET", f"{KOMGA}/api/v1/series?read_status=READ&read_status=IN_PROGRESS&size=200")["content"]
    return {"latest": [{"series": b["seriesTitle"], "book": b["metadata"]["title"], "number": b["metadata"]["number"],
                        "read": (b.get("readProgress") or {}).get("readDate"), "finished": (b.get("readProgress") or {}).get("completed")} for b in books],
            "series": [{"id": s["id"], "name": s["name"], "books": s["booksCount"], "read": s["booksReadCount"],
                        "reading": s["booksInProgressCount"]} for s in series]}


@verb("POST", "/library/read", f"komga_id (a series, from library/find), read: true|false, [issues: [numbers]; else all of it], {HIS} → marked in Ali's own Komga account, on his word")
def library_read(a):
    sid, read = need(a, "komga_id")[0], yes(a, "read")
    if read is None:
        raise Refused(400, "read: true or false")
    s = call("GET", f"{KOMGA}/api/v1/series/{q(sid)}")
    name = s["metadata"].get("title") or s["name"]
    if not his_word(heard(a), name, [None]):
        raise Refused(403, f"neither his words nor the post they answer name {name}: ask him")
    if not a.get("issues"):
        call("POST" if read else "DELETE", f"{KOMGA}/api/v1/series/{q(sid)}/read-progress")
        return {"series": name, "marked": "read" if read else "unread", "issues": "all of it"}
    want, found = {num(n) for n in a["issues"]}, []
    for b in komga_books("seriesId", sid):
        if num(b["metadata"]["number"]) in want:
            call("PATCH" if read else "DELETE", f"{KOMGA}/api/v1/books/{q(b['id'])}/read-progress", {"completed": True} if read else None)
            found.append(b["metadata"]["number"])
    if not found:
        raise Refused(404, "none of those is in the series")
    return {"series": name, "marked": "read" if read else "unread", "issues": found}


def unsound(path, through=True):
    """What's wrong with a comic's file: {"damaged": why} (`through`: read to its end), {"gone": [pages missing]}, or {}."""
    with open(path, "rb"):  # not there, or the share is away: that's no damage
        pass
    if through and (why := damaged(path)):
        return {"damaged": why}
    try:
        gone = eyes.missing(path)
    except Exception as e:  # noqa: BLE001 - the same
        return {"damaged": str(e) or type(e).__name__}
    return {"gone": gone} if gone else {}


def count(n):
    return "no one two three four five six seven eight nine ten".split()[n] if n < 11 else str(n)


def ails(wrong):
    """What `unsound` found, in words: "is damaged", or "has five pages missing: 10, 12 to 14 and 18"."""
    gone = wrong.get("gone")
    return f"has {count(len(gone))} page{'s' * (len(gone) > 1)} missing: {eyes.together(eyes.runs(gone))}" if gone else "is damaged"


def unwhole(root):
    """The files under a folder that aren't whole, by how their pages are numbered, and how many there are."""
    found, there = {}, 0
    for folder, _, files in os.walk(root):
        for path in (os.path.join(folder, f) for f in files if f.lower().endswith(".cbz")):
            there += 1
            if w := attempt(unsound, path, False):
                found[path] = w
    return found, there


def unwhole_comics():
    """The same for CLU's library, with the files CLU's own scan, which reads each to its end, found damaged."""
    found, there = unwhole("/data")
    for x in call("GET", f"{CLU}/api/problem-files?source=integrity")["problems"]:
        if x["path"].startswith("/data/") and os.path.isfile(x["path"]):
            found[x["path"]] = {"damaged": x.get("error_message") or "CLU can't read it"}
    return found, there


@verb("GET", "/library/whole", "→ every comic's and chapter's pages counted now, in seconds: the files that aren't whole (pages missing, or damaged), and for each since when and when a copy was last sought. Each morning at 9 the same look tells Ali of a new one and gets another copy; a chapter is yours to mend")
def library_whole(a):
    out = {}
    for kind, (found, there) in (("comics", unwhole_comics()), ("manga", unwhole("/manga"))):
        out[kind] = {"files": there, "not whole": [{"path": p, "wrong": ails(w),
                     **({"known since": pkt(k["since"]), "last sought": pkt(k["sought"]) if k["sought"] else "not yet"} if (k := JOBS["broken"].get(p)) else {})}
                     for p, w in sorted(found.items())]}
    return out


# --- both -----------------------------------------------------------------------------------------

@verb("POST", "/rescan", "→ Komga reads its folders now, which it does by itself every hour")
def rescan(a):
    return {"komga": [call("POST", f"{KOMGA}/api/v1/libraries/{lib['id']}/scan") or lib["name"] for lib in call("GET", f"{KOMGA}/api/v1/libraries")]}


# --- an arc: a story over several series, its issues in reading order, and their list in Komga ---------

ORDERS = {"CBRO": "Comic Book Reading Orders", "CMRO": "Complete Marvel Reading Order", "CBH": "Comic Book Herald", "CBT": "Comic Book Treasury",
          "MG": "Marvel Guides", "HTLC": "How To Love Comics", "LOCG": "League of Comic Geeks"}  # whose a reading order of Metron's is
SHELVING = threading.Lock()  # one at a time on Komga's reading lists
AT_ONCE = 200  # issues of an arc: Metron has orders of a whole universe, thousands long


def ordered(kind, by=None):
    """Whose order an arc of Metron's is in, for the agent and for the list's own words in Komga. Metron's search has the site's
    initials, the list itself its name."""
    return "the order it came out in" if kind == "arc" else f"the order of {ORDERS.get(by, by)}" if by else "a reader's own order"


def arc_of(key):
    """An arc of Metron's, by the name GET /comics/arcs has for it: its issues, in reading order."""
    if not re.fullmatch(r"(list|arc)/\d+", str(key)):
        raise Refused(400, "arc: one of those GET /comics/arcs finds for a q, as list/883")
    arc = call("GET", f"{CLU}/api/skynet/arc/{key}")
    return {**arc, "order": ordered(key.partition("/")[0], arc["by"])}


def filed_comics():
    """The comics he has, by series and number: where Komga has each."""
    return {(d["series_id"], num(d["number"])): KOMGA_CLU + d["path"].removeprefix("/data/") for d in call("GET", f"{CLU}/api/skynet/issue-dates")}


@verb("GET", "/comics/arcs", "q (an arc's or an event's name; fewer words find more) → what Metron has of that name: reading orders (list/…, by the sites that keep them) and story arcs (arc/…, in the order it came out). Or arc (one of those) → its series, each with its issues and what he has of them, and the order they're read in. Which series are the core is yours to say: few of Metron's lists mark the tie-ins")
def comics_arcs(a):
    if not a.get("arc"):
        found, name = [], q(need(a, "q")[0])
        for path, key, kind in (("metron-browse", "lists", "list"), ("metron-browse-arcs", "results", "arc")):
            r = call("GET", f"{CLU}/api/reading-lists/{path}?search={name}")
            if not r.get("success"):
                raise Refused(502, f"CLU: {r.get('message')}")
            found += [{"arc": f"{kind}/{x['id']}", "name": x["name"], "order": ordered(kind, x.get("attribution_source"))} for x in r[key]]
        return found
    arc, his, series = arc_of(a["arc"]), filed_comics(), {}
    for i in arc["issues"]:
        s = series.setdefault(i["series_id"], {"series_id": i["series_id"], "series": f"{i['series']} ({i['year']})", "issues": [], "tie-ins": [], "he has": []})
        for key, so in (("issues", True), ("tie-ins", "tie" in (i["part"] or "").lower()), ("he has", (i["series_id"], num(i["number"])) in his)):
            s[key] += [{"n": i["number"]}] * so
    order = [f"{run[0]['series']} {listed([{'n': i['number']} for i in run])}" for run in (list(g) for _, g in itertools.groupby(arc["issues"], lambda i: i["series_id"]))]
    return {"name": arc["name"], "order": arc["order"], "issues": len(arc["issues"]), "series": [{k: listed(v) if isinstance(v, list) else v for k, v in s.items() if v} for s in series.values()],
            "in order": order if len(arc["issues"]) <= AT_ONCE else "too many to show"}


def of_arc(a, left):
    """What comics/get is asked for by an arc of Metron's, as it would be by name and series: its issues in the series he wants, and
    what he has wanted of it before, so that all of it stays in order."""
    arc, which = arc_of(a["arc"]), a.get("which")
    name, series = a.get("name") or arc["name"], {i["series_id"] for i in arc["issues"]}
    wants = series if which == "all" or not which and len(series) == 1 else {int(s) for s in which if str(s).isdigit()} if isinstance(which, list) else set()
    if not wants or wants - series:
        raise Refused(400, f"which: those of its {len(series)} series he wants, by their series_ids in GET /comics/arcs?arc={a['arc']}, or \"all\"")
    before = {(s, num(n)) for s, n in JOBS["arcs"].get(name, {"issues": ()})["issues"]}
    takes = [i for i in arc["issues"] if i["series_id"] in wants or (i["series_id"], num(i["number"])) in before]
    if len(takes) > AT_ONCE:
        raise Refused(400, f"{len(takes)} issues: too many at once. Which part of it does he want?")
    if rest := [i for i in arc["issues"] if i not in takes]:
        left["the rest of it"] = f"{len(rest)} of its issues, in {len({i['series_id'] for i in rest})} other series: he hasn't asked for them"
    return {"follow": False, "order": arc["order"], **a, "name": name, "series": [{"series_id": i["series_id"], "issues": [i["number"]], "called": i["series"]} for i in takes]}


def once_each(given):
    """What's asked of each series: an arc's reading order comes back to one again and again."""
    out = {}
    for w in given:
        sid = int(need(w, "series_id")[0])
        if sid not in out or not w.get("issues"):
            out[sid] = w
        elif out[sid].get("issues"):  # else all of it is asked for already
            out[sid] = {**out[sid], "issues": [*out[sid]["issues"], *w["issues"]], "posts": {**(out[sid].get("posts") or {}), **(w.get("posts") or {})}}
    return out


def keep_order(a, takes):
    """An arc's issues in the order they're read in, for its list. `takes`: what's asked of each series, by CLU's own numbers."""
    order, arc = [], JOBS["arcs"].setdefault(a["name"], {"issues": [], "in": [], "id": None})
    for w in a.get("series") or [a]:
        ns = takes.get(int(w["series_id"]), [])
        for n in [n for n in ns if num(n) in {num(x) for x in w["issues"]}] if w.get("issues") else ns:
            if [int(w["series_id"]), n] not in order:
                order.append([int(w["series_id"]), n])
    more = [i for i in arc["issues"] if i not in order]  # asked for before, and in no order with these
    arc.update(order=a.get("order") or "reading order", issues=[*arc["issues"], *(i for i in order if i not in arc["issues"])] if more else order)
    keep_jobs()


def shelve(name):
    """An arc's reading list in Komga, made or added to: what he has of it by now, in reading order. What he changes there stays:
    only what has come since goes in, each issue after the nearest one before it, and a list he has deleted stays gone. → its
    address, or None while there's nothing to put on it."""
    with SHELVING:
        arc, his, at = JOBS["arcs"].get(name), filed_comics(), lambda i: (i[0], num(i[1]))
        if not arc:
            return None
        new = [i for i in arc["issues"] if i not in arc["in"] and at(i) in his]
        if new:
            ids = {b["url"]: b["id"] for b in komga_comics()}
            books = {at(i): ids[his[at(i)]] for i in arc["issues"] if his.get(at(i)) in ids}  # Komga may have yet to read the newest
            try:
                there = call("GET", f"{KOMGA}/api/v1/readlists/{q(arc['id'])}") if arc["id"] else next((r for r in call("GET", f"{KOMGA}/api/v1/readlists?unpaged=true")["content"] if r["name"].lower() == name.lower()), None)
            except Refused as e:
                if e.status != 404:
                    raise
                del JOBS["arcs"][name]
                return None
            row = list(there["bookIds"]) if there else []
            for i in [i for i in new if at(i) in books]:
                before = next((books[at(x)] for x in arc["issues"][:arc["issues"].index(i)][::-1] if books.get(at(x)) in row), None)
                if books[at(i)] not in row:
                    row.insert(row.index(before) + 1 if before else 0, books[at(i)])
                arc["in"].append(i)
            if there:
                call("PATCH", f"{KOMGA}/api/v1/readlists/{q(there['id'])}", {"bookIds": row})
            elif row:
                there = call("POST", f"{KOMGA}/api/v1/readlists", {"name": name, "summary": f"In {arc['order']}.", "ordered": True, "bookIds": row})
            arc["id"] = there and there["id"]
            keep_jobs()
        return f"https://komga.aliammar.net/readlists/{arc['id']}" if arc["id"] else None


# --- the job: comics fetched, checked and put in their place while the agent talks ------------------

JOBS_AT, TEMP = "/state/jobs.json", "/downloads/temp"
# The jobs; the posts that were no good, by title and size, and why; the library's files that aren't whole: what's wrong,
# since when, when a copy was last sought; the series CLU follows only until what he asked for is in; the arcs, by name:
# their issues in reading order, which of them are on their list in Komga, and its id; when the library was last looked over.
JOBS = {"jobs": {}, "bad": {}, "broken": {}, "until": [], "arcs": {}, "looked": 0}
TICK = 10  # seconds between a job's steps
SETTLED = 20  # a file unchanged for this long is all there
QUIET = 180  # CLU is done with a series this long after its last download
LOST = 900  # a finished download that hasn't shown up by now won't
PATIENCE = 6 * 3600  # one still going by now is stuck
HALT = 1800  # he hears of what's here once nothing more of a job has come for this long
MORNING = 4 * 3600  # the look over the library, 09:00 in Pakistan: seconds into the UTC day
SHARPER = 1.15  # pages so much wider are a sharper copy
ON_ITS_WAY = "on its way already"
OPEN = ("next", "clu", "coming")  # where an issue is while it's fetched; then ready, and in the end in, swapped, asked, kept, none or stuck
WAKE = threading.Event()  # a new job doesn't wait for the next step
BEAT = [time.time()]  # when the jobs' thread last went round, and after it the books', for the health check


def vain(j):
    """Whether a job nobody asked for found nothing: nobody hears of that, and it isn't kept."""
    return bool(j.get("quiet")) and all(it["state"] == "none" for it in j["items"])


def keep_jobs():
    with LOCK:
        for i, j in list(JOBS["jobs"].items()):
            if j.get("ended") and (j["ended"] < time.time() - WEEK or vain(j)):
                del JOBS["jobs"][i]
        write(JOBS_AT, JOBS)


def running():
    return [j for j in list(JOBS["jobs"].values()) if j["state"] != "done"]


def waiting():
    """What's in processed/, and when each file was written."""
    out = {}
    for f in os.scandir(PROCESSED):
        try:
            if f.is_file():
                out[f.name] = f.stat().st_mtime
        except OSError:  # CLU has just filed it
            pass
    return out


def fresh(it):
    """The files that came into processed/ for an issue since its post was taken: under its own name, or else, since a post calls
    its file what it likes, any with its number that isn't plainly another's some job is at."""
    n = num(it["n"])
    new = [f for f, at in waiting().items() if it["there"].get(f) != at and (n in numbers(f) if isinstance(n, float) else n in plain(f))]
    if own := [f for f in new if of_issue(n, it["series"], f)]:
        return own
    others = {(x["n"], x["series"]) for j in running() for x in j["items"]} if new else ()
    new = [f for f in new if not any(of_issue(*x, f) for x in others)]
    return [f for f in new if named(it["series"], f)] or new


def spoken_for():
    """The files in processed/ that are no strays: a job's, or a copy Ali has been asked about."""
    with LOCK:
        asked = {s[4] for p in open_questions().values() for x in p["parts"] for s in x["steps"] if s[0] == "clu-replace"}
    return asked | {f"{PROCESSED}/{f}" for j in running() for it in j["items"] if it["state"] in ("clu", "coming", "ready") for f in fresh(it)}


def lying(series, n):
    """A copy of an issue that waits in processed/ and is nobody's, or None."""
    mine = spoken_for() if (there := [f"{PROCESSED}/{f}" for f in sorted(waiting()) if f.lower().endswith(".cbz") and of_issue(n, series, f)]) else ()
    return next((p for p in there if p not in mine), None)


def kept(old):
    """His no to another copy of a file, or None."""
    with LOCK:
        return next((r for r in RULINGS if f"replace {old}" in r["keeps"]), None)


def barred(sid, n, old):
    """Why an issue isn't fetched, or None."""
    if any(it["sid"] == sid and it["n"] == n and it["state"] in ((*OPEN, "ready") if j["state"] == "fetching" else ("in", "swapped", "ready")) for j in running() for it in j["items"]):
        return ON_ITS_WAY  # or here, and its card to come
    with LOCK:
        if any(x["target"] == f"replace {old}" for p in open_questions().values() for x in p["parts"]):
            return "Ali has been asked about a copy of it"
    no = kept(old)
    return f"he said no to another copy on {pkt(no['at'])}: “{no['words']}”" if no else None


def give_way(sid, n):
    """A search of the tools' own (`missing`) leaves an issue to the copy the agent has found for it, unless it has one coming."""
    for j in running():
        for it in [it for it in j["items"] if j.get("quiet") and it["sid"] == sid and it["n"] == n and not it["old"] and it["state"] in ("next", "clu")]:
            if not any(d["status"] in ("downloading", "queued") for d in rows(it, call("GET", f"{CLU}/api/usenet/downloads")["downloads"])):
                with LOCK:
                    j["items"] = [x for x in j["items"] if x is not it]


def issue(sid, series, title, n, day, old, picks=(), **more):
    """An issue of a job. `picks`: the posts to take, best first, by title and size; a copy he has gives way to those alone,
    when there are any. `there`: what waited in processed/ before, which is none of its."""
    return {"sid": sid, "series": series, "title": title, "n": n, "year": (day.get("cover_date") or "")[:4] or None, "old": old, "state": "next",
            "picks": list(picks), "searched": bool(old and picks), "tried": {}, "there": waiting(), "his": False, **more}


def start(items, **about):
    """A new job. What he didn't ask for joins one like it that's still fetching: he hears of both in one post."""
    with LOCK:
        like = [j for j in running() if j["state"] == "fetching" and not any(j.get(k) for k in ("his", "name", "quiet"))]
        if like and not any(about.values()):
            like[0]["items"] += items
            for it in items:  # CLU searches a series of its own accord once a job
                like[0].get("clu", {}).pop(str(it["sid"]), None)
        else:
            JOBS["jobs"][secrets.token_hex(3)] = {"made": time.time(), "state": "fetching", "items": items, **about}
    keep_jobs()
    WAKE.set()


@verb("POST", "/comics/get", f"series_id (from find), [issues: [numbers]; else every one on sale that he lacks], [posts: {{number: [ids from search, best first]}}: yours, before CLU's choice; for one he lacks also the path of a .cbz waiting in /downloads/processed, whatever it's called], [wrong: what he has under that number is another comic, so the right one won't look like it: the number it really is if he has that one too, else true], [follow: false: these issues only; else CLU follows a new series from here on]; for an arc, arc (from comics/arcs) and which: [the series_ids he wants of it], or \"all\"; or your own: name, and series: [{{series_id, issues}}, …] in reading order (one may come several times): what he has of it stays as it is, and it gets a reading list in Komga, in order; [{HIS}] → fetched, checked and put in place while you talk: the next post when one fails, is damaged or lacks pages; an issue he lacks is filed, for one he has the copy goes in if it's proven better, else he's asked, with a picture. The card is posted by itself, where he asked or in the desk. Answers at once, with what it left out and why")
def comics_get(a):
    h, items, left, followed = heard(a) if a.get("message_id") else None, [], {}, []
    if a.get("arc"):
        a = of_arc(a, left)
    follow, takes, has = yes(a, "follow"), {}, {}
    days = {d["path"]: d for d in call("GET", f"{CLU}/api/skynet/issue-dates")}
    for sid, w in once_each(a.get("series") or [a]).items():
        was = "there"
        try:
            c = collection(sid)
        except Refused as e:
            if e.status != 404:  # 404: CLU has no folder for it yet
                raise
            try:
                if sid not in SERIES and w.get("called"):
                    comics_find({"q": w["called"]})
                comics_subscribe({"series_id": sid})
            except (Refused, OSError) as why:  # OSError: CLU keeps to Metron's limits, and that can take minutes
                if not w.get("called"):
                    raise
                left[w["called"]] = f"CLU can't take it in: {why}. Ask for the arc again and it comes too"  # the rest goes on
                continue
            c, was = collection(sid), "new"
        st, series, sale = c["issue_status"], clu_name(sid), on_sale(sid)
        found = {n: v["file_path"] for n, v in st.items() if v.get("file_path")}
        asked = [next((k for k in st if num(k) == num(n)), str(n)) for n in w.get("issues") or w.get("posts") or ()]
        if not sale and was == "there" and not (asked and all(n in found for n in asked)):  # it doesn't follow it, or nothing's out
            comics_follow({"series_id": sid, "follow": True})
            sale, was = on_sale(sid), "unfollowed" if found else "new"
        skipped = {n for n in c["manual_status"] if n not in found}
        lacks = [n for n in sale if n not in found and n not in skipped]
        if not asked and skipped:
            left[f"{series} {listed([{'n': n} for n in skipped])}"] = "skipped before; name them in `issues` to have them"
        born = (SERIES.get(sid) or {}).get("year_began")
        title = os.path.basename(os.path.dirname(next(iter(found.values())))) if found else f"{series} ({born})" if born else series
        picks, taken, wrong = {num(n): p for n, p in (w.get("posts") or {}).items()}, [], str(w.get("wrong") or "")
        really = next((n for n in found if wrong.lower() != "true" and num(n) == num(wrong)), None)
        takes[sid] = asked or [n for n in st if n in found or n in lacks]
        if a.get("name") and (his := [n for n in takes[sid] if n in found]):  # of an arc he gets what he lacks, and no better copies
            has[title] = listed([{"n": n} for n in his])
        for n in [n for n in asked or lacks if not (a.get("name") and n in found)]:
            old, his = found.get(n), his_word(h, series, [n])
            if his and old:
                with LOCK:
                    lift(h, {f"replace {old}"})
                    keep()
            if picks.get(num(n)):
                give_way(sid, n)
            here = next((inside(p) for p in picks.get(num(n)) or () if str(p).startswith("/")), None)
            if here and not (here.startswith(f"{PROCESSED}/") and here.lower().endswith(".cbz") and os.path.isfile(here) and here not in spoken_for()):
                raise Refused(400, f"#{n}: {here} is no .cbz in /downloads/processed that's nobody's (comics/downloads has those)")
            why = barred(sid, n, old) or (None if old or n in sale else "not on sale yet" if n in st else "CLU knows no such issue")
            here = None if why else here or lying(series, n)
            if old and here:
                why = f"another copy of it is here already, {here}: look at both (comics/look), then comics/replace with it, or comics/trash it"
            if why:
                left[f"{series} {n}"] = why
                if h and why == ON_ITS_WAY:
                    hasten(sid, n, h)
                continue
            taken.append(n)
            items.append(issue(sid, series, title, n, (days.get(old) if old else sale[n]) or {}, old, [mark(RESULTS[r]) for r in picks.get(num(n)) or () if r in RESULTS],
                               his=his, wrong=wrong.lower() not in ("", "false"), really=[really, found[really]] if really and found[really] != old else None, hurt=(JOBS["broken"].get(old) or {}).get("wrong"), **({"here": here} if here else {})))
        if back := [n for n in taken if n in skipped]:
            comics_skip({"series_id": sid, "issues": back, "undo": True})
        stays = was == "there" and bool(found) or (was != "unfollowed" if follow is None else follow)  # what he follows and has does, whatever he wants now
        if follow:
            JOBS["until"] = [s for s in JOBS["until"] if s != sid]
        if stays and not taken and was != "there":
            followed.append(title)
        elif not stays and sid not in JOBS["until"]:  # in it, CLU follows it for what he asked for before, and has to go on
            if not taken:
                comics_follow({"series_id": sid, "follow": False})
                continue
            if rest := [n for n in lacks if n not in taken]:  # which CLU would take along
                comics_skip({"series_id": sid, "issues": rest})
            JOBS["until"] = sorted({*JOBS["until"], sid})
    more = {**({"there already": has} if has else {}), **({"left out": left} if left else {})}
    if a.get("name") and (items or has):
        keep_order(a, takes)
    if not items and has:
        return {"getting": {}, **more, "list": attempt(shelve, a["name"]), "next": "nothing to get: what he has of it is on that reading list in Komga, in order"}
    if not items and followed:
        return {"getting": {}, **more, "follows": followed, "next": "nothing of it is on sale that he lacks: what comes out, CLU gets"}
    if not items:
        raise Refused(409, "nothing to get: " + ("; ".join(f"{k}: {v}" for k, v in left.items()) or "he lacks nothing of it that's on sale"))
    start(items, name=a.get("name"), at=h and h["at"], his=bool(h))
    coming = collections.defaultdict(list)
    for it in items:
        coming[it["title"]].append(it["n"])
    return {"getting": coming, **more, "next": "say what's coming; the rest comes by itself" if h else "no post of yours: he hears what came, or is asked, by itself"}


def hasten(sid, n, h):
    """What was on its way without him he now asks for: it doesn't wait for the day, and he hears of it where he asked."""
    for j in running():
        if not j.get("his") and any(it["sid"] == sid and it["n"] == n for it in j["items"]):
            j.update(his=True, at=h["at"], quiet=None, after=0)


def on_sale(sid):
    """A series' issues on sale, by number. CLU lists those only of a series it follows."""
    return {str(i["number"]): i for i in call("GET", f"{CLU}/api/wanted")["issues"] if i["series_id"] == sid}


def let_go():
    """CLU stops following a series he wanted only so much of, once that's in."""
    for sid in list(JOBS["until"]):
        if not comics_wanted({"series_id": sid}):
            comics_follow({"series_id": sid, "follow": False})


def mark(post):
    """A post by its title and size, as CLU's own list of downloads keeps it."""
    title, size = post if isinstance(post, list) else (post["title"], post.get("size"))
    return f"{title}|{size or 0}"


def work():
    """The jobs' own thread, for as long as comics-tools runs."""
    while True:
        try:
            tend()
        except Exception as e:  # noqa: BLE001 - whatever it was, the jobs go on
            print(f"jobs: {type(e).__name__}: {scrub(str(e))[:300]}", flush=True)
        BEAT[0] = time.time()
        WAKE.wait(TICK)
        WAKE.clear()


def tend():
    """A step of every job; each morning, the look over the library; and what's new, which wakes the agent."""
    for j in running():
        if j.get("after", 0) > time.time():
            continue
        try:
            fetch(j) if fetching(j) else finish(j)
            j.pop("waits", None)
        except Exception as e:  # noqa: BLE001 - CLU, Komga or Discord is away: the same step again in a minute
            j.update(after=time.time() + 60, waits=f"{type(e).__name__}: {scrub(str(e))[:200]}")
            print(f"jobs: {j['waits']}", flush=True)
        keep_jobs()
    if JOBS["looked"] < (time.time() - MORNING) // 86400 * 86400 + MORNING and JOBS.get("again", 0) < time.time():
        JOBS["again"] = time.time() + 600  # should it fail
        look_over()
        keep_jobs()
    for do in (landed, look_round, tell, ring):
        attempt(do)
    keep_changes()


def fetching(j):
    """Whether a job still waits for issues. What's here goes on without the ones that hang: those are a job of their own."""
    with LOCK:  # against `start`, which adds to one that does
        if j["state"] == "fetching":
            late, now = [it for it in j["items"] if it["state"] in OPEN], time.time()
            if j.get("late") != len(late):
                j.update(late=len(late), moved=now)
            if late and len(late) < len(j["items"]) and now - j["moved"] > HALT:
                JOBS["jobs"][secrets.token_hex(3)] = {**j, "items": late, "clu": dict(j.get("clu") or {})}
                j["items"], late = [it for it in j["items"] if it["state"] not in OPEN], []
            if not late:
                j["state"] = "settling"
        return j["state"] == "fetching"


def fetch(j):
    """A step of every issue that hasn't come: CLU fetches what he lacks, this what he has or the agent has picked."""
    taken, clus = {d["download_id"]: d for d in call("GET", f"{CLU}/api/usenet/downloads")["downloads"]}, collections.defaultdict(list)
    for it in [it for it in j["items"] if it["state"] in OPEN and it.get("after", 0) <= time.time()]:
        if it["state"] == "coming":
            trying([it], lambda it=it: arrive(it, taken))
        elif it["state"] == "next" and it.get("here"):
            trying([it], lambda it=it: take_in(it))
        elif it["state"] == "next" and (it["old"] or it["picks"]):
            trying([it], lambda it=it: seek(it))
        else:
            clus[it["sid"]].append(it)
    for sid, its in clus.items():
        trying(its, lambda sid=sid, its=its: clu_fetches(j, sid, its, taken))


def trying(its, do):
    """A step of some issues; one that fails waits, longer each time, and in the end is stuck."""
    try:
        do()
        for it in its:
            it.pop("fails", None)
    except Exception as e:  # noqa: BLE001 - whatever it was, the other issues go on
        print(f"jobs: {type(e).__name__}: {scrub(str(e))[:300]}", flush=True)
        for it in its:
            it["fails"] = it.get("fails", 0) + 1
            it["after"] = time.time() + min(30 * 2 ** it["fails"], 1800)
            if it["fails"] > 6:
                it.update(state="stuck", why=scrub(str(e))[:200])


def rows(it, taken):
    """CLU's own downloads of an issue, oldest first."""
    return [d for d in taken if num(d.get("issue")) == num(it["n"]) and plain(d.get("series")) == plain(it["series"])]


def post_of(it, taken):
    """The post an issue CLU has filed came from, when it knows."""
    return next((d["skynet_post"] for d in reversed(rows(it, taken)) if d["status"] == "complete" and d.get("skynet_post")), None)


def clu_fetches(j, sid, its, taken):
    """Issues he lacks: CLU's own search takes them, from Usenet with the next post when one fails, and files them. It goes on to
    GetComics only for what it finds no post of: so once all it took have failed, which it then leaves alone, it's asked again;
    and when it has been restarted, and has forgotten what it took."""
    now, at, known, taken = time.time(), j.setdefault("clu", {}), set(taken), list(taken.values())
    failed = lambda its: {d["download_id"] for it in its for d in rows(it, taken) if d["status"] == "failed"}  # noqa: E731
    c = at.get(str(sid))
    if not c or c.get("again"):
        try:
            c = at[str(sid)] = {"op": call("POST", f"{CLU}/api/series/{sid}/check-missing")["op_id"], "since": now, "busy": now, "dead": sorted(failed(its))}
        except Refused as e:
            if e.status != 409:  # 409: it's at that series already; once that's done
                raise
            return
    st = collection(sid)["issue_status"]
    for it in its:
        it["state"] = "clu"
        if path := (st.get(it["n"]) or {}).get("file_path"):
            it["post"] = post_of(it, taken)
            filed(it, path)
    if not (left := [it for it in its if it["state"] == "clu"]):
        return
    c["took"] = sorted({*c.get("took", ()), *(d["download_id"] for it in left for d in rows(it, taken))})
    busy = (call("GET", f"{CLU}/api/operation/{q(c['op'])}").get("operation") or {}).get("status") == "running" \
        or any(d["status"] in ("downloading", "queued") for it in left for d in rows(it, taken)) \
        or any(d.get("status") in ("queued", "in_progress", "retry_pending") for d in call("GET", f"{CLU}/download_status_all").values()) \
        or bool(os.listdir(TEMP))  # its search, SABnzbd, GetComics, or a file being unpacked
    if busy and now - c["since"] > PATIENCE:
        for it in left:
            it.update(state="stuck", why="CLU is still at it after six hours")
    elif busy:
        c["busy"] = now
    elif now - c["busy"] >= QUIET and not c.get("filed"):  # what came and wasn't taken for one it wants, once more
        comics_file({})
        c.update(filed=True, busy=now)
    elif now - c["busy"] >= QUIET and (failed(left) - {*c.get("dead", ())} or {*c["took"]} - known):
        c["again"] = True
    elif now - c["busy"] >= QUIET:
        for it in left:
            it.update(state="none", tried={d["download_id"]: why_failed(d) for d in rows(it, taken) if d["status"] == "failed"})


def why_failed(d):
    return "damaged" if "damaged" in (d.get("error") or "") else "failed"


def filed(it, path):
    """An issue CLU has filed is done when it's whole; else another copy is sought, and this one stays until that comes."""
    wrong = unsound(path)
    it.update(path=path, title=os.path.basename(os.path.dirname(path)), state="in")
    if wrong:
        if it.get("post"):
            JOBS["bad"][mark(it["post"])] = "damaged" if "damaged" in wrong else "short"
        it.update(old=path, hurt=wrong, filed=True, state="next", picks=[], searched=False)


def take_in(it):
    """A copy that lay in processed/ under a name CLU doesn't know the issue by gets one it does, and CLU files it as any other.
    Gone meanwhile, and the issue is fetched like the rest."""
    path, now = it["here"], time.time()
    if os.path.isfile(path):
        name, there = os.path.basename(path), waiting()
        there.pop(name, None)
        it.update(there=there, post=[name[:-4], os.path.getsize(path)], download="", since=now, down=now)
        new = f"{PROCESSED}/" + re.sub(r'[\\/*?"<>|#]+', " ", it["title"].replace(":", " -")) + f" #{HALF.sub('0.5', it['n'])}.cbz"
        if new != path:
            call("POST", f"{CLU}/rename", {"old": path, "new": new})
        it["state"] = "coming"
    del it["here"]
    if it["state"] == "coming":
        comics_file({})


def seek(it):
    """The next post of an issue, taken: the picks in their order, then what CLU finds right. With none left, that's its end."""
    known = {mark(p): p for p in list(RESULTS.values())}
    left = lambda: [m for m in it["picks"] if m not in JOBS["bad"] and m not in it["tried"]]  # noqa: E731
    if not it["searched"] and not left() or any(m not in known for m in left()):  # the second: forgotten in a restart
        r = comics_search({"series": it["series"], "issue": it["n"], "year": it["year"], "limit": 500})
        known = {mark(p): p for p in (RESULTS[x["id"]] for x in r["results"])}
        right = [] if it["searched"] else [m for m, p in known.items() if p.get("decision") == "ACCEPT" and m not in it["picks"]]
        if r["errors"] and not right and not any(m in known for m in it["picks"]):
            raise Refused(502, f"the search failed: {r['errors']}")
        it.update(picks=[m for m in it["picks"] if m in known] + right, searched=True)
    if not left():
        return it.update(state="none", tried={**{m: JOBS["bad"][m] for m in it["picks"] if m in JOBS["bad"]}, **it["tried"]})
    p = known[left()[0]]
    it.update(post=[p["title"], p.get("size") or 0], there=waiting(), since=time.time())
    it.update(download=grab({**p, "series": it["series"], "issue": it["n"]}), state="coming")


def arrive(it, taken):
    """A post on its way: downloaded, then unpacked and named by CLU, which files it if he lacks the issue."""
    now, d = time.time(), taken.get(it["download"])
    if d and d["status"] == "failed":
        return spoiled(it, why_failed(d))
    if d and not d["status"].startswith("complete"):
        it["percent"] = d.get("percent")
        return it.update(state="stuck", why="still downloading after six hours") if now - it["since"] > PATIENCE else None
    it.setdefault("down", now)  # or CLU has restarted and forgotten it: what SABnzbd had finished still comes
    if not it["old"]:
        if path := (collection(it["sid"])["issue_status"].get(it["n"]) or {}).get("file_path"):
            return filed(it, path)
    elif new := [f"{PROCESSED}/{f}" for f in fresh(it) if f.lower().endswith(".cbz") and now - waiting().get(f, now) >= SETTLED]:
        return weigh(it, max(new, key=os.path.getsize))
    if now - it["down"] > LOST:
        if not it["old"] and (strays := fresh(it)):
            return it.update(state="stuck", why=f"it's in processed/ as {strays[0]}, which CLU doesn't take for this issue")
        spoiled(it, "failed" if d else None)


def spoiled(it, why, new=None):
    """That post was no good: its file goes to CLU's trash, and the next one is up. What was wrong with it stays known; one that
    only wouldn't download may be tried again another day. With no `why`, CLU lost it: the same one again."""
    if why:
        it["tried"][mark(it["post"])] = why
        if why != "failed":
            JOBS["bad"][mark(it["post"])] = why
    if new:
        step(["clu-file", new])
    for k in ("down", "download", "percent"):
        it.pop(k, None)
    it["state"] = "next"


def weigh(it, new):
    """A copy that came for an issue he has, against his. Proven better, it goes in by itself: it's whole, every page of his is
    in it but a scanner's credits, in colour if his are, and his wasn't whole, or its pages are sharper, or he asked for it. The
    same again, or another comic: no good. Anything else is his to say. When his is the wrong comic the new one can't look like
    it, and goes in when he said so, or when all of his is in another issue he has."""
    old, bad = it["old"], unsound(new)
    if bad:
        return spoiled(it, "damaged" if "damaged" in bad else "short", new)
    c = against(old, new)
    if it.get("wrong"):
        if c and c["share"] >= 0.5:  # that very comic again
            return spoiled(it, "wrong", new)
        second = against(old, it["really"][1]) if it.get("really") else None
        it["really"] = it["really"] if second and not second["lost"] else None
        return it.update(state="ready", new=new, hurt=None, proven=it["his"] or bool(it["really"]))
    hurt = it.get("hurt") or unsound(old)
    if not c:  # his doesn't open at all: nothing to lose
        c = {"share": 1, "lost": [], "won": [], "wider": 1, "twin": False, "other": None}
    if hurt and c["share"] < 0.5:
        return spoiled(it, "wrong", new)
    if c["twin"] and not c["other"] and not hurt and not c["won"] and c["wider"] < SHARPER:
        return spoiled(it, "same", new)
    better = not c["lost"] and not c["other"] and (c["wider"] >= SHARPER or c["wider"] >= 0.9 and it["his"] or bool(hurt) and c["wider"] >= 0.5)
    it.update(state="ready", new=new, hurt=hurt, proven=better, beside={"alike": c["share"] >= 0.5, "lost": len(c["lost"]), "won": len(c["won"]), "wider": c["wider"], "other": c["other"]})


def against(old, new):
    """Two comics side by side (eyes.compare); None when the old one doesn't open."""
    try:
        with LOOKING:
            return eyes.compare(old, new)
    except zipfile.BadZipFile:
        return None


def finish(j):
    """Every issue has come or won't: the copies go in or are asked about, Komga is told, and what came of it is put by for him to
    hear. What he didn't ask for waits for the day."""
    if asleep() and not j.get("his") and not vain(j):
        return j.update(after=time.time() + 600)
    if j["state"] == "settling":
        settle(j)
        for folder, sid in {os.path.dirname(it["path"]): it["sid"] for it in j["items"] if it["state"] in ("in", "swapped")}.items():
            if not os.path.exists(f"{folder}/folder.png"):
                attempt(comics_cover, {"series_id": sid})
        attempt(let_go)
        if any(it["state"] == "in" for it in j["items"]):  # a swap has had it done
            look_again()
        j.update(state="shelving", since=time.time())
    came = [it for it in j["items"] if it["state"] in ("in", "swapped")]
    if came and time.time() - j["since"] < 300:  # Komga is still reading: five minutes at most
        there = {b["url"] for b in komga_comics()}
        if any(KOMGA_CLU + it["path"].removeprefix("/data/") not in there for it in came):
            return
    if came:
        attempt(comics_dates, {})
    if j.get("name"):
        j["list"] = attempt(shelve, j["name"])
    text, cards = outcome(j)
    if text:
        say(j.get("at") or E["COMICS_DESK"], text, cards, his=bool(j.get("his")))
    for it in j["items"]:
        if it["state"] == "swapped":
            JOBS["broken"].pop(it["old"], None)
        elif it.get("hurt"):  # looked for again in a week; he knows
            JOBS["broken"].setdefault(it["old"], {"wrong": it["hurt"], "since": time.time()}).update(told=True, sought=time.time())
    j.update(state="done", ended=time.time(), told=text)
    for title in dict.fromkeys(it["title"] for it in j["items"]):
        if new := [it for it in j["items"] if it["title"] == title and (it["state"] == "in" or it.get("filed"))]:
            note("came", title, [it["n"] for it in new], [it["path"] for it in new if it.get("path")])


def attempt(do, *a):
    """A step nothing waits for: when it fails, the rest goes on, and the next look does it."""
    try:
        return do(*a)
    except Exception as e:  # noqa: BLE001 - whatever it was
        print(f"jobs: {do.__name__}: {scrub(str(e))[:300]}", flush=True)


def settle(j):
    """What's proven goes in; the rest is a question, with both copies on a picture."""
    ready = [it for it in j["items"] if it["state"] == "ready"]
    for it in [it for it in ready if kept(it["old"])]:  # he has said no meanwhile
        step(["clu-file", it["new"]])
        it["state"] = "kept"
    ready = [it for it in ready if it["state"] == "ready"]
    for sid, proven in dict.fromkeys((it["sid"], it["proven"]) for it in ready):
        its = [it for it in ready if (it["sid"], it["proven"]) == (sid, proven)]
        names = [its[0]["series"], *comics_aliases({"series_id": sid})["aliases"]]  # as CLU finds a copy
        for path in {f"{PROCESSED}/{f}" for it in its for f in waiting() if any(of_issue(it["n"], name, f) for name in names)} - {it["new"] for it in ready}:
            step(["clu-file", path])  # an older copy of the same issue, which CLU could take for this one
        try:
            r = swap(sid, [{"issue": it["n"], "path": it["new"]} for it in its], {}, proven)
        except Refused as e:  # a file has changed meanwhile
            for it in its:
                it.update(state="stuck", why=str(e)[:200])
            continue
        done = {d["part"]: d["result"] for d in r.get("done") or []}
        for it in its:
            result = done.get(it["n"])
            if result is None:
                it["state"] = "asked"
            elif isinstance(result, dict) and "error" in result:
                it.update(state="stuck", why=str(result["error"])[:200])
            else:
                it.update(state="swapped", path=it["old"])
        if asked := [it for it in its if it["state"] == "asked"]:
            attempt(ask, j, asked, r.get("can be undone") is False)  # else GET /desk has it as not asked yet, and the agent asks


def ask(j, its, final):
    """A question about copies that aren't plainly better, with a card for each that shows it beside his. No page numbers in it: his
    yes is to the numbers in the post it answers."""
    name = f"**{its[0]['title']}**"

    def but(it):
        if it.get("wrong"):
            return "What you have under that number looks like another comic"
        b = it["beside"]
        if not b["alike"]:
            return "It's laid out unlike yours"
        if b["other"]:
            return f"It's {b['other']}, yours isn't"
        if b["lost"]:
            return f"{count(b['lost']).capitalize()} of your pages {'is' if b['lost'] == 1 else 'are'}n't in it"
        if b["wider"] < 0.9:
            return "Its pages are smaller than yours"
        return "It has every page of yours" + (f" and {count(b['won'])} more" if b["won"] else "")
    cards = [{"label": "Your call", "title": f"{its[0]['title']} {listed([it])}", "path": it["old"], "with": it["new"]} for it in its[:4] if not closed(it["old"]) and not closed(it["new"])]
    if len(its) == 1 and its[0].get("wrong"):
        text = f"What you have as {name} {listed(its)} looks like another comic. I found the right one{quality(its)}. Do you want it in its place, or keep yours?"
    elif len(its) == 1:
        text = f"I found another copy of {name} {listed(its)}{quality(its)}. {but(its[0])}. Do you want it, or keep yours?"
    else:
        text = f"I found other copies of {name}:\n" + "".join(f"- {listed([it])}{quality([it])}. {but(it)}.\n" for it in its) + "Do you want them, or keep yours?"
    post(j.get("at") or E["COMICS_DESK"], text + (" Yours would be gone for good: that's more than I can keep." if final else ""), cards)


def listed(its):
    """Issues in words: "13 to 15 and ½"."""
    ns = [num(it["n"]) for it in its]
    return eyes.together(eyes.runs(int(n) for n in ns if isinstance(n, float) and n == int(n)) + ["½" if n == 0.5 else it["n"] for n, it in zip(ns, its) if not isinstance(n, float) or n != int(n)])


def quality(its):
    """", digital" or ", a print scan", when the posts say so of all of them."""
    kinds = {"digital" if re.search(r"digital|webrip|web-dl", title, re.I) else "scan" if re.search(r"c2c|\bscan", title, re.I) else "" for title in ((it.get("post") or [""])[0] for it in its)}
    return "" if len(kinds) > 1 or kinds == {""} else (", all" * (len(its) > 1) or ",") + (" digital" if kinds == {"digital"} else " print scans" if len(its) > 1 else " a print scan")


BAD = {"damaged": "was damaged", "short": "lacked pages too", "failed": "wouldn't download", "wrong": "was another comic", "same": "was the same as yours"}


def outcome(j):
    """What a finished job has to say, "" when it's nothing worth hearing, and a card for each series of which something came; an arc is
    one card."""
    paragraphs, files, cards, quiet, arc, lacking, late = [], [], [], j.get("quiet"), j.get("name"), [], []
    for sid in dict.fromkeys(it["sid"] for it in j["items"]):
        its, said = [it for it in j["items"] if it["sid"] == sid], []
        be = lambda some, one="is", more="are": one if len(some) == 1 else more  # noqa: E731
        came = [it for it in its if it["state"] == "in" or it.get("filed")]
        of = lambda state, test=lambda it: True, its=its, came=came: [it for it in its if it not in came and it["state"] == state and test(it)]  # noqa: E731
        if came and not arc:
            said.append(f"{listed(came)} {be(came)} in{quality(came)}.")
        for it in [it for it in came if it["state"] in ("none", "stuck")]:
            said.append(f"The only copy of {listed([it])} I could get {ails(it['hurt'])}. I'll look for a whole one every week.")
        if mended := of("swapped", lambda it: it["hurt"]):
            said.append(f"{listed(mended)} {be(mended)} complete again." + (went(list(mended[0]["tried"].values())) if len(mended) == 1 else ""))
        for it in of("swapped", lambda it: it.get("wrong")):
            said.append(f"{listed([it])} was {'a second copy of ' + listed([{'n': it['really'][0]}]) if it.get('really') else 'another comic'}. The right one is in{quality([it])}.")
        if better := of("swapped", lambda it: not it["hurt"] and not it.get("wrong")):
            sharper = all(it["beside"]["wider"] >= SHARPER for it in better)
            said.append(f"{listed(better)}: {be(better, 'a ', '')}{'sharper' if sharper else 'new'} {be(better, 'copy is', 'copies are')} in{quality(better)}.")
        if lacked := of("none", lambda it: not it["old"]) if not quiet else []:
            lacking.append(f"{its[0]['title']} {listed(lacked)}")
            said += [f"{listed(lacked)} {be(lacked)} nowhere to be found right now. I'll keep looking."] * (not arc)
        for it in of("none", lambda it: it.get("hurt")) if not quiet else ():
            said.append(f"{listed([it])}: I can't get you a whole copy right now, {nowhere(list(it['tried'].values()))}. I'll look again every week and tell you when there's one.")
        if astray := of("none", lambda it: it.get("wrong")):
            said.append(f"{listed(astray)}: what you have {be(astray, 'is another comic', 'are other comics')}, and I can't find the right {be(astray, 'one', 'ones')} right now.")
        if same := of("none", lambda it: it["old"] and not it.get("hurt") and not it.get("wrong")) if j.get("his") else []:
            said.append(f"{listed(same)}: I found nothing better than what you have.")
        if stuck := of("stuck") if not quiet else []:
            late.append(f"{its[0]['title']} {listed(stuck)}")
            said += [f"{listed(stuck)} {be(stuck)} taking longer than {be(stuck, 'it', 'they')} should. I'm on it."] * (not arc)
        got = [it["path"] for it in its if it["state"] == "swapped" or it in came]
        files += got
        if said:
            paragraphs.append(f"**{its[0]['title']}** {' '.join(said)}")
        if got and not arc:
            cards.append({"label": "New on your shelf" if came else "Whole again" if mended else "A better copy", "files": got, "foot": quality([it for it in its if it.get("path") in got]).strip(", ")})
    if arc:
        at = lambda sid, n: (sid, num(n))  # noqa: E731
        ours = {at(*i) for i in JOBS["arcs"].get(arc, {}).get("issues", ())} | {at(it["sid"], it["n"]) for it in j["items"]}  # of every order of it
        here = len(ours & {*filed_comics(), *(at(it["sid"], it["n"]) for it in j["items"] if it.get("path") in files)})
        whole = here == len(ours)
        paragraphs = [f"**{arc}** is in{f', all {here} issues' if here > 1 else ''}." if whole else f"**{arc}**: {here or 'none'} of the {len(ours)} issues {'is' if here < 2 else 'are'} in.",
                      *([f"Nowhere to be found right now: {'; '.join(lacking)}. I'll keep looking."] if lacking else []),
                      *([f"Taking longer than it should: {'; '.join(late)}. I'm on it."] if late else []),
                      *(f"- {p}" for p in paragraphs)]
        if files:
            at = j.get("list")
            cards = [{"label": "New on your shelf", "title": arc, "files": files, "done": None if whole else (here, len(ours)), "url": at, "button": "Read it in order",
                      "line": at and "In reading order" + ("" if whole else ", and what's still to come joins it there")}]
    return "\n".join(paragraphs), cards[:10]


def went(tried):
    """How the copies before it went."""
    if len(tried) == 1:
        return f" The first copy I got {BAD[tried[0]]}, the second is whole."
    return f" The first {count(len(tried))} copies I got were no good, the next one is whole." if tried else ""


def nowhere(tried):
    if len(tried) == 1:
        return f"the only other one posted {BAD[tried[0]].replace('was ', 'is ').replace('lacked', 'lacks')}"
    return f"the {count(len(tried))} others posted are no good either" if tried else "nobody has posted another one"


def look_over():
    """The morning's look: a comic that isn't whole is told once, and another copy sought: now, then every week without a word
    until there is one. What he said no to stays as it is."""
    found, there = unwhole_comics()
    if not there:  # Unraid is away
        return
    attempt(let_go)
    now, known, days = time.time(), JOBS["broken"], {d["path"]: d for d in call("GET", f"{CLU}/api/skynet/issue-dates")}
    for path in [p for p, k in known.items() if k["wrong"] != found.get(p)]:  # whole again, gone, or broken some other way
        del known[path]
    news, mend = [], {True: [], False: []}
    for path, wrong in sorted(found.items()):
        k, day = known.setdefault(path, {"wrong": wrong, "since": now, "sought": 0}), days.get(path)
        n = day and str(day["number"])
        why = barred(day["series_id"], n, path) if day else "CLU doesn't know which issue it is"
        title = os.path.basename(os.path.dirname(path))
        if not why and k["sought"] < now - WEEK + 3600 and len(mend[True]) + len(mend[False]) < 20:
            k["sought"] = now
            mend[bool(k.get("told"))].append(issue(day["series_id"], clu_name(day["series_id"]), title, n, day, path, hurt=wrong))
        if not k.get("told") and not (why or "").startswith("he said no"):
            name = f"**{title}** {listed([{'n': n}])}" if day else f"**{os.path.basename(path)[:-4]}**"
            news.append((k, f"{name} {ails(wrong)}", k["sought"] == now or why == ON_ITS_WAY))
    for quiet, items in mend.items():
        if items:
            start(items, quiet=quiet)
    if news:
        more = f"\n…and {len(news) - 10} more" if len(news) > 10 else ""
        text = f"{news[0][1]}. " if len(news) == 1 else "These comics aren't whole:\n" + "\n".join(f"- {s}" for _, s, _ in news[:10]) + more + "\n"
        say(E["COMICS_DESK"], (text + (f"I'm getting {'another copy' if len(news) == 1 else 'other copies'}." if any(m for _, _, m in news) else "")).rstrip())
        for k, _, _ in news:
            k["told"] = True
    JOBS["looked"] = now


@verb("GET", "/comics/jobs", "→ what comics/get is fetching and how each issue stands, and what ended in the last week and how (`told`: what came of it, as he was to hear it). `stuck` is yours to sort out")
def comics_jobs(a):
    def stands(it):
        words = {"next": "looking for a post", "clu": "CLU is searching and downloading", "coming": "downloaded, being unpacked" if it.get("down") else f"downloading, {it.get('percent') or 0}%",
                 "ready": "here, waiting for the others", "in": "in the library", "swapped": "in, in place of the old copy", "asked": "here; Ali has been asked", "kept": "he said no to another copy",
                 "none": "no good post", "stuck": f"stuck: {it.get('why')}"}
        return {"is": words[it["state"]], **({"post": it["post"][0]} if it.get("post") else {}), **({"tried": [BAD[x] for x in it["tried"].values()]} if it["tried"] else {})}
    return [{"since": pkt(j["made"]), "ended": pkt(j["ended"]) if j.get("ended") else None, "asked by": "Ali" if j.get("his") else "you, or by itself",
             **({"arc": j["name"]} if j.get("name") else {}), **({"waits": j["waits"]} if j.get("waits") else {}), "issues": {f"{it['title']} {it['n']}": stands(it) for it in j["items"]}, "told": j.get("told")}
            for j in sorted(list(JOBS["jobs"].values()), key=lambda j: -j["made"])]


# --- what changed: the look that wakes the agent --------------------------------------------------------------

CHANGES_AT, BELL = "/state/changes.json", "/wake/cronjob.toml"  # BELL: the schedule OpenAB reads each minute (../config.toml)
SOFT = 1600  # a comic whose pages are narrower is worth a sharper copy
ISSUE = range(15, 101)  # how many pages an issue has: a preview has fewer, a collected edition more (ours: 15 to 60)
MANGA = "/manga/mangarr"  # mangarr's library, as it's mounted here
NOWHERE = ("missing", "failed")  # the kinds he's reminded of on Sundays, for as long as they can't be had
WAKES = 12  # times a day the agent is woken, at most: a fault of ours or a loop of its own can't use up Ali's plan
VAIN = 5  # rings, over eleven hours, that nobody came for: the agent can't be woken
MISSED = "never reached you"
FAILED = re.compile("⚠\ufe0f?+(?! _Session expired)")  # how OpenAB begins its post for a turn that failed; that one is an answer
# By kind of news: since when each thing is so (`seen`), what the agent has yet to see to (`due`), what of that it has been given
# (`given`), what it has seen to, when and how often (`heard`), when the kind is next looked for (`at`), and what couldn't be,
# since when and why (`blind`); what's been looked for and is `nowhere`. Besides: every file of the library, with its size; the
# posts made here, which answer nobody, and the messages of his an emoji has answered (`signed`); the manga chapters the agent has
# asked for, by series, and the thread Ali asked in; what he's to hear, put by for the agent to tell him (`tell`), and by day
# chapters that came and `lines`, on their way there; when a missing issue was last sought; the posts a comic with small pages has
# been offered; of each manga's chapters, by their numbers in mangarr, how far it's in the official translation (`stage`; "sent":
# the publisher's copy was sent for); when the agent last came for its news, how often it was rung since, when it may be again,
# and when it was in the last day.
CHANGES = {"seen": {}, "due": {}, "given": {}, "heard": {}, "at": {}, "blind": {}, "nowhere": {}, "files": {}, "posts": [], "signed": [], "going": {}, "tell": {}, "cards": {}, "lines": [],
           "sought": {}, "offered": {}, "official": {}, "came": 0, "rings": 0, "next": 0, "rung": []}
NEWS = {}


def news(kind, every, ripe=0, again=(), now=False):
    """A kind of news for the agent, by a function that answers {what a thing is known by: what to tell of it}: how often it's
    asked; how long a thing must have been so; when it's told again while it still is so (without: once, whatever comes of it);
    whether it can't wait for the day."""
    def add(fn):
        NEWS[kind] = (fn, every, ripe, again, now)
        return fn
    return add


@news("unanswered", 120, ripe=1800, again=(6 * HOUR, DAY), now=True)
def unanswered():
    """What Ali said, wherever he may, that got no answer: a restart took it, or the model was out. What never reached the agent
    at all (MISSED) doesn't wait to be ripe: words it hasn't looked at while it had nothing to do, and a reaction in a channel
    itself, which OpenAB passes over."""
    out = {}
    with LOCK:
        asked = {i for p in open_questions().values() for i in p["messages"]}
    for at, last in places().items():
        if at == E.get("COMICS_BACK") or last is not None and last < time.time() - 2 * DAY:
            continue
        page = [m for m in chat(f"{q(at)}/messages?limit=50") if when(m["id"]) > time.time() - 2 * DAY]
        words = open_words(page)
        begun = when(words[-1]["id"]) if words else 0
        missed = HEARD.get(at, 0) < begun and when(words[0]["id"]) < time.time() - THOUGHT and not at_work() \
            and not any(m["author"]["id"] == me() and FAILED.match(m["content"]) and when(m["id"]) > begun for m in page)
        for m in words:
            out[m["id"]] = {"message_id": m["id"], "thread_id": at, "at": pkt(when(m["id"])), "says": m["content"][:300], **({MISSED: True} if missed else {})}
        for m in page:
            signs = [TONES.sub("", x["emoji"].get("name") or "") for x in m.get("reactions") or [] if x.get("count", 0) > bool(x.get("me"))]
            if m["id"] in asked and (signs := [s for s in signs if s in SIGNS]):
                out[f"{m['id']} {signs[0]}"] = {"message_id": m["id"], "thread_id": at, "his reaction": signs[0], "to": m["content"][:300], **({MISSED: True} if at in channels() else {})}
    return out


@news("tell", 60, now=True)
def to_tell():
    """What he's to hear, for the agent to tell him. What he didn't ask for waits for ten minutes without more of it, to be told together."""
    some, now = dict(CHANGES["tell"]), time.time()
    fresh = any(not t["his"] and now - t["since"] < 600 for t in some.values())
    return {k: {"tell": k, "what": t["text"], "in": next((f"the desk in #{name}" for name, at in desks().items() if at == t["at"]), "where he asked"), **({"he asked for it": True} if t["his"] else {}),
                **({"card" + "s" * (len(t["news"]) > 1): t["news"]} if t["news"] else {})} for k, t in some.items() if not t["let"] and (t["his"] or not fresh)}


def latest():
    """Every issue of the last week's jobs, as the latest one has left it."""
    return {(it["sid"], it["n"]): it for j in sorted(list(JOBS["jobs"].values()), key=lambda j: j["made"]) for it in j["items"]}


@news("stuck", 600, again=(DAY, WEEK))
def stuck():
    """A job's comics that got nowhere. When Ali asked for them, he has been told it's being seen to."""
    return {f"{sid} {n}": {"series": it["title"], "series_id": sid, "issue": n, "why": it.get("why")} for (sid, n), it in latest().items() if it["state"] == "stuck"}


@news("missing", HOUR, ripe=2 * DAY, again=(WEEK, 30 * DAY))
def missing():
    """Issues on sale that he lacks. For a week they're sought here every six hours, beside CLU's own search each night; what
    hasn't come in two days is the agent's to find. A series some job is at is left alone, since CLU searches for all it lacks
    at once; so is what got stuck, which is the agent's; and all of it while one is open in CLU's editor (`unpacked`), which
    looks missing."""
    out, items, now, since = {}, [], time.time(), CHANGES["seen"].get("missing") or {}
    busy, was, still = {it["sid"] for j in running() for it in j["items"]}, latest(), not comics_unpacked({})
    for i in comics_wanted({}):
        sid, n = i["series_id"], str(i["number"])
        key = f"{sid} {n}"
        out[key] = {"series": i["series_name"], "series_id": sid, "issue": n, "cover year": (i.get("cover_date") or "")[:4]}
        if still and sid not in busy and (was.get((sid, n)) or {}).get("state") != "stuck" and now - since.get(key, now) < WEEK and now - CHANGES["sought"].get(key, 0) >= 6 * HOUR:
            CHANGES["sought"][key] = now
            items.append(issue(sid, i["series_name"], i["series_name"], n, i, None))
    if items:
        start(items, quiet=True)
    CHANGES["sought"] = {k: t for k, t in CHANGES["sought"].items() if k in out}
    return out


@news("arcs", HOUR)
def arcs():
    """None of the agent's: what has come since of an arc goes on its reading list, in its place."""
    for name in [name for name, arc in JOBS["arcs"].items() if len(arc["in"]) < len(arc["issues"])]:
        shelve(name)
    return {}


@news("strays", HOUR, ripe=HOUR, again=(DAY, WEEK))
def strays():
    """What lies in processed/ and is nobody's, once CLU has been told to file it if it wants it."""
    mine = {os.path.basename(p) for p in spoken_for()}
    out = {f: {"path": f"{PROCESSED}/{f}"} for f, at in waiting().items() if f not in mine and time.time() - at > 600}  # younger: CLU is at it
    if out.keys() - (CHANGES["seen"].get("strays") or {}).keys():
        comics_file({})
    return out


@news("unpacked", HOUR, again=(DAY, WEEK))
def unpacked():
    """An issue CLU's editor left unpacked goes back as it was once nobody has touched it for a day, and he's told. One that
    won't is the agent's."""
    out = {}
    for u in [u for u in comics_unpacked({}) if u["idle_hours"] >= IDLE]:
        folder = os.path.dirname(u["issue"])
        try:
            comics_put_back({"path": u["path"]})
        except Refused as e:
            out[u["path"]] = {"path": u["path"], "why": str(e)[:200]}
            continue
        look_again()
        CHANGES["lines"].append(f"**{os.path.basename(folder)}** {listed([{'n': nth(u['issue'])}])} was left open in CLU's editor, so I've put it back as it was."
                                + (" What you had changed in it is in CLU's trash." if u["edited"] else ""))
    return out


def there(root):
    """The comics or the chapters under a folder, one that CLU's editor has unpacked (`unpacked`) too, and each one's file."""
    def away(e):
        raise e
    out = {}
    for d, _, files in os.walk(root, onerror=away):
        for f in files:
            if f.lower().endswith((".cbz", ".zip")):
                try:
                    out[os.path.join(d, f[:-4] + ".cbz")] = os.stat(os.path.join(d, f))
                except FileNotFoundError:  # gone since
                    pass
    return out


def nth(path):
    """The issue or the chapter a file of the library is, by its name."""
    name = os.path.basename(path)[:-4]
    n = num(name.rsplit("#", 1)[1] if "#" in name and not path.startswith("/manga/") else (re.findall(r"\d+(?:\.\d+)?", name) or [name])[-1])
    return number(n) if isinstance(n, float) else name


def newcomers():
    """What has come to the library since the last look, comics and chapters apart, and all that's known now. A file that only has
    another name or folder is no newcomer, nor is a chapter fetched again; a folder that's being written to waits for the next
    look, so that what comes together is told together."""
    known, new = CHANGES["files"], {}
    for root in ("/data/", "/manga/"):
        now, had = there(root), {p: size for p, size in known.items() if p.startswith(root)}
        if had and not now:
            raise OSError(f"nothing in {root}: Unraid is away")
        gone = {p: size for p, size in had.items() if p not in now}
        sizes, places = set(gone.values()), {(os.path.dirname(p), nth(p)) for p in gone}
        late = {p: s for p, s in now.items() if had and p not in had}  # at the first look, none
        busy = {os.path.dirname(p) for p, s in late.items() if time.time() - s.st_ctime < 120}
        young = {p for p in late if os.path.dirname(p) in busy}
        new[root] = sorted((p for p, s in late.items() if p not in young and s.st_size not in sizes and (os.path.dirname(p), nth(p)) not in places), key=eyes.natural)
        known = {**{p: size for p, size in known.items() if root != "/data/" or p not in gone}, **{p: s.st_size for p, s in now.items() if p not in young}}
    return new["/data/"], new["/manga/"], known


def as_filed(path, d):
    """Whether a comic is the issue it's filed as, as far as a rule can tell: it wears the cover Metron has for that issue, and
    has as many pages as an issue has. One that doesn't may be right all the same (an issue can have several covers)."""
    worn, pages = eyes.wears(path, call("GET", d["image"], timeout=20, raw="bytes"))
    return worn and pages in ISSUE


@news("comics", HOUR)
def arrivals():
    """The comics that came since the last look and may not be what they're filed as (`as_filed`), for the agent to see, once
    their job has ended and he's to hear of them. One that CLU brought by itself is tested as a job's is, by a job of its own; he
    hears of the chapters mangarr brought too (`landed`)."""
    comics, chapters, known = newcomers()
    out, items, busy = {}, [], {it["sid"] for j in running() for it in j["items"]}
    brought = {it.get("path") for j in list(JOBS["jobs"].values()) for it in j["items"]}
    days = {d["path"]: d for d in call("GET", f"{CLU}/api/skynet/issue-dates")} if comics else {}
    taken, metron = call("GET", f"{CLU}/api/usenet/downloads")["downloads"] if comics else [], True
    for p in comics:
        d, folder = days.get(p), os.path.dirname(p)
        if d and d["series_id"] in busy or not d and p not in brought and time.time() - os.stat(p).st_ctime < 2 * HOUR:
            del known[p]  # a job is at its series, or CLU has yet to list it: the next look's
        elif d and p not in brought:  # CLU found it by itself
            del known[p]
            items.append(it := issue(d["series_id"], clu_name(d["series_id"]), "", str(d["number"]), d, None))
            it["post"] = post_of(it, taken)
            filed(it, p)
        else:
            right = attempt(as_filed, p, d) if metron and d and d.get("image") else False
            metron = metron and right is not None  # it's away: the rest are the agent's
            if not right:
                out[p] = {"series": os.path.basename(folder), "folder": folder, "issue": nth(p), "told": p in brought}
    if items:
        start(items)
    asked = {g["folder"] for g in CHANGES["going"].values()}
    for p in chapters:
        folder = os.path.dirname(p)
        if folder in asked:  # the agent's, whose news it is once all of it is in (`downloads`)
            del known[p]
        elif unsound(p):
            CHANGES["at"]["broken"] = 0
        elif p not in (c := CHANGES["cards"].setdefault(folder, {"paths": [], "since": time.time()}))["paths"]:
            c["paths"].append(p)
    if known.keys() & chapters:
        look_again()
    CHANGES["files"] = known
    return out


@news("downloads", HOUR, now=True)
def downloads():
    """The manga chapters the agent asked for, once mangarr is done with a series'; looked at every minute till then. What failed
    isn't urgent (`ring`): trying it again would fail again."""
    out, came = {}, False
    for sid, g in list(CHANGES["going"].items()):
        ended = attempt(brought, sid, g)
        if ended is None:
            continue
        with LOCK:
            if CHANGES["going"].get(sid) is not g:  # more of it was asked for just now
                continue
            del CHANGES["going"][sid]
        came = came or bool(ended)
        if ended and not (g.get("quiet") and not ended.keys() & {"failed", "not whole"}):
            out[f"{sid} {g['since']:.0f}"] = ended
    if CHANGES["going"]:
        CHANGES["at"]["downloads"] = time.time() + 60
    if came:
        look_again()  # for the card's link, and its wiki; and a file that has changed can't be read before
    return out


def brought(sid, g):
    """What came of the chapters asked for of a series; None while mangarr is at them, and {} when the series has gone."""
    try:
        chapters = chapters_of(sid)
    except Refused as e:
        if e.status != 404:
            raise
        return {}
    ns = g["numbers"] or {}
    mine = [c for c in chapters if (number(c["numberSort"]) in ns if ns else wanted(c))]
    if not g["sought"]:  # just added: mangarr reads its sites' lists first
        s = manga_of(sid)
        if not s["addOptions"].get("pending"):
            # what comes from one site isn't followed any more: from here on all of it goes by number
            ns = g["numbers"] = {**dict.fromkeys(number(c["numberSort"]) for c in mine), **ns}
            ns.update(ask_for(s, [c for c in mine if not ns[number(c["numberSort"])]]))
            g["sought"] = True
        return None
    left = [c for c in mine if busy(c)]
    if len(left) != g.get("left"):
        g.update(left=len(left), moved=time.time())
    if left and time.time() - g["moved"] < 3 * HOUR:  # by then its site is down, which mangarr waits for without an end
        return None
    came = [c for c in mine if c.get("file") and ns.get(number(c["numberSort"])) in (None, c["file"]["sourceName"]) and (c["file"].get("releaseId") or 0) not in g.get("were", ())]
    wrong = [c for c in mine if c not in came]
    if wrong and not left and not g.get("ended"):  # mangarr can call a download done a moment before its file is there
        g["ended"] = True
        return None
    paths = {f"{g['folder']}/{c['file']['relativePath']}" for c in came}
    lost = {"no site lists it": [{"n": n} for n in ns if n not in {number(c["numberSort"]) for c in mine}] if ns or mine else [{"n": "all of it"}]}
    ruled = given_up(sid) if any(c.get("file") for c in wrong) else {}
    for c in wrong:
        lost.setdefault(why_not(c, ns.get(number(c["numberSort"])), ruled), []).append({"n": number(c["numberSort"])})
    broken = {p: w for p in sorted(paths, key=eyes.natural) if os.path.exists(p) and (w := attempt(unsound, p, False))}
    words = {}
    for n, c in ((number(c["numberSort"]), c) for c in came):
        words.setdefault((g.get("quiet") or {}).get(n, "swapped") if f"{g['folder']}/{c['file']['relativePath']}" in CHANGES["files"] else "came", []).append(n)
    for what, some in words.items():
        note(what, os.path.basename(g["folder"]), some)
    CHANGES["files"].update({p: os.path.getsize(p) for p in paths if os.path.exists(p)})  # whose card is the agent's
    return {"series": g["series"], "series_id": sid, "folder": g["folder"], **({"sent for by itself": "the official translation"} if g.get("quiet") else {}), "got": f"{len(came)} of {len(ns or mine)}", **({"chapters that came": said(came)} if came else {}),
            **({"failed": why} if (why := [{"chapters": listed(its), "why": w} for w, its in lost.items() if its]) else {}),
            **({"not whole": {os.path.basename(p): ails(w) for p, w in broken.items()}} if broken else {}), **({"asked in": g["asked in"]} if g["asked in"] else {})}


def begun(a, s, numbers, were=(), sought=True, quiet=None, **more):
    """The chapters the agent has asked for of a series, each with the one site it's to come from, if any (`numbers`; None: all the
    series is to have), as they `were`, and the thread Ali asked in, if he did: `downloads` looks after them, and has them searched
    for first when they aren't yet (`sought`). `quiet`: it didn't ask, and hears only of what fails; by number, what the ledger is
    to call each."""
    sid = str(s["id"])
    with LOCK:
        was = CHANGES["going"].get(sid)
        told = [d.get("asked in") for d in (CHANGES["due"].get("downloads") or {}).values() if d["series_id"] == sid]  # else it's more of what the agent is at
        CHANGES["going"][sid] = {"series": s["title"], "folder": f"{MANGA}/{s['path']}", "since": time.time(), "sought": sought and (not was or was["sought"]),
                                 "numbers": None if numbers is None or was and was["numbers"] is None else {**(was["numbers"] if was else {}), **numbers},
                                 "were": [*(was or {}).get("were", ()), *(c["file"]["releaseId"] for c in were if (c.get("file") or {}).get("releaseId"))], "quiet": quiet,
                                 "asked in": str(a["thread_id"]) if a.get("thread_id") else was["asked in"] if was else next(filter(None, told), None)}
        CHANGES["at"]["downloads"] = 0
    return {"series_id": s["id"], "series": s["title"], **more, "next": "you're woken when it has ended: its card waits till then"}


@news("failed", HOUR, ripe=DAY, again=(3 * DAY, WEEK))
def failed_chapters():
    """The chapters mangarr is to have and can't get. It gives one up once each of its sites has failed it, so after six hours it's
    to try them all again; what hasn't come in a day is the agent's to find."""
    lacks, out, long_ago = {}, {}, time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() - 6 * HOUR))
    for c in mangarr("GET", "wanted/missing?pageSize=500")["items"]:
        if str(c["seriesId"]) not in CHANGES["going"]:
            lacks.setdefault(c["seriesId"], {})[c["id"]] = c["seriesTitle"]
    for sid, its in lacks.items():
        there = [c for c in chapters_of(sid) if c["id"] in its]
        if again := [c for c in there if (c.get("job") or {}).get("status") == "failed" and c["job"]["updatedAt"] < long_ago]:
            attempt(search, sid, again)
        out.update({f"{sid} {c['number']}": {"series": its[c["id"]], "series_id": sid, "chapter": c["number"], "why": why_not(c)} for c in there})
    return out


@news("gaps", DAY, ripe=2 * DAY, again=(WEEK, 30 * DAY))
def gaps():
    """The chapters none of a manga's sites has, though they have later ones, from the first he's to have. One that's there in
    parts is no gap."""
    out = {}
    for s in mangarr("GET", "series"):
        chapters = chapters_of(s["id"]) if s["monitorNew"] == "all" else []
        there, his = {int(c["numberSort"]) for c in chapters}, [int(c["numberSort"]) for c in chapters if wanted(c) or c.get("file")]
        out.update({f"{s['id']} {n}": {"series": s["title"], "series_id": s["id"], "chapter": str(n)} for n in range(min(his), max(there)) if n not in there} if his else {})
    return out


@news("broken", DAY, again=(WEEK,))
def broken():
    """The manga's chapters that aren't whole. The comics have the morning's look."""
    return {p: {"folder": os.path.dirname(p), "chapter": nth(p), "wrong": ails(w)} for p, w in unwhole("/manga")[0].items()}


@news("unlinked", DAY, ripe=DAY, again=(180 * DAY,))  # for some there's nothing to link, and it's long before there is
def unlinked():
    """The manga without the links their chapters' titles and dates come from."""
    return {r["komga_id"]: {"series": r["name"], "komga_id": r["komga_id"], "lacks": [k for k in ("wiki", "chapters") if not r[k]]}
            for r in library_shelf({"library": "Manga"}) if not (r["wiki"] and r["chapters"])}


@news("finished", HOUR)
def finished():
    """The series Ali has read all there is of."""
    return {s["id"]: {"series": s["name"], "books": s["books"]} for s in library_reading({})["series"] if s["books"] and s["read"] == s["books"]}


@news("official", DAY)
def official():
    """No news to tell but of what fails (`downloads`). A chapter that's still the fans' gives way to the publisher's own copy once a
    site of its series has that, and any that isn't in full size to the book's pages, once Weeb Central has those. What Weeb Central
    has by the first look may be there from elsewhere on purpose, and stays. One lot a day of a series: the rest is for the next."""
    wrong, series, early = None, [str(s["id"]) for s in mangarr("GET", "series")], {p["id"] for name, p in profiles().items() if PUBLISHER in PROFILES.get(name, (0, ()))[1]}
    for sid in [sid for sid in series if sid not in CHANGES["going"]]:
        try:
            s, has = manga_of(sid), [c for c in chapters_of(sid) if c.get("file")]
            link, there = in_official(s, has)
            full, was = {str(c["id"]) for c in there}, dict(CHANGES["official"].get(sid, {}))
            # not seen before; or the publisher's by now, sent for or by mangarr's own doing, of what it follows
            seen = {str(c["id"]): stage(s, c, full) for c in has if str(c["id"]) not in was or was[str(c["id"])] in (False, "sent") and published_by(c["file"])}
            with LOCK:
                known = CHANGES["official"].setdefault(sid, {})
                known.update(seen)
            if turned := [c for c in has if was.get(str(c["id"])) is False and str(c["id"]) in seen]:
                note("official", os.path.basename(s["path"]), [number(c["numberSort"]) for c in turned])
            lots = [(link, [c for c in there if known[str(c["id"])] is not True], True)]
            for x in s["sources"] if s["profileId"] in early else ():
                lots.append((x, [c for c in has if known[str(c["id"])] is False and any(r["seriesSourceId"] == x["id"] and published_by(r) and not r["removed"] and not r["blocklisted"] for r in c["releases"])], "sent"))
            if lot := next((lot for lot in lots if lot[1]), None):
                at, its, state = lot
                take_from(s, at, its, again=state is True)
                begun({}, s, {number(c["numberSort"]): at["sourceName"] for c in its}, its, quiet={number(c["numberSort"]): "the book's pages" if published_by(c["file"]) else "official" for c in its})
                with LOCK:
                    known.update({str(c["id"]): state for c in its})
        except Exception as e:  # noqa: BLE001 - whatever it was: the others all the same
            wrong = e
    CHANGES["official"] = {sid: known for sid, known in CHANGES["official"].items() if sid in series}
    if wrong:
        raise wrong
    return {}


@news("sharper", WEEK)
def sharper():
    """No news to tell: a comic with small pages gets a better copy once one is posted, and each post is tried once."""
    items = []
    for d in call("GET", f"{CLU}/api/skynet/issue-dates"):
        p, sid, n = d["path"], d["series_id"], str(d["number"])
        if len(items) == 10 or not 0 < (attempt(width, p) or 0) < SOFT or barred(sid, n, p):
            continue
        series, offered = clu_name(sid), CHANGES["offered"].setdefault(p, [])
        r = comics_search({"series": series, "issue": n, "year": (d.get("cover_date") or "")[:4] or None, "limit": 100})["results"]
        new = [m for x in r if x["decision"] == "ACCEPT" and re.search("digital", x["title"], re.I) and (m := mark(RESULTS[x["id"]])) not in offered]
        if new:
            offered += new
            items.append(issue(sid, series, os.path.basename(os.path.dirname(p)), n, d, p, new))
    if items:
        start(items, quiet=True)
    return {}


def width(path):
    """How wide a comic's pages are, going by three of them; a double page counts by its height."""
    with zipfile.ZipFile(path) as z:
        pages, sizes = eyes.pages(z), []
        for i in {len(pages) // 4, len(pages) // 2, len(pages) * 3 // 4} & set(range(len(pages))):
            with z.open(pages[i]) as f:
                sizes.append(min(dims(f.read(262144)) or (0, 0)))
    return sorted(sizes)[len(sizes) // 2] if sizes else 0


def ongoing():
    """The manga whose new chapters mangarr is to fetch."""
    return [s for s in mangarr("GET", "series") if s["monitorNew"] == "all" and s["status"] == "ongoing"]


@news("quiet", DAY)
def quiet():
    """The series he follows that have had nothing new for three times as long as is usual for them, with nothing known to be
    coming: on a break, over, or going on where our sites don't see it. Told once, until something has come again."""
    out, comics, rows = {}, {}, {}
    for i in call("GET", f"{CLU}/api/wanted")["issues"]:  # all that's on sale of the series CLU follows
        comics.setdefault(i["series_id"], []).append(i)
    for sid, its in comics.items():
        if len(collection(sid)["issue_status"]) == len(its):  # else more is announced
            rows[str(sid)] = "a comic", its[0]["series_name"], {i.get("store_date"): str(i["number"]) for i in its}
    for s in ongoing():
        rows[f"m{s['id']}"] = "a manga", s["title"], {(c.get("releaseDate") or "")[:10]: number(c["numberSort"]) for c in chapters_of(s["id"])}
    for sid, (what, name, on) in rows.items():
        days = [datetime.date.fromisoformat(d) for d in sorted(filter(None, on))[-11:]]
        apart = sorted((b - a).days for a, b in zip(days, days[1:]))
        if len(apart) < 3 or (silent := (datetime.date.fromtimestamp(time.time()) - days[-1]).days) <= max(21, 3 * (usual := apart[len(apart) // 2])):
            continue
        last = on[days[-1].isoformat()]
        out[f"{sid} {last}"] = {"series": name, "series_id": sid.lstrip("m"), "is": what, "last one": f"{last}, {silent} days ago", "usually": f"every {usual} days"}
    return out


@news("deaf", HOUR, ripe=2 * DAY, again=(WEEK, 30 * DAY))
def deaf():
    """What's up, but finds nothing new any more: CLU's nightly work switched off, a manga none of whose sites answers."""
    jobs = {"get-sync-schedule": "comics that come out", "get-getcomics-schedule": "comics he lacks, at night"}
    out = {path: {"no longer looks for": what, "why": "it's switched off in CLU"} for path, what in jobs.items() if call("GET", f"{CLU}/api/{path}")["next_run"] == "Not scheduled"}
    for s in ongoing():
        at = manga_of(s["id"])["sources"]
        if all(x["consecutiveFailures"] for x in at):
            out[f"m{s['id']}"] = {"no longer looks for": f"new chapters of {s['title']}", "series_id": str(s["id"]), "why": "; ".join(f"{x['sourceName']}: {(x.get('lastError') or 'no answer')[:120]}" for x in at) or "it has no site"}
    return out


@news("week", HOUR)
def week():
    """For his digest, on Sundays from eleven: what the last seven days brought, and what waits for him. With neither, there's
    none, whatever is still nowhere."""
    t, out = time.gmtime(time.time() + 5 * HOUR), {}
    if t.tm_wday != 6 or t.tm_hour < 11:
        return {}
    files = {}
    for x in [x for x in noted(time.time() - WEEK) if not x["what"].startswith("book ")]:
        out.setdefault(x["what"], {}).setdefault(x["series"], {}).update(dict.fromkeys(x["issues"]))
        files.setdefault(x["series"], []).extend(x.get("files", ()))
    out = {what: {series: listed([{"n": n} for n in sorted(ns, key=eyes.natural)]) or "all of it" for series, ns in of.items()} for what, of in out.items()}
    with LOCK:
        if asked := [f"{p['about']} {listed([{'n': x['name']} for x in p['parts'] if x['name']])}: {p['what']}" for p in open_questions().values()]:
            out["waits for his answer"] = asked
    if not out:
        return {}
    if unread := {s["name"]: s["books"] - s["read"] for s in library_reading({})["series"] if s["read"] < s["books"]}:
        out["still to read of what he has begun"] = unread
    nowhere = {}
    for what in (x for its in CHANGES["nowhere"].values() for x in its):
        nowhere.setdefault(what["series"], []).append({"n": what.get("issue") or what["chapter"]})
    if nowhere:
        out["looked for, and nowhere yet"] = {series: listed(ns) for series, ns in nowhere.items()}
    if there := [f for f in itertools.chain(*itertools.zip_longest(*files.values())) if f and os.path.isfile(f)]:  # one of each series first
        out["card"] = {"label": "Your week", "files": there}
    return {time.strftime("%Y-%m-%d", t): out}


@news("blind", HOUR, ripe=6 * HOUR, again=(DAY, WEEK))  # the last: what the others couldn't see
def blind():
    return {k: {"can't look for": k, "since": pkt(b["since"]), "why": b["why"]} for k, b in CHANGES["blind"].items()}


def look_round():
    """Each kind of news in its own time; an app that's away keeps none of the others from it."""
    for kind, (fn, every, *_) in NEWS.items():
        now = time.time()
        if CHANGES["at"].get(kind, 0) > now:
            continue
        CHANGES["at"][kind] = now + every
        try:
            found = fn()
        except Exception as e:  # noqa: BLE001 - whatever it was: again in a while
            CHANGES["at"][kind] = now + min(every, HOUR / 2)
            CHANGES["blind"].setdefault(kind, {"since": now})["why"] = f"{type(e).__name__}: {scrub(str(e))[:200]}"
            print(f"news: {kind}: {CHANGES['blind'][kind]['why']}", flush=True)
            continue
        CHANGES["blind"].pop(kind, None)
        heed(kind, found)


def heed(kind, found):
    """What of a kind the agent has yet to see to. What stands at the first look ever is no news, but for what Ali said or is to hear."""
    _, _, ripe, again, _ = NEWS[kind]
    with LOCK:
        now, first = time.time(), kind not in CHANGES["seen"]
        seen, due, heard = (CHANGES[k].setdefault(kind, {}) for k in ("seen", "due", "heard"))
        if first and kind not in ("unanswered", "tell"):
            heard.update({k: [now, 1] for k in found})
        if again:  # what's over isn't news any more; what happens once is, until it's seen to
            for k in [k for k in seen if k not in found]:
                del seen[k]
                over(kind, k)
        for k, what in found.items():
            since, (last, times) = seen.setdefault(k, now) if again else now - ripe, heard.get(k, (0, 0))
            if now - since >= (0 if MISSED in what else ripe) and (not times or again and now - last >= again[min(times, len(again)) - 1]):
                due[k] = what
        if kind in NOWHERE:
            CHANGES["nowhere"][kind] = [what for k, what in found.items() if now - seen[k] >= ripe]


def ring():
    """Wakes the agent when there's something it has yet to see to, and never else: one minute of schedule, in the file OpenAB
    reads every minute. At once for what can't wait, else by day and three hours after the last time. It comes for its news
    (`changes`) and says when it's done (`seen_to`), or it's rung again, later each time."""
    with LOCK:
        now, due = time.time(), {k: d for k, d in CHANGES["due"].items() if d and k in NEWS}
        CHANGES["rung"] = [t for t in CHANGES["rung"] if t > now - DAY]
        if not due:
            if CHANGES["rings"]:  # over before the agent came
                write(BELL, "")
            return CHANGES.update(rings=0, next=0)
        pressing = any(NEWS[k][4] and not what.get("failed") for k, d in due.items() for what in d.values())
        if now < CHANGES["next"] or len(CHANGES["rung"]) >= WAKES or not pressing and (asleep() or now - CHANGES["came"] < 3 * HOUR):
            return
        t = time.gmtime(now + 120 + 5 * HOUR)  # the next minute may be read already
        write(BELL, f'[[jobs]]\nschedule = "{t.tm_min} {t.tm_hour} {t.tm_mday} {t.tm_mon} *"\ntimezone = "Asia/Karachi"\nchannel = "{E["COMICS_CHANNEL"]}"\n'
                    f'thread_id = "{E["COMICS_BACK"]}"\nsender_name = "comics-tools"\nmessage = "Something changed (AGENTS.md → What changed)."\n')
        CHANGES.update(rings=CHANGES["rings"] + 1, next=now + min(900 * 4 ** CHANGES["rings"], 6 * HOUR), rung=[*CHANGES["rung"], now])
        if CHANGES["rings"] == VAIN:  # who else would tell him?
            CHANGES["lines"].append("Something in the library needs me, and for half a day I haven't been able to see to it. Most likely ChatGPT is down, is used up for now, or has signed me out.")


@verb("GET", "/changes", "→ what's new for you to see to, by kind (comics skill → What changed). It stays so until you've said it's done")
def changes(a):
    now, out, before = time.time(), {}, False
    with LOCK:
        for kind, due in CHANGES["due"].items():
            given, some, heard = CHANGES["given"].get(kind, []), list(due.items())[:200], CHANGES["heard"].get(kind, {})
            if some:
                out[kind] = alike([{**what, **({"seen to before": pkt(heard[k][0]).rsplit(" ", 1)[0]} if k in heard else {})} for k, what in some])
            for k, _ in some:
                if k in given:  # the second time is the last, whatever comes of it
                    before = True
                    hear(kind, k)
                else:
                    CHANGES["given"].setdefault(kind, []).append(k)
        if CHANGES["rings"] >= VAIN:
            out["you were away"] = "he was told that you couldn't be reached, and waited: say that you're back"
        CHANGES.update(came=now, rings=0, next=now + HOUR)
        write(BELL, "")
    keep_changes()
    if before:
        out["note"] = "you had some of this before, and never said it was done: look first at what you did about it (GET /desk)"
    return out or {"nothing": "all is as it was"}


@verb("POST", "/changes", "→ all of that is seen to. Else you're woken for it once more")
def seen_to(a):
    with LOCK:
        done = [hear(kind, k) for kind, given in CHANGES["given"].items() for k in list(given)]
        CHANGES["next"] = 0
    keep_changes()
    return {"done": len(done)}


def hear(kind, k):
    """The agent has seen to one thing; the caller holds LOCK."""
    heard = CHANGES["heard"].setdefault(kind, {})
    heard[k] = [time.time(), heard.get(k, (0, 0))[1] + 1]
    if kind == "tell" and k in CHANGES["tell"]:  # it has let that lie
        CHANGES["tell"][k]["let"] = True
    over(kind, k)


def over(kind, k):
    """A thing isn't news any more; the caller holds LOCK."""
    CHANGES["due"].get(kind, {}).pop(k, None)
    CHANGES["given"][kind] = [g for g in CHANGES["given"].get(kind, []) if g != k]


def alike(news):
    """What's the same of several issues or chapters, said once: `issues`: "1 to 3 and 5"."""
    out = {}
    for what in news:
        rest = {k: v for k, v in what.items() if k not in ("issue", "chapter")}
        out.setdefault(json.dumps(rest, sort_keys=True), (rest, []))[1].extend((k, what[k]) for k in ("issue", "chapter") if k in what)
    return [{**rest, **({ns[0][0] + "s": listed(sorted(({"n": n} for _, n in ns), key=lambda it: eyes.natural(it["n"])))} if ns else {})} for rest, ns in out.values()]


def landed():
    """What came or was put right by itself, by day, put by to be told: `lines`, and the chapters mangarr brought, once Komga has read
    them."""
    if asleep():
        return
    while CHANGES["lines"]:
        say(E["COMICS_DESK"], CHANGES["lines"].pop(0), now=CHANGES["rings"] >= VAIN)
    for folder, c in list(CHANGES["cards"].items()):
        home = on_shelf(folder)
        read = {b["url"]: b["metadata"]["number"] for b in komga_books("seriesId", home["id"])} if home else {}
        ns = [read.get(as_komga(p)) for p in c["paths"]]
        if None in ns and time.time() - c["since"] < HOUR:  # Komga is still at it
            continue
        ns = [n or nth(p) for n, p in zip(ns, c["paths"])]
        name = (home["metadata"].get("title") or home["name"]) if home else os.path.basename(folder)
        say(E["COMICS_DESK"], f"**{name}** chapter{'s' * (len(ns) > 1)} {listed([{'n': n} for n in ns])} {'is' if len(ns) == 1 else 'are'} in.", [{"label": "New on your shelf", "files": c["paths"]}])
        del CHANGES["cards"][folder]
        note("came", name, ns, c["paths"])


def tell():
    """What the agent hasn't told him within the hour, or has let lie, as it stands: a post for each place, and by day what he didn't
    ask for. Cards that can't be made for a day are left out."""
    now = time.time()
    late = {k: t for k, t in CHANGES["tell"].items() if (t["let"] or now - t["since"] > HOUR) and (t["his"] or not asleep())}
    for at in dict.fromkeys(t["at"] for t in late.values()) if not at_work() else ():
        with LOCK:
            some = {k: CHANGES["tell"].pop(k) for k, t in late.items() if t["at"] == at and k in CHANGES["tell"]}
        try:
            cards = [c for t in some.values() for c in t["cards"]][:10]
            post(at, "\n".join(t["text"] for t in some.values()), cards if now - min(t["since"] for t in some.values()) < DAY else ())
        except BaseException:
            with LOCK:
                CHANGES["tell"].update(some)
            raise
        with LOCK:
            for k in some:
                over("tell", k)
        keep_changes()


def keep_changes():
    with LOCK:
        for heard in CHANGES["heard"].values():
            for k in [k for k, (at, _) in heard.items() if at < time.time() - 400 * DAY]:
                del heard[k]
        write(CHANGES_AT, CHANGES)


@verb("GET", "/", "→ this list")
def help_(a):
    return [f"{m} {p} — {doc}" for (m, p), (fn, doc) in VERBS.items()]


def from_agent(ip):
    """The agent's container, by its name on `backend`; or this container (its health check). It also
    listens on clu_backend, door-mangarr and edge, whose other containers get nothing."""
    try:
        return ip == "127.0.0.1" or ip in {x[4][0] for x in socket.getaddrinfo("comics-agent", None)}
    except OSError:
        return False


class Handler(http.server.BaseHTTPRequestHandler):
    def answer(self, method):
        url = urllib.parse.urlsplit(self.path)
        a = dict(urllib.parse.parse_qsl(url.query))
        status, body, called = 200, None, url.path != "/healthz" and self.client_address[0] != "127.0.0.1"
        with LOCK:
            CALLS["now"] += called
        try:
            if not from_agent(self.client_address[0]):
                raise Refused(403, "the comics agent's only")
            if url.path == "/healthz":
                if time.time() - min(BEAT) > HOUR:
                    raise Refused(503, "the jobs' thread hangs")
                if not os.access(os.path.dirname(BELL), os.W_OK):
                    raise Refused(503, "can't write the prompt that wakes the agent")
                body = {"ok": True}
            else:
                fn = VERBS.get((method, url.path), (None,))[0]
                if not fn:
                    raise Refused(404, "not a verb: GET / lists them")
                n = int(self.headers.get("Content-Length") or 0)
                if n > 1_000_000:
                    raise Refused(413, "too big")
                a.update(json.loads(self.rfile.read(n) or b"{}") if n else {})
                body = fn(a)
        except Refused as e:
            status, body = e.status, {"error": str(e)}
        except Exception as e:  # noqa: BLE001 - the agent reads the reason
            status, body = 500, {"error": f"{type(e).__name__}: {e}"}
        finally:
            with LOCK:
                CALLS.update(now=CALLS["now"] - called, last=time.time() if called else CALLS["last"])
        data = body if isinstance(body, bytes) else scrub(json.dumps(body, ensure_ascii=False, default=str)).encode()
        self.send_response(status)
        self.send_header("Content-Type", "image/jpeg" if isinstance(body, bytes) else "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self.answer("GET")

    def do_POST(self):
        self.answer("POST")

    def log_message(self, fmt, *args):  # one line per call, no query values; none for the health check
        if self.path == "/healthz":
            return
        print(f"{self.command} {urllib.parse.urlsplit(self.path).path} {args[1] if len(args) > 1 else ''}", flush=True)
