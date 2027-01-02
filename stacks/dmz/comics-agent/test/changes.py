"""When the agent is woken, and for what: comics-tools' look at what changed (`NEWS`), over days that pass in seconds, in the
world `world.py` makes up. Run as `jobs.py` is: its first lines say how.
"""
import io
import os
import re
import shutil
import sys
import tomllib
import urllib.error
import urllib.request

from PIL import Image

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # which `python3 -I` leaves out
from world import (ALI, BACK, BATMAN, BOT, CHANNEL, CT, DESK, NEW, SAGA, THREAD, cards, check, clock, comic, done, fresh, load,  # noqa: E402
                   refused, serve, spoken, today, told, unsaid, weeb, whole)

BELL = "/wake/cronjob.toml"
NOTHING = {"nothing": "all is as it was"}
VAGABOND = "/manga/mangarr/Vagabond"


def bell():
    """The prompt OpenAB is to wake the agent with, or None."""
    if not os.path.exists(BELL):
        return None
    with open(BELL, "rb") as f:
        return next(iter(tomllib.load(f).get("jobs", [])), None)


def hour():
    """Of the day, in Pakistan."""
    return (clock.time() / 3600 + 5) % 24


def hours(n, step=60, comes=True, week=False):
    """Time passes, whatever runs, and the agent comes when it's rung (unless it can't), tells him what it's given to tell, sees to the
    rest and says so. When it was rung, and what it was given but for that; a digest's, only with `week`."""
    end, was, rung = clock.on + n * 3600, bell(), []
    while clock.on < end:
        CT[0].tend()
        if (now := bell()) != was and now:
            if r := spoken(CT[0].changes({})) if comes else now:
                rung.append((hour(), r))
            if comes:
                CT[0].seen_to({})
                now = None
        was = now
        clock.on += step
    return [(h, r) for h, r in rung if week or list(r) != ["week"]]


def attempted(fn, *a):
    """What a call fails with."""
    try:
        return fn(*a)
    except Exception as e:  # noqa: BLE001 - whatever it is
        return f"{type(e).__name__}: {e}"


def till(h, step=60, **how):
    """On to an hour of the day."""
    return hours((h - hour()) % 24, step, **how)


# --- the library as it stands, and what comes to it ---------------------------------------------------------------------
w, ct = fresh()
w.has(SAGA, 1, 2)
w.manga("Vagabond", 1, 2)
w.manga("Vagabond", 3, gone=(2,))
w.links["Vagabond"], w.finished["Saga (2012)"] = (), 2
w.lists("Vagabond", 4)
w.loses("Vagabond", 4)
comic(f"{NEW}/a stray 1.cbz", "x")
w.shelf = w.files()
clock.on += 1200
rung = hours(20)
check("what stands at the first look is no news", rung == [] and ct.changes({}) == NOTHING and not told(), (rung, ct.CHANGES["due"], told()))

w, ct = fresh()
w.has(SAGA, 1, 2, 3)
w.manga("Vagabond", 1, 2)
w.shelf = w.files()
rung = hours(200, 600)
check("a week in which nothing changes never wakes it, and says nothing", rung == [] and not told() and not w.grabbed and not os.path.exists(BELL), (rung, told(), w.grabbed))
till(3)
w.on_sale(SAGA, 4)
w.rows.append({"download_id": "n1", "status": "complete", "series": "Saga", "issue": "4", "skynet_post": ["Saga 4 (digital)", 5], "post": {"site": "usenet"}})
comic(w.file(SAGA, 4), f"{SAGA} 4")
w.said[w.file(SAGA, 4)] = "Chapter Four", "B. K. V.", "2012-06-13", 22, "Somebody is born."
w.finished["Saga (2012)"] = 1
night = till(8, comes=False)
(at, b), = hours(0.3, 10, comes=False)
check("what CLU brings at night wakes the agent ten minutes into the day: a minute or two ahead, in the back room, by a prompt that names nothing", night == [] and not told() and 8.15 < at < 8.25 and b["thread_id"] == BACK
      and b["channel"] == CHANNEL and b["timezone"] == "Asia/Karachi" and 1.5 <= (int(b["schedule"].split()[0]) + 60 * int(b["schedule"].split()[1]) - at * 60) <= 2.5 and "Saga" not in str(b), (night, told(), at, b))
r = ct.changes({})
check("it's given what there is to tell, and what his card will say", [{k: v for k, v in t.items() if k != "tell"} for t in r["tell"]] == [{"what": "**Saga (2012)** 4 is in, digital.", "in": "the desk in #comics", "card": [
    {"card": "Saga (2012) #4", "called": "Chapter Four", "facts": "B. K. V. · 22 pages · 13 June 2012 · you've read 1 · digital", "about": "Somebody is born."}]}], r)
spoken(r, "Look who's up. Four is here. 🍼")
check("and he hears it in its words, with the cover", told() == [("Look who's up. Four is here. 🍼", 1)] and [{**x, "url": x["url"][:38]} for x in cards()[0]] == [{"label": "New on your shelf", "title": "Saga (2012) #4", "words": "*Chapter Four*",
      "facts": "B. K. V. · 22 pages · 13 June 2012 · you've read 1 · digital", "url": "https://komga.aliammar.net/series/k0", "large": True, "button": "Read it"}], (told(), cards()))
ct.seen_to({})
w.finished.clear()
while not ct.CHANGES["due"].get("comics"):
    hours(0.1, 10, comes=False)
r = ct.changes({})
im = Image.open(io.BytesIO(ct.comics_look({"came": 1})))
check("whether it's what it's filed as is the agent's to see, its cover large, and no other", im.width < 560 and im.height > 760 and refused(ct.comics_look, {"came": 2})[:3] == "404", im.size)
check("it's given what came, once", r == {"comics": [{"series": "Saga (2012)", "folder": w.folder(SAGA), "told": True, "issues": "4"}]} and bell() is None and ct.seen_to({}) == {"done": 1} and hours(30, 300) == [] and ct.changes({}) == NOTHING, r)

till(9)
n, w.takes = len(told()), {str(i): (i - 4) * 25 for i in range(5, 12)}
for i in range(5, 12):
    w.on_sale(SAGA, i)
    w.post(SAGA, i, "(digital)")
ct.comics_get({"series_id": SAGA, **w.says(ALI, "get me the rest of saga")})
w.says(BOT, "They're on their way.")
rung = hours(0.5)
rung += hours((ct.CHANGES["at"]["comics"] - clock.time()) / 3600 + 0.02)
some = len(w.files())
rung += hours(9)
check("a series that comes in bit by bit is news once, after its card", 4 < some < 11 and len(told()) == n + 2 and "5 to 11 are in" in told()[-1][0]
      and [r for _, r in rung] == [{"comics": [{"series": "Saga (2012)", "folder": w.folder(SAGA), "told": True, "issues": "5 to 11"}]}], (some, rung, told()))

w, ct = fresh()
w.has(SAGA, 1, 2)
hours(1)
w.on_sale(SAGA, 3)
odd = "/data/Dynamite/Another Comic (2019)/Another Comic (2019) #7.cbz"
w.unlisted.add(w.file(SAGA, 3))
comic(w.file(SAGA, 3), f"{SAGA} 3")
comic(odd, "x")
rung = hours(1.4)
early = told()
w.unlisted.clear()
rung += hours(5)
check("one CLU has yet to list isn't the agent's to tell of, one it never lists is", not early and [t.split(" [")[0] for t, _ in told()] == ["**Saga (2012)** 3 is in."]
      and sorted((x["issues"], x["told"]) for _, r in rung for x in r["comics"]) == [("3", True), ("7", False)], (early, told(), rung))

w, ct = fresh()
w.has(SAGA, 1)
hours(1)
w.on_sale(SAGA, *range(2, 9))
w.metron = {(SAGA, str(n)): f"{SAGA} {n}/{n == 3:d}" for n in range(2, 8)}  # 3's is its second page, behind a scanner's own
for n, what, how in ((2, 2, {}), (3, 3, {"scan": True}), (4, 1, {}), (5, 5, {"pages": 8}), (6, 6, {"pages": 140}), (7, 7, {}), (8, 8, {})):
    comic(w.file(SAGA, n), f"{SAGA} {what}", **{"pages": 22, **how})
rung = hours(5)
check("a comic that wears its issue's cover and is as long as an issue is nobody's to look at; another issue's, a preview, a collected edition and one whose cover Metron hasn't are the agent's",
      "2 to 8 are in" in told()[0][0] and [x["issues"] for _, r in rung for x in r["comics"]] == ["4 to 6 and 8"], (told(), rung))
w.on_sale(SAGA, 9, 10, 11)
w.metron.update({(SAGA, str(n)): f"{SAGA} {n}/0" for n in (9, 10, 11)})
w.down = {"metron"}
for n in (9, 10, 11):
    comic(w.file(SAGA, n), f"{SAGA} {n}", pages=22)
rung = hours(6)
check("while Metron is away, what comes is the agent's to look at, and it's asked for one cover only", [x["issues"] for _, r in rung for x in r["comics"]] == ["9 to 11"] and w.asked == 1, (rung, w.asked))

w, ct = fresh()
w.has(SAGA, 1)
hours(1)
w.on_sale(SAGA, 2)
comic(w.file(SAGA, 2), f"{SAGA} 2", gone=(3,))
w.post(SAGA, 2, "(digital)")
hours(3)
check("one that came with pages missing is made whole before he hears of it", whole(w.file(SAGA, 2)) and len(told()) == 1 and "2 is in" in told()[0][0], told())

w, ct = fresh()
w.has(SAGA, 1)
hours(1)
w.on_sale(SAGA, 2, 3)
sought = lambda: sum(p == f"/api/series/{SAGA}/check-missing" for _, p, _ in w.acts)  # noqa: E731
rung = hours(22, 120)
check("a new issue nobody has posted is sought every six hours, night and day, without a word", rung == [] and not told() and sought() == 4, (rung, told(), sought()))
w.post(SAGA, 2)
hours(6, 120)
check("and is in within six hours of being posted", len(told()) == 1 and "2 is in." in told()[0][0], told())
rung = hours(48, 300)
lacks = {"missing": [{"series": "Saga", "series_id": SAGA, "cover year": "2009", "issues": "3"}]}
check("one that's nowhere in two days is the agent's to find, by day", [r for _, r in rung if "missing" in r] == [lacks] and 8 <= rung[-1][0] < 23, rung)
again = lambda: [{"missing": [{**lacks["missing"][0], "seen to before": ct.pkt(ct.CHANGES["heard"]["missing"][f"{SAGA} 3"][0])[:6]}]}]  # noqa: E731
then, rung = again(), hours(8 * 24, 600)
check("again a week later, with the day it was seen to", [r for _, r in rung] == then, (rung, then))
was, then, rung = sought(), again(), (hours(26 * 24, 1200), hours(5 * 24, 1200))
check("then once a month, and it's left to CLU's own search", [[r for _, r in x] for x in rung] == [[], then] and sought() == was, (rung, then, was, sought()))
w.on_sale(SAGA, 3, day=today(400))
hours(1)
check("and never once it's no longer so", ct.CHANGES["due"]["missing"] == {} and hours(40 * 24, 3600) == [], ct.CHANGES["due"])

w, ct = fresh()
w.has(SAGA, 1)
w.on_sale(SAGA, 2)
hours(8 * 24, 1200)
w.files_at_once = False
w.acts.clear()
comic(f"{NEW}/Another Comic 7.cbz", "x")
comic(f"{NEW}/Saga (2012) #2.cbz", f"{SAGA} 2")
hours(0.1)
young = any(p == "/api/scan-downloads" for _, p, _ in w.acts)
rung = hours(5)
check("what waits in processed/ is filed if CLU wants it; the rest is the agent's, an hour later", not young and os.path.exists(w.file(SAGA, 2)) and [r["strays"] for _, r in rung if "strays" in r] == [[{"path": f"{NEW}/Another Comic 7.cbz"}]], (os.listdir(NEW), rung))

w, ct = fresh()
w.has(SAGA, 1)
w.on_sale(SAGA, 2, 3)
w.files_at_once = False
odd, other = f"{NEW}/The Beginning (2012).cbz", f"{NEW}/Another Comic 2.cbz"
comic(odd, f"{SAGA} 2")
comic(other, "x")
hours(0.05)
check("the tools' own search for what he lacks takes no file for its find that waited here before", len(ct.running()) == 1 and ct.spoken_for() == set(), (ct.comics_jobs({}), ct.spoken_for()))
w.post(SAGA, 3, fate="hangs")
given = ct.comics_get({"series_id": SAGA, "posts": {"2": [odd]}})
hours(1)
check("and a copy the agent names goes before that search", given["getting"] == {"Saga (2012)": ["2"]} and len(told()) == 1 and "2 is in." in told()[0][0]
      and whole(w.file(SAGA, 2)) and not w.grabbed and os.listdir(NEW) == [os.path.basename(other)], (given, told(), w.grabbed, os.listdir(NEW)))
hours(7)
comic(odd, f"{SAGA} 3")
check("unless it has one coming", len(w.rows) == 1 and "on its way already" in refused(ct.comics_get, {"series_id": SAGA, "posts": {"3": [odd]}}), (w.rows, ct.comics_jobs({})))

w, ct = fresh()
w.has(SAGA, 7)
hours(1)
at, folder = w.file(SAGA, 7), w.file(SAGA, 7)[:-4] + "_folder"
os.rename(at, at[:-4] + ".zip")
os.mkdir(folder)
os.utime(folder, (clock.time(), clock.time()))
rung, still = hours(20, 300), os.path.isdir(folder)
rung += hours(8, 300)
check("an issue left open in CLU's editor is put back after a day; he hears of it, and nothing else does", still and whole(at) and w.trash == [folder] and rung == [] and [t for t, _ in told()] == [
    "**Saga (2012)** 7 was left open in CLU's editor, so I've put it back as it was. What you had changed in it is in CLU's trash."], (still, told(), w.trash, rung))

w, ct = fresh()
w.has(BATMAN, 1, scan=True)
w.has(BATMAN, 2)
w.post(BATMAN, 1, "(digital)", wide=400)
w.post(BATMAN, 2, "(digital)")
w.post(BATMAN, 2, "c2c", wide=400)
hours(2)
check("a comic with small pages gets a sharper digital copy by itself, and he hears only of one that's better", [t.split(" [")[0] for t, _ in told()] == ["**Absolute Batman (2024)** 1: a sharper copy is in, digital."] and len(w.grabbed) == 2, (told(), w.grabbed))
rung = hours(24 * 15, 1200)
check("and each post is tried once", len(w.grabbed) == 2 and len(told()) == 1 and rung == [], (w.grabbed, rung))

w, ct = fresh()
w.has(SAGA, 1)
till(1)
w.on_sale(SAGA, 2, 3)
for n in (2, 3):
    w.post(SAGA, n)
ct.comics_get({"series_id": SAGA, "issues": [2]})
hours(2)
by_night = told()
check("what he didn't ask for waits for the day", not by_night and os.path.exists(w.file(SAGA, 2)), by_night)
refused(ct.comics_get, {"series_id": SAGA, "issues": [2], **w.says(ALI, "get me saga 2", at=THREAD)})
hours(0.2, 10)
check("unless he asks for it meanwhile: then he hears it at once, where he asked", len(told()) == 1 and "2 is in." in told()[0][0] and w.messages[-1]["at"] == THREAD, told())

w, ct = fresh()
w.has(SAGA, 1)
hours(1)
w.on_sale(SAGA, 2)
w.post(SAGA, 2, fate="hangs")
rung = hours(12, 120)
check("one that hangs is the agent's: it isn't started over and over", [list(r) for _, r in rung] == [["stuck"]] and len(w.grabbed) == 1 and not told(), (rung, w.grabbed, told()))

# --- manga ------------------------------------------------------------------------------------------------------------------
w, ct = fresh()
w.manga("Vagabond", 1)
w.lists("Vagabond", 2, 3, 4, 5, 6, watched=False)
w.shelf = w.files()
till(2)
r = ct.manga_fill({"series_id": 1, "numbers": [2, "3", 9], "thread_id": THREAD})
check("chapters it asks for are fetched from the best site, and it's told which no site has", (r["fetching"], r["no site lists"]) == ("2 and 3", "9") and w.fetching("Vagabond") == {2: "MangaDot", 3: "MangaDot"}, (r, w.fetching("Vagabond")))
w.manga("Vagabond", 2)
hours(1.4)
w.manga("Vagabond", 3, gone=(1,))
w.late = {3}
rung = hours(0.1)
check("they wake it as the last is in, at night too, with where he asked and what isn't whole, and Komga has them by then", f"{VAGABOND}/Vagabond Ch.0002.cbz" in w.shelf and len(rung) == 1 and rung[0][0] < 3.5 and rung[0][1] == {"downloads": [
    {"series": "Vagabond", "series_id": "1", "folder": VAGABOND, "got": "2 of 2", "chapters that came": "2 and 3", "not whole": {"Vagabond Ch.0003.cbz": "has one page missing: 1"}, "asked in": THREAD}]}, rung)
rung = till(10)
check("their card is the agent's to write, and it isn't rung again", not told() and rung == [], (told(), rung))
ct.manga_fill({"series_id": 1, "numbers": [4, 5], "thread_id": THREAD})
w.manga("Vagabond", 4)
w.loses("Vagabond", 5)
rung = hours(0.1, comes=False)
ct.changes({})
r = ct.manga_fill({"series_id": 1, "numbers": [5]})
ct.seen_to({})
hours(1)
tried = w.fetching("Vagabond")
w.manga("Vagabond", 5)
again = hours(0.1)
check("one mangarr had given up is sought anew, and wakes it again when it's in, for the same thread", len(rung) == 1 and "woken when it has ended" in r["next"] and tried == {5: "MangaDot"} and [(r["downloads"][0]["got"], r["downloads"][0].get("asked in")) for _, r in again] == [("1 of 1", THREAD)], (rung, r, tried, again))
till(1, 120)
ct.manga_fill({"series_id": 1, "numbers": [6]})
w.loses("Vagabond", 6)
night, rung = till(8, 120), hours(40, 300)
check("one that failed waits for the day and is told once, and an older thread isn't taken for its own", night == [] and [r for _, r in rung] == [{"downloads": [
    {"series": "Vagabond", "series_id": "1", "folder": VAGABOND, "got": "0 of 1", "failed": [{"chapters": "6", "why": "the pages won't load"}]}]}], (night, rung))
ct.manga_fill({"series_id": 1, "numbers": [6]})
w.series["Vagabond"]["chapters"][6]["monitored"] = True
r = ct.manga_stop({"series_id": 1})
rung = till(10)
check("one it stopped is no news, and isn't sought again", r == {"stopped": "6"} and rung == [] and w.fetching("Vagabond") == {} and not w.series["Vagabond"]["chapters"][6]["monitored"], (r, rung))
ct.manga_fill({"series_id": 1, "numbers": [6]})
w.series["Vagabond"]["chapters"][6]["job"]["error"] = "the site is down"
early, rung = hours(2.8), hours(1)
check("one whose site is down is told after three hours", early == [] and [r["downloads"][0]["failed"] for _, r in rung] == [[{"chapters": "6", "why": "on its way, after this: the site is down"}]], (early, rung))
w.manga("Vagabond", 6)
rung = hours(2)
check("… and when it comes after all, he hears of it", rung == [] and len(told()) == 1 and "**Vagabond** chapter 6 is in." in told()[0][0], (rung, told()))
r = ct.manga_fill({"series_id": 1, "numbers": [1, 2]})
check("what he has isn't fetched again unasked", r == {"he has": "1 and 2: name a source for another copy", "note": "nothing to fetch"} and w.fetching("Vagabond") == {}, r)
r = ct.manga_fill({"series_id": 1, "numbers": [1, 2], "source": "WeebCentral"})
order = [x["sourceName"] for x in sorted(w.series["Vagabond"]["sources"], key=lambda x: x["effectivePriority"])]
check("a copy of another site's comes from there, in place of his and to stay, and the sites are ranked as they were", w.fetching("Vagabond") == {1: "WeebCentral", 2: "WeebCentral"} and order == ["MangaDot", "Atsumaru", "WeebCentral"]
      and not w.series["Vagabond"]["chapters"][1]["monitored"], (r, w.fetching("Vagabond"), order))
w.manga("Vagabond", 1)
w.manga("Vagabond", 2, site="Atsumaru")
w.ruled.append({"id": 1, "seriesId": 1, "seriesSourceId": 3, "chapterUrl": "/chapters/Vagabond2", "reason": "low resolution: most pages are 784 px wide, the profile wants 1000; trying another source"})
rung = hours(3.2)
check("… and one that came from elsewhere after all is told", [(r["downloads"][0]["got"], r["downloads"][0]["failed"]) for _, r in rung] == [("1 of 2", [{"chapters": "2", "why": "the copy there is Atsumaru's; WeebCentral's: low resolution: most pages are 784 px wide, the profile wants 1000"}])] and len(told()) == 1, rung)
w.loses("Vagabond", 6, why="low resolution")
r = ct.manga_status({"series_id": 1, "numbers": "1,6"})
check("a chapter's copies are told apart", r["has"] == "1 to 6" and r["lacks"] == [] and r["folder"] == VAGABOND and r["chapters"]["1"]["his"]["source"] == "WeebCentral" and r["chapters"]["6"]["copies"][0]["ruled out"] == "low resolution", r)
check("another site takes the first one's place", ct.manga_sources({"series_id": 1, "sources": [["Atsumaru", "Vagabond"], ["MangaDot", "Vagabond (colour)"]]}) == {"sites": ["Atsumaru", "MangaDot"]}
      and [(x["sourceName"], x["mangaUrl"]) for x in sorted(w.series["Vagabond"]["sources"], key=lambda x: x["effectivePriority"])] == [("Atsumaru", "Vagabond"), ("MangaDot", "Vagabond (colour)")], w.series["Vagabond"]["sources"])
del w.series["Vagabond"]["sources"]
bare = ct.manga_status({"series_id": 1})["sites"]
ct.manga_sources({"series_id": 1, "sources": [["WeebCentral", "Vagabond"], ["MangaDot", "Vagabond"]]})
check("a series put back whole has no sites, till it's given some", bare == [] and [x["source"] for x in ct.manga_status({"series_id": 1})["sites"]] == ["WeebCentral", "MangaDot"], (bare, w.series["Vagabond"]["sources"]))

# the official translation, once it's out
w, ct = fresh()
w.manga("Berserk", 1, site="MangaDot")
w.manga("Vagabond", 1, 2, 3, 4, site="MangaDot")
w.manga("Vagabond", 5, 6, site="WeebCentral")
w.official, w.shelf = {"Vagabond": {1}}, w.files()
hours(1)
CT[0] = ct = load()
r = ct.manga_status({"series_id": 2})
check("what's official when it's first seen stays as it is, and it's known what isn't yet", w.fetching("Vagabond") == {} and r["not in the official translation yet"] == "2 to 6", r)
w.official = {"Berserk": None, "Vagabond": {1, 2, 3, 5}}
rung = hours(24, 300)
its = w.series["Vagabond"]
check("what has become official since is sent for from Weeb Central, whatever the order, also at the address his copy came from; nothing else is, and the sites are ranked as they were",
      rung == [] and w.fetching("Vagabond") == dict.fromkeys((2, 3, 5), "WeebCentral") and [x["sourceName"] for x in sorted(its["sources"], key=lambda x: x["effectivePriority"])] == ["MangaDot", "Atsumaru", "WeebCentral"]
      and [n for n, c in its["chapters"].items() if c["monitored"]] == [1, 4], (rung, w.fetching("Vagabond"), its))
w.manga("Vagabond", 2, 3, 5)
scans = len([p for _, p, _ in w.acts if p.endswith("/scan")])
rung = hours(8, 300)
r = ct.manga_status({"series_id": 2, "numbers": "5"})
check("it takes the old one's place, Komga reads it again, and nobody hears of it before Sunday", [list(r) for _, r in rung] == [["blind"]] and not told() and len([p for _, p, _ in w.acts if p.endswith("/scan")]) > scans and [(x["what"], x["series"], x["issues"]) for x in ct.ledger({})] == [("official", "Vagabond", "2, 3 and 5")]
      and r["not in the official translation yet"] == "4 and 6", (rung, told(), ct.ledger({}), r))
check("a series Weeb Central no longer says it of keeps none of the others from it, and is told", rung[0][1]["blind"][0]["can't look for"] == "official" and "no longer says" in rung[0][1]["blind"][0]["why"], rung)
w.lists("Vagabond", 7, watched=False)
ct.manga_fill({"series_id": 2, "numbers": [7]})
w.official = {"Vagabond": {1, 2, 3, 4, 5}}
hours(1, 300)
sent = w.fetching("Vagabond")
w.manga("Vagabond", 7)
rung = hours(1)
check("a series the agent is at waits, and it hears of its own", sent == {7: "MangaDot"} and [r["downloads"][0]["got"] for _, r in rung] == [("1 of 1")], (sent, rung))
hours(24, 300)
sent = w.fetching("Vagabond")
w.loses("Vagabond", 4, why="low resolution")
rung = hours(80, 600)
check("one that fails is the agent's, once, and isn't sent for again", sent == {4: "WeebCentral"} and [r for _, r in rung] == [{"downloads": [
    {"series": "Vagabond", "series_id": "2", "folder": VAGABOND, "sent for by itself": "the official translation", "got": "0 of 1",
     "failed": [{"chapters": "4", "why": "the copy there is MangaDot's; WeebCentral's: low resolution"}]}]}] and w.fetching("Vagabond") == {}, (sent, rung))
ct.manga_fill({"series_id": 2, "numbers": [5], "source": "WeebCentral"})
sent = w.fetching("Vagabond")
w.loses("Vagabond", 5, why="the pages won't load")
rung = till(12, 300)
check("a copy fetched again from where his came from, that doesn't come, isn't taken for his", sent == {5: "WeebCentral"} and [r["downloads"][0]["failed"] for _, r in rung] == [[{"chapters": "5", "why": "his old copy is still there; WeebCentral's: the pages won't load"}]], (sent, rung))
ct.manga_fill({"series_id": 2, "numbers": [4], "source": "WeebCentral"})
w.manga("Vagabond", 4)
ct.manga_fill({"series_id": 2, "numbers": [3], "source": "WeebCentral"})
said = refused(ct.manga_fill, {"series_id": 2, "numbers": [4], "source": "WeebCentral"})
check("a site's link isn't made new while chapters come by it", "still fetching" in said and w.fetching("Vagabond") == {3: "WeebCentral"}, (said, w.fetching("Vagabond")))
w.manga("Vagabond", 3)
del w.series["Berserk"]
hours(24, 600)
check("a series that's gone is forgotten", list(ct.CHANGES["official"]) == ["2"], ct.CHANGES["official"])

# a weekly manga's: the fans' copy first, the publisher's small one some days later, the book's pages in the end
w, ct = fresh()
FANS, SMALL = "not in the official translation yet", "official, in small pages till the book's are out"
where = lambda sid=1: {k: v for k, v in ct.manga_status({"series_id": sid}).items() if k in (FANS, SMALL)}
w.manga("Berserk", 1, 2, 3, 4, site="MangaDot")
w.manga("Punpun", 1, 2, site="MangaDot")
w.lists("Punpun", 3)
w.prints("Punpun", 3, by="VIZ Media")
w.manga("Punpun", 3, site="MangaDot", by="VIZ Media", wide=1100)
w.lists("Omniscient Reader", profileId=2)
w.manga("Omniscient Reader", 1, site="MangaDot")
w.prints("Berserk", 1, 2)
w.prints("Punpun", 1)
w.prints("Omniscient Reader", 1)
w.official, w.shelf = {"Punpun": {1, 2}}, w.files()
rung = hours(1, 300)
sent = {t: w.fetching(t) for t in w.series}
check("the publisher's own copy is sent for as soon as a site has it, but not in place of the book's, nor of a strip's", rung == [] and sent == {"Berserk": {1: "MangaDot", 2: "MangaDot"}, "Punpun": {}, "Omniscient Reader": {}}, (rung, sent))
check("mangarr takes it before the fans' by itself from then on, its small pages too, and a series can be kept from it", [(p["name"], p["isDefault"], p["config"]["lowRes"]["width"], p["config"]["preferredScanlators"][0] == ct.PUBLISHER, p["config"]["minPages"]) for p in w.profiles] == [
    ("Default", True, 750, True, 0), ("Webtoon", False, 800, False, 0), ("Narrow", False, 0, True, 0), ("Sharp", False, 1000, False, 0)], w.profiles)
w.manga("Berserk", 1, 2)
rung = hours(2, 300)
check("it's in the ledger as official, and known to be small", rung == [] and [(x["what"], x["issues"]) for x in ct.ledger({})] == [("official", "1 and 2")] and where() == {FANS: "3 and 4", SMALL: "1 and 2"}, (rung, ct.ledger({}), where()))
w.prints("Berserk", 3, by="VIZ Media")
w.prints("Berserk", 4)
w.ruled = [{"id": 1, "reason": "low resolution", **{k: w.series["Berserk"]["chapters"][4]["releases"][-1][k] for k in ("seriesSourceId", "chapterUrl")}, "seriesId": 1}]
w.seek(w.series["Berserk"])
sent = w.fetching("Berserk")
w.manga("Berserk", 3)
written = [p for m, p, _ in w.acts if "/profiles/" in p]
rung = hours(24, 300)
check("one mangarr has swapped by itself is noted, and not sent for, nor is one it has ruled out", sent == {3: "MangaDot"} and rung == [] and w.fetching("Berserk") == {} and [(x["what"], x["issues"]) for x in ct.ledger({})][0] == ("official", "3") and where() == {FANS: "4", SMALL: "1 to 3"}, (sent, rung, ct.ledger({}), where()))
check("mangarr's profiles are left alone once they're right", [p for m, p, _ in w.acts if "/profiles/" in p] == written, w.acts[-9:])
w.official = {"Berserk": {1, 4}, "Punpun": {1, 2, 3}}
hours(24, 300)
sent = w.fetching("Berserk")
w.manga("Berserk", 1, 4)
rung = hours(1, 300)
check("the book's pages take the place of either, but not of the publisher's own in full size", w.fetching("Punpun") == {} == where(2) and sent == {1: "WeebCentral", 4: "WeebCentral"} and rung == [] and [(x["what"], x["issues"]) for x in ct.ledger({})][:2] == [("official", "4"), ("the book's pages", "1")] and where() == {SMALL: "2 and 3"}, (sent, rung, ct.ledger({}), where()))
hours(48, 600)
check("… and stay", w.fetching("Berserk") == {}, w.fetching("Berserk"))
r = ct.manga_official({"series_id": 1, "soon": False, "thread_id": THREAD})
hours(0.1)
sent = w.fetching("Berserk")
w.manga("Berserk", 2, 3)
rung = hours(0.1)
check("he can have the fans' sharper pages till the book's are out", r["fetching"] == "2 and 3" and sent == {2: "MangaDot", 3: "MangaDot"} and [(r["downloads"][0]["got"], r["downloads"][0]["asked in"]) for _, r in rung] == [("2 of 2", THREAD)]
      and w.series["Berserk"]["profileId"] == 4 and where() == {FANS: "2 and 3"}, (r, sent, rung, where()))
w.official["Berserk"] = {1, 2, 4}
for _ in range(50):
    if not (sent := w.fetching("Berserk")):
        hours(0.5, 300)
w.manga("Berserk", 2)
hours(1)
check("… and those still come", sent == {2: "WeebCentral"} and [(x["what"], x["issues"]) for x in ct.ledger({})][:2] == [("official", "2"), ("swapped", "2 and 3")] and where() == {FANS: "3"}, (sent, ct.ledger({}), where()))
r = ct.manga_official({"series_id": 1, "soon": "true"}), ct.manga_official({"series_id": 2, "soon": False})
hours(0.2)
check("or the official as soon as it's out after all", "by itself" in r[0]["next"] and w.series["Berserk"]["profileId"] == 1 and w.fetching("Berserk") == {3: "MangaDot"} and "none" in r[1]["note"], (r, w.fetching("Berserk")))
w.manga("Berserk", 3)
w.lists("Berserk", 5, 6)
w.manga("Berserk", 5, 6, site="MangaDot")
w.prints("Berserk", 5, 6, by="Official")
for _ in range(50):
    if not (sent := w.fetching("Berserk")):
        hours(0.5, 300)
w.manga("Berserk", 5, wide=1100)
w.loses("Berserk", 6)
rung = hours(24, 300)
w.ruled, w.official["Berserk"] = [], {1, 2, 4, 5}
hours(49, 600)
check("one that fails is told once, and not sent for again; one that came in full size stays", sent == {5: "MangaDot", 6: "MangaDot"} and [(r["downloads"][0]["got"], r["downloads"][0]["failed"]) for _, r in rung] == [("1 of 2", [{"chapters": "6", "why": "his old copy is still there; MangaDot's: the pages won't load"}])]
      and w.fetching("Berserk") == {} and where() == {FANS: "6", SMALL: "3"}, (sent, rung, w.fetching("Berserk"), where()))
check("a strip has nothing to choose", "nothing to choose" in refused(ct.manga_official, {"series_id": 3, "soon": False}) and "true or false" in refused(ct.manga_official, {"series_id": 1}) and w.series["Omniscient Reader"]["profileId"] == 2)

w, ct = fresh()
w.out_there, w.down = {"Omniscient Reader": (1, 2, 3)}, {"weeb"}
found = ct.manga_search({"q": "omniscient reader"})
check("a search has the work, each site's copy, and the site that doesn't answer", found["works"][0]["anilist"] == "77" and found["works"][0]["also"] == ["The other name"] and [(c["source"], c.get("title") or c["error"]) for c in found["copies"]] == [
    ("MangaDot", "Omniscient Reader"), ("MangaDot", "Another"), ("Atsumaru", "Omniscient Reader"), ("Atsumaru", "Another"), ("WeebCentral", "timed out")], found)
seen = ct.manga_compare({"q": "omniscient reader"})["copies"]
check("the sites are compared by their own pages, and mangarr keeps nothing of it", [(c["chapters"], c["translators"], c["pages"]["3"]["sampled"][0]["px"]) for c in seen[:2]] == [(3, {"them": [1, 3]}, (900, 1350)), (3, {"them": [1, 3]}, (1400, 2100))]
      and list(w.previews.values()) == [None, None] and not w.series, (seen, w.previews))
w.down, w.official = set(), {"Omniscient Reader": {1, 2}}
seen = ct.manga_compare({"q": "omniscient reader", "numbers": "3"})["copies"]
check("Weeb Central's copy says which of its chapters are the official translation", [(c["source"], c.get("official")) for c in seen] == [("MangaDot", None), ("Atsumaru", None), ("WeebCentral", "1 and 2")], seen)
ct.manga_add({"anilist": 77, "sources": [["Atsumaru", "Omniscient Reader"], ["MangaDot", "Omniscient Reader"]], "thread_id": THREAD})
rung = hours(0.1)
added = w.series["Omniscient Reader"]
check("a series it adds is fetched once its sites' lists are in, from the site it put first, as the webtoon it is", rung == [] and w.fetching("Omniscient Reader") == {1: "Atsumaru", 2: "Atsumaru", 3: "Atsumaru"} and added["profileId"] == 2 and added["monitorNew"] == "all", (rung, added))
w.manga("Omniscient Reader", 1, 2, 3)
rung = hours(0.1)
check("… and wakes it once all of it is in", [(r["downloads"][0]["got"], r["downloads"][0]["asked in"]) for _, r in rung] == [("3 of 3", THREAD)] and not told(), rung)
w, ct = fresh()
w.out_there, w.official = {"Omniscient Reader": (1, 2, 3, 4)}, {"Omniscient Reader": {1, 2}}
everywhere = [[x, "/series/OmniscientReader" if x == "WeebCentral" else "Omniscient Reader"] for x in ("MangaDot", "Atsumaru", "WeebCentral")]
ct.manga_add({"anilist": 77, "sources": everywhere, "chapters": [1, 2, 3]})
clock.on += 45  # its sites' lists are in
ct.manga_fill({"series_id": 1, "numbers": [4], "source": "Atsumaru"})
hours(0.1)
sent = w.fetching("Omniscient Reader")
w.manga("Omniscient Reader", 1, 2, 3)
w.manga("Omniscient Reader", 4, site="MangaDot")
rung = hours(0.1)
check("of a series it adds, what's official comes from Weeb Central at once, the rest from its first site, and what it named one for from that, or it's told", sent == {1: "WeebCentral", 2: "WeebCentral", 3: "MangaDot", 4: "Atsumaru"}
      and [(r["downloads"][0]["got"], r["downloads"][0]["failed"]) for _, r in rung] == [("3 of 4", [{"chapters": "4", "why": "the copy there is MangaDot's"}])], (sent, rung))
hours(49, 600)
check("… once", w.fetching("Omniscient Reader") == {}, w.fetching("Omniscient Reader"))
w.lists("Omniscient Reader", 5, watched=False)
w.official = {"Omniscient Reader": {1, 2, 5}}
ct.manga_fill({"series_id": 1, "numbers": [5]})
hours(0.1)
check("a chapter filled in is the official one too", w.fetching("Omniscient Reader") == {5: "WeebCentral"}, w.fetching("Omniscient Reader"))
w, ct = fresh()
w.out_there, w.official, w.down = {"Omniscient Reader": (1, 2, 3)}, {"Omniscient Reader": {1, 2}}, {"weeb"}
ct.manga_add({"anilist": 77, "sources": everywhere})
hours(0.1)
sent = w.fetching("Omniscient Reader")
w.manga("Omniscient Reader", 1, 2, 3)
w.down = set()
hours(25, 300)
check("while Weeb Central doesn't answer they come from the others, and give way once it does", sent == dict.fromkeys((1, 2, 3), "MangaDot") and w.fetching("Omniscient Reader") == {1: "WeebCentral", 2: "WeebCentral"}, (sent, w.fetching("Omniscient Reader")))
w, ct = fresh()
w.out_there, w.narrow = {"Omniscient Reader": (1, 2, 3)}, {1}
ct.manga_compare({"q": "omniscient reader", "numbers": "1,3"})
ct.manga_add({"anilist": 77, "sources": [["Atsumaru", "Omniscient Reader"], ["MangaDot", "Omniscient Reader"]]})
check("one with chapters no site has wide enough gets the profile that takes them from the first site all the same", w.series["Omniscient Reader"]["profileId"] == 3, w.series["Omniscient Reader"]["profileId"])
w, ct = fresh()
w.out_there = {"Berserk": (1, 2, 3)}
ct.manga_add({"anilist": "none", "title": "Berserk", "sources": [["MangaDot", "Berserk"]], "chapters": [2, 3, 7]})
hours(0.1)
arc = w.fetching("Berserk"), w.series["Berserk"]["monitorNew"], [c["monitored"] for c in w.series["Berserk"]["chapters"].values()]
w.manga("Berserk", 2, 3)
rung = hours(0.1)
check("of an arc, only its chapters are fetched, and nothing after them", arc == ({2: "MangaDot", 3: "MangaDot"}, "none", [False] * 3) and [(r["downloads"][0]["got"], r["downloads"][0]["failed"]) for _, r in rung] == [("2 of 3", [{"chapters": "7", "why": "no site lists it"}])], (arc, rung))
w.series["Berserk"].update(path="Berserk of Gluttony", metadata={"altTitles": ["ベルセルク"]})
check("a manga is found by its name, its folder's and any other it goes by", [[x["name"] for x in ct.manga_library({"q": k})] for k in ("BERSERK", "berserk of gluttony", "ベルセルク", "Vagabond")] == [["Berserk"]] * 3 + [[]])
check("a chapter's number is told from its file, also when the manga has a # in its name", [ct.nth(p) for p in ("/manga/mangarr/#DRCL/#DRCL Ch.0003.cbz", "/manga/mangarr/20th Century Boys/20th Century Boys Ch.0007.5.cbz")] == ["3", "7.5"])
check("a site nobody knows is refused, with those there are", "MangaDot, Atsumaru, WeebCentral" in refused(ct.manga_add, {"anilist": 77, "sources": [["Asura", "x"]]}))

w, ct = fresh()
w.manga("Vagabond", 1, 2)
w.shelf = w.files()
hours(1)
w.slow = 1200
w.manga("Vagabond", 3)
w.manga("Vagabond", 4)
for _ in range(200):
    if not told():
        hours(0.02)
read = f"{VAGABOND}/Vagabond Ch.0004.cbz" in w.shelf
rung = hours(3)
check("the chapters mangarr brings are one card, once Komga has them, and wake nobody", read and rung == [] and len(told()) == 1 and told()[0][1] == 1
      and re.fullmatch(r"\*\*Vagabond\*\* chapters 3 and 4 are in\.", told()[0][0]), (read, rung, told()))
till(4)
w.manga("Vagabond", 5)
till(7.9)
night = len(told())
hours(1)
check("one that comes at night is told at eight", night == 1 and len(told()) == 2 and "chapter 5 is in." in told()[1][0], (night, told()))
os.rename(VAGABOND, VAGABOND + " (1998)")
os.rename(VAGABOND + " (1998)/Vagabond Ch.0004.cbz", VAGABOND + " (1998)/Vagabond Ch.0004.5.cbz")
hours(3)
os.remove(VAGABOND + " (1998)/Vagabond Ch.0002.cbz")
rung = hours(2)
comic(VAGABOND + " (1998)/A better group - Chapter 2.cbz", "fetched again", pages=6)
rung += hours(2)
check("chapters that only moved, have another number now or were fetched again are no news", len(told()) == 2 and rung == [], (told(), rung))
clock.on += ct.CHANGES["at"]["comics"] - clock.time() - 60
w.manga("Vagabond", 6, spoil=True)
rung = hours(0.05, 20)
w.manga("Vagabond", 6)
rung += hours(3)
check("one that's still being written isn't broken, but waits for the next look", len(told()) == 3 and "chapter 6 is in." in told()[2][0] and rung == [], (told()[2:], rung))
w.manga("Vagabond", 7, gone=(2,))
rung = hours(3)
check("one that isn't whole is the agent's, not a card", len(told()) == 3 and [r for _, r in rung] == [{"broken": [{"folder": VAGABOND, "wrong": "has one page missing: 2", "chapters": "7"}]}], (told(), rung))
w.lists("Vagabond", 8)
w.lists("Vagabond", 9, watched=False)
w.loses("Vagabond", 8, 9, why="the site is away")
short, idle = hours(5, 300), w.fetching("Vagabond")
hours(2.2, 300)
tried = w.fetching("Vagabond")
w.loses("Vagabond", 8, why="the site is away")
rung = hours(12, 300), hours(24, 300)
check("a chapter mangarr has given up is tried again after six hours, at every site; one nobody follows isn't", short == [] and idle == {} and tried == {8: "MangaDot"}, (short, idle, tried))
check("… and is the agent's once it has failed for a day", rung[0] == [] and [r["failed"] for _, r in rung[1]] == [[{"series": "Vagabond", "series_id": 1, "why": "on its way", "chapters": "8"}]], rung)

w, ct = fresh()
w.manga("Vagabond", 1)
w.shelf = w.files()
hours(1)
w.manga("One Piece", 1)
w.links["One Piece"] = ("Wiki",)
w.shelf = w.files()
rung = hours(23, 300), hours(30, 300)
check("a manga nobody linked to its chapters' titles is the agent's after a day", [[list(r) for _, r in x] for x in rung] == [[], [["unlinked"]]] and rung[1][0][1]["unlinked"][0]["lacks"] == ["chapters"], rung)
rung = [r["unlinked"] for _, r in hours(60 * 24, 6 * 3600) if "unlinked" in r]
check("… once: for some there is no such page, and next month there won't be either", rung == [], rung)
w.manga("Pokémon Adventures", 1)
w.links["Pokémon Adventures"] = (("Wiki", "https://bulbapedia.bulbagarden.net/wiki/Pok%C3%A9mon_Adventures_volume_1"),)
w.shelf = w.files()
rung = [r["unlinked"] for _, r in hours(3 * 24, 3600) if "unlinked" in r]
check("one that's filed by volume needs no list of chapters", rung == [], rung)

VOLUME = "{{Graphic novel list\n| VolumeNumber = 1\n| OriginalRelDate = August 3, 2007\n%s}}"
PAGES = {"List_of_Monster_chapters": VOLUME % "| ChapterList =\n{{Numbered list|start=1|{{Nihongo|\"Herr Dr. Tenma\"|x|y}}}}\n", "Uzumaki": VOLUME % "| ChapterListCol1 =\n* 1. {{Nihongo|\"The Spiral Obsession\"|x|y}}\n",
         "Pluto": VOLUME % "|ChapterList=\n* Act 1 : {{Nihongo|\"Mont Blanc\"|x|y}}\n", "Goodnight_Punpun": VOLUME % "| Summary = 1. Punpun meets Aiko.\n", "List_of_Naruto_volumes": "{{Main|List of Naruto chapters (Part I){{!}}List of ''Naruto'' chapters (Part I)}}",
         "List_of_Case_Closed_volumes": "{{:List of Case Closed volumes (1–20)}}", "Monster": "A manga by [[Naoki Urasawa]]."}
ct.wiki_page = lambda url, prop: {"wikitext": PAGES[url.partition("/wiki/")[2]]}
at = {s["name"]: s["komga_id"] for s in ct.library_shelf({"library": "Manga"})}


def linked(series, page):
    try:
        ct.manga_wiki({"komga_id": at[series], "chapters": f"https://en.wikipedia.org/wiki/{page}"})
        return True
    except ct.Refused as e:
        return e.status


got = {p: linked("One Piece", p) for p in PAGES}
check("Wikipedia's list of chapters is taken from wherever it stands, and only where it says which chapters a volume holds",
      got == {p: 404 if p in ("Goodnight_Punpun", "Monster") else True for p in PAGES}, got)
check("… but not for a manga that's filed by volume: its numbers aren't chapters'", linked("Pokémon Adventures", "List_of_Monster_chapters") == 409)

w, ct = fresh()
w.manga("Vagabond", 1, 2)
w.manga("One Piece", 1, 2)
w.lists("Berserk", 1, 2, 9, watched=False)
w.shelf = w.files()
hours(1)
w.manga("Vagabond", 4, 5.1, 5.2, 8)
w.lists("Vagabond", 0.5, watched=False)
w.lists("One Piece", 4, watched=False, monitorNew="none")
rung = hours(45, 600), hours(30, 600), hours(9 * 24, 3600)
lacks = {"series": "Vagabond", "series_id": 1, "chapters": "3, 6 and 7"}
check("a chapter none of a manga's sites has, though later ones are out, is the agent's after two days, and again a week later; not one that's there in parts, nor of a manga he doesn't follow or has nothing of",
      rung[0] == [] and [r for _, r in rung[1]] == [{"gaps": [lacks]}] and [[{k: v for k, v in x.items() if k != "seen to before"} for x in r["gaps"]] for _, r in rung[2]] == [[lacks]], rung)
w.manga("Vagabond", 3, 6, 7)
check("… until one of them has it", hours(40 * 24, 3600) == [] and not ct.CHANGES["seen"]["gaps"], ct.CHANGES["seen"])


def site_more(site, *names, down=()):
    """Chapter 3 is at one site alone, which the series doesn't have: the agent adds these sites, and has 3 fetched at once."""
    global w, ct
    w, ct = fresh()
    w.manga("Vagabond", 1, 2, 4)
    s, w.alone, w.down = w.series["Vagabond"], {("Vagabond", site): (3,)}, set(down)
    s["sources"] = s["sources"][:1]
    hours(1)
    added = ct.manga_sources({"series_id": 1, "sources": [[x, weeb("Vagabond") if x == "WeebCentral" else "Vagabond"] for x in ("MangaDot", *names)]})
    return added, ct.manga_fill({"series_id": 1, "numbers": [3]}), w.fetching("Vagabond"), len([run for run in w.commands if "reads" in run])


r = site_more("Atsumaru", "Atsumaru")
check("a site more that has it: once it's added, a fetch that's asked for at once finds it", r[0] == {"sites": ["MangaDot", "Atsumaru"]} and r[1].get("fetching") == "3" and "no site lists" not in r[1] and r[2:] == ({3: "Atsumaru"}, 1), r)
w.manga("Vagabond", 3)
rung = hours(1)
check("… and it comes without a word to him", [r["downloads"][0]["got"] for _, r in rung] == ["1 of 1"] and "asked in" not in rung[0][1]["downloads"][0] and told() == [], (rung, told()))
r = site_more("WeebCentral", "Atsumaru", "WeebCentral")
check("two sites more at once: the second is read too, though mangarr was at the first's list when it came", r[0] == {"sites": ["MangaDot", "Atsumaru", "WeebCentral"]} and r[2:] == ({3: "WeebCentral"}, 2), r)
r = site_more("WeebCentral", "WeebCentral", down=["weeb"])
check("one that doesn't answer is named, and not asked twice", r == ({"sites": ["MangaDot", "WeebCentral"], "not read yet": {"WeebCentral": "timed out"}}, {"no site lists": "3", "note": "nothing to fetch"}, {}, 1), r)

# --- what goes quiet, and the week --------------------------------------------------------------------------------------------
w, ct = fresh()
for n in range(1, 7):
    w.on_sale(SAGA, n, day=today(-7 * (8 - n)))
    w.on_sale(BATMAN, n, day=today(-7 * (8 - n)))
w.has(SAGA)
w.has(BATMAN)
os.makedirs(w.folder(SAGA))
os.makedirs(w.folder(BATMAN))
w.skipped = {s: {str(n) for n in range(1, 8)} for s in (SAGA, BATMAN)}
w.on_sale(BATMAN, 7, day=today(60))
w.lists("Vagabond", *range(1, 7))
for n, c in w.series["Vagabond"]["chapters"].items():
    c.update(state="cleaned", releaseDate=today(-3 * (8 - n)) + "T00:00:00Z")
for title, last, every, about in (("Berserk", 6, 3, {"status": "completed"}), ("One Piece", 6, 3, {"monitorNew": "none"}), ("20th Century Boys", 3, 3, {}), ("Pluto", 6, 30, {})):
    for n, c in w.lists(title, *range(1, last + 1), **about)["chapters"].items():
        c.update(state="cleaned", releaseDate=today(-every * (last - n) - min(every, 15)) + "T00:00:00Z")
rung = hours(7 * 24, 1200), hours(30 * 24, 3600)
check("a series that has had nothing for three times as long as usual is the agent's, once; not one that's over, has a date for its next, isn't followed, is new or comes monthly", rung[0] == [] and [x for _, r in rung[1] for x in r["quiet"]] == [
    {"series": "Saga", "series_id": str(SAGA), "is": "a comic", "last one": "6, 22 days ago", "usually": "every 7 days"},
    {"series": "Vagabond", "series_id": "1", "is": "a manga", "last one": "6, 22 days ago", "usually": "every 3 days"}], rung)

w, ct = fresh()
w.has(SAGA, 1)
w.manga("Vagabond", 1)
w.manga("One Piece", 1)
w.shelf = w.files()
hours(1)
w.off = {"/api/get-sync-schedule", "/api/get-getcomics-schedule"}
for x in w.series["Vagabond"]["sources"] + w.series["One Piece"]["sources"][1:]:
    x.update(consecutiveFailures=3, lastError="no such host")
rung = hours(40, 600), hours(30, 600)
check("CLU's nightly work switched off, and a manga none of whose sites answers, are the agent's after two days", rung[0] == [] and [r for _, r in rung[1]] == [{"deaf": [
    {"no longer looks for": "comics that come out", "why": "it's switched off in CLU"},
    {"no longer looks for": "comics he lacks, at night", "why": "it's switched off in CLU"},
    {"no longer looks for": "new chapters of Vagabond", "series_id": "1", "why": "MangaDot: no such host; Atsumaru: no such host; WeebCentral: no such host"}]}], rung)

w, ct = fresh()
w.has(SAGA, 1, 2, wide=300, extra=("sketch 1", "sketch 2"))
w.manga("Vagabond", 1)
w.shelf = w.files()
w.finished["Vagabond"] = 1
w.on_sale(SAGA, 4, 5)
w.on_sale(SAGA, 5, day=today(12))
rung = hours(6 * 24 + 12, 600, week=True)
check("a week in which nothing came, and nothing waits, has no digest, whatever is still nowhere", rung == [] and ct.ledger({}) == [], (rung, ct.ledger({})))
hours(13, 600)
w.lists("Vagabond", 9)
w.loses("Vagabond", 9)
w.on_sale(SAGA, 3)
comic(w.file(SAGA, 3), f"{SAGA} 3")
w.manga("Vagabond", 2)
ct.manga_fill({"series_id": 1, "numbers": [1], "source": "WeebCentral"})
hours(0.1)
w.manga("Vagabond", 1)
hours(30, 600)
ct.comics_trash({"series_id": SAGA, "issues": [3], **w.says(ALI, "bin saga 3 please")})
ct.comics_skip({"series_id": SAGA, "issues": [3]})
w.says(BOT, "It's gone.")
w.post(SAGA, 1, "(digital)", wide=400)
ct.comics_get({"series_id": SAGA, "issues": [1], **w.says(ALI, "is there a better copy of saga 1?")})
w.says(BOT, "I'll see.")
hours(2)
rung = hours(6 * 24, 600, week=True)
sundays = [(h, r["week"]) for h, r in rung if "week" in r]
check("on Sunday at eleven it gets what the week brought, what waits for his answer, what he has yet to read and what's nowhere yet, once", len(sundays) == 1 and 11 <= sundays[0][0] < 14.5 and sundays[0][1] == [{
    "came": {"Saga (2012)": "3", "Vagabond": "2"}, "swapped": {"Vagabond": "1"}, "taken out": {"Saga": "3"}, "waits for his answer": sundays[0][1][0]["waits for his answer"],
    "card": {"label": "Your week", "files": ["/manga/mangarr/Vagabond/Vagabond Ch.0002.cbz"]},
    "still to read of what he has begun": {"Vagabond": 1}, "looked for, and nowhere yet": {"Saga": "4", "Vagabond": "9"}}] and "Saga" in sundays[0][1][0]["waits for his answer"][0], sundays)
n = len(w.messages)
ct.desk_post({"text": "What a week.", "cards": [sundays[0][1][0]["card"]]})
check("its card has the covers of what came and is still there", [(x["label"], x["title"], x["facts"], x["large"]) for x in cards(n)[0]] == [("Your week", "Vagabond, chapter 2", "you've read 1", True)] and told(n)[0][1] == 1, cards(n))
ct.desk_post({"text": "And what a week.", "cards": [{"label": "Your week", "files": [*sorted(w.files())]}]})
check("of several series, their covers and how much came", [(x["title"], x["facts"]) for x in cards(n)[1]] == [(None, "2 issues, 2 chapters")] and told(n)[1][1] == 1, cards(n))
w.manga("Vagabond", 3)
rung = [r["week"][0] for _, r in hours(7 * 24, 600, week=True) if "week" in r]
check("… and the Sunday after, that week's alone", len(rung) == 1 and rung[0]["came"] == {"Vagabond": "3"} and "swapped" not in rung[0], rung)
log = ct.ledger({"q": "saga"})
check("the ledger says what became of a series, the latest first", [(x["what"], x["issues"]) for x in log] == [("taken out", "3"), ("came", "3")] and ct.ledger({"q": "spawn"}) == [], log)

# --- what Ali said ------------------------------------------------------------------------------------------------------------
w, ct = fresh()
w.has(SAGA, 1)
hours(1)
w.says(ALI, "is saga any good?")
clock.on += 300
w.says(BOT, "It's the best thing Image has.")
rung = till(1)
check("what he said and was answered is no news", rung == [], rung)
mine = w.says(ALI, "and what comes after it?")
ct.post(DESK, "**Saga (2012)** 2 is in.")
w.says(BOT, "⚠️ usage limit reached")
rung = hours(1)
check("what nobody answered in half an hour rings, at night too: a card or a failed turn is no answer", len(rung) == 1 and 1.5 <= rung[0][0] < 1.8 and [(x["message_id"], x["says"]) for x in rung[0][1]["unanswered"]] == [(mine["message_id"], "and what comes after it?")], rung)
w.says(BOT, "⚠️ _Session expired, starting fresh..._\n\nTry Paper Girls.")
rung = hours(12, 300)
check("an answer is one, whatever OpenAB puts before it", rung == [] and not ct.CHANGES["due"]["unanswered"], (rung, ct.CHANGES["due"]))
w.says(ALI, "and then?")
rung = hours(0.8, comes=False)
w.says(BOT, "Then all of Descender.")
hours(0.3, comes=False)
check("what's over before it comes doesn't wake it", rung and bell() is None, (rung, bell()))

w, ct = fresh()
w.has(BATMAN, 1, wide=300, extra=("sketch 1", "sketch 2"))
w.post(BATMAN, 1, "(digital)", wide=400)
rung = hours(8)
check("a copy he's been asked about is no stray, and waiting for him is no news", len(told()) == 1 and len(os.listdir(NEW)) == 1 and rung == [], (told(), os.listdir(NEW), rung))
w.messages[-1]["reactions"] = [{"emoji": {"name": "👍🏽"}, "count": 1, "me": False}]
rung = hours(1)
check("nor does a 👍 to a question get lost", len(told()) == 1 and len(rung) == 1 and rung[0][1]["unanswered"][0]["his reaction"] == "👍", (rung, told()))

w, ct = fresh()
os.environ["BOOKS_DESK"] = THREAD
w.has(SAGA, 1)
w.says(ALI, "is it any good?")
w.says(BOT, "The best.")
mine = w.says(ALI, "and dune?", at=THREAD)
rung = hours(1)
del os.environ["BOOKS_DESK"]
check("what he said in #books isn't answered by what's said in #comics", len(rung) == 1 and [(x["message_id"], x["thread_id"]) for x in rung[0][1]["unanswered"]] == [(mine["message_id"], THREAD)], rung)

w, ct = fresh()
w.has(SAGA, 1)
hours(1)
w.says(ALI, "desk", at=CHANNEL)
w.messages[-1]["type"] = 18
check("a thread he opens, which Discord notes in his name, is nothing he said", hours(0.7) == [] and "nothing" in ct.here({"said": "desk"}), ct.here({"said": "desk"}))
since = hour()
mine, his = w.says(ALI, "is saga any good?", at=CHANNEL), w.says(ALI, "and paper girls?", at=THREAD)
rung = hours(0.4)
check("what never reached it, in a channel itself or a thread of his own, rings within minutes", len(rung) == 1 and 0.08 <= rung[0][0] - since < 0.2
      and {(x["message_id"], x["thread_id"], x[ct.MISSED]) for x in rung[0][1]["unanswered"]} == {(x["message_id"], x["thread_id"], True) for x in (mine, his)}, (since, rung))
w.says(BOT, "The best.", at=CHANNEL)
w.says(BOT, "Nearly as good.", at=THREAD)
w.says(ALI, "get me both", at=CHANNEL)
ct.desk({"thread_id": CHANNEL})
w.says(ALI, "please", at=CHANNEL)
rung = hours(0.45)
check("what it has looked at, and what he adds to that, it may be busy with", rung == [], rung)
rung = hours(0.2)
check("… for half an hour", len(rung) == 1 and len(rung[0][1]["unanswered"]) == 2 and ct.MISSED not in rung[0][1]["unanswered"][0], rung)
w.says(BOT, "Here they are.", at=CHANNEL)
w.says(ALI, "thanks", at=CHANNEL)
ct.CALLS["now"] = 1
rung = hours(0.4)
ct.CALLS.update(now=0, last=clock.time())
check("nor does it ring while it's at work: that comes next", rung == [] and hours(0.05) == [], rung)
rung = hours(0.2)
check("… but when it has stopped", len(rung) == 1, rung)

w, ct = fresh()
w.has(BATMAN, 1, wide=300, extra=("sketch 1", "sketch 2"))
w.post(BATMAN, 1, "(digital)", wide=400)
ct.comics_get({"series_id": BATMAN, "issues": [1], **w.says(ALI, "is there a better batman 1?", at=CHANNEL)})
w.says(BOT, "I'll see.", at=CHANNEL)
rung = hours(1)
asked = w.messages[-1]
asked["reactions"] = [{"emoji": {"name": "👍"}, "count": 1, "me": False}]
since, rung = hour(), [*rung, *hours(0.2)]
check("a 👍 in a channel itself, which OpenAB passes over, is answered within minutes", (asked["at"], "?" in asked["content"]) == (CHANNEL, True) and len(rung) == 1 and rung[0][0] - since < 0.1
      and rung[0][1]["unanswered"][0]["his reaction"] == "👍", (asked, rung))

# --- what he hears ----------------------------------------------------------------------------------------------------------------
w, ct = fresh()
w.has(SAGA, 1)
w.manga("Vagabond", 1)
w.manga("Monster", 1)
w.shelf = w.files()
hours(1)
w.on_sale(SAGA, 2)
w.post(SAGA, 2, "(digital)")
ct.comics_get({"series_id": SAGA, "issues": [2], **w.says(ALI, "get me saga 2", at=THREAD)})
w.says(BOT, "It's coming.", at=THREAD)
n = len(w.messages)
w.manga("Vagabond", 2)
while not told(n):
    (at, _), = hours(1, 30, comes=False)[:1] or [(0, 0)]
    r = ct.changes({})
    if r.get("tell"):
        break
check("what he asked for wakes it at once, and says where he asked", [(t["what"], t["in"], t.get("he asked for it")) for t in r["tell"]] == [("**Saga (2012)** 2 is in, digital.", "where he asked", True)], r)
hours(1.5, 60, comes=False)
posts = lambda: [(m["content"], m["at"], len(m["embeds"])) for m in w.messages[n:]]  # noqa: E731
check("what it doesn't tell within the hour goes out as it stands, each where it belongs", sorted(posts()) == [("**Saga (2012)** 2 is in, digital.", THREAD, 1), ("**Vagabond** chapter 2 is in.", DESK, 1)], posts())
r = ct.changes({})
check("once: by then it's no news any more", "tell" not in r and not ct.CHANGES["tell"] and "he has heard of it" in refused(ct.desk_post, {"tell": ["ABCDEF"], "text": "x"}), r)
ct.seen_to({})

n = len(w.messages)
w.manga("Vagabond", 3)
w.manga("Monster", 2)
while not ct.CHANGES["tell"]:
    hours(0.05, 30, comes=False)
w.on_sale(SAGA, 3)
w.post(SAGA, 3, "(digital)")
ct.comics_get({"series_id": SAGA, "issues": [3], **w.says(ALI, "and saga 3", at=THREAD)})
n += 1
while not (r := ct.changes({})).get("tell") or len(r["tell"]) < 3:
    hours(0.05, 30, comes=False)
keys = {t["what"].split("**")[1]: t["tell"] for t in r["tell"]}
check("one post can tell of several things, in one place", "a post for each" in refused(ct.desk_post, {"tell": list(keys.values()), "text": "All here."}) and len(ct.CHANGES["tell"]) == 3, r)
ct.desk_post({"tell": [keys["Vagabond"], keys["Monster"]], "text": "Two for the night shift."})
check("with a card each", posts() == [("Two for the night shift.", DESK, 2)] and sorted(x["title"] for x in cards(n)[0]) == ["Monster, chapter 2", "Vagabond, chapter 3"] and all(x["large"] for x in cards(n)[0]), cards(n))
CT[0] = ct = load()
ct.JOBS["looked"] = clock.time()
check("what's still to be told outlives a restart", [t["text"] for t in ct.CHANGES["tell"].values()] == ["**Saga (2012)** 3 is in, digital."], ct.CHANGES["tell"])
w.down = {"komga"}
check("with Komga away its card can't be made, and it stays to be told", "URLError" in str(attempted(ct.desk_post, {"tell": [keys["Saga (2012)"]], "text": "Three!"})) and len(ct.CHANGES["tell"]) == 1 and len(w.messages) == n + 1, ct.CHANGES["tell"])
w.down = set()
ct.seen_to({})
ct.CALLS["last"] = clock.time()
hours(0.05, 30, comes=False)
busy = len(told(n))
hours(0.2, 30, comes=False)
check("what it lets lie goes out as it stands, once it's no longer at work", (busy, told(n)[1:]) == (1, [("**Saga (2012)** 3 is in, digital.", 1)]), (busy, told(n)))

till(23.5)
ct.comics_get({"series_id": SAGA, "issues": [1], **w.says(ALI, "find me a better saga 1", at=THREAD)})
n = len(w.messages)
w.manga("Monster", 3)
hours(3, comes=False)
check("at night he hears only of what he asked for", [(m["content"], m["at"]) for m in w.messages[n:]] == [("**Saga (2012)** 1: I found nothing better than what you have.", THREAD)], posts())

# --- the agent's side of it ----------------------------------------------------------------------------------------------------
w, ct = fresh()
w.has(SAGA, 1)
hours(1)
w.says(ALI, "hello?")
rung = hours(4, comes=False)
short = told()
rung += hours(20, comes=False)
gaps = [round((b - a) % 24 * 4) / 4 for (a, _), (b, _) in zip(rung, rung[1:])]
check("while it doesn't come it's rung again, later each time", gaps == [0.25, 1, 4, 6, 6, 6], gaps)
check("and he's told once that it can't be woken", not short and [t[:49] for t, _ in told()] == ["Something in the library needs me, and for half a"], (short, told()))
back = ct.changes({})
check("and when it's back it's told that he has waited", "say that you're back" in back["you were away"] and "unanswered" in back and "you were away" not in ct.changes({}), back)
w, ct = fresh()
w.has(SAGA, 1)
hours(1)
ct.WAKES = 3
w.says(ALI, "hello?")
check("but only so often a day, whatever happens", len(hours(24, comes=False)) == 3)

w, ct = fresh()
w.has(SAGA, 1, 2)
hours(1)
w.finished["Saga (2012)"] = 1
rung = hours(3)
check("a series he's in the middle of isn't finished", rung == [], rung)
w.finished["Saga (2012)"] = 2
rung = hours(2, comes=False)
r = ct.changes({})
CT[0] = ct = load()  # its turn dies, and so does comics-tools
again = hours(3.1, comes=False)
note = ct.changes({}).get("note", "")
CT[0] = ct = load()
rest = hours(40, 300)
check("a turn that died is made up for: what it was given and never finished, it's given once more, and no more", rung and r == {"finished": [{"series": "Saga (2012)", "books": 2}]} and len(again) == 1 and "had some of this before" in note and rest == [], (rung, r, again, note, rest))
till(10)
w.has(SAGA, 3)
w.finished["Saga (2012)"] = 3
rung = hours(6)
check("a series he has read to its end is news once", [list(r) for _, r in rung] == [["comics"]], rung)

w, ct = fresh()
w.has(SAGA, 1)
w.manga("Vagabond", 1)
w.shelf = w.files()
hours(4)
w.down = {"mangarr"}
comic(w.file(SAGA, 2), f"{SAGA} 2")
w.on_sale(SAGA, 2)
rung, later = hours(4.5), hours(5.6, 120)
check("an app that's away keeps nothing else back", [list(r) for _, r in rung] == [["comics"]], rung)
check("and is told once it has been for six hours", len(later) == 1 and {x["can't look for"] for x in later[0][1]["blind"]} == {"failed", "deaf"}, (later, ct.CHANGES["blind"]))
w.down = set()
hours(1)
check("until it's back", ct.CHANGES["blind"] == {} and [r for _, r in hours(30, 600) if "blind" in r] == [], ct.CHANGES["blind"])
till(12)
n = len(told())
shutil.move("/data/Image Comics", "/state/away")
hours(3)
shutil.move("/state/away", "/data/Image Comics")
w.on_sale(SAGA, 3)
comic(w.file(SAGA, 3), f"{SAGA} 3")
till(12)
rung = [r["comics"] for _, r in till(11, 300) if "comics" in r]
check("with Unraid gone and back, only what came since is new", len(told()) == n + 1 and "3 is in." in told()[-1][0], (told(), rung))

at = serve(ct.Handler)


def health():
    try:
        with urllib.request.urlopen(at + "/healthz") as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code


ct.BEAT[0] = clock.time()
ok = health()
clock.on += 7200
hung = health()
ct.BEAT[0] = clock.time()
well, ct.BELL = health(), "/nowhere/cronjob.toml"
check("it's unhealthy when the jobs hang, or when it can't wake the agent", (ok, hung, well, health()) == (200, 503, 200, 503), (ok, hung, well))
done()
