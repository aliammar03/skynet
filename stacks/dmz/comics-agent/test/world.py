"""A CLU, a Komga, a mangarr, a Weeb Central and a Discord made up here, with comics drawn here, for `jobs.py` and `changes.py`: they run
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
os.environ.update(COMICS_ALI=ALI, COMICS_CHANNEL=CHANNEL, COMICS_DESK=DESK, COMICS_BACK=BACK, DISCORD_BOT_TOKEN="d-token", KOMGA_API_KEY="k-key")
NEW, DAY = "/downloads/processed", 86400
SPIDEY, BATMAN, SAGA, SPAWN = 3, 1, 5, 6
NAMES = {SPIDEY: ("Ultimate Spider-Man", 2000, "Marvel"), BATMAN: ("Absolute Batman", 2024, "DC Comics"), SAGA: ("Saga", 2012, "Image Comics"), SPAWN: ("Spawn", 1992, "Image Comics")}
fails, count = [], [0]


def unfit(body, files):
    """What Discord would refuse of a message, by the limits it gives; or None."""
    cards, sizes = body.get("embeds", []), {"title": 256, "description": 4096, "url": 2048}
    links = [b for row in body.get("components", []) for b in row["components"]]
    text = lambda e: [e.get("title", ""), e.get("description", ""), e.get("author", {}).get("name", ""), e.get("footer", {}).get("text", "")]  # noqa: E731
    pictures = [e[k]["url"] for e in cards for k in ("image", "thumbnail") if k in e]
    return "no words" if not body["content"] and not cards and not files else "content" if len(body["content"]) > 2000 else "cards" if len(cards) > 10 or sum(len(x) for e in cards for x in text(e)) > 6000 \
        else "a card's" if any(len(e.get(k, "")) > n for e in cards for k, n in sizes.items()) or any(len(text(e)[2]) > 256 or len(text(e)[3]) > 2048 for e in cards) or not all(e.keys() - {"color"} for e in cards) \
        else "a link twice" if len({e["url"] for e in cards if "url" in e}) < sum("url" in e for e in cards) else "a colour" if any(not 0 <= e.get("color", 0) <= 0xFFFFFF for e in cards) \
        else "a picture" if any(u not in {f"attachment://{i + 1}.jpg" for i in range(files)} for u in pictures) or len(set(pictures)) < len(pictures) \
        else "a button" if len(links) > 5 or any(b["style"] != 5 or not b["url"].startswith("https://") or not 0 < len(b["label"]) <= 80 or len(b["url"]) > 512 for b in links) else None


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


# --- CLU, Komga, mangarr and Discord, made up -----------------------------------------------------------------
SITES = ("MangaDot", "Atsumaru", "WeebCentral")  # those mangarr reads, as it ranks them by itself


def weeb(title):
    """A series' address at Weeb Central; its chapters' begin alike."""
    return f"/series/{title.replace(' ', '')}"


def chapter(title, n):
    """The file mangarr makes of a chapter."""
    whole, _, part = str(n).partition(".")
    return f"/manga/mangarr/{title}/{title} Ch.{whole.zfill(4)}{'.' * bool(part)}{part}.cbz"


class World:
    def __init__(self):
        for d in ("/data", "/downloads", "/manga", "/state", "/wake"):
            for x in os.listdir(d):
                shutil.rmtree(f"{d}/{x}") if os.path.isdir(f"{d}/{x}") else os.remove(f"{d}/{x}")
        os.makedirs(NEW)
        os.makedirs("/downloads/temp")
        self.followed, self.issues, self.skipped, self.usenet, self.damaged = set(), {}, {}, {}, set()
        self.rows, self.ops, self.trash, self.claims, self.grabbed, self.messages, self.acts, self.read, self.failed = [], {}, [], [], [], [], [], {}, []
        self.shelf, self.ages, self.down, self.holds, self.files_at_once = set(), {}, set(), 10**9, True
        self.links, self.finished = {}, {}  # Komga's links of a manga, and how many of a series he has read
        self.ids, self.readlists, self.arcs = {}, {}, {}  # Komga's books, by file, and its reading lists; Metron's arcs
        self.series, self.out_there, self.ruled, self.commands, self.previews = {}, {}, [], [], {}  # mangarr's own; by title, the chapters each site has of what it hasn't; the copies it has given up on
        self.alone = {}  # by title and site, the chapters that site alone has
        self.official = {}  # by title, the chapters Weeb Central has in the official translation; None: it no longer says so
        self.profiles = [{"id": i + 1, "name": x, "isDefault": not i, "config": {"allowUpgrades": True, "minPages": 0, "preferredScanlators": first, "lowRes": {"width": wide, "action": "retry" if wide else "keep"}}}
                         for i, (x, wide, first) in enumerate((("Default", 1000, ["TCB"]), ("Webtoon", 800, ["Asura"]), ("Narrow", 0, ["TCB", "Asura"])))]
        self.narrow, self.late = set(), set()  # the chapters no site has wide enough; those whose file mangarr doesn't have at the next look, though their download's done
        self.slow, self.reads = 0, None  # how long Komga takes to read its folders, and when it will have
        self.unknown, self.waits = set(), set()  # series Metron's search doesn't find; those CLU waits for too long
        self.unlisted, self.takes = set(), {}  # comics CLU has yet to list; by issue, how many looks at a download it takes
        self.picky, self.said = False, {}  # Discord refuses every card; what Komga knows of a comic, by its file: title, writer, day, pages, what it's about
        self.metron, self.asked, self.off = {}, 0, set()  # by (series, issue), the page its cover is at Metron, when it has one, and how often that was asked for while it's away; what's switched off in CLU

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

    def arc(self, key, name, *issues, by="CBRO"):
        """An arc at Metron: (series, number) or (series, number, "Tie-In"), in reading order."""
        self.arcs[key] = {"name": name, "by": by if key.startswith("list/") else None, "issues": [
            {"series_id": sid, "series": NAMES[sid][0], "year": NAMES[sid][1], "number": str(n), "cover_date": "2009-05-06", "store_date": "", "part": part[0] if part else None} for sid, n, *part in issues]}

    def shelved(self, name):
        """What's on a reading list in Komga, as (series, number), in order."""
        at = {i: f for f, i in self.ids.items()}
        row = next((r["bookIds"] for r in self.readlists.values() if r["name"] == name), [])
        return [next((sid, re.sub(r".*#|\.cbz$", "", at[i])) for sid in NAMES if at[i].startswith(self.folder(sid) + "/")) for i in row]

    def on_sale(self, sid, *numbers, day="2009-05-06"):
        for n in numbers:
            self.issues.setdefault(sid, {})[str(n)] = {"cover_date": day, "store_date": day}

    def files(self):
        return {os.path.join(d, f) for root in ("/data", "/manga") for d, _, fs in os.walk(root) for f in fs if f.endswith(".cbz")}

    def lacks(self, sid):
        return [n for n in self.issues.get(sid, {}) if not os.path.exists(self.file(sid, n)) and n not in self.skipped.get(sid, ()) and self.issues[sid][n]["store_date"] <= today()]

    # mangarr
    def lists(self, title, *numbers, watched=True, **about):
        """A series of mangarr's, and chapters its sites have."""
        s = self.series.setdefault(title, {"id": len(self.series) + 1, "title": title, "path": title, "status": "ongoing", "monitorNew": "all", "profileId": 1, "metadata": {}, "addOptions": {"pending": False}, "chapters": {}, "sources": [
            {"id": i + 1, "moduleId": 2, "sourceId": f"s{i}", "sourceName": x, "lang": "en", "mangaUrl": weeb(title) if x == "WeebCentral" else title, "title": title, "chapters": 9, "effectivePriority": i, "consecutiveFailures": 0, "lastError": "", "lastSuccessAt": self.now()} for i, x in enumerate(SITES)]})
        s.update(about)
        for n in numbers:
            s["chapters"].setdefault(n, {"id": s["id"] * 10000 + int(n * 10), "seriesId": s["id"], "number": str(n), "numberSort": float(n), "monitored": watched, "state": "missing", "releases": []})
            c = s["chapters"][n]
            c["releases"] = c["releases"] or [self.copy(c, x) for x in s["sources"]]
        return s

    def copy(self, c, x, by="them"):
        """A chapter's copy at a site, by the series' link there; the publisher's own is one more, `by` its name."""
        own = by != "them"
        return {"id": c["id"] * 100 + x["id"] + 50 * own, "seriesSourceId": x["id"], "sourceName": x["sourceName"], "chapterUrl": x["mangaUrl"].replace("/series/", "/chapters/") + c["number"] + f"/{by}" * own, "scanlator": by, "removed": False}

    def prints(self, title, *numbers, site="MangaDot", by="MANGA Plus"):
        """The publisher's own copy of chapters is out, small, and a site has it."""
        s = self.series[title]
        for c in [s["chapters"][n] for n in numbers]:
            c["releases"].append(self.copy(c, next(x for x in s["sources"] if x["sourceName"] == site), by))

    def manga(self, title, *numbers, site="", by="them", **how):
        """Chapters of a manga come in: the copies mangarr was fetching, if it was, else the site's, `by` whom it is."""
        for n in numbers:
            c = self.lists(title, n)["chapters"][n]
            comic(chapter(title, n), **{"what": f"{title} {n}", "pages": 5, **how})
            r = next((r for r in c["releases"] if ((r["sourceName"], r["scanlator"]) == (site, by) if site else r["id"] == c.get("job", {}).get("release"))), {"id": 0, "sourceName": site, "scanlator": ""})
            c.update(state="imported", file={"relativePath": os.path.basename(chapter(title, n)), "sourceName": r["sourceName"], "scanlator": r["scanlator"], "pageCount": 5,
                                             "avgWidth": 1200, **({"releaseId": r["id"]} if r["id"] else {})})  # the average, which double pages raise
            c.setdefault("job", {"id": c["id"], "error": ""})["status"] = "completed"

    def loses(self, title, *numbers, why="the pages won't load"):
        """mangarr gives chapters up, each site's copy of them having failed."""
        for c in [self.series[title]["chapters"][n] for n in numbers]:
            c.update(state="failed", job={"id": c["id"], "status": "failed", "error": why, "updatedAt": self.now()})
            self.ruled += [{"id": c["id"] * 10 + i, "seriesId": c["seriesId"], "seriesSourceId": r["seriesSourceId"], "chapterUrl": r["chapterUrl"], "reason": why} for i, r in enumerate(c["releases"])]

    def now(self):
        return clock.strftime("%Y-%m-%dT%H:%M:%S.5Z", clock.gmtime(clock.time()))

    def fetching(self, title):
        """What mangarr is at of a series, and from which site."""
        return {n: c["job"]["site"] for n, c in self.series[title]["chapters"].items() if c.get("job", {}).get("status") == "queued"}

    def seek(self, s, ids=None):
        """mangarr's own choice, of these chapters or all it follows: the best site's copy, and of its copies the one by those the
        series' profile puts first, that it hasn't given up on; in place of a worse one too, and of one from a link that's gone."""
        site = {x["id"]: x["effectivePriority"] for x in s["sources"]}
        first = next((p["config"]["preferredScanlators"] for p in self.profiles if p["id"] == s["profileId"]), [])
        rank = lambda r: (site[r["seriesSourceId"]], next((i for i, by in enumerate(first) if re.search(by, r["scanlator"], re.I)), 99))
        for c in s["chapters"].values():
            if c["id"] not in ids if ids else not c["monitored"] or c["state"] == "cleaned":
                continue
            there = [r for r in c["releases"] if r["seriesSourceId"] in site]
            left = sorted((r for r in there if not self.is_ruled(r, c)), key=rank)
            his = next((rank(r) for r in there if r["id"] == c.get("file", {}).get("releaseId")), (99, 99) if ids or "file" not in c else (-1, 0))
            if left and c.get("job", {}).get("status") != "queued" and rank(left[0]) < his:
                c["job"] = {"id": c["id"], "status": "queued", "error": "", "site": left[0]["sourceName"], "release": left[0]["id"], "updatedAt": self.now()}

    def refresh(self, s):
        """mangarr reads the lists of a series' sites, as they are when it begins: asked again meanwhile, it's the same job."""
        at = next((i for i, run in enumerate(self.commands) if run["status"] == "queued" and run["series"] is s and "reads" in run), None)
        if at is None:
            at = len(self.commands)
            self.commands.append({"status": "queued", "series": s, "ids": None, "reads": [x["id"] for x in s["sources"]], "at": clock.time() + 5})
        return {"id": at, "status": "queued"}

    def read_list(self, s, x):
        """A new link's list has come: its copies, and the chapters it alone has."""
        if x["sourceName"] == "WeebCentral" and "weeb" in self.down:
            return x.update(lastError="timed out", consecutiveFailures=1)
        x["lastSuccessAt"], here = self.now(), (s["title"], x["sourceName"])
        for n in self.alone.get(here, ()):
            self.lists(s["title"], n, watched=s["monitorNew"] == "all")["chapters"][n]["releases"] = []
        others = {n for at, ns in self.alone.items() if at[0] == here[0] and at != here for n in ns}
        for n, c in s["chapters"].items():
            if n not in others:
                c["releases"].append(self.copy(c, x))

    def titled(self, url):
        """The work a site has at an address."""
        return next((t for t in (*self.out_there, *self.series) if url in (t, weeb(t))), url)

    def is_ruled(self, r, c):
        return any((b["seriesId"], b["seriesSourceId"], b["chapterUrl"]) == (c["seriesId"], r["seriesSourceId"], r["chapterUrl"]) for b in self.ruled)

    def mangarr(self, method, path, body, ask):
        path = path.removeprefix("/api/v1/")
        for s in self.series.values():  # one just added, whose sites' lists have come
            if s["addOptions"]["pending"] and clock.time() >= s["ready"]:
                self.lists(s["title"], *self.out_there.get(s["title"], ()), watched=s["monitor"] == "all", addOptions={"pending": False})
        for run in self.commands:
            if run["status"] == "queued" and clock.time() >= run["at"]:
                run["status"] = "completed"
                for x in run["series"].get("sources") or ():
                    if x["id"] in run.get("reads", ()) and not x.get("lastSuccessAt"):
                        self.read_list(run["series"], x)
                self.seek(run["series"], run["ids"])
        everyone = {c["id"]: c for s in self.series.values() for c in s["chapters"].values()}
        if path == "sources":
            return [{"moduleId": 2, "id": f"s{i}", "name": x, "lang": "en", "enabled": True} for i, x in enumerate(SITES)] + [{"moduleId": 2, "id": "s9", "name": "MangaDot", "lang": "fr", "enabled": False}]
        if path == "sources/search":
            return [{"sourceName": x, "results": [{"url": weeb(k) if x == "WeebCentral" else k, "title": k} for k in ("Another", *self.out_there)]} if x != "WeebCentral" or "weeb" not in self.down else {"sourceName": x, "results": [], "error": "timed out"} for x in SITES]
        if m := re.fullmatch(r"sources/2/(s\d)/manga", path):
            return {"details": {"author": "Him", "status": "ongoing"}, "chapters": [{"number": n, "scanlator": "them", "url": ask["url"].replace("/series/", "/chapters/") + str(n)} for n in self.out_there.get(self.titled(ask["url"]), ())]}
        if path == "modules":
            return [{"id": 1, "implementation": "anilist"}, {"id": 2, "implementation": "native"}]
        if path == "profiles":
            if method == "POST":
                self.profiles.append({**body, "id": len(self.profiles) + 1})
            return self.profiles[-1] if method == "POST" else self.profiles
        if m := re.fullmatch(r"profiles/(\d+)", path):
            self.profiles[int(m[1]) - 1] = body
            return body
        if path == "series/lookup":
            return {"results": [{"id": "77", "title": k, "year": 1998, "authors": ["Him"], "status": "ongoing", "format": "manhwa", "altTitles": ["The other name", "別の名"], "totalChapters": 90, "description": "Somebody climbs.", "coverUrl": "https://s4.anilist.co/1.jpg"} for k in self.out_there], "errors": []}
        if path.startswith("series/lookup/1/"):
            return {"id": path.rsplit("/", 1)[1], "format": "manhwa", "title": next(iter(self.out_there))}
        if path == "previews":
            at = 900 + len(self.previews)
            time.sleep(0.05)
            if at in self.previews:
                raise CT[0].Refused(500, "constraint failed: UNIQUE constraint failed: series.root_folder_id, series.path")
            self.previews[at] = body["source"]
            return {"seriesId": at, "created": True, "inLibrary": False}
        if m := re.fullmatch(r"read/chapters/9(\d)(\d+)(/pages/\d+)?", path):
            wide = {"s0": 900, "s1": 1400, "s2": 1200}[self.previews[900 + int(m[1])]["sourceId"]]
            return draw(path, wide if int(m[2]) not in self.narrow else 700) if m[3] else {"pages": [{}] * 9}
        if m := re.fullmatch(r"series/(9\d\d)(/chapters)?", path):
            if method == "DELETE":
                return self.previews.update({int(m[1]): None})
            return [{"id": int(f"9{int(m[1]) - 900}{int(n)}"), "numberSort": float(n)} for n in self.out_there[self.titled(self.previews[int(m[1])]["url"])]]
        if path == "series" and method == "POST":
            title = body.get("title") or next(iter(self.out_there))
            s = self.lists(title, addOptions={"pending": True}, ready=clock.time() + 40, **{k: body[k] for k in ("monitor", "monitorNew", "profileId")})
            picked = {x["sourceId"]: x["url"] for x in body["sources"]}
            s["sources"] = [{**x, "mangaUrl": picked[x["sourceId"]]} for x in s["sources"] if x["sourceId"] in picked]
            return s
        if path == "series":
            return [{**s, "stats": {"fileCount": sum("file" in c for c in s["chapters"].values())}} for s in self.series.values()]
        if m := re.fullmatch(r"commands/(\d+)", path):
            return {"id": int(m[1]), "status": self.commands[int(m[1])]["status"]}
        if path == "blocklist":
            return [b for b in self.ruled if b["seriesId"] == int(ask["seriesId"])]
        if path.startswith("blocklist/"):
            self.ruled = [b for b in self.ruled if b["id"] != int(path.split("/")[1])]
        if path == "wanted/missing":
            return {"items": [{**c, "seriesTitle": s["title"]} for s in self.series.values() for c in s["chapters"].values() if c["monitored"] and c["state"] != "cleaned" and "file" not in c]}
        if path == "queue":
            return {"items": [{**c["job"], "seriesId": s["id"], "seriesTitle": s["title"], "chapter": c["number"]} for s in self.series.values() for c in s["chapters"].values() if c.get("job", {}).get("status") == "queued"]}
        if path == "queue/bulk":
            for c in everyone.values():
                if c.get("job", {}).get("id") in body["ids"]:
                    del c["job"]
        if path == "chapters/monitor":
            for i in body["chapterIds"]:
                everyone[i]["monitored"] = body["monitored"]
        if not (m := re.fullmatch(r"series/(\d+)(/.*)?", path)):
            return None
        if not (s := next((s for s in self.series.values() if s["id"] == int(m[1])), None)):
            raise CT[0].Refused(404, "series not found")
        if m[2] == "/chapters":
            late, self.late = self.late, set()
            return [{**{k: v for k, v in c.items() if k != "file" or c["numberSort"] not in late}, "releases": [{**r, "blocklisted": self.is_ruled(r, c)} for r in c["releases"]]} for c in s["chapters"].values()]
        if m[2] == "/search":
            self.commands.append({"status": "queued", "series": s, "ids": body.get("chapterIds"), "at": clock.time() + 3})
            return {"id": len(self.commands) - 1, "status": "queued"}
        if m[2] == "/refresh":
            return self.refresh(s)
        if m[2] == "/sources/order":
            for x in s["sources"]:
                x["effectivePriority"] = body["linkIds"].index(x["id"])
        elif (m[2] or "").endswith("/replace"):
            old = next(x for x in s["sources"] if x["id"] == int(m[2].split("/")[2]))
            new = {**old, "id": max(x["id"] for x in s["sources"]) + 10, "mangaUrl": body["url"], "lastSuccessAt": None}
            s["sources"] = [new if x is old else x for x in s["sources"]]
            for c in s["chapters"].values():
                c["releases"] = [r for r in c["releases"] if r["seriesSourceId"] != old["id"]]
            self.refresh(s)
            return new
        elif m[2] == "/sources":
            s.setdefault("sources", []).append({"id": 9 + len(s["sources"]), "sourceId": body["sourceId"], "sourceName": body["sourceName"], "mangaUrl": body["url"], "title": "", "chapters": 0, "effectivePriority": 9, "consecutiveFailures": 0, "lastError": "", "lastSuccessAt": None})
            self.refresh(s)
        elif m[2] and method == "DELETE" and m[2].startswith("/sources/"):
            s["sources"] = [x for x in s["sources"] if x["id"] != int(m[2].rsplit("/", 1)[1])]
        elif method == "PUT":
            s.update(body)
        return s

    # the posts, and what becomes of them
    def post(self, sid, n, title="", size=50, score=85, fate="", site="usenet", **makes):
        """A post of an issue, on Usenet or GetComics. `fate`: "fails", "hangs", or "damaged" as CLU finds it; what it `makes`:
        how the comic in it is."""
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
                self.failed.append(r["post"])
                r.update(status="failed", error={"fails": "Aborted, cannot be completed", "damaged": "The post is damaged: 005.jpg"}[r["post"]["fate"]])
                if r["next"]:
                    self.take(r["sid"], r["issue"], r["next"])
            else:
                r["status"] = "complete"
                comic(f"{NEW}/{r['series']} ({self.issues[r['sid']][r['issue']]['cover_date'][:4]}) #{r['issue']}.cbz", **r["post"]["makes"])

    # Discord
    def says(self, who, text, to=None, at=DESK, pictures=(), embeds=(), components=()):
        clock.on += 1
        m = {"id": str((int(clock.time() * 1000) - 1420070400000) << 22), "author": {"id": who, "username": "x"}, "content": text, "at": at, "reactions": [], "pictures": pictures, "embeds": list(embeds), "components": list(components)}
        if to:
            m["referenced_message"] = to
        self.messages.append(m)
        return {"message_id": m["id"], "thread_id": at}

    def discord(self, method, path, body, ask, pictures):
        if path == "/users/@me":
            return {"id": BOT}
        place = lambda at: {"id": at, "guild_id": "1", "parent_id": CHANNEL if at != CHANNEL else None, "last_message_id": next((m["id"] for m in self.messages[::-1] if m["at"] == at), None)}  # noqa: E731
        if path == "/guilds/1/threads/active":
            return {"threads": [place(at) for at in (DESK, BACK, THREAD)]}
        if re.fullmatch(r"/channels/\d+/typing", path):
            return None
        if m := re.fullmatch(r"/channels/(\d+)", path):
            return place(m[1])
        if m := re.fullmatch(r"/channels/(\d+)/messages", path):
            if method == "POST":
                assert body["allowed_mentions"] == {"parse": []} and all(p[:2] == b"\xff\xd8" for p in pictures)
                if wrong := unfit(body, len(pictures)) or self.picky and body.get("embeds") and "a card":
                    raise CT[0].Refused(400, wrong)
                return {"id": self.says(BOT, body["content"], at=m[1], pictures=pictures, embeds=body.get("embeds", ()), components=body.get("components", ()))["message_id"]}
            return [x for x in self.messages if x["at"] == m[1] and int(x["id"]) < int(ask.get("before") or 2**63)][::-1][:int(ask["limit"])]
        if m := re.fullmatch(r"/channels/(\d+)/messages/(\d+)", path):
            return next(x for x in self.messages if x["id"] == m[2] and x["at"] == m[1])
        raise AssertionError(path)

    def known(self, f):
        title, writer, day, pages, about = self.said.get(f) or [None] * 5
        return {"metadata": {"number": re.sub(r".*(#|Ch\.0*)|\.cbz$", "", f), "title": title, "releaseDate": day, "summary": about, "authors": [{"name": writer, "role": "writer"}, {"name": "An Inker", "role": "inker"}] if writer else []},
                "media": {"pagesCount": pages}}

    def komga(self, method, path, body, ask):
        at = lambda f: "/books/Comics/clu/" + f.removeprefix("/data/") if f.startswith("/data/") else "/books/Manga/" + f.removeprefix("/manga/")  # noqa: E731
        if self.reads and clock.time() >= self.reads:
            self.shelf, self.reads = self.files(), None
        folders = sorted({os.path.dirname(f) for f in self.shelf})
        libraries = [{"id": "L1", "name": "Comics"}, {"id": "L2", "name": "Manga"}]
        if path.endswith("/libraries"):
            return libraries
        if m := re.search(r"/libraries/L(\d)$", path):
            return libraries[int(m[1]) - 1]
        if path.endswith("/scan"):
            self.reads = clock.time() + self.slow
        if m := re.search(r"/api/v1/series(?:/k(\d+))?$", path):
            rows = [{"id": f"k{i}", "name": os.path.basename(f), "url": at(f), "libraryId": "L2" if f.startswith("/manga/") else "L1", "booksCount": sum(os.path.dirname(x) == f for x in self.shelf),
                     "booksReadCount": self.finished.get(os.path.basename(f), 0), "booksInProgressCount": 0,
                     "metadata": {"title": os.path.basename(f), "ageRating": self.ages.get(f), "links": [{"label": x} if isinstance(x, str) else dict(zip(("label", "url"), x)) for x in self.links.get(os.path.basename(f), ("Wiki", "Chapters"))]}} for i, f in enumerate([*folders, *self.ages])]
            if m[1]:
                return rows[int(m[1])]
            return {"content": [r for r in rows if ask.get("library_id") in (None, r["libraryId"]) and ("read_status" not in ask or r["booksReadCount"])]}
        if path.endswith("/api/v1/books"):
            return {"content": []}
        if path.endswith("/books/list"):
            what, value = next((k, v["value"]) for k, v in body["condition"].items())
            return {"content": [{"id": self.ids.setdefault(f, f"b{len(self.ids)}"), "url": at(f), **self.known(f)} for f in sorted(self.shelf) if what == "libraryId" or f.startswith(folders[int(value[1:])] + "/")]}
        if m := re.search(r"/readlists(?:/(\w+))?$", path):
            if method == "POST":
                assert body["bookIds"] and body["ordered"] and body["name"] not in [r["name"] for r in self.readlists.values()], body
                i = f"r{len(self.readlists)}"
                self.readlists[i] = {"id": i, **body}
                return self.readlists[i]
            if m[1] and m[1] not in self.readlists:
                raise CT[0].Refused(404, "no such list")
            if method == "PATCH":
                self.readlists[m[1]].update(body)
            return self.readlists[m[1]] if m[1] else {"content": list(self.readlists.values())}
        if m := re.search(r"/(books|series)/(\w+)/read-progress$", path):
            self.read[m[2]] = method
        if path.endswith("/thumbnail"):
            return draw("a poster")
        return None

    def clu(self, method, path, body, ask):
        refuse = lambda status, why: (_ for _ in ()).throw(CT[0].Refused(status, why))  # noqa: E731
        sid = int((re.search(r"/api/series/(\d+)/", path) or [0, 0])[1])
        if path.startswith("/series/s-") and int(path[10:]) in self.waits:
            raise TimeoutError("timed out")
        if path.startswith("/series/s-"):
            return f'<img src="/static/logo.png"><img src="https://static.metron.cloud/media/issue/{path[10:]}/1-0.jpg"><a href="https://metron.cloud/series/{path[10:]}/"><a href="https://metron.cloud/series/its-name-1992/">'
        if path.endswith("/check-collection"):
            if not os.path.isdir(self.folder(sid)):
                refuse(404, "Series not mapped")
            there = {n: self.file(sid, n) for n in self.issues.get(sid, {})}
            return {"issue_status": {n: {"found": os.path.exists(f), "file_path": f if os.path.exists(f) else None} for n, f in there.items()}, "manual_status": {n: {"status": "skipped"} for n in self.skipped.get(sid, ())},
                    "found_count": 0, "total_count": len(there)}
        if path.endswith("/search-aliases"):
            return {"series_name": NAMES[sid][0]}
        if path == "/api/series/search":
            return {"series": [{"id": i, "name": n, "year_began": y, "publisher": h} for i, (n, y, h) in NAMES.items() if i not in self.unknown]}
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
            return [{"path": self.file(s, n), "number": n, "series_id": s, **i, "image": "https://static.metron.cloud/" + urllib.parse.quote(self.metron[s, n]) if (s, n) in self.metron else None}
                    for s in self.issues for n, i in self.issues[s].items() if os.path.exists(self.file(s, n)) and self.file(s, n) not in self.unlisted]
        if m := re.fullmatch(r"/api/skynet/arc/(\w+/\d+)", path):
            x = self.arcs.get(m[1]) or refuse(404, "Metron has nothing there, or does not answer")
            return {**x, "by": {"CBRO": "Comic Book Reading Orders", "LOCG": "League of ComicGeeks"}.get(x["by"])}  # its search has the initials
        if m := re.fullmatch(r"/api/reading-lists/metron-browse(-arcs)?", path):
            kind, key = ("arc", "results") if m[1] else ("list", "lists")
            return {"success": True, key: [{"id": int(k.split("/")[1]), "name": x["name"], **({"attribution_source": x["by"]} if key == "lists" else {})} for k, x in self.arcs.items() if k.startswith(kind) and ask["search"].lower() in x["name"].lower()]}
        if path in ("/api/get-sync-schedule", "/api/get-getcomics-schedule"):
            return {"next_run": "Not scheduled" if path in self.off else "2026-12-29 03:00:00"}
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
            for n in self.lacks(sid):  # GetComics only when Usenet has no post it may take; it never takes a failed one again
                good = [p for p in self.usenet.get((sid, n), []) if p["decision"] == "ACCEPT" and p not in self.failed]
                if good := [p for p in good if p["site"] == "usenet"] or good:
                    self.take(sid, n, good)
            self.ops["o1"] = 3
            return {"success": True, "op_id": "o1"}
        if path.startswith("/api/operation/"):
            self.ops["o1"] -= 1
            return {"operation": {"status": "running"} if self.ops["o1"] > 0 else None}
        if path == "/api/scan-downloads":
            self.files_at_once = True
            self.step()
        if path == "/api/delete-multiple" or path.endswith("/delete-file"):
            for f in body.get("targets") or [body["path"]]:
                self.trash.append(f)
                shutil.rmtree(f) if os.path.isdir(f) else os.remove(f)
            return {"success": True, "results": [{"success": True}]}
        if path == "/rename":
            if os.path.exists(body["new"]):
                raise CT[0].Refused(400, "Destination already exists")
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
        ask, where = dict(urllib.parse.parse_qsl(u.query)), next(k for k, v in {"discord": "discord.com", "komga": "komga", "mangarr": "mangarr:", "clu": "clu:", "metron": "static.metron.cloud", "weeb": "weebcentral.com", "anilist": "s4.anilist.co"}.items() if v in url)
        if where in self.down:
            self.asked += where == "metron"
            raise urllib.error.URLError("away")
        self.acts.append((method, u.path, body))
        if where == "discord":
            return self.discord(method, u.path.removeprefix("/api/v10"), body, ask, pictures)
        if where == "komga":
            return self.komga(method, u.path, body, ask)
        if where == "clu":
            return self.clu(method, u.path, body, ask)
        if where == "anilist":
            assert raw == "bytes"
            return draw("its cover at AniList", 180)
        if where == "metron":
            assert raw == "bytes"
            return draw(urllib.parse.unquote(u.path[1:]), 180)
        if where == "weeb":
            assert raw is True
            at = u.path.removesuffix("/full-chapter-list")
            title = self.titled(at)
            there, listed = self.official.get(title, ()), sorted({*self.out_there.get(title, ()), *self.series.get(title, {"chapters": ()})["chapters"]})
            mark = lambda n: "" if there is None else f'<img src="/static/images/chapter-badge{"-official" * (n in there)}.svg">'  # noqa: E731
            return "".join(f'<a href="https://weebcentral.com{at.replace("/series/", "/chapters/")}{n}" class="row">{mark(n)}<span>Chapter {n}</span></a>\n' for n in listed)
        return self.mangarr(method, u.path, body or {}, ask)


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
    """Another world, on a Monday at ten in the morning in Pakistan, whose look over the library is done."""
    clock.on = (4 * DAY + 5 * 3600 - time.time()) % (7 * DAY)
    W[0] = World()
    CT[0] = load()
    CT[0].JOBS["looked"] = clock.time()
    return W[0], CT[0]


def unsaid():
    """What he's to hear goes out as it stands: the agent lets it lie."""
    for t in CT[0].CHANGES["tell"].values():
        t["let"] = True
    CT[0].tell()


def spoken(news, words=None):
    """The agent tells him what it was given to, in its own words, or in those it came with: a post for each place. The rest of its news."""
    for place in dict.fromkeys(t["in"] for t in news.get("tell", ())):
        some = [t for t in news["tell"] if t["in"] == place]
        CT[0].desk_post({"tell": [t["tell"] for t in some], "text": words or "\n".join(t["what"] for t in some)})
    return {k: v for k, v in news.items() if k != "tell"}


def go(limit=3000):
    """Time passes until no job runs, and what came of them is told."""
    for _ in range(limit):
        CT[0].tend()
        unsaid()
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


def cards(since=0):
    """The cards of each of those posts, each as what's on it: label, title, words, facts, link; and its button."""
    return [[{"label": e.get("author", {}).get("name"), "title": e.get("title"), "words": e.get("description"), "facts": e.get("footer", {}).get("text"), "url": e.get("url"), "large": "image" in e,
              "button": next((b["label"] for row in m["components"] for b in row["components"] if b["url"] == e.get("url")), None)} for e in m["embeds"]] for m in W[0].messages[since:] if m["author"]["id"] == BOT]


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


LINK = r"https://komga\.aliammar\.net/series/k\d+"


def done():
    print(f"{count[0] - len(fails)} ok, {len(fails)} failed")
    sys.exit(bool(fails))
