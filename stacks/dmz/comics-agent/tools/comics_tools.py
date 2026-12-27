"""comics-tools (ADR-0017): the comics agent's hands, and its ears.

A fixed list of verbs over CLU, SABnzbd, Komga, Uchiyomi and the desk, for the agent in `comics-agent`,
which reaches this on the stack's `backend` and holds no key: every key is here. `GET /` lists the verbs;
anything else is refused. Grabs are capped at 360 an hour. A file of the library is replaced or removed
on Ali's word alone: the agent reads what he meant, and this reads his words back from Discord, checks
that he asked for it or was asked about it by name, and does that much. Answers carry no URL (an
indexer's NZB link holds its API key) and no key. Python's standard library only.
"""
import collections
import concurrent.futures
import http.server
import json
import os
import re
import secrets
import socket
import struct
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import zipfile

E = os.environ
CLU, SAB = "http://clu:5577", "http://sabnzbd:8080"
KOMGA, UCHIYOMI = "https://komga.aliammar.net", "https://uchiyomi.aliammar.net"  # through caddy-apps on edge
DISCORD = "https://discord.com/api/v10"
AUTH = {
    KOMGA: {"X-API-Key": E.get("KOMGA_API_KEY", "")},
    UCHIYOMI: {"Authorization": "Bearer " + E.get("UCHIYOMI_TOKEN", "")},
    DISCORD: {"Authorization": "Bot " + E.get("DISCORD_BOT_TOKEN", ""), "User-Agent": "DiscordBot (https://github.com/aliammar03/skynet, 1)"},
}
GRABS_PER_HOUR = 360
LOCK, SWAPS = threading.Lock(), threading.Lock()
SERIES, RESULTS, QUESTIONS, RULINGS, SPENT, GRABS, ME = {}, {}, {}, [], set(), collections.deque(), {}
URLS = re.compile(r"\b(?:https?|nntps?)://[^\s\"'<>]+")
IMAGES = (".jpg", ".jpeg", ".png", ".gif", ".webp", ".avif", ".jxl")


class Refused(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def call(method, url, body=None, timeout=120, raw=False):
    base = next((b for b in AUTH if url.startswith(b)), None)
    headers = {"User-Agent": "comics-tools/1.0 (a home library)", **AUTH.get(base, {})}
    if body is not None:  # Uchiyomi refuses a JSON content type without a body
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, None if body is None else json.dumps(body).encode(), headers, method=method)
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
    keys = [E.get(k) for k in ("KOMGA_API_KEY", "UCHIYOMI_TOKEN", "DISCORD_BOT_TOKEN")]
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


@verb("POST", "/comics/check", "series_id → CLU searches and grabs that series' missing issues (op_id; see /comics/op)")
def comics_check(a):
    return call("POST", f"{CLU}/api/series/{int(need(a, 'series_id')[0])}/check-missing")


@verb("GET", "/comics/op", "id (op_id) → a CLU operation's progress; null when it has finished")
def comics_op(a):
    return call("GET", f"{CLU}/api/operation/{q(need(a, 'id')[0])}").get("operation")


@verb("POST", "/comics/skip", "series_id, issues: [numbers], [undo] → CLU skips those issues (off the wanted list: an arc's edges), or wants them again")
def comics_skip(a):
    sid, issues = int(need(a, "series_id")[0]), [str(n) for n in need(a, "issues")[0]]
    if a.get("undo"):
        return call("DELETE", f"{CLU}/api/series/{sid}/bulk-manual-status", {"issue_numbers": issues})
    return call("POST", f"{CLU}/api/series/{sid}/bulk-manual-status", {"issue_numbers": issues, "status": "skipped", "notes": "outside an arc (comics agent)"})


@verb("POST", "/comics/follow", "series_id, follow: true|false → whether CLU's nightly search looks for the series' new and missing issues")
def comics_follow(a):
    sid, follow = int(need(a, "series_id")[0]), a.get("follow")
    if follow not in (True, False, "true", "false"):
        raise Refused(400, "follow: true or false")
    return call("POST", f"{CLU}/api/series/{sid}/monitored", {"enabled": follow in (True, "true")})


def collection(sid):
    return call("GET", f"{CLU}/api/series/{sid}/check-collection")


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


@verb("POST", "/comics/search", "series, issue, [year (cover year)], [volume], [limit 25] → Usenet posts, scored by CLU (ids)")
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


@verb("POST", "/comics/grab", "result (an id from search) → SABnzbd downloads it for CLU, which files it if wanted")
def comics_grab(a):
    x = RESULTS.get(need(a, "result")[0])
    if not x:
        raise Refused(404, "no such result; search again")
    with LOCK:
        now = time.time()
        while GRABS and GRABS[0] < now - 3600:
            GRABS.popleft()
        if len(GRABS) >= GRABS_PER_HOUR:
            raise Refused(429, f"{GRABS_PER_HOUR} grabs in the last hour; wait")
        GRABS.append(now)
    name = re.sub(r"[/\\#]", " ", f"{x['series']} {x['issue']}").strip() + ".cbz"
    return call("POST", f"{CLU}/api/usenet/grab", {"nzb_url": x["nzb_url"], "filename": name, "series": x["series"], "issue": x["issue"]})


@verb("GET", "/comics/downloads", "→ CLU's latest Usenet downloads (each with the post it took), and the files waiting in processed/ to be filed")
def comics_downloads(a):
    d = call("GET", f"{CLU}/api/usenet/downloads")["downloads"][-int(a.get("limit") or 30):]
    keys = ("filename", "series", "issue", "status", "stage", "percent", "error")
    # skynet_post: the post's title and size, kept by our fix `failover` in CLU; the release a report names.
    return {"downloads": [{**{k: x.get(k) for k in keys}, "post": (x.get("skynet_post") or [None])[0]} for x in d],
            "processed": sorted(os.listdir("/downloads/processed")), "temp": sorted(os.listdir("/downloads/temp"))}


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


KOMGA_CLU = "/books/Comics/clu/"  # CLU's library (/data here) as Komga sees it


@verb("POST", "/comics/dates", "→ each filed issue's release date in Komga set to the day it went on sale (Metron's, through CLU) and locked; an issue Metron has no such day for keeps its cover month, and a date already locked (set before, or by hand) stays")
def comics_dates(a):
    days = {d["path"]: d["store_date"] for d in call("GET", f"{CLU}/api/skynet/issue-dates") if d.get("store_date")}
    lib = next(x["id"] for x in call("GET", f"{KOMGA}/api/v1/libraries") if x["name"] == "Comics")
    books = call("POST", f"{KOMGA}/api/v1/books/list?unpaged=true", {"condition": {"libraryId": {"operator": "is", "value": lib}}})["content"]
    out = collections.Counter()
    for b in books:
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


@verb("GET", "/comics/inspect", "path (a file from series or downloads, or a chapter in manga/status' folder) → format, pages, page sizes, ComicInfo")
def comics_inspect(a):
    path = inside(need(a, "path")[0])
    out = {"path": path, "mb": round(os.path.getsize(path) / 1e6, 1)}
    with open(path, "rb") as f:
        magic = f.read(4)
    if magic[:2] != b"PK":
        return {**out, "format": "rar" if magic == b"Rar!" else magic.hex(), "note": "not a CBZ; CLU converts CBR to CBZ when it files"}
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
    return {**out, "format": "zip", "pages": len(pages), "page_sizes": sizes, "other_files": [n for n in names if n not in pages][:10],
            "comicinfo": ci}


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


@verb("POST", "/comics/unpacked", f"path (from GET) → the issue back as it was (CLU renames it back to .cbz), the unpacked pages, edits and all, in CLU's trash; only one untouched for {IDLE} hours. Then /rescan with deep")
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


HIS = "message_id + thread_id (from the sender context, when Ali asked for it himself)"


@verb("POST", "/comics/trash", f"paths: [strays in /downloads/processed] → CLU's trash now; series_id + issues: [numbers] | paths: [library files], [{HIS}] → done, if he asked for it; else a question for him (/answer). An issue goes back on the wanted list")
def comics_trash(a):
    parts, about, files, strays = [], [], [], []
    for path in a.get("paths") or []:
        real = inside(path)
        if real.startswith("/downloads/processed/"):  # a stray CLU won't file: nobody's asked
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
    rule(h, f"{series_of(path)} {issue or ''}".strip(), [f"replace {path}"])
    return {"back": path, "the other copy": "in CLU's trash" if there else None, "rescan": look_again()}


def damaged(path):
    """What's wrong with an archive: the first file in it whose checksum fails, or why it can't be read; else None."""
    try:
        with zipfile.ZipFile(path) as z:
            return z.testzip()
    except (zipfile.BadZipFile, OSError) as e:
        return str(e)


def brief(path):
    """A copy in a few words, for the proposal: its pages, their usual size, its weight."""
    if damaged(path):
        return f"a damaged file, {round(os.path.getsize(path) / 1e6, 1)} MB"
    i = comics_inspect({"path": path})
    px = sorted(filter(None, (i.get("page_sizes") or {}).values()))
    w, h = px[len(px) // 2] if px else ("?", "?")
    return f"{i.get('pages', '?')} pages of {w}×{h}, {i['mb']} MB"


@verb("POST", "/comics/replace", f"series_id, swaps: [{{issue, path (a better copy waiting in /downloads/processed)}}], [{HIS}] → done, if he asked for it; else a question for him (/answer). The swap: the new file in the old one's place, tagged, the old one in CLU's trash, the issue never missing, Komga told")
def comics_replace(a):
    sid, swaps = need(a, "series_id", "swaps")
    st, series, parts, olds = collection(int(sid))["issue_status"], clu_name(sid), [], []
    for s in swaps:
        n, new = str(need(s, "issue")[0]), inside(need(s, "path")[0])
        old = (st.get(n) or {}).get("file_path")
        if not old:
            raise Refused(404, f"#{n} has no file in the library: POST /comics/file files the copy")
        if not (new.startswith("/downloads/processed/") and new.lower().endswith(".cbz") and os.path.isfile(new)):
            raise Refused(400, f"#{n}: path must be a .cbz waiting in /downloads/processed")
        if damaged(new):
            raise Refused(409, f"#{n}: the new copy is damaged ({damaged(new)}): grab another post")
        olds.append(old)
        parts.append({"name": n, "said": f"{brief(old)} → {brief(new)}", "steps": [["clu-replace", series, n, old, new]], "target": f"replace {old}"})
    final = too_much(olds)
    return propose(a, series, "a better copy in place of yours" + (", the old ones gone for good: more than CLU's trash holds" if final else ""), parts, final)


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

STATE = "/state/desk.json"  # in a folder of comics-tools' own, which the agent can't reach
WEEK = 7 * 86400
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
    "uchiyomi-unfollow": lambda sid: call("POST", f"{UCHIYOMI}/api/admin/series/bulk/auto-update", {"seriesIds": [sid], "autoUpdate": False}),
    "uchiyomi-chapters": lambda sid, ids: call("POST", f"{UCHIYOMI}/api/admin/series/{q(sid)}/chapters/delete", {"bookIds": ids}),
    "uchiyomi-series": lambda sid: call("DELETE", f"{UCHIYOMI}/api/admin/series/{q(sid)}"),
}


def step(s):
    try:
        return STEPS[s[0]](*s[1:]) or "done"
    except (Refused, OSError) as e:
        return {"error": str(e)}


def look_again():
    """Komga and Uchiyomi read their folders, after a change to the library."""
    try:
        rescan({"deep": 1})
        return "done"
    except (Refused, OSError, KeyError) as e:
        return f"failed ({e}): POST /rescan with deep"


def keep():
    """What waits, his rulings and the messages that said yes, to disk; the caller holds LOCK. With no folder (the
    arena's world) they stay in memory."""
    if os.path.isdir(os.path.dirname(STATE)):
        with open(STATE + ".new", "w", encoding="utf-8") as f:
            json.dump({"questions": QUESTIONS, "rulings": RULINGS, "spent": [i for i in SPENT if when(i) > time.time() - WEEK]}, f, ensure_ascii=False)
        os.replace(STATE + ".new", STATE)


def remember():
    """What keep() kept, at the start."""
    try:
        with open(STATE, encoding="utf-8") as f:
            kept = json.load(f)
        QUESTIONS.update(kept["questions"])
        RULINGS.extend(kept["rulings"])
        SPENT.update(kept["spent"])
    except (OSError, ValueError, KeyError) as e:  # none yet, or unreadable: the agent asks again
        print(f"no questions or rulings read: {e}", flush=True)


def chat(path, body=None):
    return call("GET" if body is None else "POST", f"{DISCORD}/channels/{path}", body)


def in_comics(channel):
    """The channel, if it's #comics or a thread in it."""
    where = chat(q(channel))
    if E["COMICS_CHANNEL"] not in (where.get("id"), where.get("parent_id")):
        raise Refused(403, "not in #comics")
    return where["id"]


def me():
    if not ME:
        ME.update(call("GET", f"{DISCORD}/users/@me"))
    return ME["id"]


def when(message):
    """The time in a Discord message's id."""
    return ((int(message) >> 22) + 1420070400000) / 1000


def pkt(t):
    return time.strftime("%d %b %H:%M", time.gmtime(t + 5 * 3600))


def posts(at, before, since=0):
    """The agent's own posts in a thread before a message, newest first, back to a time."""
    while True:
        page = chat(f"{q(at)}/messages?before={q(before)}&limit=100")
        for m in page:
            if when(m["id"]) < since:
                return
            if m["author"]["id"] == me():
                yield m
        if len(page) < 100:
            return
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


def num(n):
    """An issue's number, as numbers() reads it; another name ("Annual 1") as plain text."""
    try:
        return float(HALF.sub("0.5", str(n)))
    except ValueError:
        return plain(n)


def heard(a):
    """What Ali said, read back from Discord: his message, or his reaction to a post of the agent's. `post` is
    what it answers: the post he replied or reacted to, else the agent's last one before it."""
    at = in_comics(a.get("thread_id") or need(a, "channel_id")[0])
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
    if p["final"] and not names:
        return "it can't be undone, and his words neither name it nor answer it directly: ask him about just this one"
    if any(int(i) < h["id"] for i in p["messages"]) or any(asks(m, p) for at in {h["at"], E["COMICS_DESK"]} for m in posts(at, h["id"], p["made"] - 60)):
        return None
    return f"he hasn't been asked about it yet: ask him now, naming {p['about']}" + (" in full, and that it's for good" if p["final"] else "")


def view(code, p):
    return {"question": code, "about": p["about"], "what": p["what"], "parts": {x["name"] or "all of it": x["said"] for x in p["parts"]},
            "can be undone": not p["final"], "asked": pkt(when(p["messages"][0])) if p["messages"] else "not yet",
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


def carry_out(parts):
    return [{"part": x["name"] or "all of it", "result": r[0] if len(r) == 1 else r} for x in parts for r in [[step(s) for s in x["steps"]]]]


def rule(h, about, keeps=()):
    """What Ali said, kept in his words; `keeps`: what he isn't asked about again."""
    words = h["words"] or (f"{'👎' if h['sign'] == 'no' else '👍'} on “{h['post']['content'][:150]}”" if h["sign"] else "(no words)")
    with LOCK:
        RULINGS.append({"n": max((r["n"] for r in RULINGS), default=0) + 1, "at": time.time(), "about": about, "words": words[:400], "keeps": list(keeps)})
        keep()
        return RULINGS[-1]["n"]


def propose(a, about, what, parts, final=False):
    """Files of the library replaced or removed: now, when Ali asked for it himself and it can be undone; else as a
    question, which the agent puts to him in its own words. Kept a week, across restarts."""
    h = heard(a) if a.get("message_id") else None
    his = bool(h) and h["sign"] != "no" and when(h["id"]) > time.time() - WEEK and covers(h, about, [x["name"] for x in parts])
    now, out = his and not final, {}
    with LOCK:
        if his:  # his own word lifts an earlier no
            for r in RULINGS:
                r["keeps"] = [t for t in r["keeps"] if r["at"] > when(h["id"]) or t not in {x["target"] for x in parts}]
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
    return {**out, "done": carry_out(parts), "rescan": look_again()} if now else out


@verb("GET", "/desk", "[thread_id], [limit 12] → what waits for Ali's answer, his rulings, and the latest messages there (oldest first): who, when, what it answers, his reactions. The desk is where he talks to you; other posts of yours land there too")
def desk(a):
    at = in_comics(a["thread_id"]) if a.get("thread_id") else E["COMICS_DESK"]
    page = chat(f"{q(at)}/messages?limit=100")
    with LOCK:
        for p in open_questions().values() if at != E.get("COMICS_BACK") else ():
            p["messages"] = p["messages"] or [m["id"] for m in page if asks(m, p)][-1:]
        keep()
        out = {"waiting": [view(c, p) for c, p in QUESTIONS.items()],
               "rulings": [{"n": r["n"], "on": pkt(r["at"]), "about": r["about"], "words": r["words"]} for r in RULINGS]}

    def shown(m):
        r, to = {"id": m["id"], "at": pkt(when(m["id"])), "who": {E["COMICS_ALI"]: "Ali", me(): "you"}.get(m["author"]["id"], m["author"].get("username")), "says": m["content"][:400]}, m.get("referenced_message")
        if to:
            r["answers"] = {"id": to["id"], "says": to["content"][:150]}
        his = [x["emoji"].get("name") for x in m.get("reactions") or [] if x.get("count", 0) > bool(x.get("me"))]
        return {**r, **({"his reactions": his} if his else {}), **({"attached": [f["filename"] for f in m["attachments"]]} if m.get("attachments") else {})}
    return {**out, "messages": [shown(m) for m in page[:int(a.get("limit") or 12)][::-1]]}


@verb("POST", "/desk", "text, [thread_id: the thread he asked in] → posted there for Ali, in your words: news, or a question another verb gave you. From the back room only: in the desk, your answer is the post")
def desk_post(a):
    text, at = need(a, "text")[0], in_comics(a["thread_id"]) if a.get("thread_id") else E["COMICS_DESK"]
    if at == E.get("COMICS_BACK"):
        raise Refused(400, "Ali doesn't read the back room: give the thread he asked in, or none for the desk")
    if any(c in text for c in list(QUESTIONS)):
        raise Refused(400, "leave the question's id out: it means nothing to Ali")
    chunks = [""]
    for line in re.findall(r"[^\n]{1,1900}\n?|\n", text):  # Discord takes 2,000 characters a message
        if len(chunks[-1]) + len(line) > 1950:
            chunks.append("")
        chunks[-1] += line
    ids = [chat(f"{q(at)}/messages", {"content": c, "allowed_mentions": {"parse": []}})["id"] for c in chunks if c.strip()]
    with LOCK:
        for p in open_questions().values():
            if asks({"id": ids[0], "author": {"id": me()}, "content": text}, p):
                p["messages"] += ids
        keep()
        silent = [c for c, p in QUESTIONS.items() if not p["messages"]]
    return {"posted": ids, **({"not asked yet": silent} if silent else {})}


@verb("POST", "/answer", "message_id + thread_id (from the sender context: Ali's message, or your post he reacted to), yes: [questions], no: [questions], one part of one as \"<question>/<part>\" → a yes is carried out, all of it, Komga told; a no is kept in his words, the spare copy trashed, and he isn't asked again; what's in neither keeps waiting. `refused` says why a yes didn't count")
def answer(a):
    h, yes, no = heard(a), picked(a.get("yes")), picked(a.get("no"))
    if not yes and not no:
        raise Refused(400, "missing: yes or no")
    if h["sign"] == "yes" and no or h["sign"] == "no" and yes:
        raise Refused(409, f"his reaction says {h['sign']}")
    if any(yes[c] is None or no[c] is None or set(yes[c]) & set(no[c]) for c in yes.keys() & no.keys()):
        raise Refused(400, "the same thing in yes and in no")
    out, alone = {"done": [], "kept": [], "refused": []}, len(yes) == 1 and h["id"] not in SPENT
    for code, only in yes.items():
        with LOCK:
            p = open_questions().get(code)
        why = unsettled(p, h, alone) if p else "no such question waits: GET /desk"
        parts = [] if why else take(code, only, h["id"])
        if parts:
            out["done"].append({"about": p["about"], "results": carry_out(parts)})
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
    if out["done"]:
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


# --- manga: Uchiyomi ------------------------------------------------------------------------------

# adult=1: Uchiyomi leaves out every source whose extension calls itself 18+ (most of the big manga
# sites, for the adult titles they also carry), and the series added from them, unless asked.
@verb("GET", "/manga/search", "q → the best match on each of Uchiyomi's sources (source, source_id, title, lang, inLibrary)")
def manga_search(a):
    hits = call("GET", f"{UCHIYOMI}/api/sources/find?q={q(need(a, 'q')[0])}&adult=1", timeout=180)["content"]
    return [{"source": h["source"], "name": h.get("name"), "source_id": h["sourceId"], "title": h["title"],
             "lang": h.get("lang"), "inLibrary": h.get("inLibrary")} for h in hits]


@verb("GET", "/manga/detail", "source, source_id → that source's copy: status, chapter count, first, last, groups")
def manga_detail(a):
    src, sid = need(a, "source", "source_id")
    d = call("GET", f"{UCHIYOMI}/api/sources/detail?source={q(src)}&sourceId={q(sid)}", timeout=180)
    return {**{k: d.get(k) for k in ("title", "author", "status", "count", "first", "last", "versions", "genres")},
            "numbering": (d.get("numbering") or {}).get("applied"),
            "groups": [{k: g.get(k) for k in ("name", "releases", "first", "last", "langs")} for g in d.get("groups", [])]}


def failed(e):
    return f"{getattr(e, 'status', type(e).__name__)} {str(e)[:120]}"


def number(n):
    return str(int(n)) if n == int(n) else str(n)


def listing(hit):
    """A source's chapters as an add would take them, one copy a number with its translator
    (Uchiyomi's preview: nothing added), or why not."""
    try:
        return call("GET", f"{UCHIYOMI}/api/sources/preview?source={q(hit['source'])}&sourceId={q(hit['source_id'])}", timeout=60)["content"]
    except (Refused, OSError, KeyError) as e:
        return failed(e)


def copy_of(hit, listed, numbers):
    """One source's copy for manga/compare: the work, who translates which chapters, and two interior
    pages of each sampled chapter read from the source, each page's pixel size and KB."""
    src, sid = hit["source"], hit["source_id"]
    out, start = {"name": hit.get("name"), "source": src, "source_id": sid, "title": hit.get("title")}, time.monotonic()
    try:
        d = manga_detail({"source": src, "source_id": sid})
        out.update(author=d.get("author"), status=d.get("status"))
        if isinstance(listed, str):
            return {**out, "error": listed, "seconds": round(time.monotonic() - start, 1)}
        nums = {c["number"] for c in listed}
        out.update(chapters=len(nums), first=min(nums, default=None), last=max(nums, default=None), translators={})
        for c in listed:
            r = out["translators"].setdefault(c.get("scanlator") or "?", [c["number"], c["number"]])
            r[:] = [min(r[0], c["number"]), max(r[1], c["number"])]
        out["pages"] = {}
        for n in numbers:
            if n not in nums:
                out["pages"][number(n)] = "not listed"
                continue
            at = f"source={q(src)}&sourceId={q(sid)}&number={number(n)}"
            count = call("GET", f"{UCHIYOMI}/api/sources/preview/pages?{at}", timeout=60)["count"]
            pages = []
            for i in sorted({count // 3, 2 * count // 3}):
                data = call("GET", f"{UCHIYOMI}/img/sources/preview?{at}&i={i}", timeout=60, raw="bytes")
                pages.append({"px": dims(data[:262144]), "kb": len(data) // 1024})
            out["pages"][number(n)] = {"of": count, "sampled": pages}
    except (Refused, OSError, KeyError) as e:
        out["error"] = failed(e)
    out["seconds"] = round(time.monotonic() - start, 1)
    return out


@verb("GET", "/manga/compare", "q, [numbers: chapters to sample, comma-separated; default the run's middle and last] → each source's copy side by side: the work (title, author, status), its chapters and who translates which, and two pages of each sampled chapter read straight from the source (pixel size, KB); nothing is added. For a series not in the library yet")
def manga_compare(a):
    try:
        numbers = [float(x) for x in str(a.get("numbers") or "").replace(" ", "").split(",") if x]
    except ValueError:
        raise Refused(400, "numbers: chapter numbers, comma-separated") from None
    hits = manga_search({"q": need(a, "q")[0]})
    if not hits:
        return []
    with concurrent.futures.ThreadPoolExecutor(len(hits)) as pool:
        lists = list(pool.map(listing, hits))
        if not numbers:  # the middle and the last of the run, as most sources list it
            lasts = sorted(max(c["number"] for c in x) for x in lists if isinstance(x, list) and x)
            last = lasts[len(lasts) // 2] if lasts else 1
            numbers = sorted({float(max(int(last) // 2, 1)), float(last)})
        return list(pool.map(lambda h: copy_of(h[0], h[1], numbers), zip(hits, lists)))


@verb("POST", "/manga/add", "source, source_id, [chapters: \"none\"], [follow: false] → Uchiyomi adds the series, downloads it, and follows its new chapters; \"none\" downloads nothing yet (an arc: then manga/fill its numbers)")
def manga_add(a):
    src, sid = need(a, "source", "source_id")
    body = {"source": src, "sourceId": sid, "autoUpdate": a.get("follow") not in (False, "false")}
    if a.get("chapters") == "none":  # the row and its listing, no download (Uchiyomi's chapterFrom: none)
        body["chapterFrom"] = "none"
    return call("POST", f"{UCHIYOMI}/api/sources/add", body, timeout=180)


# A fan wiki's page for chapter 1: "Chapter_1", "Chapter_001" or "Chapter_1_(webtoon)"; komga-wiki reads
# the others' names from it (stacks/dmz/komga/wiki/wiki.py).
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


@verb("POST", "/manga/wiki", "komga_id (a manga series in Komga, from library/find), and url (its fan wiki's page for chapter 1, or for volume 1 when it's filed by volume: …/wiki/Chapter_1, …/wiki/Chapter_1_(webtoon)) and/or chapters (its Wikipedia list of chapters: …/wiki/List_of_…_chapters) → linked in Komga (Wiki, Chapters), and locked once Komf has matched the series (locked: true), so its later matches keep them (locked: false: Komf hasn't matched it yet, and its match would drop them: link again after it has): within the hour komga-wiki fills each chapter's title, summary and release date from the fan wiki, and a chapter it has none for gets its volume's date and its English title from Wikipedia; answers what each page holds")
def manga_wiki(a):
    sid = need(a, "komga_id")[0]
    url, listing = a.get("url"), a.get("chapters")
    if not url and not listing:
        raise Refused(400, "missing: url or chapters")
    if url and (urllib.parse.urlsplit(url).scheme != "https" or not CHAPTER_1.fullmatch(urllib.parse.unquote(urllib.parse.urlsplit(url).path))):
        raise Refused(400, "url: the wiki's page for chapter 1, https://<wiki>/wiki/<its name>1, or …1_(webtoon)")
    if listing and not re.fullmatch(r"https://[a-z-]+\.wikipedia\.org/wiki/List_of_.+_chapters(_\(.*\))?", urllib.parse.unquote(listing).replace(" ", "_")):
        raise Refused(400, "chapters: Wikipedia's list, https://en.wikipedia.org/wiki/List_of_<series>_chapters")
    s = call("GET", f"{KOMGA}/api/v1/series/{q(sid)}")
    if call("GET", f"{KOMGA}/api/v1/libraries/{q(s['libraryId'])}").get("name") != "Manga":
        raise Refused(400, "komga_id: a series in Komga's Manga library")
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
        out["sub_pages"] = len(set(re.findall(r"\[\[\s*(List of [^\]|#]*? chapters \([^)\]]*\))", text)))
        if not out["volumes"] and not out["sub_pages"]:
            raise Refused(404, "that page lists no volumes")
        add["chapters"] = {"label": "Chapters", "url": listing}
    links = [x for x in s["metadata"].get("links") or [] if (x.get("label") or "").lower() not in add]
    # Komf matches a series again whenever Komga's scan adds chapters to it, and replaces its links
    # unless they're locked: locked once Komf's own are in, so its first match still brings them.
    out["locked"] = bool(s["metadata"].get("linksLock")) or any((x.get("label") or "").lower() not in ("wiki", "chapters") for x in links)
    call("PATCH", f"{KOMGA}/api/v1/series/{q(sid)}/metadata", {"links": links + list(add.values()), "linksLock": out["locked"]})
    return out


@verb("GET", "/manga/library", "q → series in Uchiyomi's library (id, name, books)")
def manga_library(a):
    r = call("POST", f"{UCHIYOMI}/api/series/search?adult=1", {"query": a.get("q") or ""})["content"]
    return [{"id": s["id"], "name": s.get("name"), "books": s.get("booksCount"), "following": s.get("autoUpdate")} for s in r]


@verb("GET", "/manga/status", "series_id (from library) → books, its newest chapters, its folder here (for inspect), the runs it lacks, what its sources list that it lacks and why, its downloads")
def manga_status(a):
    sid = need(a, "series_id")[0]
    s = call("GET", f"{UCHIYOMI}/api/series/{q(sid)}")
    listing = call("GET", f"{UCHIYOMI}/api/series/{q(sid)}/listing")
    jobs = call("GET", f"{UCHIYOMI}/api/sources/jobs")["content"]
    # Uchiyomi's downloads (its /library-dl) are Unraid's Books/Manga/uchiyomi, here /manga/uchiyomi.
    folder = f"/manga/uchiyomi/{s['folder']}" if s.get("folder") else None
    held = sorted({b["number"] for b in series_books(sid) if b["number"] is not None})
    return {"name": s.get("name"), "books": s.get("booksCount"), "newest": held[-5:], "following": s.get("autoUpdate"),
            "folder": folder, "files": sorted(os.listdir(folder))[:3] if folder and os.path.isdir(folder) else None,
            "gaps": call("GET", f"{UCHIYOMI}/api/series/{q(sid)}/gaps")["gaps"], "checked": listing.get("checkedAt"),
            "lacks": [{k: x.get(k) for k in ("number", "why", "sourceName", "scanlator", "attempts")} for x in listing["content"]],
            "jobs": [{k: j.get(k) for k in ("title", "done", "total", "status", "origin", "reason")} for j in jobs if j.get("seriesId") == sid]}


@verb("GET", "/manga/jobs", "→ Uchiyomi's downloads in progress (folder: for manga/stop), and the failed ones with why")
def manga_jobs(a):
    keys = ("title", "folder", "seriesId", "done", "total", "status", "origin", "reason")
    return [{k: j.get(k) for k in keys} for j in call("GET", f"{UCHIYOMI}/api/sources/jobs")["content"]]


@verb("POST", "/manga/fill", "series_id, [numbers] → fetch what its followed sources list that it lacks (default: every missing or failed one)")
def manga_fill(a):
    sid = need(a, "series_id")[0]
    nums = a.get("numbers") or [x["number"] for x in call("GET", f"{UCHIYOMI}/api/series/{q(sid)}/listing")["content"]
                                if x.get("why") in ("missing", "failed")]
    if not nums:
        return {"note": "its sources list nothing it lacks: try /manga/fill-other"}
    return call("POST", f"{UCHIYOMI}/api/sources/fetch", {"seriesId": sid, "numbers": nums}, timeout=180)


@verb("POST", "/manga/fill-other", "series_id → other sources' offers for its missing chapters (plan); then plan, source, source_series_id, numbers → fetch them")
def manga_fill_other(a):
    if a.get("plan"):
        plan, src, ssid, nums = need(a, "plan", "source", "source_series_id", "numbers")
        return call("POST", f"{UCHIYOMI}/api/sources/fill", {"planId": plan, "source": src, "sourceSeriesId": ssid, "numbers": nums}, timeout=180)
    r = call("POST", f"{UCHIYOMI}/api/sources/fill/scan", {"seriesId": need(a, "series_id")[0]}, timeout=180)
    for _ in range(60):
        if r.get("done") or r.get("failed") or not r.get("scanId"):
            break
        time.sleep(3)
        r = call("GET", f"{UCHIYOMI}/api/sources/fill/scan/{q(r['scanId'])}")
    keys = ("source", "name", "sourceSeriesId", "title", "count", "first", "last", "coverage", "fillable", "why")
    return {**{k: r.get(k) for k in ("done", "failed", "planId", "title", "have", "gaps", "following")},
            "candidates": [{k: c.get(k) for k in keys} for c in r.get("candidates", []) if c.get("count")]}


@verb("POST", "/manga/stop", "folder (from manga/jobs) → that download stops after the chapter in flight; what landed stays")
def manga_stop(a):
    return call("POST", f"{UCHIYOMI}/api/sources/jobs/{q(need(a, 'folder')[0])}/cancel")


@verb("POST", "/manga/follow", "series_id, follow: true|false → whether Uchiyomi keeps fetching the series' new chapters")
def manga_follow(a):
    sid, follow = need(a, "series_id")[0], a.get("follow")
    if follow not in (True, False, "true", "false"):
        raise Refused(400, "follow: true or false")
    return call("POST", f"{UCHIYOMI}/api/admin/series/bulk/auto-update", {"seriesIds": [sid], "autoUpdate": follow in (True, "true")})


def series_books(sid):
    """A series' chapters in Uchiyomi: id and number, every page."""
    books, page = [], 0
    while True:
        d = call("GET", f"{UCHIYOMI}/api/series/{q(sid)}/books?size=500&page={page}")
        books += [{"id": b["id"], "number": b.get("number")} for b in d.get("content", [])]
        if d.get("last", True):
            return books
        page += 1


@verb("POST", "/manga/trash", "series_id + numbers: [chapters] | whole: true → a question for Ali, always (/answer): those chapters' files deleted for good (whole: unfollowed, every file deleted, out of the library)")
def manga_trash(a):
    sid = need(a, "series_id")[0]
    s, books = call("GET", f"{UCHIYOMI}/api/series/{q(sid)}"), series_books(sid)
    if a.get("whole"):
        ids = [b["id"] for b in books]
        steps = [["uchiyomi-unfollow", sid], *([["uchiyomi-chapters", sid, ids]] if ids else []), ["uchiyomi-series", sid]]
        parts = [{"name": None, "said": f"its {len(ids)} chapters' files deleted, unfollowed, out of the library", "steps": steps, "target": f"delete {sid}"}]
    else:
        wanted = {float(n) for n in need(a, "numbers")[0]}
        found = sorted((b for b in books if b["number"] is not None and float(b["number"]) in wanted), key=lambda b: float(b["number"]))
        if not found:
            raise Refused(404, "none of those chapters is in the series")
        parts = [{"name": number(float(b["number"])), "said": "its file deleted", "steps": [["uchiyomi-chapters", sid, [b["id"]]]],
                  "target": f"delete {sid} {b['id']}"} for b in found]
    return propose(a, s.get("name") or "", "deleted from Uchiyomi for good", parts, final=True)


# --- what Ali has, and reads ---------------------------------------------------------------------

@verb("GET", "/library/find", "q → that series in Komga (id, books, how many Ali has read) and in Uchiyomi (id, books): the ids make his links")
def library_find(a):
    term = need(a, "q")[0]
    komga = call("GET", f"{KOMGA}/api/v1/series?search={q(term)}&size=10")["content"]
    uchiyomi = call("POST", f"{UCHIYOMI}/api/series/search?adult=1", {"query": term, "size": 10})["content"]
    return {"komga": [{"id": s["id"], "name": s["name"], "books": s["booksCount"], "read": s["booksReadCount"]} for s in komga],
            "uchiyomi": [{"id": s["id"], "name": s["name"], "books": s.get("booksCount")} for s in uchiyomi]}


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
            labels = {(x.get("label") or "").lower() for x in s["metadata"].get("links") or []}
            r.update(komga_id=s["id"], wiki="wiki" in labels, chapters="chapters" in labels)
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


# --- both -----------------------------------------------------------------------------------------

@verb("POST", "/rescan", "[deep=1] → Komga and Uchiyomi scan their libraries, and Uchiyomi stops following series no source can update (CLU's); deep: Uchiyomi's Rescan everything too (after a trash or swap)")
def rescan(a):
    out = {"komga": [call("POST", f"{KOMGA}/api/v1/libraries/{lib['id']}/scan") or lib["name"] for lib in call("GET", f"{KOMGA}/api/v1/libraries")],
           "uchiyomi": call("POST", f"{UCHIYOMI}/api/refresh", timeout=180), "unfollowed": unfollow_sourceless()}
    if a.get("deep"):  # its preview, then the plan applied: rows of files gone marked, moved files paired
        start = time.time() * 1000
        call("POST", f"{UCHIYOMI}/api/admin/tasks/rescan/run")
        for _ in range(100):
            time.sleep(3)
            s = call("GET", f"{UCHIYOMI}/api/admin/tasks/rescan/status")
            plan = s.get("plan") or {}
            if not s.get("running") and (plan.get("at") or 0) >= start:
                break
        out["deep"] = call("POST", f"{UCHIYOMI}/api/admin/tasks/rescan/apply", {"plan": plan["id"]}) if plan.get("id") else s.get("error") or "no plan"
    return out


def unfollow_sourceless():
    """Uchiyomi follows every series it finds in its folders, CLU's comics too, which no source of its
    own can update: its updater tries them every night and Health lists them as series that can no
    longer update. CLU updates them, so Uchiyomi stops following them. Answers their names."""
    found, page = [], 0
    while True:
        d = call("POST", f"{UCHIYOMI}/api/series/search?adult=1",
                 {"condition": {"allOf": [{"hasMainSource": {"operator": "isFalse"}}]}, "size": 100, "page": page})
        found += [s for s in d.get("content", []) if s.get("autoUpdate")]
        if d.get("last", True):
            break
        page += 1
    for i in range(0, len(found), 500):
        call("POST", f"{UCHIYOMI}/api/admin/series/bulk/auto-update",
             {"seriesIds": [s["id"] for s in found[i:i + 500]], "autoUpdate": False})
    return [s.get("name") for s in found]


@verb("GET", "/", "→ this list")
def help_(a):
    return [f"{m} {p} — {doc}" for (m, p), (fn, doc) in VERBS.items()]


def from_agent(ip):
    """The agent's container, by its name on `backend`; or this container (its health check). It also
    listens on clu_backend and edge, whose other containers get nothing."""
    try:
        return ip == "127.0.0.1" or ip in {x[4][0] for x in socket.getaddrinfo("comics-agent", None)}
    except OSError:
        return False


class Handler(http.server.BaseHTTPRequestHandler):
    def answer(self, method):
        url = urllib.parse.urlsplit(self.path)
        a = dict(urllib.parse.parse_qsl(url.query))
        status, body = 200, None
        try:
            if not from_agent(self.client_address[0]):
                raise Refused(403, "the comics agent's only")
            if url.path == "/healthz":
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
        data = scrub(json.dumps(body, ensure_ascii=False, default=str)).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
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


if __name__ == "__main__":
    remember()
    http.server.ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
