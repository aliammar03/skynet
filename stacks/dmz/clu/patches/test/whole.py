"""CLU whole, offline, on a made-up library: its nightly search, a post that fails or comes damaged, its filing,
its search window, and the swap of a library file and its undoing. Each check names the fix it fails without (run.sh --each).

Run by run.sh inside CLU's image after apply.py. The app starts as it does in the container, with an
empty database; the indexers answer from posts.json by word, as Newznab does; the download client is
one that fails what it is told to fail. Exits 1 when a check fails.
"""

import json
import logging
import os
import re
import sqlite3
import struct
import sys
import types
import zipfile
import zlib

os.makedirs("/config", exist_ok=True)
os.chdir("/app")
sys.path.insert(0, "/app")
import app  # noqa: E402

logging.disable(logging.CRITICAL)
import core.database as db  # noqa: E402
import models.comicvine_sqlite as cv  # noqa: E402
import models.download_clients as clients  # noqa: E402
import models.download_clients.base as base  # noqa: E402
import models.download_clients.sabnzbd_client as sabnzbd  # noqa: E402
import models.download_sources as sources  # noqa: E402
import models.getcomics as getcomics  # noqa: E402
import models.indexers as indexers  # noqa: E402
import models.usenet as usenet  # noqa: E402
import requests  # noqa: E402

CASES = {c["case"]: c for c in json.load(open("/patches/test/posts.json"))}
failed = 0


def check(fix, what, ok, got=""):
    global failed
    failed += not ok
    print(f"  {'ok   ' if ok else 'FAILS'} {fix}: {what}" + ("" if ok else f" (got {got})"))


# --- the library, as ours is set up ---------------------------------------------------------------

for key, value in {
    "watch": "/downloads/temp", "target": "/downloads/processed",
    "enable_custom_rename": True, "custom_rename_pattern": "{series_name} ({volume_year}) #{issue_number}",
}.items():
    db.set_user_preference(key, value)
    app.app.config[key.upper()] = value
for d in ("/downloads/temp", "/downloads/processed", "/data"):
    os.makedirs(d, exist_ok=True)
SERIES = {  # id: publisher, name, start year, ComicVine's id, {number: (cover date, on-sale date)}
    1: ("DC Comics", "Watchmen", 1986, 100, {"5": ("1987-01-01", None)}),
    2: ("Marvel", "Ultimate Spider-Man", 2000, 200, {"15": ("2002-01-01", "2001-11-07"), "½": ("2002-01-01", "2002-01-02")}),
    3: ("IDW Publishing", "TMNT: The Last Ronin", 2020, 300, {"3": ("2021-05-01", "2021-05-26")}),
    4: ("DC Comics", "All Star Superman", 2006, 400, {"1": ("2006-01-01", "2005-11-16")}),
}
con = db.get_db_connection()
for sid, (pub, name, year, cv_id, issues) in SERIES.items():
    con.execute("INSERT OR IGNORE INTO publishers (id, name) VALUES (?, ?)", (sid * 10, pub))
    folder = f"/data/{pub}/{name.replace(':', ' -')} ({year})"
    os.makedirs(folder, exist_ok=True)
    con.execute("INSERT INTO series (id, name, volume, volume_year, publisher_id, cv_id, mapped_path, monitored)"
                " VALUES (?, ?, 1, ?, ?, ?, ?, 1)", (sid, name, year, sid * 10, cv_id, folder))
    for i, (number, (cover, sale)) in enumerate(issues.items()):
        con.execute("INSERT INTO issues (id, series_id, number, cover_date, store_date, image) VALUES (?, ?, ?, ?, ?, 'cover.jpg')",
                    (sid * 100 + i, sid, number, cover, sale))
con.commit()
con.close()
# ComicVine's local copy: the name The Last Ronin is posted under is its volume's alias.
con = sqlite3.connect("/tmp/cv.db")
con.execute("CREATE TABLE cv_volume (id INTEGER, name TEXT, aliases TEXT)")
con.execute("INSERT INTO cv_volume VALUES (300, 'TMNT: The Last Ronin', 'Teenage Mutant Ninja Turtles: The Last Ronin')")
con.commit()
con.close()
cv.get_connection_params = lambda: {"database_path": "/tmp/cv.db"}

# --- the outside world ----------------------------------------------------------------------------

POSTS = {(p["title"], p["size"]): p for c in CASES.values() for p in c["posts"]}
words = lambda text: set(re.findall(r"[a-z0-9]+", text.lower().replace("'", "")))  # noqa: E731


class Indexer:
    last_error = None

    def search(self, query, limit=100, indexer_id=0):
        return [types.SimpleNamespace(title=t, size=s, nzb_url=f"post:{t}:{s}", guid=f"post:{t}:{s}", indexer_id=1,
                                      indexer_name="test") for t, s in POSTS if words(query) <= words(t)]


class Client:
    grabs = []

    def add_nzb(self, payload, name):
        self.grabs.append(payload)
        return types.SimpleNamespace(success=True, client_id=str(len(self.grabs)), error=None)


db.get_enabled_indexers = lambda: [{"id": 1, "name": "test", "url": "", "api_key": "", "indexer_type": "newznab", "enabled": True}]
db.get_active_download_client = lambda: {"client_type": "test", "config": {}}
indexers.get_indexer_impl = lambda *a, **k: Indexer()
clients.get_download_client_by_name = lambda *a, **k: Client()
usenet._fetch_nzb = lambda url: url  # the client gets the post's name for its NZB
usenet._ensure_poller = lambda: None  # its loop is run by hand below
getcomics.search_getcomics_for_issue = lambda *a, **k: []
getcomics.search_getcomics = lambda *a, **k: []
getcomics.repair_series_tags = lambda *a, **k: None
taken = {}


def usenet_first(series, issue, **k):
    out = usenet.try_download_for_issue(series, issue, **k)
    taken[(series, issue)] = (out["chosen"] or {}).get("title")
    return out


sources.split_around_getcomics = lambda: ([("usenet", "Usenet", usenet_first)], [])


def best(case, title):
    c = CASES[case]
    return title in {c["posts"][i]["title"] for i in c["best"]}


# --- the nightly search ---------------------------------------------------------------------------

app.scheduled_getcomics_download(dry_run=True)
got = taken.get(("Watchmen", "5"))
check("search-undated-issues", "Watchmen #5, with no on-sale date, is searched", best("Watchmen (1986) #5 (no on-sale date)", got), got)
got = taken.get(("Ultimate Spider-Man", "15"))
check("cover-year", "Ultimate Spider-Man #15, on sale in 2001, is found as (2002)", best("Ultimate Spider-Man (2000) #15 (cover year 2002)", got), got)
got = getcomics.get_series_aliases("TMNT: The Last Ronin") or ""
check("aliases-from-comicvine", "The Last Ronin gets its long name", "teenage mutant ninja turtles" in got.lower(), got)
getcomics.update_series_aliases("TMNT: The Last Ronin", "Teenage Mutant Ninja Turtles The Last Ronin")
taken.clear()
app.scheduled_getcomics_download(dry_run=True, only_series_id=3)
got = taken.get(("TMNT: The Last Ronin", "3"))
check("aliases-searched", "The Last Ronin #3 is found under its alias", best("TMNT: The Last Ronin (2020) #3", got), got)

# --- the search window ----------------------------------------------------------------------------

web = app.app.test_client()
got = web.post("/api/usenet/search", json={"series": "TMNT: The Last Ronin", "issue": "3", "issue_year": 2021}).get_json()
got = [r["title"] for r in got["results"] if r["decision"] == "ACCEPT"]
check("aliases-in-search-window", "the window finds it under its alias too", bool(got), got)

# --- a post that fails at the client, then the next, until none is left -----------------------------


class Round(Exception):
    pass


def after_poll(_):
    raise Round


def poll():
    """One round of CLU's own loop over its downloads."""
    sleep, usenet.time = usenet.time, types.SimpleNamespace(**{**vars(usenet.time), "sleep": after_poll})
    try:
        usenet._poll_loop()
    except Round:
        pass
    finally:
        usenet.time = sleep


seen_by, alerts = usenet._statuses_for, []
usenet._notify_terminal_status = lambda *a: alerts.append(a[1])
usenet._statuses_for = lambda _: {str(i + 1): types.SimpleNamespace(status="failed", percent=0, stage="", storage_path=None)
                                  for i in range(len(Client.grabs))}
app.scheduled_getcomics_download(only_series_id=4)
first = len(Client.grabs)
for _ in range(8):
    poll()
grabs = [g.split(":")[1] for g in Client.grabs]
right = {CASES["All Star Superman (2006) #1"]["posts"][i]["title"] for i in CASES["All Star Superman (2006) #1"]["right"]}
check("failover", "a failed post gives way to the next right one, each tried once",
      first == 1 and len(grabs) == len(set(Client.grabs)) == 3 and set(grabs) <= right, grabs)
Client.grabs.clear()
stamps = db.get_wanted_queue_stamps(4)
check("retry-failed-downloads", "with none left, the issue is searched again next night", not stamps.get("1"), stamps)
usenet.grab_nzb("post:by hand:1", "by hand.cbz", series="Saga", issue="1")
poll()
check("quiet-search", "of all that failed, only the one taken by hand is an alert", alerts == ["by hand.cbz"], alerts)
Client.grabs.clear()

# --- many downloads that end at once --------------------------------------------------------------------

ended = [{"nzo_id": f"n{i}", "name": "x", "status": "Failed" if i % 2 else "Completed", "storage": "/usenet/x"} for i in range(150)]
requests.get = lambda url, params, timeout: types.SimpleNamespace(raise_for_status=lambda: None, json=lambda: {
    params["mode"]: {"slots": ended[:int(params.get("limit") or 10)] if params["mode"] == "history" else []}})  # as SABnzbd answers
sab, kept = sabnzbd.SABnzbdClient(base.DownloadClientConfig(host="sab", port=8080, api_key="x")), (db.get_download_client_config, clients.get_download_client_by_name)
db.get_download_client_config, clients.get_download_client_by_name = lambda *a: {"host": "sab"}, lambda *a, **k: sab
got = seen_by("sabnzbd")
check("whole-history", "how each of a search's 150 downloads ended is seen, not only of the last ten", len(got) == 150 and {s.status for s in got.values()} == {"complete", "failed"}, len(got))
db.get_download_client_config, clients.get_download_client_by_name = kept

# --- a post that was damaged before it was posted: the client calls it complete -----------------------


def page(n):
    return b"\xff\xd8\xff\xe0" + bytes([n]) * 4000


def comic(path, info=None, pages=3):
    with zipfile.ZipFile(path, "w") as z:
        for n in range(pages):
            z.writestr(f"{n:03}.jpg", page(n))
        if info:
            z.writestr("ComicInfo.xml", "<ComicInfo>" + "".join(f"<{k}>{v}</{k}>" for k, v in info.items()) + "</ComicInfo>")


def rar(path, pages=3):
    """A RAR (4, its files stored as they are), byte by byte: nothing in CLU's image writes one."""
    def block(kind, flags, body, data=b""):
        head = struct.pack("<BHH", kind, flags, 7 + len(body)) + body
        return struct.pack("<H", zlib.crc32(head) & 0xFFFF) + head + data
    out = b"Rar!\x1a\x07\0" + block(0x73, 0, bytes(6))
    for n in range(pages):
        name, data = b"%03d.jpg" % n, page(n)
        out += block(0x74, 0x8000, struct.pack("<IIBIIBBHI", len(data), len(data), 3, zlib.crc32(data), 0x5B9B8000, 20, 0x30, len(name), 0o100644) + name, data)
    with open(path, "wb") as f:
        f.write(out + block(0x7B, 0x4000, b""))


def spoil(path):
    """One byte of its last page changed."""
    data = bytearray(open(path, "rb").read())
    data[data.rindex(page(2)) + 2000] ^= 1
    open(path, "wb").write(data)


usenet._request_wanted_sweep = lambda *a: None
usenet._statuses_for = lambda _: {str(i + 1): types.SimpleNamespace(status="complete", percent=100, stage="", storage_path=f"/tmp/usenet/{i + 1}")
                                  for i in range(len(Client.grabs))}
for i, (make, name, broken) in enumerate(((rar, "a.cbr", True), (comic, "b.cbz", True), (rar, "c.cbr", False))):
    os.makedirs(f"/tmp/usenet/{i + 1}", exist_ok=True)
    make(f"/tmp/usenet/{i + 1}/{name}")
    if broken:
        spoil(f"/tmp/usenet/{i + 1}/{name}")
app.scheduled_getcomics_download(only_series_id=1)
for _ in range(8):
    poll()
got = [(d["status"], d["error"]) for d in usenet.get_usenet_downloads()[-len(Client.grabs):]]
there = sorted(os.listdir("/downloads/temp"))
check("damaged-posts", "a damaged post has failed, whatever the client says, and the next is taken until one is whole",
      [s for s, _ in got] == ["failed", "failed", "complete"] and all("damaged" in e for _, e in got[:2]) and there == ["c.cbr"], (got, there))
check("damaged-posts", "nothing of a damaged one is left lying", not os.path.exists("/tmp/usenet/1/a.cbr") and not os.path.exists("/tmp/usenet/2/b.cbz"))
for f in there:
    os.remove(f"/downloads/temp/{f}")

# --- filing ---------------------------------------------------------------------------------------


# A release tagged by its scanner: its Volume is ComicVine's series id, which reads as a year.
comic("/downloads/processed/Watchmen 005 (1987) (digital) (Marika-Empire).cbz",
      {"Series": "Watchmen", "Number": "5", "Volume": "3622", "Year": "1987", "Notes": "Tagged with ComicTagger 1.3 using info from Comic Vine"})
comic("/downloads/processed/Ultimate Spider-Man (2002) #000.5.cbz")
app.process_incoming_wanted_issues()
files = {os.path.relpath(os.path.join(r, f), "/data") for r, _, fs in os.walk("/data") for f in fs if f.endswith(".cbz")}
want = "DC Comics/Watchmen (1986)/Watchmen (1986) #005.cbz"
check("name-from-series", "Watchmen #5 is filed under the series' start year", want in files, sorted(files))
want = "Marvel/Ultimate Spider-Man (2000)/Ultimate Spider-Man (2000) #000.5.cbz"
check("half-issues", "#½ is filed from a download named #000.5", want in files, sorted(files))
got = web.get("/api/series/2/check-collection").get_json()["issue_status"].get("½", {})
check("half-issues", "and counts as in the library", bool(got.get("found")), got)
web.get("/api/series/1/check-collection")
got = {d["number"]: d for d in web.get("/api/skynet/issue-dates").get_json() or []} if \
    web.get("/api/skynet/issue-dates").status_code == 200 else {}
check("issue-dates", "a filed issue's dates, series and cover are given with its file",
      [(got.get("5") or {}).get(k) for k in ("cover_date", "series_id", "image")] == ["1987-01-01", 1, "cover.jpg"], got)

# --- an arc's issues, as Metron's client gives them ---------------------------------------------------

from mokkari.schemas.issue import BaseIssue  # noqa: E402
from mokkari.schemas.reading_list import ReadingListItem  # noqa: E402

import routes.reading_lists as lists  # noqa: E402


def issue(i, series, number, cover, sale):
    return {"id": i, "number": number, "cover_date": cover, "store_date": sale, "modified": "2026-01-01T00:00:00Z",
            "series": {"id": series, "name": f"Series {series}", "volume": 1, "year_began": 2005}}


class Metron:
    using = lambda self, **_: self  # noqa: E731
    reading_list = lambda self, i: types.SimpleNamespace(name="House of M", attribution_source="CBRO") if i == 883 else None  # noqa: E731
    arc = lambda self, i: types.SimpleNamespace(name="A Court of Owls")  # noqa: E731

    def reading_list_items(self, i):
        return [ReadingListItem(id=n, order=order, issue_type=kind, issue=issue(n, *it)) for n, (order, kind, it) in enumerate((
            (3, "Tie-In", (2, "7", "2005-10-01", None)), (None, "Core Issue", (1, "3", "2005-10-01", "2005-08-17")),
            (1, "Prologue", (3, "½", "2005-08-01", None)), (2, "Core Issue", (1, "1", "2005-08-01", "2005-06-01"))))]

    def arc_issues_list(self, i):  # by cover date, #2 of the annual would come before the #1 it follows
        dates = ((1, "2", "2011-12-01", "2011-10-19"), (1, "1", "2011-11-01", "2011-09-21"), (5, "1", "2011-10-01", "2011-11-02"))
        return [BaseIssue(**issue(n, s, number, cover, None if i == 178 and s == 5 else sale), issue="x") for n, (s, number, cover, sale) in enumerate(dates)]


lists.get_flask_api = lambda: Metron()
got = web.get("/api/skynet/arc/list/883").get_json() or {}
check("arc-issues", "a reading list's issues come in its order, with their parts, and what has no place in it last",
      (got.get("name"), got.get("by"), [(i["series_id"], i["number"], i["part"], i["cover_date"]) for i in got.get("issues", [])]) ==
      ("House of M", "CBRO", [(3, "½", "Prologue", "2005-08-01"), (1, "1", "Core Issue", "2005-08-01"), (2, "7", "Tie-In", "2005-10-01"), (1, "3", "Core Issue", "2005-10-01")]), got)
got = {i: [(x["series_id"], x["number"]) for x in (web.get(f"/api/skynet/arc/arc/{i}").get_json() or {}).get("issues", [])] for i in (177, 178)}
check("arc-issues", "a story arc's by the day they went on sale, or by cover date when Metron hasn't every day",
      got == {177: [(1, "1"), (1, "2"), (5, "1")], 178: [(5, "1"), (1, "1"), (1, "2")]}, got)
check("arc-issues", "one Metron doesn't have is said to be missing", web.get("/api/skynet/arc/list/1").status_code == 404)

# --- a file whose name CLU can't place, under one it can (comics-tools' comics/get leans on it) ---------

odd, ronin = "/downloads/processed/Book Three (2021).cbz", "TMNT - The Last Ronin (2020)"
comic(odd)
web.post("/api/scan-downloads")
left = os.path.exists(odd)
got = web.post("/rename", json={"old": odd, "new": f"/downloads/processed/{ronin} #3.cbz"}).get_json()
web.post("/api/scan-downloads")
check("CLU's own rename", "a file it can't place is filed once it has its issue's name",
      left and got.get("success") and os.path.exists(f"/data/IDW Publishing/{ronin}/{ronin} #003.cbz"), (left, got, os.listdir("/downloads/processed")))

# --- a swap (CLU's own; comics-tools' comics/replace leans on it) -----------------------------------

old = "/data/DC Comics/Watchmen (1986)/Watchmen (1986) #005.cbz"
if not os.path.exists(old):
    comic(old)
comic("/downloads/processed/Watchmen (1987) #005 (1).cbz", pages=9)  # as CLU calls a second copy
web.post("/api/problem-files/replace", json={"path": old, "series": "Watchmen", "issue": "5"})
got = web.post("/api/problem-files/replacements/apply", json={}).get_json()["changed"]
pages = len(zipfile.ZipFile(old).namelist()) if os.path.exists(old) else 0
check("CLU's own swap", "the waiting copy takes the library file's place, the old one goes to the trash",
      pages == 9 and [c["status"] for c in got] == ["applied"] and os.path.exists((got[0] or {}).get("trashed_path") or ""), got)

# --- and its undoing (comics/undo) ---------------------------------------------------------------------

trash = lambda: {i["name"]: i["original_path"] for i in web.get("/api/trash/list").get_json()["items"]}  # noqa: E731
first = next((n for n, path in trash().items() if path == old), None)
clash = web.post("/api/trash/restore", json={"name": first}).status_code
room = web.get("/api/trash/info").get_json()
gone = web.post("/api/delete-multiple", json={"targets": [old]}).get_json()["results"]
back = web.post("/api/trash/restore", json={"name": first}).get_json()
pages = len(zipfile.ZipFile(old).namelist()) if os.path.exists(old) else 0
check("CLU's own trash", "won't put a file back over another; with that one trashed too, each knows its place",
      clash == 409 and gone[0]["success"] and back["success"] and 0 < pages != 9 and list(trash().values()) == [old]
      and 0 < room["size"] < room["max_size"], (clash, gone, back, pages, trash(), room))

# --- what a full trash gives up ------------------------------------------------------------------------

app.app.config["TRASH_MAX_SIZE_MB"] = 1
folder = "/data/DC Comics/A Full Trash (2020)"
os.makedirs(folder)
for n in ("first", "older", "third"):
    with open(f"{folder}/{n}.cbz", "wb") as f:
        f.write(b"x" * 400_000)
os.utime(f"{folder}/older.cbz", (1.4e9, 1.4e9))  # an old file, trashed second
for n in ("first", "older", "third"):
    web.post("/api/delete-multiple", json={"targets": [f"{folder}/{n}.cbz"]})
left = [n for n, path in trash().items() if path.startswith(folder)]
check("trash-in-order", "a full trash gives up what went in first, and lists the newest first", left == ["third.cbz", "older.cbz"], left)

print(f"whole: {'all right' if not failed else f'{failed} wrong'}")
sys.stdout.flush()
os._exit(1 if failed else 0)
