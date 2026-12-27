"""A CLU, a Komga, an Uchiyomi and a Discord made up here, with comics drawn here, for `jobs.py` and `changes.py`: they run
comics-tools itself against it, on a clock of their own. No network."""
import functools
import http.server
import importlib.util
import io
import json
import os
import random
import re
import shutil
import sys
import threading
import time
import types
import urllib.parse
import urllib.request
import zipfile

from PIL import Image, ImageDraw

sys.dont_write_bytecode = True
PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../tools/comics_tools.py")
ALI, BOT, CHANNEL, DESK, BACK, THREAD = "1351", "1567", "10", "20", "30", "40"
os.environ.update(COMICS_ALI=ALI, COMICS_CHANNEL=CHANNEL, COMICS_DESK=DESK, COMICS_BACK=BACK, DISCORD_BOT_TOKEN="d-token", KOMGA_API_KEY="k-key", UCHIYOMI_TOKEN="u-token")
NEW, DAY = "/downloads/processed", 86400
SPIDEY, BATMAN, SAGA, SPAWN = 3, 1, 5, 6
NAMES = {SPIDEY: ("Ultimate Spider-Man", 2000, "Marvel"), BATMAN: ("Absolute Batman", 2024, "DC Comics"), SAGA: ("Saga", 2012, "Image Comics"), SPAWN: ("Spawn", 1992, "Image Comics")}
fails, count = [], [0]


class Clock:
    """The time, which the test moves on; waiting takes none of it."""
    on = 0

    def time(self):
        return time.time() + self.on

    def sleep(self, seconds):
        self.on += seconds

    def __getattr__(self, name):
        return getattr(time, name)


clock = Clock()


class Files:
    """`os`, but a file was last changed when the test's clock says so: its mtime, which `comic` sets."""
    def __getattr__(self, name):
        return getattr(os, name)

    def stat(self, path):
        s = os.stat(path)
        return types.SimpleNamespace(st_size=s.st_size, st_mtime=s.st_mtime, st_ctime=s.st_mtime)


def today(ahead=0):
    return time.strftime("%Y-%m-%d", time.gmtime(clock.time() + ahead * DAY))


# --- comics, drawn ------------------------------------------------------------------------------------------

@functools.lru_cache(None)
def draw(what, wide=300, scan=False, grey=False):
    """A page one would know again by `what` it is, at any width; `grey`: in black and white; `scan`: as a scanner sees it, on
    yellowed paper."""
    r = random.Random(what)
    im = Image.new("RGB", (200, 300), tuple(r.randrange(120, 256) for _ in range(3)))
    pen = ImageDraw.Draw(im)
    for _ in range(12):
        x, y = r.randrange(180), r.randrange(280)
        pen.rectangle((x, y, x + r.randrange(20, 110), y + r.randrange(20, 140)), tuple(r.randrange(200) for _ in range(3)))
    im = im.resize((wide, wide * 3 // 2))
    if grey:
        im = im.convert("L").convert("RGB")
    if scan:
        im = im.crop((wide // 60, wide // 60, wide - wide // 80, wide * 3 // 2 - wide // 50)).point(lambda v: 12 + v * 0.88)
        im = Image.merge("RGB", [b.point(lambda v, k=k: v * k) for b, k in zip(im.split(), (0.98, 0.93, 0.8))])
    out = io.BytesIO()
    im.save(out, "JPEG", quality=70 if scan else 90)
    return out.getvalue()


def comic(path, what, pages=12, gone=(), extra=(), odd=(), spoil=False, rating="", **look):
    """A comic of `pages` pages (its cover is 0), without some, and with some that aren't in it (a sketchbook), or that are
    named another way: "-005a" as its own are, "zWater" not."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    stem = os.path.basename(path)[:-4].replace("#", "")
    with zipfile.ZipFile(path, "w") as z:
        for i in [i for i in range(pages) if i not in gone]:
            z.writestr(f"{stem}-{i:03}.jpg", draw(f"{what}/{i}", **look))
        for i, x in enumerate(extra):
            z.writestr(f"{stem}-{pages + i:03}.jpg", draw(f"{what}/{x}", **look))
        for x in odd:
            z.writestr(f"{stem if x[0] == '-' else ''}{x}.jpg", draw(f"{what}/{x}", **look))
        z.writestr("ComicInfo.xml", f"<ComicInfo><Series>{what}</Series><AgeRating>{rating}</AgeRating></ComicInfo>")
    if spoil:
        with open(path, "r+b") as f:
            f.seek(4000)
            f.write(b"\0\0\0\0spoiled")
    os.utime(path, (clock.time(), clock.time()))


# --- CLU, Komga, Uchiyomi and Discord, made up ----------------------------------------------------------------

class World:
    def __init__(self):
        for d in ("/data", "/downloads", "/manga", "/state", "/wake"):
            for x in os.listdir(d):
                shutil.rmtree(f"{d}/{x}") if os.path.isdir(f"{d}/{x}") else os.remove(f"{d}/{x}")
        os.makedirs(NEW)
        os.makedirs("/downloads/temp")
        self.followed, self.issues, self.skipped, self.usenet, self.damaged = set(), {}, {}, {}, set()
        self.rows, self.ops, self.trash, self.claims, self.grabbed, self.messages, self.acts, self.read = [], {}, [], [], [], [], [], {}
        self.shelf, self.ages, self.down, self.holds, self.files_at_once = set(), {}, set(), 10**9, True
        self.jobs, self.links, self.finished = [], {}, {}  # Uchiyomi's downloads; Komga's links of a manga, and how many of a series he has read
        self.slow, self.reads = 0, None  # how long Komga takes to read its folders, and when it will have
        self.unlisted, self.takes = set(), {}  # comics CLU has yet to list; by issue, how many looks at a download it takes

    # the library
    def folder(self, sid):
        name, year, house = NAMES[sid]
        return f"/data/{house}/{name} ({year})"

    def file(self, sid, n):
        return f"{self.folder(sid)}/{os.path.basename(self.folder(sid))} #{n}.cbz"

    def has(self, sid, *numbers, followed=True, **how):
        """Issues he has."""
        self.on_sale(sid, *numbers)
        for n in numbers:
            comic(self.file(sid, n), **{"what": f"{sid} {n}", **how})
        self.shelf = self.files()
        if followed:
            self.followed.add(sid)

    def on_sale(self, sid, *numbers, day="2009-05-06"):
        for n in numbers:
            self.issues.setdefault(sid, {})[str(n)] = {"cover_date": day, "store_date": day}

    def files(self):
        return {os.path.join(d, f) for root in ("/data", "/manga") for d, _, fs in os.walk(root) for f in fs if f.endswith(".cbz")}

    def lacks(self, sid):
        return [n for n in self.issues.get(sid, {}) if not os.path.exists(self.file(sid, n)) and n not in self.skipped.get(sid, ()) and self.issues[sid][n]["store_date"] <= today()]

    # Uchiyomi
    def manga(self, title, *numbers, **how):
        """Chapters of a manga, in its folder."""
        for n in numbers:
            comic(f"/manga/uchiyomi/WC (EN)/{title}/Chapter {n}.cbz", **{"what": f"{title} {n}", "pages": 5, **how})

    def downloads(self, title, total, origin="check", **more):
        """A download of Uchiyomi's, which is its only one of that series."""
        self.jobs = [j for j in self.jobs if j["title"] != title] + [{"folder": f"WC (EN)/{title}", "title": title, "seriesId": f"u-{title}", "total": total, "done": 0, "status": "downloading", "origin": origin,
                                                                       "startedAt": int(clock.time() * 1000), **more}]
        return self.jobs[-1]

    def uchiyomi(self, method, path, body):
        if path == "/api/sources/jobs":
            return {"content": [dict(j) for j in self.jobs]}
        if path == "/api/sources/fetch":
            return {"ok": True, "started": True, "folder": self.downloads(body["seriesId"].removeprefix("u-"), len(body["numbers"]), "fetch")["folder"]}
        return {"content": [], "last": True, "running": False, "plan": {"id": "p", "at": clock.time() * 1000}}

    # the posts, and what becomes of them
    def post(self, sid, n, title="", size=50, score=85, fate="", site="usenet", **makes):
        """A post of an issue. `fate`: "fails", "hangs", or "damaged" as CLU finds it; what it `makes`: how the comic in it is."""
        post = {"title": f"{NAMES[sid][0]} {n} {title}".strip(), "size": size * 10**6, "score": score, "decision": "ACCEPT" if score >= 40 else "REJECT", "fate": fate, "site": site,
                "makes": {"what": f"{sid} {n}", **makes}}
        self.usenet.setdefault((sid, str(n)), []).append(post)
        return post

    def take(self, sid, n, posts):
        """A post on its way, by CLU's own row; the next when it fails, if CLU chose them."""
        p = posts[0]
        self.grabbed.append(p["title"])
        self.rows.append({"download_id": f"d{len(self.rows)}", "status": "downloading", "percent": 0, "series": NAMES[sid][0], "issue": n, "error": None, "skynet_post": [p["title"], p["size"]],
                          "sid": sid, "post": p, "next": posts[1:], "steps": 0})
        return self.rows[-1]["download_id"]

    def step(self):
        """Ten seconds of SABnzbd, GetComics and CLU."""
        for f in os.listdir(NEW) if self.files_at_once else ():  # CLU files what's wanted
            for sid in NAMES:
                n = re.sub(r".*#|\.cbz$", "", f)
                if f.endswith(".cbz") and f.startswith(NAMES[sid][0]) and n in self.lacks(sid) and os.path.isdir(self.folder(sid)):
                    shutil.move(f"{NEW}/{f}", self.file(sid, n))
                    break
        for r in [r for r in self.rows if r["status"] == "downloading"]:
            r["steps"], r["percent"] = r["steps"] + 1, 50
            if r["steps"] < self.takes.get(r["issue"], 3) or r["post"]["fate"] == "hangs":
                continue
            if r["post"]["fate"]:
                r.update(status="failed", error={"fails": "Aborted, cannot be completed", "damaged": "The post is damaged: 005.jpg"}[r["post"]["fate"]])
                if r["next"]:
                    self.take(r["sid"], r["issue"], r["next"])
            else:
                r["status"] = "complete"
                comic(f"{NEW}/{r['series']} ({self.issues[r['sid']][r['issue']]['cover_date'][:4]}) #{r['issue']}.cbz", **r["post"]["makes"])

    # Discord
    def says(self, who, text, to=None, at=DESK, pictures=()):
        clock.on += 1
        m = {"id": str((int(clock.time() * 1000) - 1420070400000) << 22), "author": {"id": who, "username": "x"}, "content": text, "at": at, "reactions": [], "pictures": pictures}
        if to:
            m["referenced_message"] = to
        self.messages.append(m)
        return {"message_id": m["id"], "thread_id": at}

    def discord(self, method, path, body, ask, pictures):
        if path == "/users/@me":
            return {"id": BOT}
        if m := re.fullmatch(r"/channels/(\d+)", path):
            return {"id": m[1], "parent_id": CHANNEL if m[1] != CHANNEL else None}
        if m := re.fullmatch(r"/channels/(\d+)/messages", path):
            if method == "POST":
                assert len(body["content"]) <= 2000 and body["allowed_mentions"] == {"parse": []} and all(p[:2] == b"\xff\xd8" for p in pictures)
                return {"id": self.says(BOT, body["content"], at=m[1], pictures=pictures)["message_id"]}
            return [x for x in self.messages if x["at"] == m[1] and int(x["id"]) < int(ask.get("before") or 2**63)][::-1][:int(ask["limit"])]
        if m := re.fullmatch(r"/channels/(\d+)/messages/(\d+)", path):
            return next(x for x in self.messages if x["id"] == m[2] and x["at"] == m[1])
        raise AssertionError(path)

    def komga(self, method, path, body, ask):
        at = lambda f: "/books/Comics/clu/" + f.removeprefix("/data/") if f.startswith("/data/") else "/books/Manga/" + f.removeprefix("/manga/")  # noqa: E731
        if self.reads and clock.time() >= self.reads:
            self.shelf, self.reads = self.files(), None
        folders = sorted({os.path.dirname(f) for f in self.shelf})
        if path.endswith("/libraries"):
            return [{"id": "L1", "name": "Comics"}, {"id": "L2", "name": "Manga"}]
        if path.endswith("/scan"):
            self.reads = clock.time() + self.slow
        if path.endswith("/api/v1/series"):
            rows = [{"id": f"k{i}", "name": os.path.basename(f), "url": at(f), "libraryId": "L2" if f.startswith("/manga/") else "L1", "booksCount": sum(os.path.dirname(x) == f for x in self.shelf),
                     "booksReadCount": self.finished.get(os.path.basename(f), 0), "booksInProgressCount": 0,
                     "metadata": {"title": os.path.basename(f), "ageRating": self.ages.get(f), "links": [{"label": x} for x in self.links.get(os.path.basename(f), ("Wiki", "Chapters"))]}} for i, f in enumerate([*folders, *self.ages])]
            return {"content": [r for r in rows if ask.get("library_id") in (None, r["libraryId"]) and ("read_status" not in ask or r["booksReadCount"])]}
        if path.endswith("/api/v1/books"):
            return {"content": []}
        if m := re.search(r"/api/v1/series/k(\d+)$", path):
            return {"id": f"k{m[1]}", "name": os.path.basename(folders[int(m[1])]), "metadata": {"title": os.path.basename(folders[int(m[1])])}}
        if path.endswith("/books/list"):
            what, value = next((k, v["value"]) for k, v in body["condition"].items())
            return {"content": [{"id": f"b{i}", "url": at(f), "metadata": {"number": re.sub(r".*(#|Chapter )|\.cbz$", "", f)}} for i, f in enumerate(sorted(self.shelf)) if what == "libraryId" or f.startswith(folders[int(value[1:])] + "/")]}
        if m := re.search(r"/(books|series)/(\w+)/read-progress$", path):
            self.read[m[2]] = method
        if path.endswith("/thumbnail"):
            return draw("a poster")
        return None

    def clu(self, method, path, body, ask):
        refuse = lambda status, why: (_ for _ in ()).throw(CT[0].Refused(status, why))  # noqa: E731
        sid = int((re.search(r"/api/series/(\d+)/", path) or [0, 0])[1])
        if path.endswith("/check-collection"):
            if not os.path.isdir(self.folder(sid)):
                refuse(404, "Series not mapped")
            there = {n: self.file(sid, n) for n in self.issues.get(sid, {})}
            return {"issue_status": {n: {"found": os.path.exists(f), "file_path": f if os.path.exists(f) else None} for n, f in there.items()}, "manual_status": {n: {"status": "skipped"} for n in self.skipped.get(sid, ())},
                    "found_count": 0, "total_count": len(there)}
        if path.endswith("/search-aliases"):
            return {"series_name": NAMES[sid][0]}
        if path == "/api/series/search":
            return {"series": [{"id": i, "name": n, "year_began": y, "publisher": h} for i, (n, y, h) in NAMES.items()]}
        if path.endswith("/subscribe"):
            os.makedirs(self.folder(sid))
            self.followed.add(sid)
        if path == "/api/libraries":
            return {"libraries": [{"path": "/data"}]}
        if path.endswith("/monitored"):
            (self.followed.add if body["enabled"] else self.followed.discard)(sid)
        if path.endswith("/bulk-manual-status"):
            self.skipped.setdefault(sid, set())
            (self.skipped[sid].update if method == "POST" else self.skipped[sid].difference_update)(body["issue_numbers"])
        if path == "/api/wanted":
            return {"issues": [{"series_id": s, "series_name": NAMES[s][0], "series_volume": 1, "number": n, "name": [], **i} for s in self.followed for n, i in self.issues.get(s, {}).items() if i["store_date"] <= today()]}
        if path == "/api/skynet/issue-dates":
            return [{"path": self.file(s, n), "number": n, "series_id": s, **i} for s in self.issues for n, i in self.issues[s].items() if os.path.exists(self.file(s, n)) and self.file(s, n) not in self.unlisted]
        if path == "/api/usenet/search":
            s = next(i for i, x in NAMES.items() if x[0] == body["series"])
            there = [p for p in self.usenet.get((s, body["issue"]), []) if p["site"] == "usenet"]
            return {"results": [{**{k: p[k] for k in ("title", "size", "score", "decision")}, "nzb_url": f"https://index.er/{s}/{body['issue']}/{i}?apikey=SECRET", "indexer_name": "x"} for i, p in enumerate(there)], "errors": []}
        if path == "/api/usenet/grab":
            s, n, i = body["nzb_url"].split("?")[0].split("/")[3:]
            return {"success": True, "download_id": self.take(int(s), n, [[p for p in self.usenet[int(s), n] if p["site"] == "usenet"][int(i)]])}
        if path == "/api/usenet/downloads":
            self.step()
            return {"downloads": [{k: v for k, v in r.items() if k not in ("sid", "post", "next", "steps")} for r in self.rows if r["post"]["site"] == "usenet"]}
        if path == "/download_status_all":
            return {r["download_id"]: {"status": "in_progress" if r["status"] == "downloading" else r["status"]} for r in self.rows if r["post"]["site"] == "getcomics"}
        if path.endswith("/check-missing"):
            for n in self.lacks(sid):
                if good := [p for p in self.usenet.get((sid, n), []) if p["decision"] == "ACCEPT"]:
                    self.take(sid, n, good)
            self.ops["o1"] = 3
            return {"success": True, "op_id": "o1"}
        if path.startswith("/api/operation/"):
            self.ops["o1"] -= 1
            return {"operation": {"status": "running"} if self.ops["o1"] > 0 else None}
        if path == "/api/scan-downloads":
            self.files_at_once = True
            self.step()
        if path == "/api/delete-multiple":
            for f in body["targets"]:
                self.trash.append(f)
                shutil.rmtree(f) if os.path.isdir(f) else os.remove(f)
            return {"success": True, "results": [{"success": True}]}
        if path == "/rename":
            os.rename(body["old"], body["new"])
        if path == "/api/trash/info":
            return {"size": 0, "max_size": self.holds}
        if path == "/api/problem-files":
            return {"problems": [{"path": f, "source": "integrity", "error_message": "bad CRC"} for f in self.damaged if os.path.exists(f)]}
        if path == "/api/problem-files/replace":
            self.claims.append(body)
        if path == "/api/problem-files/replacements/apply":
            done = []
            for c in self.claims:  # CLU takes the first it finds
                new = next((f for f in sorted(os.listdir(NEW)) if f.startswith(c["series"]) and f.endswith(f"#{c['issue']}.cbz")), None)
                if new:
                    self.trash.append(c["path"])
                    shutil.move(f"{NEW}/{new}", c["path"])
                    self.damaged.discard(c["path"])
                done.append({"target_path": c["path"], "status": "applied" if new else "waiting", "new_filename": new})
            self.claims = []
            return {"replacements": done}
        if path == "/api/generate-folder-thumbnail":
            open(f"{body['folder_path']}/folder.png", "w").close()
        return {"success": True, "results": []}

    def call(self, method, url, body=None, timeout=120, raw=False, pictures=()):
        u = urllib.parse.urlsplit(url)
        ask, where = dict(urllib.parse.parse_qsl(u.query)), next(k for k, v in {"discord": "discord.com", "komga": "komga", "uchiyomi": "uchiyomi", "clu": "clu:"}.items() if v in url)
        if where in self.down:
            raise urllib.error.URLError("away")
        self.acts.append((method, u.path, body))
        if where == "discord":
            return self.discord(method, u.path.removeprefix("/api/v10"), body, ask, pictures)
        if where == "komga":
            return self.komga(method, u.path, body, ask)
        if where == "clu":
            return self.clu(method, u.path, body, ask)
        return self.uchiyomi(method, u.path, body)


def load():
    """comics-tools started afresh: what it kept on disk, and nothing else."""
    spec = importlib.util.spec_from_file_location("ct", PATH)
    ct = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ct)
    ct.time, ct.os, ct.call = clock, Files(), W[0].call
    ct.remember()
    return ct


W, CT = [None], [None]


def fresh():
    """Another world, at ten in the morning in Pakistan, whose look over the library is done."""
    clock.on = (5 * 3600 - time.time()) % DAY
    W[0] = World()
    CT[0] = load()
    CT[0].JOBS["looked"] = clock.time()
    return W[0], CT[0]


def go(limit=3000):
    """Time passes until no job runs."""
    for _ in range(limit):
        CT[0].tend()
        if not CT[0].running():
            return
        clock.on += 10
    sys.exit("FAIL  a job never ended: " + json.dumps(CT[0].comics_jobs({}), ensure_ascii=False))


def morning(days=1):
    """The look of another morning, and what comes of it."""
    clock.on += days * DAY
    CT[0].tend()
    go()


def told(since=0):
    """What the agent's account has posted, and how many pictures went with it."""
    return [(m["content"], len(m["pictures"])) for m in W[0].messages[since:] if m["author"]["id"] == BOT]


def check(name, cond, detail=""):
    count[0] += 1
    if not cond:
        fails.append(name)
    print(("ok    " if cond else "FAIL  ") + name, "" if cond else detail, flush=True)


def refused(fn, *a, **k):
    try:
        fn(*a, **k)
    except CT[0].Refused as e:
        return f"{e.status} {e}"
    return ""


def whole(path, pages=12):
    with zipfile.ZipFile(path) as z:
        return z.testzip() is None and sum(n.endswith(".jpg") for n in z.namelist()) == pages


def serve(handler):
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{s.server_port}"


LINK = r" \[Read it\]\(<https://komga\.aliammar\.net/series/k\d+>\)"


def done():
    print(f"{count[0] - len(fails)} ok, {len(fails)} failed")
    sys.exit(bool(fails))
