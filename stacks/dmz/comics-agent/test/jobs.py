"""comics-tools' job, its morning look and its eyes, in the world `world.py` makes up: what's broken is found and mended
untold, what's proven better goes in, what isn't is asked about with a picture. In the image comics-tools runs in, for
Pillow, and with folders of its own; no network, well under a minute. CI runs it, and `changes.py`
(.github/workflows/check.yml).

    docker build -t comics-tools stacks/dmz/comics-agent/tools
    docker run --rm --network none --tmpfs /data --tmpfs /downloads --tmpfs /manga --tmpfs /state --tmpfs /wake \\
      -v "$PWD/stacks/dmz/comics-agent:/src:ro" comics-tools python3 -I /src/test/jobs.py
"""
import email
import http.server
import importlib.util
import io
import json
import os
import re
import shutil
import sys
import urllib.error
import urllib.parse
import urllib.request
import zipfile

from PIL import Image

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # which `python3 -I` leaves out
from world import (ALI, BATMAN, BOT, CT, DESK, LINK, NAMES, NEW, PATH, SAGA, SPAWN, SPIDEY, THREAD, cards, check, clock, comic, done, draw,  # noqa: E402
                   fresh, go, load, morning, refused, serve, today, told, unsaid, whole)

# --- the morning's look ------------------------------------------------------------------------------------------
w, ct = fresh()
w.has(SPIDEY, 129, 131)
w.has(SPIDEY, 130, gone=(4, 6, 7, 8, 10))
w.post(SPIDEY, 130, "(2009) (digital)", fate="damaged")
w.post(SPIDEY, 130, "(2009) (digital) (repost)", size=49)
morning()
say = told()
check("an issue with pages taken out is found without being told, and he hears it once", say[0] == ("**Ultimate Spider-Man (2000)** 130 has five pages missing: 4, 6 to 8 and 10. I'm getting another copy.", 0), say)
check("the first post is damaged, the next is whole: it's made whole and told, with its cover", len(say) == 2 and say[1][1] == 1 and re.fullmatch(r"\*\*Ultimate Spider-Man \(2000\)\*\* 130 is complete again\. The first copy I got was damaged, the second is whole\.", say[1][0]), say)
check("the card has what it is, its cover large, and where to read it", [x["title"] for x in cards()[0]] == [] and [{**x, "url": bool(re.fullmatch(LINK, x["url"]))} for x in cards()[1]] == [
    {"label": "Whole again", "title": "Ultimate Spider-Man (2000) #130", "words": None, "facts": "digital", "url": True, "large": True, "button": "Read it"}], cards())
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
unsaid()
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
w.on_sale(SAGA, 6, day=today(40))
w.post(SAGA, 2, "(2012) (Digital)", fate="fails")
w.post(SAGA, 2, "(2012) (Digital) (Zone)")
w.post(SAGA, 3, "(2012) (digital)")
w.post(SAGA, 5, "(2012) (digital)", site="getcomics")
r = ct.comics_get({"series_id": SAGA, **w.says(ALI, "get me the rest of saga", at=THREAD)})
check("what he lacks and is on sale is on its way at once", r["getting"] == {"Saga (2012)": ["2", "3", "4", "5"]} and "left out" not in r, r)
check("the same again is on its way already", "on its way already" in refused(ct.comics_get, {"series_id": SAGA, "issues": [2]}))
go()
check("they're filed, one of them by the next post, one from GetComics; the one nobody has is told, where he asked, with the covers",
      len(told()) == 1 and re.fullmatch(r"\*\*Saga \(2012\)\*\* 2, 3 and 5 are in\. 4 is nowhere to be found right now\. I'll keep looking\.", told()[0][0]) and told()[0][1] == 1 and w.messages[-1]["at"] == THREAD, told())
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
check("a new one that lacks pages gives way to a whole one, or he's told", re.fullmatch(r"\*\*Saga \(2012\)\*\* 2 and 3 are in, all digital\. The only copy of 3 I could get has two pages missing: 3 and 4\. I'll look for a whole one every week\.", told()[0][0]), told())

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

w, ct = fresh()
w.has(SAGA, 1)
w.on_sale(SAGA, 2, 3, 4)
w.post(SAGA, 2, "(digital)", fate="fails")
w.post(SAGA, 2, "(c2c)", size=40, fate="fails")
w.post(SAGA, 2, "(digital)", site="getcomics")
w.post(SAGA, 3, "(digital)", fate="fails")
w.post(SAGA, 4, "(digital)")
ct.comics_get({"series_id": SAGA})
go()
check("when every copy on Usenet is dead, CLU goes on to GetComics in the same order, and asks no one a third time", told()[0][0].startswith("**Saga (2012)** 2 and 4 are in. 3 is nowhere to be found right now.")
      and len(w.grabbed) == 5 and sum(a[1].endswith("/check-missing") for a in w.acts) == 2, (told(), w.grabbed, [a for a in w.acts if "check-missing" in a[1]]))
ct.comics_get({"series_id": SAGA, "issues": [3]})
go()
check("what failed in an order before isn't news to the next", sum(a[1].endswith("/check-missing") for a in w.acts) == 3 and "3 is nowhere to be found" in told()[1][0], ([a for a in w.acts if "check-missing" in a[1]], told()))

w, ct = fresh()
w.has(SAGA, 1)
w.on_sale(SAGA, 2, 3)
w.post(SAGA, 2)
ct.comics_get({"series_id": SAGA})
ct.tend(), ct.tend()
w.rows.clear()  # CLU has restarted
go()
check("when CLU has forgotten what it was fetching, it's asked again", "2 is in. 3 is nowhere to be found" in told()[0][0] and w.grabbed == ["Saga 2"] * 2, (told(), w.grabbed))

# --- more of a series while the first of it is on its way, or still looked for ---------------------------------------
w, ct = fresh()
w.on_sale(SPAWN, 1, 2, 3)
w.on_sale(SAGA, 1)
w.post(SPAWN, 1)
w.post(SAGA, 1)
w.arc("list/883", "House of M", (SPAWN, 1), (SAGA, 1, "Tie-In"), (SPAWN, 2))
ct.comics_get({"arc": "list/883", "which": [SPAWN]})
ct.tend()
r = ct.comics_get({"arc": "list/883", "which": [SPAWN, SAGA]})
check("the tie-ins asked for while the story itself is on its way: that goes on, and is still followed", r["getting"] == {"Saga (2012)": ["1"]} and r["left out"] == {"Spawn 1": "on its way already", "Spawn 2": "on its way already"}
      and w.followed == {SPAWN, SAGA} and ct.JOBS["until"] == [SAGA, SPAWN] and w.skipped == {SPAWN: {"3"}}, (r, w.followed, ct.JOBS["until"], w.skipped))
go()
check("each order's card counts the whole arc", [t.split("\n")[0] for t, _ in told()] == ["**House of M**: 2 of the 3 issues are in."] * 2 and sum("Nowhere to be found right now: Spawn (1992) 2. I'll keep looking." in t for t, _ in told()) == 1, told())
ct.comics_get({"series_id": SPAWN, "issues": [3], "follow": False})
check("nor does one more issue end the search for one that was nowhere", w.skipped[SPAWN] == set() and SPAWN in w.followed, (w.skipped, w.followed))
w.post(SPAWN, 2)
go()
comic(w.file(SPAWN, 3), "3")
refused(ct.comics_get, {"series_id": SPAWN, "follow": True})
morning()
check("once he wants all of it, it stays followed", SPAWN in w.followed and SPAWN not in ct.JOBS["until"] and w.followed == {SPAWN}, (w.followed, ct.JOBS["until"]))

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
check("an arc across two series is one post, by its name: how much of it is in, and what isn't", told()[0][0] == "**Hell's Web**: 3 of the 4 issues are in.\nNowhere to be found right now: Spawn (1992) 6. I'll keep looking.", told())
check("its card has the covers of all that came, how far it is, and its reading list", cards()[0] == [{"label": "New on your shelf", "title": "Hell's Web", "words": "*In reading order, and what's still to come joins it there*", "facts": "3 issues",
      "url": "https://komga.aliammar.net/readlists/r0", "large": True, "button": "Read it in order"}], cards()[0])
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

# --- an arc's reading list -----------------------------------------------------------------------------------------------
w, ct = fresh()
w.has(SPIDEY, 1, followed=False)
w.on_sale(SPIDEY, 2)
w.on_sale(SPAWN, *range(1, 7))
for sid, n in ((SPIDEY, 2), *((SPAWN, n) for n in range(1, 6))):
    w.post(sid, n)
ct.comics_find({"q": "spawn"})
WEB = {"name": "Hell's Web", "follow": False, "series": [{"series_id": SPIDEY, "issues": [1]}, {"series_id": SPAWN, "issues": [6]}, {"series_id": SPIDEY, "issues": [2]}, {"series_id": SPAWN, "issues": [3, 4]}]}
r = ct.comics_get(WEB)
check("of an arc he gets what he lacks, and hears what's there already", r["getting"] == {"Ultimate Spider-Man (2000)": ["2"], "Spawn (1992)": ["6", "3", "4"]} and r["there already"] == {"Ultimate Spider-Man (2000)": "1"}, r)
go()
check("it's on a reading list in Komga, in the order it was asked for in", w.shelved("Hell's Web") == [(SPIDEY, "1"), (SPIDEY, "2"), (SPAWN, "3"), (SPAWN, "4")] and w.readlists["r0"]["summary"] == "In reading order.", w.readlists)
say = told()[0][0]
check("the card leads to that list, and to no series; what's nowhere is still to come", [x["url"] for x in cards()[0]] == ["https://komga.aliammar.net/readlists/r0"] and "6. I'll keep looking." in say and sorted(w.grabbed) == ["Spawn 3", "Spawn 4", "Ultimate Spider-Man 2"], (say, w.grabbed))
mine = w.readlists["r0"]["bookIds"]
mine[:] = [mine[3], mine[0], mine[2]]  # he puts 4 first, and takes Spider-Man 2 off
comic(w.file(SPAWN, 6), "6")
w.shelf = w.files()
clock.on += 3700
ct.tend()
check("what comes later goes in after the one before it, and what he has changed there stays", w.shelved("Hell's Web") == [(SPAWN, "4"), (SPIDEY, "1"), (SPAWN, "6"), (SPAWN, "3")], w.shelved("Hell's Web"))
acts = len(w.acts)
clock.on += 3700
ct.tend()
check("one that's whole is left alone", not [a for a in w.acts[acts:] if "readlists" in a[1]], w.acts[acts:])
check("a series that's named twice keeps what was picked for it both times", ct.once_each([{"series_id": SPAWN, "issues": [n], "posts": {str(n): [f"post {n}"]}} for n in (1, 2)]) == {SPAWN: {"series_id": SPAWN, "issues": [1, 2], "posts": {"1": ["post 1"], "2": ["post 2"]}}})
r = ct.comics_get({**WEB, "series": [*WEB["series"], {"series_id": SPAWN, "issues": [5]}]})
w.readlists.clear()
go()
check("a list he has deleted isn't made again, and the card leads to none", w.readlists == {} and r["getting"] == {"Spawn (1992)": ["5"]} and told()[-1][0] == "**Hell's Web** is in." and [x["url"] for x in cards()[-1]] == [None], (w.readlists, told(), cards()[-1]))

w, ct = fresh()
w.has(SPIDEY, 1, 2, 3)
w.on_sale(SPAWN, 1, 2, 3)
w.on_sale(SAGA, 1)
for sid, n in ((SPAWN, 1), (SPAWN, 2), (SAGA, 1)):
    w.post(sid, n)
w.arc("list/883", "House of M", (SPIDEY, 1), (SPAWN, 1, "Tie-In"), (SPIDEY, 2), (SAGA, 1), (SPAWN, 2, "Tie-In"), (SPIDEY, 3))
w.arc("list/92", "House of M", (SPIDEY, 1), by="LOCG")
w.arc("arc/360", "House of M", (SPIDEY, 1), (SPAWN, 1))
r = ct.comics_arcs({"q": "house of"})
check("Metron's arcs are found by name, and whose order each is in", [(x["arc"], x["order"]) for x in r] == [("list/883", "the order of Comic Book Reading Orders"), ("list/92", "the order of League of Comic Geeks"), ("arc/360", "the order it came out in")], r)
r = ct.comics_arcs({"arc": "list/883"})
check("one of them has its series, what he has of them, which are marked as tie-ins, and the order", r["series"] == [{"series_id": SPIDEY, "series": "Ultimate Spider-Man (2000)", "issues": "1 to 3", "he has": "1 to 3"}, {"series_id": SPAWN, "series": "Spawn (1992)", "issues": "1 and 2", "tie-ins": "1 and 2"}, {"series_id": SAGA, "series": "Saga (2012)", "issues": "1"}]
      and r["in order"] == ["Ultimate Spider-Man 1", "Spawn 1", "Ultimate Spider-Man 2", "Saga 1", "Spawn 2", "Ultimate Spider-Man 3"] and r["order"] == "the order of Comic Book Reading Orders", r)
check("only what Metron has is asked for", refused(ct.comics_arcs, {"arc": "../wanted"}).startswith("400") and refused(ct.comics_get, {"arc": "list/1"}).startswith("404"))
check("nothing of an arc comes unless it's said which of its series", all(refused(ct.comics_get, {"arc": "list/883", **w}).startswith("400 which: those of its 3 series") for w in ({}, {"which": []}, {"which": SPIDEY}, {"which": "core"}, {"which": [SPIDEY, BATMAN]})) and not ct.JOBS["arcs"] and not ct.running())
r = ct.comics_get({"arc": "list/883", "which": [SPIDEY]})
check("when he has all of that, it gets its list at once, and nothing is fetched", r["getting"] == {} and r["list"].endswith("/readlists/r0") and r["left out"] == {"the rest of it": "3 of its issues, in 2 other series: he hasn't asked for them"} and not ct.running()
      and w.shelved("House of M") == [(SPIDEY, "1"), (SPIDEY, "2"), (SPIDEY, "3")] and w.readlists["r0"]["summary"] == "In the order of Comic Book Reading Orders.", (r, w.readlists))
r = ct.comics_get({"arc": "list/883", "which": [SPAWN]})
go()
check("one more of its series comes when he wants it, though nobody had looked it up", r["getting"] == {"Spawn (1992)": ["1", "2"]} and r["left out"] == {"the rest of it": "1 of its issues, in 1 other series: he hasn't asked for them"} and sorted(w.grabbed) == ["Spawn 1", "Spawn 2"], (r, w.grabbed))
check("… and go on the same list, each in its place", w.shelved("House of M") == [(SPIDEY, "1"), (SPAWN, "1"), (SPIDEY, "2"), (SPAWN, "2"), (SPIDEY, "3")] and len(w.readlists) == 1, (w.shelved("House of M"), len(w.readlists)))
say = told()[0][0]
check("the card says the arc is in, with its list", say == "**House of M** is in, all 5 issues." and [(x["title"], x["words"], x["button"]) for x in cards()[0]] == [("House of M", "*In reading order*", "Read it in order")], (say, cards()[0]))
morning()
check("its series are followed no longer than that takes", w.followed == {SPIDEY} and w.skipped == {SPAWN: {"3"}}, (w.followed, w.skipped))
w.post(SPAWN, 3)
ct.comics_get({"name": "House of M", "follow": False, "series": [{"series_id": SPAWN, "issues": [3]}]})
go()
check("one more by the arc's name comes after the rest, which keeps its order", w.shelved("House of M") == [(SPIDEY, "1"), (SPAWN, "1"), (SPIDEY, "2"), (SPAWN, "2"), (SPIDEY, "3"), (SPAWN, "3")] and len(ct.JOBS["arcs"]["House of M"]["issues"]) == 6, (w.shelved("House of M"), ct.JOBS["arcs"]))

w, ct = fresh()
w.has(SPIDEY, 1)
w.on_sale(SPIDEY, *range(2, 5))
w.on_sale(SPAWN, 1)
w.on_sale(SAGA, 1)
for sid, n in ((SPIDEY, 2), (SPAWN, 1), (SAGA, 1)):
    w.post(sid, n)
w.arc("list/7", "Lost Souls", (SPIDEY, 1), (SPAWN, 1), (SAGA, 1), (SPIDEY, 2))
w.arc("list/8", "Everything", *((SPIDEY, n) for n in range(1, 202)), by=None)
check("an order that's no site's is a reader's own", ct.comics_arcs({"arc": "list/8"})["order"] == ct.comics_arcs({"q": "everything"})[0]["order"] == "a reader's own order")
w.readlists["r0"] = {"id": "r0", "name": "Lost Souls", "bookIds": ["his"], "summary": "", "ordered": True}
w.unknown, w.waits = {SPAWN}, {SAGA}
r = ct.comics_get({"arc": "list/7", "which": "all"})
check("a series CLU can't take in, or not in time, doesn't hold up the rest of the arc", r["getting"] == {"Ultimate Spider-Man (2000)": ["2"]} and set(r["left out"]) == {"Spawn", "Saga"} and "timed out" in r["left out"]["Saga"], r)
go()
check("a list of that name is added to, not made twice", list(w.readlists) == ["r0"] and w.readlists["r0"]["bookIds"][0] != "his" and "his" in w.readlists["r0"]["bookIds"] and len(w.readlists["r0"]["bookIds"]) == 3, w.readlists)
w.unknown, w.waits = set(), set()
r = ct.comics_get({"arc": "list/7", "which": "all"})
go()
check("asked for again, they come too, each in its place", r["getting"] == {"Spawn (1992)": ["1"], "Saga (2012)": ["1"]} and "left out" not in r and [w.ids[w.file(*i)] for i in ((SPIDEY, 1), (SPAWN, 1), (SAGA, 1), (SPIDEY, 2))] == [i for i in w.readlists["r0"]["bookIds"] if i != "his"], (r, w.readlists, w.ids))
check("a whole universe isn't fetched at once", refused(ct.comics_get, {"arc": "list/8"}).startswith("400 201 issues"))
w, ct = fresh()
w.has(SPIDEY, 1)
w.down.add("komga")
r = ct.comics_get({"name": "One", "series": [{"series_id": SPIDEY}]})
w.down.clear()
clock.on += 3700
ct.tend()
check("Komga away: the list is made within the hour", r["list"] is None and w.shelved("One") == [(SPIDEY, "1")], (r, w.readlists))

w, ct = fresh()
w.on_sale(SPAWN, 1, day=today(40))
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
    r"\*\*Saga \(2012\)\*\* 2 is in\." + r"\n\*\*Ultimate Spider-Man \(2000\)\*\* 2 is nowhere to be found right now\. I'll keep looking\.\n\*\*Absolute Batman \(2024\)\*\* 13: a sharper copy is in, digital\.", say[DESK]), told())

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
while not ct.CHANGES["tell"]:
    ct.tend()
    clock.on += 10
unsaid()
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
check("sharper copies with every page of his go in by themselves", len(told()) == 1 and re.fullmatch(r"\*\*Absolute Batman \(2024\)\*\* 13 and 14: sharper copies are in, all digital\.", told()[0][0]) and w.trash == [w.file(BATMAN, 13), w.file(BATMAN, 14)] and not ct.QUESTIONS, told())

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
his = f"{NEW}/Absolute Batman (2009) #1.cbz"
check("its file is no stray, and isn't given for another issue", "is no stray" in refused(ct.comics_trash, {"paths": [his]}) and ct.comics_downloads({})["processed"] == [] and "that's nobody's" in refused(ct.comics_get, {"series_id": BATMAN, "posts": {"2": [his]}}))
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
comic(f"{NEW}/Absolute Batman (2024) #13 (1).cbz", f"{BATMAN} 13")
check("his no is kept: it isn't fetched again, nor is a copy that waits here offered", "he said no to another copy" in refused(ct.comics_get, {"series_id": BATMAN, "issues": [13]}), refused(ct.comics_get, {"series_id": BATMAN, "issues": [13]}))
os.remove(f"{NEW}/Absolute Batman (2024) #13 (1).cbz")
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
check("the right comic for a wrong one goes in when he said it's wrong", len(told()) == 1 and re.fullmatch(r"\*\*Saga \(2012\)\*\* 12 was another comic\. The right one is in\.", told()[0][0]) and w.trash == [w.file(SAGA, 12)], told())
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
check("nor is it one when all of his is in another issue he has: then it's made right, and he hears what it was", re.fullmatch(r"\*\*Saga \(2012\)\*\* 2 was a second copy of 3\. The right one is in, digital\.", told()[1][0]), told())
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
    unsaid()
    CT[0] = load()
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
unsaid()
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
morning()
check("an older copy left in processed/ isn't taken for the new one", whole(w.file(SPIDEY, 130)) and zipfile.ZipFile(w.file(SPIDEY, 130)).read("Ultimate Spider-Man (2009) 130-004.jpg") == draw(f"{SPIDEY} 130/4"), told())

# --- what's here already ----------------------------------------------------------------------------------------------------
w, ct = fresh()
w.has(SAGA, 1, extra=("script 1", "script 2"))
w.has(BATMAN, 1)
plainer, other = f"{NEW}/Saga (2012) #001 (1).cbz", f"{NEW}/Absolute Batman - Ark M (2024) #001.cbz"
comic(plainer, f"{SAGA} 1", wide=400)
comic(other, "another series")
why = refused(ct.comics_get, {"series_id": SAGA, "issues": [1], "wrong": True})
check("another copy of his that waits here isn't sought elsewhere: the agent is pointed to it", plainer in why and "comics/replace" in why and not ct.running(), why)
w.post(BATMAN, 1, "(digital)", wide=400)
ct.comics_get({"series_id": BATMAN, "posts": {"1": found(BATMAN, 1)}})
go()
check("a series with words in common is another: its file is no copy of his, and a swap leaves it be", "1: a sharper copy is in" in told()[0][0] and os.path.exists(other) and w.trash == [w.file(BATMAN, 1)], (told(), w.trash))

w, ct = fresh()
w.has(SAGA, 1)
w.on_sale(SAGA, 2, 3, 4)
w.files_at_once = False
odd, plain = f"{NEW}/The Beginning (2012).cbz", f"{NEW}/Saga (2012) #4.cbz"
comic(odd, f"{SAGA} 2")
comic(plain, f"{SAGA} 4")
check("only a file that waits here can be given for an issue", all("is no .cbz in" in refused(ct.comics_get, {"series_id": SAGA, "posts": {"2": [p]}}) for p in (w.file(SAGA, 1), f"{NEW}/../../data/Image Comics/Saga (2012)/Saga (2012) #1.cbz", f"{NEW}/nothing.cbz")))
w.post(SAGA, 4)
ct.comics_get({"series_id": SAGA, "issues": [4]})
since = clock.on
go()
check("one he lacks that waits here under its own name is in within minutes, and isn't downloaded again", "4 is in." in told()[0][0] and whole(w.file(SAGA, 4)) and not w.grabbed and clock.on - since < 600, (told(), w.grabbed, clock.on - since))
w.files_at_once = False
ct.comics_get({"series_id": SAGA, "posts": {"2": [odd]}})
go()
check("a file CLU can't place goes in as the issue the agent says it is, and he hears it's in", "2 is in." in told()[1][0] and whole(w.file(SAGA, 2)) and not w.grabbed and not os.listdir(NEW), (told(), w.grabbed, os.listdir(NEW)))
comic(odd, f"{SAGA} 3")
w.post(SAGA, 3)
ct.comics_get({"series_id": SAGA, "posts": {"3": [odd]}})
os.remove(odd)
go()
check("and when it's gone by then, the issue is fetched like any other", "3 is in." in told()[2][0] and len(w.grabbed) == 1, (told(), w.grabbed))

w, ct = fresh()
w.has(SPIDEY, 5, gone=(4,))
w.has(BATMAN, 5, gone=(4,))
w.post(SPIDEY, 5, fate="hangs")
w.post(BATMAN, 5, fate="hangs")
clock.on += 86400
while len(w.rows) < 2:
    ct.tend()
    clock.on += 10
w.rows.clear()  # CLU has restarted, and forgotten both; what was unpacked by then is one of them
comic(f"{NEW}/Absolute Batman (2009) #5.cbz", f"{BATMAN} 5")
go()
check("of two issues with one number on their way, neither takes the other's file", whole(w.file(BATMAN, 5)) and w.trash == [w.file(BATMAN, 5)] and "**Absolute Batman (2024)** 5 is complete again." in str(told()), (told(), w.trash))
of = ct.of_issue
check("a file is an issue's by the whole of its series' name, however it's written", all(of(n, s, f) for n, s, f in (
    ("1", "House of M", "House of M (2005) #001 (1).cbz"), ("462", "The Uncanny X-Men", "Uncanny X-Men (2005) #462.cbz"), ("3", "Civil War: House of M", "Civil War- House of M 03 (of 5) (2008) (Digital).cbz"),
    ("17", "Cable / Deadpool", "Cable & Deadpool 017 (2005).cbz"), ("1", "Spider-Man 2099", "Spider-Man 2099 001.cbz"), ("130", "Ultimate Spider-Man", "Ultimate Spider-Man (2009) 130.cbz"), ("½", "Batman and Robin", "Batman & Robin #000.5.cbz"))))
check("and no other's", not any(of(n, s, f) for n, s, f in (
    ("4", "House of M", "House of M - Avengers (2008) #004.cbz"), ("4", "House of M: Avengers", "House of M - Masters of Evil (2010) #004.cbz"), ("5", "Civil War: House of M", "Civil War- House of M 03 (of 5) (2008) (Digital).cbz"),
    ("1", "House of M: Avengers", "House of M- Avengers (2008) #004 (1).cbz"), ("1", "Spider-Man", "Spider-Man 2099 (2014) #001.cbz"))))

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
ct.desk_post({"text": "Here's the page.", "cards": [{"path": b, "page": 2}], "thread_id": THREAD})
ct.desk_post({"text": "These two came.", "cards": [{"files": [b, w.file(SAGA, 1)]}]})
ct.desk_post({"text": "Yours is the one above.", "cards": [{"path": b, "with": w.file(BATMAN, 2), "label": "Your call"}]})
check("he gets a page, covers, or two copies on a card", [x[1] for x in told()] == [1, 1, 1] and [x["large"] for c in cards() for x in c] == [True] * 3, told())
check("nor does he get one from inside what's 18+", "nobody looks inside" in refused(ct.desk_post, {"text": "x", "cards": [{"path": w.file(SPAWN, 1)}]}) and "nobody looks inside" in refused(ct.desk_post, {"text": "x", "cards": [{"path": b, "with": w.file(SPAWN, 1)}]}))
ct.desk_post({"text": "x", "cards": [{"files": [w.file(SPAWN, 1)]}]})
check("nor the cover of one", told()[-1][1] == 0 and [x["title"] for x in cards()[-1]] == ["Spawn (1992) #1"], (told()[-1], cards()[-1]))
ct.comics_find({"q": "spawn"})
w.out_there["Vagabond"] = (1, 2)
ct.manga_search({"q": "vagabond"})
w.finished["Absolute Batman (2024)"] = 2
n = len(w.messages)
ct.desk_post({"text": "Three for you.", "cards": [{"series": "k0", "says": "Yours already."}, {"comic": SPAWN, "says": "Capes and chains."}, {"manga": 77, "says": "Slow, then not, [they say](<https://example.com/Vagabond_(manga)>).", "foot": "start at **1** ([why](<https://example.com/why>))"}]})
check("a series of his, a comic and a manga he hasn't: each with its cover, small, and what's known of it", told(n) == [("Three for you.", 3)] and [(x["title"], x["words"], x["facts"], x["url"], x["large"]) for x in cards(n)[0]] == [
    ("Absolute Batman (2024)", "Yours already.", "2 issues here · you've read all", "https://komga.aliammar.net/series/k0", False), ("Spawn", "Capes and chains.", "Image Comics · 1992", "https://metron.cloud/series/its-name-1992/", False),
    ("Vagabond", "Slow, then not, they say.", "Him · 1998 · 90 chapters · still running · start at 1 (why)", "https://anilist.co/manga/77", False)], cards(n))
ct.desk_post({"text": "Just [one](<https://example.com/why>), then.", "cards": [{"manga": 77}]})
check("what he hasn't got isn't there to read: its button says so", [x["button"] for x in cards()[-1]] == ["More about it"], cards()[-1])
check("the link is the card's, and none's in the words above", told()[-1] == ("Just one, then.", 1), told()[-1])
check("one it hasn't looked up is refused, in words that say where", "comics/find" in refused(ct.desk_post, {"text": "x", "cards": [{"comic": 987654}]}) and "manga/search" in refused(ct.desk_post, {"text": "x", "cards": [{"manga": 5}]}))
ct.desk_post({"text": "Only the second.", "cards": [{"series": "k0", "issues": [2]}]})
check("an issue of a series of his", [x["title"] for x in cards()[-1]] == ["Absolute Batman (2024) #2"] and "none of those issues" in refused(ct.desk_post, {"text": "x", "cards": [{"series": "k0", "issues": [77]}]}), cards()[-1])
check("a card with nothing on it is refused, and more than ten, and a post without words", "nothing on it" in refused(ct.desk_post, {"text": "x", "cards": [{"label": "New"}]}) and "up to ten" in refused(ct.desk_post, {"text": "x", "cards": [{"says": "x"}] * 11})
      and "missing: text" in refused(ct.desk_post, {"cards": [{"says": "x"}]}) and len(told(n)) == 3, told(n))
ct.desk_post({"text": "a\n" * 1500, "cards": [{"title": "Last", "says": "[A talk](<https://example.com/talk>)"}]})
check("a card with no page of its own keeps the link in its words", [x["words"] for x in cards()[-1]] == ["[A talk](<https://example.com/talk>)"], cards()[-1])
check("a long post takes several messages, its cards with the last", [len(c) for c in cards()[-2:]] == [0, 1] and all(len(t) <= 2000 for t, _ in told()))
w.picky = True
ct.desk_post({"text": "Look at this.", "cards": [{"series": "k0", "says": "Yours already."}]})
w.picky = False
check("cards Discord won't have go as words", told()[-1] == ("Look at this.\n\nAbsolute Batman (2024)\nYours already.\n2 issues here · you've read all", 1) and cards()[-1] == [], told()[-1])
w.down = {"metron", "anilist"}
ct.desk_post({"text": "No pictures today.", "cards": [{"comic": SPAWN}, {"manga": 77}]})
w.down = set()
check("without a cover the card goes all the same", told()[-1][1] == 0 and [x["title"] for x in cards()[-1]] == ["Spawn", "Vagabond"], cards()[-1])
check("nor anything from outside the library", "only CLU's library" in refused(ct.desk_post, {"text": "x", "cards": [{"files": ["/etc/passwd"]}]}))



def lacks(double, gone):
    """The pages said to be missing of a comic with these double pages and without those."""
    with zipfile.ZipFile("/data/Saga.cbz", "w") as z:
        for i in {*range(12)} - gone:
            out = io.BytesIO()
            Image.new("L", (60, 45) if i in double else (30, 45)).save(out, "JPEG")
            z.writestr(f"Saga-{i:03}.jpg", out.getvalue())
    return ct.eyes.missing("/data/Saga.cbz")


check("a hole beside a double page is its other half where every double page has one, else a page that's gone; the cover may go round the comic",
      [lacks({5}, {6}), lacks({0, 5, 8}, {4, 9}), lacks({5, 8}, {6}), lacks({5, 8}, {2, 6, 9})] == [[], [], [6], [2]], [lacks({0, 5, 8}, {4, 9}), lacks({5, 8}, {6})])
with zipfile.ZipFile("/data/Saga.cbz", "w") as z:
    round_it, out = Image.new("RGB", (600, 450)), io.BytesIO()
    for x, side in ((0, "back"), (300, "front")):
        round_it.paste(Image.open(io.BytesIO(draw(side))), (x, 0))
    round_it.save(out, "JPEG")
    z.writestr("0.jpg", out.getvalue())
    z.writestr("1.jpg", draw("a page"))
check("a cover that goes round the comic is known by its front", [ct.eyes.wears("/data/Saga.cbz", draw(x, 180)) for x in ("front", "another")] == [(True, 2), (False, 2)])

got = []


class Ear(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        got.append(email.message_from_bytes(f"Content-Type: {self.headers['Content-Type']}\r\n\r\n".encode() + self.rfile.read(int(self.headers["Content-Length"]))))
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'{"id": "1"}')

    def log_message(self, *a):
        pass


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
done()
