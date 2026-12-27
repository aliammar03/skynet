"""comics-tools' job, its morning look and its eyes, against a CLU, a Komga and a Discord made up here, with comics
drawn here: what's broken is found and mended untold, what's proven better goes in, what isn't is asked about with a
picture. In the image comics-tools runs in, for Pillow, and with folders of its own; no network, well under a minute.
CI runs it (.github/workflows/check.yml).

    docker build -t comics-tools stacks/dmz/comics-agent/tools
    docker run --rm --network none --tmpfs /data --tmpfs /downloads --tmpfs /manga --tmpfs /state \\
      -v "$PWD/stacks/dmz/comics-agent:/src:ro" comics-tools python3 -I /src/test/jobs.py
"""
import email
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
        for d in ("/data", "/downloads", "/manga", "/state"):
            for x in os.listdir(d):
                shutil.rmtree(f"{d}/{x}") if os.path.isdir(f"{d}/{x}") else os.remove(f"{d}/{x}")
        os.makedirs(NEW)
        os.makedirs("/downloads/temp")
        self.followed, self.issues, self.skipped, self.usenet, self.damaged = set(), {}, {}, {}, set()
        self.rows, self.ops, self.trash, self.claims, self.grabbed, self.messages, self.acts, self.read = [], {}, [], [], [], [], [], {}
        self.shelf, self.ages, self.down, self.holds, self.files_at_once = set(), {}, set(), 10**9, True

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
        return {os.path.join(d, f) for d, _, fs in os.walk("/data") for f in fs if f.endswith(".cbz")}

    def lacks(self, sid):
        return [n for n in self.issues.get(sid, {}) if not os.path.exists(self.file(sid, n)) and n not in self.skipped.get(sid, ()) and self.issues[sid][n]["store_date"] <= "2026"]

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
            if r["steps"] < 3 or r["post"]["fate"] == "hangs":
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

    def komga(self, method, path, body):
        at = lambda f: "/books/Comics/clu/" + f.removeprefix("/data/") if f.startswith("/data/") else "/books/Manga/" + f.removeprefix("/manga/")  # noqa: E731
        folders = sorted({os.path.dirname(f) for f in self.shelf})
        if path.endswith("/libraries"):
            return [{"id": "L1", "name": "Comics"}]
        if path.endswith("/scan"):
            self.shelf = self.files()
        if path.endswith("/api/v1/series"):
            return {"content": [{"id": f"k{i}", "name": os.path.basename(f), "url": at(f), "metadata": {"title": os.path.basename(f), "ageRating": self.ages.get(f)}} for i, f in enumerate([*folders, *self.ages])]}
        if m := re.search(r"/api/v1/series/k(\d+)$", path):
            return {"id": f"k{m[1]}", "name": os.path.basename(folders[int(m[1])]), "metadata": {"title": os.path.basename(folders[int(m[1])])}}
        if path.endswith("/books/list"):
            what, value = next((k, v["value"]) for k, v in body["condition"].items())
            return {"content": [{"id": f"b{i}", "url": at(f), "metadata": {"number": re.sub(r".*#|\.cbz$", "", f)}} for i, f in enumerate(sorted(self.shelf)) if what == "libraryId" or f.startswith(folders[int(value[1:])] + "/")]}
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
            return {"issues": [{"series_id": s, "series_name": NAMES[s][0], "series_volume": 1, "number": n, "name": [], **i} for s in self.followed for n, i in self.issues.get(s, {}).items() if i["store_date"] <= "2026"]}
        if path == "/api/skynet/issue-dates":
            return [{"path": self.file(s, n), "number": n, "series_id": s, **i} for s in self.issues for n, i in self.issues[s].items() if os.path.exists(self.file(s, n))]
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
                os.remove(f)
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
            return self.komga(method, u.path, body)
        if where == "clu":
            return self.clu(method, u.path, body, ask)
        return {"content": [], "last": True, "running": False, "plan": {"id": "p", "at": clock.time() * 1000}}


def load():
    """comics-tools started afresh: what it kept on disk, and nothing else."""
    spec = importlib.util.spec_from_file_location("ct", PATH)
    ct = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ct)
    ct.time, ct.call = clock, W[0].call
    ct.remember()
    return ct


W, CT = [None], [None]


def fresh():
    """Another world, on a morning whose look is done."""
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


LINK = r" \[Read it\]\(<https://komga\.aliammar\.net/series/k\d+>\)"

# --- the morning's look ------------------------------------------------------------------------------------------
w, ct = fresh()
w.has(SPIDEY, 129, 131)
w.has(SPIDEY, 130, gone=(4, 6, 7, 8, 10))
w.post(SPIDEY, 130, "(2009) (digital)", fate="damaged")
w.post(SPIDEY, 130, "(2009) (digital) (repost)", size=49)
morning()
say = told()
check("an issue with pages taken out is found without being told, and he hears it once", say[0] == ("**Ultimate Spider-Man (2000)** 130 has five pages missing: 4, 6 to 8 and 10. I'm getting another copy.", 0), say)
check("the first post is damaged, the next is whole: it's made whole and told, with its cover", len(say) == 2 and say[1][1] == 1 and re.fullmatch(r"\*\*Ultimate Spider-Man \(2000\)\*\* 130 is complete again\. The first copy I got was damaged, the second is whole\." + LINK, say[1][0]), say)
check("his old copy is in CLU's trash, the whole one in its place", whole(w.file(SPIDEY, 130)) and w.trash == [w.file(SPIDEY, 130)] and not os.listdir(NEW), w.trash)
morning()
check("the next morning has nothing to say", len(told()) == 2 and not ct.JOBS["broken"], told())

w, ct = fresh()
w.has(SAGA, *range(1, 30))
morning()
check("a library that's whole is looked over without a word", not told() and ct.JOBS["looked"] and not w.grabbed)
shutil.rmtree("/data/Image Comics")
ct.JOBS["looked"] = 0
morning()
check("a library that isn't there is no news, and the look is still due", not told() and not ct.JOBS["looked"])

w, ct = fresh()
w.has(SPIDEY, 130, gone=(4, 5))
w.post(SPIDEY, 130, "one", fate="damaged")
w.post(SPIDEY, 130, "two", fate="fails")
morning()
say = told()
check("with no whole copy to be had he hears that, once", say[1] == ("**Ultimate Spider-Man (2000)** 130: I can't get you a whole copy right now, the two others posted are no good either. I'll look again every week and tell you when there's one.", 0), say)
for _ in range(6):
    morning()
check("the week after is quiet", len(told()) == 2 and len(w.grabbed) == 2, (told(), w.grabbed))
morning()
check("a week on it's sought again without a word: what was damaged isn't taken again, what wouldn't download is", len(told()) == 2 and [t[-3:] for t in w.grabbed] == ["one", "two", "two"], (told(), w.grabbed))
w.post(SPIDEY, 130, "three")
morning(7)
check("and when there's one, it's in and he's told", len(told()) == 3 and "130 is complete again. The first copy I got wouldn't download, the second is whole." in told()[2][0] and whole(w.file(SPIDEY, 130)), told())

w, ct = fresh()
w.has(SPIDEY, 130, gone=(4,))
w.has(BATMAN, 1)
w.damaged.add(w.file(BATMAN, 1))
w.has(SAGA, 2, gone=(9,))
with open(w.file(SAGA, 2).replace("#2", "#3"), "wb") as f:
    f.write(b"PK\3\4 cut short")
w.on_sale(SAGA, 3)
os.makedirs("/manga/Vagabond")
comic("/manga/Vagabond/Vagabond 1.cbz", "v", gone=(3,))
ct.JOBS["looked"] = 0
ct.tend()
check("several at once are one post: missing pages, what CLU found damaged, what doesn't open", told() == [("""These comics aren't whole:
- **Absolute Batman (2024)** 1 is damaged
- **Saga (2012)** 2 has one page missing: 9
- **Saga (2012)** 3 is damaged
- **Ultimate Spider-Man (2000)** 130 has one page missing: 4
I'm getting other copies.""", 0)], told())
r = ct.library_whole({})
check("the agent sees the same, the manga too", [len(r[k]["not whole"]) for k in ("comics", "manga")] == [4, 1] and r["manga"]["not whole"][0]["wrong"] == "has one page missing: 3" and "known since" in r["comics"]["not whole"][0], r)
go()

w, ct = fresh()
w.has(SAGA, 1)
comic("/data/Image Comics/Saga (2012)/Saga - an oddity.cbz", "x", gone=(3,))
morning(), morning(), morning(7)
check("one CLU can't place is told once too, and no copy promised", told() == [("**Saga - an oddity** has one page missing: 3.", 0)], told())

w, ct = fresh()
w.has(SPIDEY, 130, gone=(4,))
w.post(SPIDEY, 130, "two")
ct.RULINGS.append({"at": clock.time(), "words": "leave it", "keeps": [f"replace {w.file(SPIDEY, 130)}"]})
morning()
check("what he said no to stays as it is, without a word", not told() and not w.grabbed and not whole(w.file(SPIDEY, 130)), told())

w, ct = fresh()
w.has(SPIDEY, 130, gone=(4,))
w.post(SPIDEY, 130, "a", what="another comic", pages=12)
w.post(SPIDEY, 130, "b", gone=(5,))
w.post(SPIDEY, 130, "c", spoil=True)
w.post(SPIDEY, 130, "d")
morning()
check("another comic, one that lacks pages too and one CLU didn't see was damaged: all in the trash, the fourth is in", len(told()) == 2 and "The first three copies I got were no good, the next one is whole." in told()[1][0] and whole(w.file(SPIDEY, 130))
      and len(w.trash) == 4 and sorted(ct.JOBS["bad"].values()) == ["damaged", "short", "wrong"], (told(), w.trash, ct.JOBS["bad"]))

# --- comics he lacks -----------------------------------------------------------------------------------------------
w, ct = fresh()
w.has(SAGA, 1)
w.on_sale(SAGA, 2, 3, 4, 5)
w.on_sale(SAGA, 6, day="2027-02-03")
w.post(SAGA, 2, "(2012) (Digital)", fate="fails")
w.post(SAGA, 2, "(2012) (Digital) (Zone)")
w.post(SAGA, 3, "(2012) (digital)")
w.post(SAGA, 5, "(2012) (digital)", site="getcomics")
r = ct.comics_get({"series_id": SAGA, **w.says(ALI, "get me the rest of saga", at=THREAD)})
check("what he lacks and is on sale is on its way at once", r["getting"] == {"Saga (2012)": ["2", "3", "4", "5"]} and "left out" not in r, r)
check("the same again is on its way already", "on its way already" in refused(ct.comics_get, {"series_id": SAGA, "issues": [2]}))
go()
check("they're filed, one of them by the next post, one from GetComics; the one nobody has is told, where he asked, with the covers",
      len(told()) == 1 and re.fullmatch(r"\*\*Saga \(2012\)\*\* 2, 3 and 5 are in\. 4 is nowhere to be found right now\. I'll keep looking\." + LINK, told()[0][0]) and told()[0][1] == 1 and w.messages[-1]["at"] == THREAD, told())
check("the series has its cover, and stays followed", os.path.exists(w.folder(SAGA) + "/folder.png") and SAGA in w.followed)
r = refused(ct.comics_get, {"series_id": SAGA, "issues": [6, 7]})
check("what isn't on sale, or doesn't exist, is left out and why", "Saga 6: not on sale yet" in r and "Saga 7: CLU knows no such issue" in r, r)

w, ct = fresh()
w.has(SAGA, 1)
w.on_sale(SAGA, 2, 3)
w.post(SAGA, 2, "(digital)", gone=(3, 4))
w.post(SAGA, 2, "(digital) b", size=40)
w.post(SAGA, 3, "(digital)", gone=(3, 4))
ct.comics_get({"series_id": SAGA})
go()
check("a new one that lacks pages gives way to a whole one, or he's told", re.fullmatch(r"\*\*Saga \(2012\)\*\* 2 and 3 are in, all digital\. The only copy of 3 I could get has two pages missing: 3 and 4\. I'll look for a whole one every week\." + LINK, told()[0][0]), told())

w, ct = fresh()
w.has(SAGA, 1)
w.on_sale(SAGA, 2, 3)
w.post(SAGA, 2, "a", score=20, what="not saga")
b = w.post(SAGA, 2, "b", score=30)
w.post(SAGA, 2, "c")
found = {x["title"][-1]: x["id"] for x in ct.comics_search({"series": "Saga", "issue": 2})["results"]}
ct.comics_get({"series_id": SAGA, "posts": {"2": [found["b"]]}})
go()
check("a post of the agent's own choosing is taken before CLU's, and only that issue", w.grabbed == [b["title"]] and "2 is in." in told()[0][0], (w.grabbed, told()))

w, ct = fresh()
w.has(SAGA, 1)
w.on_sale(SAGA, 2, 3)
w.post(SAGA, 2)
w.post(SAGA, 3, fate="hangs")
w.files_at_once = False
ct.comics_get({"series_id": SAGA, "issues": [2]})
go()
check("what CLU left lying in processed/ is filed after all", "2 is in." in told()[0][0] and os.path.exists(w.file(SAGA, 2)), told())
ct.comics_get({"series_id": SAGA, "issues": [3]})
since = clock.on
go()
check("a download that never ends is stuck after six hours, and the agent sees why", "3 is taking longer than it should. I'm on it." in told()[1][0] and 6 * 3600 < clock.on - since < 7 * 3600 and "after six hours" in str(ct.comics_jobs({})[0]), (told(), clock.on - since))
w.on_sale(SAGA, 4)
w.post(SAGA, 4)
w.files_at_once = False
ct.comics_get({"series_id": SAGA, "posts": {"4": [ct.comics_search({"series": "Saga", "issue": 4})["results"][0]["id"]]}})
go()
check("and one CLU won't take for the issue it is", "which CLU doesn't take for this issue" in str(ct.comics_jobs({})[0]), ct.comics_jobs({})[0])

# --- a story of some issues, and what's followed ----------------------------------------------------------------------
w, ct = fresh()
w.has(SPIDEY, 1, followed=True)
w.on_sale(SPIDEY, 2, 3)
w.on_sale(SPAWN, *range(1, 7))
for sid, n in ((SPIDEY, 2), (SPIDEY, 3), *((SPAWN, n) for n in range(1, 6))):
    w.post(sid, n)
ct.comics_find({"q": "spawn"})
r = ct.comics_get({"name": "Hell's Web", "follow": False, "series": [{"series_id": SPIDEY, "issues": [2]}, {"series_id": SPAWN, "issues": [3, 4, 6]}]})
go()
check("an arc across two series is one post, by its name", told()[0][0].startswith("**Hell's Web**:\n- **Ultimate Spider-Man (2000)** 2 is in.") and "\n- **Spawn (1992)** 3 and 4 are in. 6 is nowhere to be found right now. I'll keep looking." in told()[0][0], told())
check("of a series that's new only what was asked for is taken", sorted(w.grabbed) == ["Spawn 3", "Spawn 4", "Ultimate Spider-Man 2", "Ultimate Spider-Man 3"], w.grabbed)
check("it's followed until that's in, and a series he follows stays followed", w.followed == {SPIDEY, SPAWN} and ct.JOBS["until"] == [SPAWN], (w.followed, ct.JOBS["until"]))
comic(w.file(SPAWN, 6), "6")
morning()
check("then no longer", w.followed == {SPIDEY} and not ct.JOBS["until"], w.followed)
r = refused(ct.comics_get, {"series_id": SPAWN})
check("asking for the rest names what was skipped, and follows nothing", "Spawn 1, 2 and 5: skipped before" in r and w.followed == {SPIDEY}, (r, w.followed))
ct.comics_get({"series_id": SPAWN, "issues": [1], "follow": True})
go()
check("one skipped before comes when it's named", os.path.exists(w.file(SPAWN, 1)) and SPAWN in w.followed and w.skipped[SPAWN] == {"2", "5"}, (w.skipped, w.followed))

w, ct = fresh()
w.on_sale(SPAWN, 1, day="2027-05-01")
ct.comics_find({"q": "spawn"})
r = ct.comics_get({"series_id": SPAWN})
check("a series with nothing out yet is followed, and stays so when asked for again", r["getting"] == {} and r["follows"] == ["Spawn (1992)"] and ct.comics_get({"series_id": SPAWN})["follows"] and w.followed == {SPAWN}, r)

w, ct = fresh()
w.has(SAGA, 1)
w.has(SPIDEY, 1)
w.has(BATMAN, 13, wide=200)
w.on_sale(SAGA, 2, 3)
w.on_sale(SPIDEY, 2)
w.on_sale(SPAWN, 1)
w.post(SAGA, 2)
w.post(BATMAN, 13, "(digital)", wide=400)
w.post(SPAWN, 1)
ct.comics_find({"q": "spawn"})
r = ct.comics_get({"series_id": SAGA, "issues": [2]})
ct.comics_get({"series_id": SPIDEY, "issues": [2]})
ct.comics_get({"series_id": BATMAN, "issues": [13]})
mine = ct.comics_get({"series_id": SPAWN, "issues": [1], **w.says(ALI, "get me spawn 1", at=THREAD)})
check("what it gets for him unasked isn't for the agent to tell", "no post of yours" in r["next"] and "say what's coming" in mine["next"], (r, mine))
go()
say = {m["at"]: m["content"] for m in w.messages if m["author"]["id"] == BOT}
check("it's one post, whatever the series; what he asked for is its own, where he asked", len(told()) == 2 and "**Spawn (1992)** 1 is in." in say[THREAD] and re.fullmatch(
    r"\*\*Saga \(2012\)\*\* 2 is in\." + LINK + r"\n\*\*Ultimate Spider-Man \(2000\)\*\* 2 is nowhere to be found right now\. I'll keep looking\.\n\*\*Absolute Batman \(2024\)\*\* 13: a sharper copy is in, digital\." + LINK, say[DESK]), told())

w, ct = fresh()
w.has(SAGA, 1)
w.has(SPIDEY, 1)
w.on_sale(SAGA, 2, 3)
w.on_sale(SPIDEY, 2)
w.post(SAGA, 2)
w.post(SPIDEY, 2, fate="hangs")
ct.comics_get({"series_id": SAGA, "issues": [2]})
ct.comics_get({"series_id": SPIDEY, "issues": [2]})
since = clock.on
while clock.on < since + 1200:
    ct.tend()
    clock.on += 10
w.post(SAGA, 3)
ct.comics_get({"series_id": SAGA, "issues": [3]})
check("while one hangs, another issue of a series that's in joins it", not told() and len(ct.running()) == 1, told())
while not told():
    ct.tend()
    clock.on += 10
check("what's here is told when nothing more has come for half an hour", "2 and 3 are in." in told()[0][0] and "Spider" not in told()[0][0] and 2900 < clock.on - since < 4000, (told(), clock.on - since))
go()
check("and the one that hangs when it's over", len(told()) == 2 and "**Ultimate Spider-Man (2000)** 2 is taking longer than it should. I'm on it." == told()[1][0], told())

# --- a better copy ------------------------------------------------------------------------------------------------------
w, ct = fresh()
w.has(BATMAN, 13, 14, wide=200, scan=True)
w.post(BATMAN, 13, "(digital)", wide=400)
w.post(BATMAN, 14, "(digital)", wide=400)
found = lambda sid, n: [x["id"] for x in ct.comics_search({"series": NAMES[sid][0], "issue": n})["results"]]  # noqa: E731
ct.comics_get({"series_id": BATMAN, "posts": {"13": found(BATMAN, 13), "14": found(BATMAN, 14)}})
go()
check("sharper copies with every page of his go in by themselves", len(told()) == 1 and re.fullmatch(r"\*\*Absolute Batman \(2024\)\*\* 13 and 14: sharper copies are in, all digital\." + LINK, told()[0][0]) and w.trash == [w.file(BATMAN, 13), w.file(BATMAN, 14)] and not ct.QUESTIONS, told())

w, ct = fresh()
w.has(BATMAN, 1, wide=300, extra=("sketch 1", "sketch 2"))
w.post(BATMAN, 1, "(digital)", wide=400)
ct.comics_get({"series_id": BATMAN, "posts": {"1": found(BATMAN, 1)}})
go()
say = told()
check("one that lacks pages of his is a question, with a picture of both", say == [("I found another copy of **Absolute Batman (2024)** 1, digital. Two of your pages aren't in it. Do you want it, or keep yours?", 1)] and not w.trash, say)
waits = ct.desk({})["waiting"]
check("the desk says where both copies are, to look at", ct.comics_look(waits[0]["both copies"]["1"])[:2] == b"\xff\xd8", waits)
check("which counts as asked", len(waits) == 1 and waits[0]["asked"] != "not yet", waits)
check("its file is no stray", "is no stray" in refused(ct.comics_trash, {"paths": [f"{NEW}/Absolute Batman (2009) #1.cbz"]}) and ct.comics_downloads({})["processed"] == [])
check("asked again, the agent hears it has been", "Ali has been asked" in refused(ct.comics_get, {"series_id": BATMAN, "issues": [1]}))
r = ct.answer({**w.says(ALI, "yeah take it", to=w.messages[-1]), "yes": [waits[0]["question"]]})
check("his yes swaps it", r["done"] and w.trash == [w.file(BATMAN, 1)] and whole(w.file(BATMAN, 1)), r)

w, ct = fresh()
for n, odd in ((6, "zWater"), (7, "-005a"), (8, "-012cert"), (9, "-00fc"), (10, "a cover")):
    w.has(BATMAN, n, wide=200, odd=(odd,))
    w.post(BATMAN, n, "(digital)", wide=400, odd=("zzz-scanner",))
    ct.comics_get({"series_id": BATMAN, "posts": {str(n): found(BATMAN, n)}})
go()
say = "\n".join(t for t, _ in told())
check("the page a scanner signs with is no loss", "6: a sharper copy is in, digital." in say and w.trash == [w.file(BATMAN, 6)], (say, w.trash))
check("a page that's only named oddly is", all(f"- {n}, digital. One of your pages isn't in it.\n" in say for n in (7, 8, 9, 10)), say)

w, ct = fresh()
w.has(BATMAN, 2, 3, 4)
comic(w.file(BATMAN, 3), f"{BATMAN} 3", grey=True)
comic(w.file(BATMAN, 4), f"{BATMAN} 4", grey=True, scan=True)
w.post(BATMAN, 2, "(digital)", wide=700, grey=True)
w.post(BATMAN, 3, "(digital)", wide=700)
w.post(BATMAN, 4, "(digital)", wide=700, grey=True)
for n in ("2", "3", "4"):
    ct.comics_get({"series_id": BATMAN, "posts": {n: found(BATMAN, n)}})
go()
say = [t for t, _ in told()]
check("a sharper copy in black and white is no better than his in colour", say[0] == "I found other copies of **Absolute Batman (2024)**:\n- 2, digital. It's in black and white, yours isn't.\n- 3, digital. It's in colour, yours isn't.\nDo you want them, or keep yours?", say)
check("yellowed paper is no colour", "4: a sharper copy is in, digital." in say[1] and w.trash == [w.file(BATMAN, 4)], (say, w.trash))

w, ct = fresh()
w.has(BATMAN, 13, what="a page laid out for phones")
w.post(BATMAN, 13, "(digital)", wide=700)
ct.comics_get({"series_id": BATMAN, "posts": {"13": found(BATMAN, 13)}})
go()
check("a copy laid out another way is his to say", told() == [("I found another copy of **Absolute Batman (2024)** 13, digital. It's laid out unlike yours. Do you want it, or keep yours?", 1)], told())
ct.answer({**w.says(ALI, "keep mine", to=w.messages[-1]), "no": [ct.desk({})["waiting"][0]["question"]]})
check("his no is kept: it isn't fetched again", "he said no to another copy" in refused(ct.comics_get, {"series_id": BATMAN, "issues": [13]}), refused(ct.comics_get, {"series_id": BATMAN, "issues": [13]}))
r = ct.comics_get({"series_id": BATMAN, "issues": [13], **w.says(ALI, "ok get me the other batman 13 after all")})
check("until he asks for it himself", r["getting"], r)

w, ct = fresh()
w.has(BATMAN, 5)
w.post(BATMAN, 5, "same")
ct.comics_get({"series_id": BATMAN, "issues": [5], **w.says(ALI, "is there a better copy of absolute batman 5?")})
go()
check("the same release again is no better, and he hears so when he asked", told() == [("**Absolute Batman (2024)** 5: I found nothing better than what you have.", 0)] and len(w.trash) == 1 and w.trash[0].startswith(NEW), (told(), w.trash))
ct.comics_get({"series_id": BATMAN, "posts": {"5": found(BATMAN, 5)}})
go()
check("and nothing when he didn't", len(told()) == 1, told())

w, ct = fresh()
w.has(BATMAN, 5, wide=300, scan=True)
w.post(BATMAN, 5, "(digital)", wide=290)
ct.comics_get({"series_id": BATMAN, "issues": [5], **w.says(ALI, "get me the digital copy of absolute batman 5")})
go()
check("one he asked for goes in when it loses nothing", len(told()) == 1 and "5: a new copy is in, digital." in told()[0][0] and not ct.QUESTIONS, told())
w.has(BATMAN, 6, wide=400, scan=True)
w.post(BATMAN, 6, "tiny", wide=200)
ct.comics_get({"series_id": BATMAN, "issues": [6], **w.says(ALI, "absolute batman 6 too")})
go()
check("not when it's smaller: he's asked", told()[-1][0] == "I found another copy of **Absolute Batman (2024)** 6. Its pages are smaller than yours. Do you want it, or keep yours?", told())

w, ct = fresh()
w.has(SAGA, 12, what="saga 21")
w.has(SAGA, 13, what="saga 31")
w.post(SAGA, 12)
w.post(SAGA, 13)
ct.comics_get({"series_id": SAGA, "issues": [12], "wrong": True, **w.says(ALI, "saga 12 is the wrong comic, get the right one")})
go()
check("the right comic for a wrong one goes in when he said it's wrong", len(told()) == 1 and re.fullmatch(r"\*\*Saga \(2012\)\*\* 12 was another comic\. The right one is in\." + LINK, told()[0][0]) and w.trash == [w.file(SAGA, 12)], told())
ct.comics_get({"series_id": SAGA, "issues": [13], "wrong": True})
go()
check("and is a question when he didn't", told()[1:] == [("What you have as **Saga (2012)** 13 looks like another comic. I found the right one. Do you want it in its place, or keep yours?", 1)], told())

w, ct = fresh()
w.has(SAGA, 3, 4)
w.has(SAGA, 2, 5, what="saga 3")
comic(w.file(SAGA, 3), "saga 3", wide=400, extra=("a sketch",))
for n in (2, 5):
    w.post(SAGA, n, "again", what="saga 3")
    w.post(SAGA, n, "(digital)")
    ct.comics_get({"series_id": SAGA, "issues": [n], "wrong": {2: 3, 5: "4"}[n]})
go()
check("nor is it one when all of his is in another issue he has: then it's made right, and he hears what it was", re.fullmatch(r"\*\*Saga \(2012\)\*\* 2 was a second copy of 3\. The right one is in, digital\." + LINK, told()[1][0]), told())
check("only when it is", told()[0][0] == "What you have as **Saga (2012)** 5 looks like another comic. I found the right one, digital. Do you want it in its place, or keep yours?", told())
check("the wrong comic again is no answer to it", len(w.grabbed) == 4 and sorted(ct.JOBS["bad"].values()) == ["wrong", "wrong"], (w.grabbed, ct.JOBS["bad"]))
w.has(SAGA, 6, what="saga 9")
ct.comics_get({"series_id": SAGA, "issues": [6], "wrong": True})
go()
check("with no right one to be had he hears that it's wrong", told()[2:] == [("**Saga (2012)** 6: what you have is another comic, and I can't find the right one right now.", 0)], told())
w.post(SAGA, 6)
ct.comics_get({"series_id": SAGA, "issues": [6], "wrong": 6})
go()
check("naming the issue itself proves nothing", "What you have as **Saga (2012)** 6 looks like another comic." in told()[-1][0], told())

w, ct = fresh()
w.holds = 1000
w.has(BATMAN, 5, wide=200)
w.post(BATMAN, 5, wide=400)
ct.comics_get({"series_id": BATMAN, "posts": {"5": found(BATMAN, 5)}})
go()
check("what CLU's trash couldn't hold is asked, and said to be for good", told()[0][0] == "I found another copy of **Absolute Batman (2024)** 5. It has every page of yours. Do you want it, or keep yours? Yours would be gone for good: that's more than I can keep."
      and ct.desk({})["waiting"][0]["asked"] != "not yet", (told(), ct.desk({})["waiting"]))

w, ct = fresh()
w.has(BATMAN, 5, wide=200)
comic(f"{NEW}/Absolute Batman (2024) #5.cbz", f"{BATMAN} 5", wide=400)
r = ct.comics_replace({"series_id": BATMAN, "swaps": [{"issue": 5, "path": f"{NEW}/Absolute Batman (2024) #5.cbz"}], "proven": True})
check("only the job can say a copy is proven, the agent can't", "question" in r and not w.trash, r)

w, ct = fresh()
w.has(BATMAN, 5, wide=200)
w.post(BATMAN, 5, wide=400)
ct.comics_get({"series_id": BATMAN, "posts": {"5": found(BATMAN, 5)}})
ct.tend()
ct.RULINGS.append({"at": clock.time(), "words": "no leave batman alone", "keeps": [f"replace {w.file(BATMAN, 5)}"]})
go()
check("his no while it's coming is heeded", not told() and w.trash == [f"{NEW}/Absolute Batman (2009) #5.cbz"], (told(), w.trash))

# --- when things go wrong -------------------------------------------------------------------------------------------------
w, ct = fresh()
w.has(SPIDEY, 130, gone=(4,))
w.post(SPIDEY, 130, "a", spoil=True)
w.post(SPIDEY, 130, "b")
ct.JOBS["looked"] = 0
for _ in range(400):
    CT[0].tend()
    CT[0] = load()  # comics-tools dies after every step
    clock.on += 10
    if not CT[0].running():
        break
check("a job outlives any number of restarts, and says things once", len(told()) == 2 and "130 is complete again. The first copy I got was damaged, the second is whole." in told()[1][0] and len(w.grabbed) == 2, (told(), w.grabbed))

w, ct = fresh()
w.has(SPIDEY, 130, gone=(4,))
w.post(SPIDEY, 130, "a")
ct.comics_get({"series_id": SPIDEY, "issues": [130]})
ct.tend(), ct.tend()
w.rows.clear()  # CLU has restarted, and what it had is lost
go()
check("a download CLU lost is taken again", w.grabbed == ["Ultimate Spider-Man 130 a"] * 2 and whole(w.file(SPIDEY, 130)), w.grabbed)

w, ct = fresh()
w.has(SPIDEY, 130, gone=(4,))
w.post(SPIDEY, 130, "a")
w.down = {"discord"}
ct.JOBS["looked"] = 0
for _ in range(100):
    try:
        ct.tend()
    except urllib.error.URLError:
        pass
    clock.on += 10
w.down = set()
for _ in range(200):
    ct.tend()
    clock.on += 10
check("with Discord away the work goes on, and he hears of it after, once", len(told()) == 1 and "130 is complete again." in told()[0][0] and whole(w.file(SPIDEY, 130)), told())

w, ct = fresh()
w.has(SPIDEY, 130, gone=(4,))
w.has(SAGA, 1)
w.on_sale(SAGA, 2)
w.post(SAGA, 2)
w.post(SPIDEY, 130, "a")
real, ct.unsound = ct.unsound, lambda p, *a: real(p, *a) if "Saga" in p else {}["a bug"]
ct.comics_get({"series_id": SPIDEY, "issues": [130]})
ct.comics_get({"series_id": SAGA})
go()
check("an issue that trips over a fault of ours is stuck, not in the way", "2 is in." in told()[0][0] and "130 is taking longer than it should. I'm on it." in told()[1][0] and "stuck" in str(ct.comics_jobs({})), told())

w, ct = fresh()
w.has(SPIDEY, 130, gone=(4,))
w.post(SPIDEY, 130, "a")
comic(f"{NEW}/Ultimate Spider-Man (2000) #130.cbz", "an older try")
clock.on += 100
ct.comics_get({"series_id": SPIDEY, "issues": [130]})
go()
check("an older copy left in processed/ isn't taken for the new one", whole(w.file(SPIDEY, 130)) and zipfile.ZipFile(w.file(SPIDEY, 130)).read("Ultimate Spider-Man (2009) 130-004.jpg") == draw(f"{SPIDEY} 130/4"), told())

# --- eyes, for the agent and for him ----------------------------------------------------------------------------------------
w, ct = fresh()
w.has(BATMAN, 1, 2, gone=(3,))
w.has(SPAWN, 1, rating="Adults Only 18+")
w.has(SAGA, 1)
w.ages[w.folder(SAGA)] = 18
comic("/manga/Vagabond/Vagabond 1.cbz", "v")
size = lambda jpeg: Image.open(io.BytesIO(jpeg)).size  # noqa: E731
b = w.file(BATMAN, 1)
check("it sees a comic whole, a page of it large, two copies side by side, a series' covers", size(ct.comics_look({"path": b}))[0] > 1000 and size(ct.comics_look({"path": b, "page": "2"}))[1] > size(ct.comics_look({"path": b, "page": "2"}))[0]
      and size(ct.comics_look({"path": b, "with": w.file(BATMAN, 2)}))[0] > 1000 and size(ct.comics_look({"path": w.folder(BATMAN)}))[0] > 100)
check("a page that's missing is said to be", "404 no page 3" in refused(ct.comics_look, {"path": b, "page": 3}))
check("never inside what's rated 18+, or a manga without a rating", all("nobody looks inside" in refused(ct.comics_look, {"path": p}) for p in (w.file(SPAWN, 1), w.file(SAGA, 1), w.folder(SAGA), "/manga/Vagabond/Vagabond 1.cbz")))
ct.desk_post({"text": "Here's the page.", "picture": {"path": b, "page": 2}, "thread_id": THREAD})
ct.desk_post({"picture": {"covers": [b, w.file(SAGA, 1)]}})
ct.desk_post({"text": "Try this one", "picture": {"poster": "k0"}})
check("he gets pictures with a post, or alone", [x[1] for x in told()] == [1, 1, 1], told())
check("nor does he get one from inside what's 18+", "nobody looks inside" in refused(ct.desk_post, {"text": "x", "picture": {"path": w.file(SPAWN, 1)}}) and "rated 18+" in refused(ct.desk_post, {"text": "x", "picture": {"covers": [w.file(SPAWN, 1)]}}))

got = []


class Ear(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        got.append(email.message_from_bytes(f"Content-Type: {self.headers['Content-Type']}\r\n\r\n".encode() + self.rfile.read(int(self.headers["Content-Length"]))))
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'{"id": "1"}')

    def log_message(self, *a):
        pass


def serve(handler):
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{s.server_port}"


spec = importlib.util.spec_from_file_location("real", PATH)
real = importlib.util.module_from_spec(spec)
spec.loader.exec_module(real)
real.call("POST", serve(Ear) + "/x", {"content": "héllo"}, pictures=[draw("a"), draw("b")])
parts = got[0].get_payload()
check("a post with pictures is the form Discord wants", [p.get_param("name", header="content-disposition") for p in parts] == ["payload_json", "files[0]", "files[1]"]
      and json.loads(parts[0].get_payload(decode=True)) == {"content": "héllo"} and parts[2].get_payload(decode=True) == draw("b") and parts[1].get_filename() == "1.jpg", got[0].as_string()[:300])
at = serve(ct.Handler)
with urllib.request.urlopen(at + "/comics/look?" + urllib.parse.urlencode({"path": b})) as r:
    check("a picture comes over HTTP as one", r.headers["Content-Type"] == "image/jpeg" and size(r.read())[0] > 1000)
with urllib.request.urlopen(at + "/comics/jobs") as r:
    check("and the rest as before", r.headers["Content-Type"].startswith("application/json") and json.load(r) == [])

# --- what he has read -------------------------------------------------------------------------------------------------------
w, ct = fresh()
w.has(SAGA, 1, 2, 3)
ct.library_read({"komga_id": "k0", "issues": [1, 2], "read": True, **w.says(ALI, "mark saga 1 and 2 as read")})
check("what he says he has read is marked", w.read == {"b0": "PATCH", "b1": "PATCH"}, w.read)
ct.library_read({"komga_id": "k0", "read": "false", **w.says(ALI, "I haven't read any of saga")})
check("or all of it unread", w.read["k0"] == "DELETE", w.read)
check("on his word alone", "neither his words" in refused(ct.library_read, {"komga_id": "k0", "read": True, **w.says(ALI, "thanks")}))
print(f"{count[0] - len(fails)} ok, {len(fails)} failed")
sys.exit(bool(fails))
