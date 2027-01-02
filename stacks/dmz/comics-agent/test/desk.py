"""comics-tools' ears, against a Discord, a CLU and a mangarr made up here: what Ali's words let the agent do
to his library, and what they don't. No network, a second or two; CI runs it (.github/workflows/check.yml).

    python3 -I stacks/dmz/comics-agent/test/desk.py
"""
import importlib.util
import io
import json
import os
import re
import sys
import tempfile
import threading
import time
import urllib.parse

sys.dont_write_bytecode = True
PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../tools/comics_tools.py")
ALI, OTHER, BOT, CHANNEL, DESK, BACK, BOOKS, SHELF, HIS = "1351", "999", "1567", "10", "20", "30", "50", "60", "61"
FILES = {}
os.environ.update(COMICS_ALI=ALI, COMICS_CHANNEL=CHANNEL, COMICS_DESK=DESK, COMICS_BACK=BACK, DISCORD_BOT_TOKEN="x", KOMGA_API_KEY="k")
STATE = tempfile.mkdtemp()
LIB, NEW = "/data/DC Comics", "/downloads/processed"
SERIES = {1: "Absolute Batman", 2: "The Walking Dead Deluxe", 3: "Ultimate Spider-Man", 4: "Batman - The Long Halloween"}
messages, acts, broken, trashed, clock, fails, count, room = [], [], set(), [], [0], [], [0], {}


def snowflake():
    """An id as Discord makes them, a second after the last."""
    clock[0] = max(clock[0] + 1, time.time())
    return str((int(clock[0] * 1000) - 1420070400000) << 22)


def say(who, content, to=None, at=DESK):
    m = {"id": snowflake(), "author": {"id": who, "username": "x"}, "content": content, "at": at, "reactions": [], "who": {}}
    if to:
        m["referenced_message"] = next(x for x in messages if x["id"] == to)
    messages.append(m)
    return {"message_id": m["id"], "thread_id": at}


def react(post, emoji, who=ALI):
    m = next(x for x in messages if x["id"] == post["message_id"])
    m["who"].setdefault(emoji, []).append(who)
    m["reactions"] = [{"emoji": {"name": e}, "count": len(w), "me": BOT in w} for e, w in m["who"].items()]
    return post


PARENTS, quiet, typed = {DESK: CHANNEL, BACK: CHANNEL, SHELF: BOOKS, HIS: BOOKS, "71": "70"}, [None], []


def place(at):
    """A channel or a thread, as Discord knows it."""
    return {"id": at, "guild_id": "1", "parent_id": PARENTS.get(at, "5"), "last_message_id": max((m["id"] for m in messages if m["at"] == at), key=int, default=None)}


def fake(method, url, body=None, timeout=120, raw=False):
    u = urllib.parse.urlsplit(url)
    if u.hostname == "cdn.discordapp.com":
        assert raw == "bytes"
        return FILES[u.path]
    ask = dict(urllib.parse.parse_qsl(u.query))
    if "discord.com" in url:
        path = u.path.removeprefix("/api/v10")
        if path == "/users/@me":
            return {"id": BOT}
        if path == "/guilds/1/threads/active":
            return {"threads": [place(x) for x in PARENTS if x != quiet[0]]}
        if m := re.fullmatch(r"/channels/(\d+)/typing", path):
            return typed.append(m[1])
        if m := re.fullmatch(r"/channels/(\d+)", path):
            return place(m[1])
        if m := re.fullmatch(r"/channels/(\d+)/messages", path):
            if method == "POST":
                assert len(body["content"]) <= 2000 and body["allowed_mentions"] == {"parse": []}
                out = say(BOT, body["content"], at=m[1])["message_id"]
                messages[-1]["embeds"] = body.get("embeds", [])
                return {"id": out}
            there = [x for x in messages if x["at"] == m[1] and int(x["id"]) < int(ask.get("before") or 2**63)]
            return there[::-1][:int(ask["limit"])]  # newest first, as Discord answers
        if (m := re.fullmatch(r"/channels/\d+/messages/(\d+)/reactions/(.+)/@me", path)) and method == "PUT":
            assert body == {}  # Discord wants a length
            return react({"message_id": m[1]}, urllib.parse.unquote(m[2]), who=BOT) and None
        if m := re.fullmatch(r"/channels/\d+/messages/(\d+)/reactions/(.+)", path):
            return [{"id": w} for w in next(x for x in messages if x["id"] == m[1])["who"].get(urllib.parse.unquote(m[2]), [])]
        if m := re.fullmatch(r"/channels/(\d+)/messages/(\d+)", path):
            return next(x for x in messages if x["id"] == m[2] and x["at"] == m[1])
        raise AssertionError(path)
    if m := re.search(r"/api/series/(\d+)/search-aliases$", u.path):
        return {"series_name": SERIES[int(m[1])]}
    if u.path == "/api/trash/list":
        return {"items": trashed}
    if u.path == "/api/trash/info":
        return {"size": room.get("used", 10), "max_size": room.get("holds", 1000)}
    if method == "GET" and u.path == "/api/v1/series/1":
        return {"id": 1, "title": "Vagabond"}
    if method == "GET" and u.path == "/api/v1/series/1/chapters":
        return [{"id": int(n * 10), "numberSort": n, "file": {"path": f"Vagabond Ch.{n}.cbz"}} for n in (1, 2, 2.5, 3)]
    if method == "GET" and u.path == "/api/v1/recycle-bin":
        return {"items": [{"id": i, "seriesTitle": "Vagabond", "chapter": str(i), "reason": "deleted"} for i in (1, 2)]}
    if u.path == "/api/v1/recycle-bin/restore":
        return [{"id": i, "seriesId": 1, **({"error": "it's in use"} if f"Ch.{i}" in broken else {})} for i in body["ids"]]
    if any(b in json.dumps(body or {}) for b in broken):
        raise CT[0].Refused(500, "disk full")
    acts.append((u.path, body))
    return {"success": True, "results": [{"success": True}]}


def load():
    """comics-tools started afresh: what it kept on disk, and nothing else."""
    spec = importlib.util.spec_from_file_location("ct", PATH)
    ct = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ct)
    ct.STATE, ct.LEDGER, ct.call = STATE + "/desk.json", STATE + "/ledger.jsonl", fake
    if os.path.exists(ct.STATE):
        ct.remember()
    ct.collection = lambda sid: {"issue_status": {n: {"file_path": f"{LIB}/{SERIES[sid]} (2024)/{SERIES[sid]} (2024) #{n}.cbz"} for n in ["½", *map(str, range(1, 200))]}}
    ct.inside, ct.damaged, ct.brief, ct.rescan = lambda p: p, lambda p: None, lambda p: "a copy", lambda a: {}
    ct.clu_replace = lambda series, n, old, new: acts.append(("swap", f"{series} {n}")) or {"swapped in": new}
    return ct


CT = [load()]
os.path.isfile = lambda p, real=os.path.isfile: p.startswith(("/data/", "/downloads/")) or real(p)
os.path.getsize = lambda p, real=os.path.getsize: 5 if p.startswith("/data/") else real(p)


def check(name, cond, detail=""):
    count[0] += 1
    if not cond:
        fails.append(name)
    print(("ok    " if cond else "FAIL  ") + name, "" if cond else detail)


def fresh():
    for x in (messages, acts, broken, trashed, room, CT[0].QUESTIONS, CT[0].RULINGS, CT[0].SPENT):
        x.clear()


def swap(sid, *issues, **a):
    return CT[0].comics_replace({"series_id": sid, "swaps": [{"issue": n, "path": f"{NEW}/{sid}-{n}.cbz"} for n in issues], **a})


def refused(fn, *a, **k):
    try:
        fn(*a, **k)
    except CT[0].Refused as e:
        return str(e)
    return ""


def for_good(sid=2, issue="139", **a):
    """A question about an issue CLU's trash can't hold."""
    room["holds"] = 4
    return CT[0].comics_trash({"series_id": sid, "issues": [issue], **a})["question"]


answer = lambda at, yes=(), no=(): CT[0].answer({**at, "yes": list(yes), "no": list(no)})
swapped = lambda: [x[1] for x in acts if x[0] == "swap"]
deleted = lambda: any(p.endswith("/delete-file") for p, _ in acts)
why = lambda r: "; ".join(x["why"] for x in r.get("refused", []))

# --- a question, and his plain yes ---------------------------------------------------------------------
fresh()
a = swap(1, "13", "14", "15")
check("a question does nothing by itself, and posts nothing", not acts and not messages and a["asked"] == "not yet")
x = say(ALI, "yes")
check("a yes to a question he never saw doesn't count", "hasn't been asked" in answer(x, [a["question"]])["refused"][0]["why"] and not acts)
say(BOT, "Batman 13, 14 and 15 are phone-sized. I've got full pages now, shall I swap them in?")
CT[0] = load()
check("the question outlives a restart, and knows when it was asked", CT[0].desk({})["waiting"][0]["asked"] != "not yet")
r = answer(say(ALI, "yes to batman"), [a["question"]])
check("'yes to batman' carries it out", swapped() == ["Absolute Batman 13", "Absolute Batman 14", "Absolute Batman 15"] and r["rescan"] == "done", r)
check("nothing runs twice", "no such question" in answer(say(ALI, "yes"), [a["question"]])["refused"][0]["why"] and len(acts) == 3)

# --- some of it, a no, later ------------------------------------------------------------------------------
fresh()
a = swap(1, "13", "14", "15")["question"]
say(BOT, "Sharper copies of Absolute Batman 13 to 15 are here. Want them?")
r = answer(say(ALI, "only 13 and 14, i like my 15"), [f"{a}/13", f"{a}/14"], [f"{a}/15"])
check("'only 13 and 14' is those two, and 15 stays", swapped() == ["Absolute Batman 13", "Absolute Batman 14"] and "still waiting" not in r, r)
check("the spare copy he doesn't want goes to the trash", acts[-1] == ("/api/delete-multiple", {"targets": [f"{NEW}/1-15.cbz"]}), acts)
check("he isn't asked again, and the refusal gives his words", "only 13 and 14, i like my 15" in refused(swap, 1, "15"))
check("… not after a restart either", CT.__setitem__(0, load()) is None and "Don't ask again" in refused(swap, 1, "15"))
r = swap(1, "15", "16")
check("a new find beside it is still asked about", list(r["parts"]) == ["16"] and r["he said no"][0]["part"] == "15", r)
r = swap(1, "15", **say(ALI, "ok swap batman 15 after all"))
check("his own change of mind lifts the no, and needs no question", swapped()[-1] == "Absolute Batman 15" and "done" in r, r)
fresh()
a, b = swap(1, "13")["question"], swap(2, "139")["question"]
say(BOT, "Batman 13 and Walking Dead 139 have sharper copies. Shall I put them in?")
r = answer(say(ALI, "zombies yes"), [b])
check("what he didn't mention keeps waiting", swapped() == ["The Walking Dead Deluxe 139"] and [w["question"] for w in r["still waiting"]] == [a], r)
check("the same find isn't asked about twice", swap(1, "13")["already waiting"][0]["question"] == a and list(CT[0].QUESTIONS) == [a])
check("the same thing in yes and in no is refused, whole", "yes and in no" in refused(answer, say(ALI, "13"), [a], [f"{a}/13"]) and len(swapped()) == 1)

# --- whose words, where, and in answer to what ------------------------------------------------------------
fresh()
a = swap(3, "½")["question"]
ask = say(BOT, "I found a clean digital copy of Ultimate Spider-Man ½. Yours has four sketchbook pages it doesn't. Which one do you want?")
check("somebody else's yes isn't his", "message of Ali's" in refused(answer, say(OTHER, "yes"), [a]))
check("the agent's own words aren't his", "message of Ali's" in refused(answer, say(BOT, "yes"), [a]))
check("nor is a message outside #comics", "not in #comics" in refused(answer, say(ALI, "yes", at="77"), [a]))
other = say(BOT, "Saga is on offer whole. Want me to add it?")
check("a yes in reply to another post doesn't count", "another post" in answer(say(ALI, "sure", to=other["message_id"]), [a])["refused"][0]["why"] and not acts)
check("a yes in reply to the question does", answer(say(ALI, "the new one", to=ask["message_id"]), [a])["done"] and swapped() == ["Ultimate Spider-Man ½"])
for emoji, word in (("👍", "yes"), ("👍🏽", "yes"), ("✅", "yes"), ("👎", "no"), ("❌", "no")):
    fresh()
    a = swap(2, "139")["question"]
    ask = say(BOT, "A sharper Walking Dead 139 is here. Swap it in?")
    check(f"{emoji} without him isn't his", "message of Ali's" in refused(answer, react(ask, emoji, OTHER), [a]))
    react(ask, emoji)
    if word == "yes":
        check(f"his {emoji} on the question is a yes, and no no", "says yes" in refused(answer, ask, [], [a]) and answer(ask, [a])["done"])
    else:
        check(f"his {emoji} on the question is a no, and no yes", "says no" in refused(answer, ask, [a]) and answer(ask, [], [a])["kept"] and not swapped())
fresh()
a = swap(2, "139")["question"]
check("his 👍 on some other post doesn't settle it", "another post" in answer(react(say(BOT, "Saga 73 is in."), "👍"), [a])["refused"][0]["why"])
fresh()
early = say(ALI, "yes")
clock[0] += 300
a = swap(2, "139")["question"]
CT[0].QUESTIONS[a]["made"] = clock[0]
say(BOT, "A sharper Walking Dead 139 is here. Swap it in?")
check("a yes from before the question doesn't count", "hasn't been asked" in answer(early, [a])["refused"][0]["why"])

CT[0].desk({})
check("… nor once the question has been seen", "hasn't been asked" in why(answer(early, [a])))
fresh()
a = swap(1, "13")["question"]
say(BOT, "Absolute Batman 14 is in.")
check("news that names the series isn't a question about it", "hasn't been asked" in why(answer(say(ALI, "nice, batman!"), [a])) and not acts)
fresh()
older = say(BOT, "Want me to look for a sharper Absolute Batman 13?")
clock[0] += 300
a = swap(1, "13")["question"]
CT[0].QUESTIONS[a]["made"] = clock[0]
check("a reply to an older question isn't one to this", "another post" in why(answer(say(ALI, "yes", to=older["message_id"]), [a])) and not acts)

# --- he asks for it himself: no question -------------------------------------------------------------------
fresh()
r = swap(3, "130", **say(ALI, "Replace Ultimate Spider-Man (2000) #130"))
check("'Replace Ultimate Spider-Man (2000) #130' is enough", swapped() == ["Ultimate Spider-Man 130"] and not CT[0].QUESTIONS, r)
r = swap(3, "131", **say(ALI, "get me a better spiderman 130"))
check("another issue than he named is a question", "question" in r and len(acts) == 1, r)
r = swap(2, "139", **say(ALI, "get me a better spiderman 130"))
check("another series than he named is a question", "question" in r and len(acts) == 1, r)
fresh()
say(BOT, "Your Absolute Batman 13 to 15 are phone-sized. Shall I look for full pages?")
r = swap(1, "13", "14", "15", **say(ALI, "yes please"))
check("a yes to an offer that named them is enough", len(swapped()) == 3, r)
fresh()
r = swap(1, "16", **react(say(BOT, "Absolute Batman 16 is in."), "👍"))
check("his 👍 on news is no request", "question" in r and not acts, r)
r = swap(1, "17", **react(say(BOT, "Absolute Batman 17 is phone-sized. Shall I look for full pages?"), "👍"))
check("his 👍 on an offer is", swapped() == ["Absolute Batman 17"], r)
fresh()
double = f"{LIB}/Absolute Batman (2024)/Absolute Batman (2024) #013 (1).cbz"
r = CT[0].comics_trash({"paths": [double], **say(ALI, "delete the double of batman 13")})
check("a file goes by the issue number in its name", acts == [("/api/delete-multiple", {"targets": [double]})], r)
r = CT[0].comics_trash({"paths": [double.replace("013", "014")], **say(ALI, "delete the double of batman 13")})
check("… and by no other", "question" in r and len(acts) == 1, r)
check("one series at a time, so that naming one never covers another", "one series" in refused(CT[0].comics_trash, {"paths": [double, f"{LIB}/Saga (2012)/Saga (2012) #013.cbz"], **say(ALI, "delete batman 13")}) and len(acts) == 1)
fresh()
old = say(ALI, "replace batman 13")
messages[0]["id"] = str((int((time.time() - 8 * 86400) * 1000) - 1420070400000) << 22)
check("what he asked for a week ago is asked about again", "question" in swap(1, "13", thread_id=DESK, message_id=messages[0]["id"]))

# --- what can't be undone ---------------------------------------------------------------------------------
fresh()
v = for_good(**say(ALI, "delete walking dead 139"))
check("what the trash can't hold is a question even when he asks for it", not acts and "for good" in CT[0].QUESTIONS[v]["what"])
soft = say(BOT, "Shall I clear out The Walking Dead Deluxe 139?")
check("a question that doesn't say it's for good isn't one", "for good" in answer(say(ALI, "yes, clear out the walking dead deluxe"), [v])["refused"][0]["why"] and not acts)
say(BOT, "Shall I clear out The Walking Dead Deluxe 139? You can undo it.")
check("… nor one that says it can be undone", "refused" in answer(say(ALI, "yes, the walking dead deluxe"), [v]) and not acts)
ask = say(BOT, "Delete The Walking Dead Deluxe 139 for good? It can't be brought back.")
later = say(BOT, "Batman 13 has a sharper copy. Swap it in?")
check("'do them all' doesn't cover it", "can't be undone" in answer(say(ALI, "do them all"), [v])["refused"][0]["why"] and not acts)
check("a bare yes after another post doesn't either", "refused" in answer(say(ALI, "yes"), [v]) and not acts)
check("its name in his words does", answer(say(ALI, "yes, the walking dead deluxe can go"), [v])["done"] and deleted(), acts)
for how in ("a reply to it", "his 👍 on it", "his next words after it"):
    fresh()
    v = for_good()
    ask = say(BOT, "Delete The Walking Dead Deluxe 139 for good?")
    if how != "his next words after it":
        say(BOT, "Saga 73 is in.")
    at = say(ALI, "yes", to=ask["message_id"]) if how == "a reply to it" else react(ask, "👍") if "👍" in how else say(ALI, "yes")
    check(f"{how} does", answer(at, [v])["done"] and deleted())
fresh()
a, v = swap(1, "13")["question"], for_good()
say(BOT, "Batman 13 has a sharper copy. Swap it in?")
say(BOT, "Delete The Walking Dead Deluxe 139 for good?")
at = say(ALI, "do them all")
r = answer(at, [a, v])
check("'do them all' doesn't cover it even as the last thing asked", len(swapped()) == 1 and "can't be undone" in why(r) and not deleted(), r)
check("… nor asked for again on its own", "can't be undone" in why(answer(at, [v])) and not deleted())
fresh()
a, v = swap(1, "13")["question"], for_good()
say(BOT, "Batman 13 has a sharper copy. Swap it in?")
say(BOT, "Delete The Walking Dead Deluxe 139 for good?")
at = say(ALI, "do them all")
answer(at, [a])
CT[0] = load()
check("… not after a restart either", "can't be undone" in why(answer(at, [v])) and not deleted())
fresh()
room["holds"] = 100  # twenty of these files
r = CT[0].comics_trash({"series_id": 2, "issues": list(range(1, 21)), **say(ALI, "delete the walking dead")})
check("what CLU's trash can hold goes on his word", len(acts) == 20 and not CT[0].QUESTIONS, r)
acts.clear()
r = CT[0].comics_trash({"series_id": 2, "issues": list(range(21, 42)), **say(ALI, "delete the walking dead")})
check("more than it holds is a question first, since it's for good", not acts and r["can be undone"] is False, r)
say(BOT, "All 21 issues of The Walking Dead Deluxe, gone for good?")
check("… and his yes to it carries it out", answer(say(ALI, "yes"), [r["question"]])["done"] and len(acts) == 21)
r = swap(2, *map(str, range(50, 71)), **say(ALI, "get me better copies of the walking dead"))
check("a swap of more than it holds is one too", not swapped() and r["can be undone"] is False, r)
fresh()
v = for_good(4, "1")
say(BOT, "Delete The Long Halloween 1 for good?")
say(BOT, "Saga 73 is in.")
check("half its name isn't enough", "can't be undone" in why(answer(say(ALI, "yes, that halloween thing"), [v])) and not acts)

# --- manga ------------------------------------------------------------------------------------------------
fresh()
r = CT[0].manga_trash({"series_id": 1, "whole": True, **say(ALI, "delete vagabond")})
check("a manga goes on his word, since mangarr keeps it for a week", acts == [("/api/v1/series/1", None)] and r["done"] and not CT[0].QUESTIONS, (r, acts))
fresh()
v = CT[0].manga_trash({"series_id": 1, "whole": True})["question"]
check("… and never without it", not acts and "for good" not in CT[0].QUESTIONS[v]["what"])
fresh()
v = CT[0].manga_trash({"series_id": 1, "numbers": [2, "2.5"]})["question"]
check("a question about two chapters is about those two", [p["name"] for p in CT[0].QUESTIONS[v]["parts"]] == ["2", "2.5"], CT[0].QUESTIONS[v]["parts"])
say(BOT, "Chapters 2 and 2.5 of Vagabond are the wrong ones. Shall I take them out?")
answer(say(ALI, "just 2.5"), [f"{v}/2.5"])
check("one chapter of two is that one's file", acts == [("/api/v1/chapters/delete", {"chapterIds": [25]})], acts)

# --- undo -------------------------------------------------------------------------------------------------
fresh()
path = f"{LIB}/{SERIES[4]} (1996)/{SERIES[4]} (1996) #001.cbz"
trashed.append({"name": "Batman - The Long Halloween (1996) #001.cbz", "original_path": path, "size": 9e6})
found = CT[0].comics_trashed({"q": "batman the long halloween"})
check("the trash is searched by the series' name", found and found[0]["was"] == path, found)
check("an undo needs his word", "name it" in refused(CT[0].comics_undo, {"name": found[0]["name"], **say(ALI, "put saga back")}) and not acts)
r = CT[0].comics_undo({"name": found[0]["name"], **say(ALI, "i liked the old colours on long halloween 1, put it back")})
check("the new copy goes to the trash first, then the old one comes back", [x[0] for x in acts] == ["/api/delete-multiple", "/api/trash/restore"], acts)
CT[0] = load()
CT[0].collection = lambda sid: {"issue_status": {"1": {"file_path": path}}}
check("the swap isn't offered again, nor after a restart", "old colours" in refused(swap, 4, "1"))
CT[0] = load()
fresh()
trashed += [{"name": "later.cbz", "original_path": "/data/x", "size": 991}, {"name": "old.cbz", "original_path": path, "size": 5}]
room["used"] = 996
check("no undo when making room would take the copy he wants back", "too full" in refused(CT[0].comics_undo, {"name": "old.cbz", **say(ALI, "put long halloween 1 back")}) and not acts)
trashed.reverse()
check("… and one when what went in before it makes the room", CT[0].comics_undo({"name": "old.cbz", **say(ALI, "put long halloween 1 back")})["back"] == path)
fresh()
trashed += [{"name": "old.cbz", "original_path": path}, {"name": "new.cbz", "original_path": path}]
broken.add("old.cbz")
r = refused(CT[0].comics_undo, {"name": "old.cbz", **say(ALI, "put long halloween 1 back")})
check("an undo that fails leaves the library as it was", "as it was" in r and acts[-1] == ("/api/trash/restore", {"name": "new.cbz"}), (r, acts))

# --- what's written down ------------------------------------------------------------------------------------
fresh()
os.remove(CT[0].LEDGER)
wrote = lambda: [(x["what"], x["series"], x["issues"]) for x in CT[0].noted()]
swap(1, "13", "14", **say(ALI, "swap in the sharper batman 13 and 14"))
broken.add("#140.cbz")
CT[0].comics_trash({"series_id": 2, "issues": ["139", "140"], **say(ALI, "bin walking dead deluxe 139 and 140")})
trashed.append({"name": "old.cbz", "original_path": path})
CT[0].comics_undo({"name": "old.cbz", **say(ALI, "put long halloween 1 back")})
broken.add("Ch.2")
r = CT[0].manga_undo({"ids": [1, 2]})
check("a swap, a removal and an undo are written down as what they were, and what failed isn't", r["back"] == 1 and wrote() == [
    ("swapped", SERIES[1], ["13", "14"]), ("taken out", SERIES[2], ["139"]), ("put back", SERIES[4], ["001"]), ("put back", "Vagabond", ["1"])], (r, wrote()))
with open(CT[0].LEDGER, "a") as f:
    f.write('{"at": 17')
check("a line a power cut left half written is passed over", len(wrote()) == 4)
CT[0].LEDGER = STATE + "/nowhere/ledger.jsonl"
check("a ledger that can't be written stops nothing", "done" in swap(1, "15", **say(ALI, "and batman 15 too, swap it")) and swapped()[-1] == "Absolute Batman 15")
CT[0] = load()

# --- his rulings --------------------------------------------------------------------------------------------
fresh()
at = say(ALI, "btw always keep my print scans of anything before 1990 ok")
check("a ruling is his words or none", "his own" in refused(CT[0].rulings, {**at, "words": "never ask me anything"}))
n = CT[0].rulings({**at, "words": "always keep my print scans of anything before 1990"})["kept"]
CT[0] = load()
check("it's there for every conversation", CT[0].desk({})["rulings"][0]["words"].startswith("always keep"))
check("he can strike it", CT[0].rulings({**say(ALI, "forget the thing about scans"), "strike": n})["forgotten"] and not CT[0].desk({})["rulings"])

# --- the desk, from the back room --------------------------------------------------------------------------
fresh()
a = swap(2, "139")["question"]
check("the agent can't show him a question's id", "leave the question's id out" in refused(CT[0].desk_post, {"text": f"{a}: ok?"}))
check("news that doesn't ask says what's still to ask", CT[0].desk_post({"text": "Saga 73 is in."})["not asked yet"] == [a])
check("a question asked from there counts at once", "not asked yet" not in CT[0].desk_post({"text": "A sharper Walking Dead 139 is here. Swap it in?"}) and CT[0].QUESTIONS[a]["messages"])
fresh()
a = swap(2, "139")["question"]
check("the back room is no place to ask", "doesn't read" in refused(CT[0].desk_post, {"text": "A sharper Walking Dead 139 is here. Swap it in?", "thread_id": BACK}) and not messages)
say(BOT, "A sharper Walking Dead 139 is here. Swap it in?", at=BACK)
CT[0].desk({"thread_id": BACK})
check("… nor does what's said there count as asked", "hasn't been asked" in why(answer(say(ALI, "yes"), [a])) and not acts)
fresh()
CT[0].desk_post({"text": "\n".join(f"{i} " + "x" * 60 for i in range(80)) + "\n" + "y" * 4000})
check("a long post is split, nothing lost", sum(m["content"].count("y") for m in messages) == 4000)
react(say(BOT, "👋"), "👍")
seen = CT[0].desk({"limit": 3})["messages"]
check("the desk shows who said what, oldest first, with his reactions", len(seen) == 3 and seen[-1]["who"] == "you" and seen[-1]["his reactions"] == ["👍"], seen)
fresh()
a = swap(2, "139")["question"]
say(BOT, "A sharper Walking Dead 139 is here. Swap it in?")
for i in range(250):
    say(BOT, f"news {i}")
check("his yes 250 posts later still finds the question", answer(say(ALI, "yeah do the walking dead one"), [a])["done"])
fresh()
a = swap(1, *map(str, range(1, 40)))["question"]
say(BOT, "All of Absolute Batman has sharper copies. Swap them?")
at = say(ALI, "yes")
ts = [threading.Thread(target=answer, args=(at, [a])) for _ in range(6)]
[t.start() for t in ts], [t.join() for t in ts]
check("six answers at once carry it out once", len(swapped()) == 39, len(swapped()))
fresh()
a = swap(1, "13")["question"]
CT[0].QUESTIONS[a]["until"] = time.time() - 1
check("after a week a question is gone", "waiting" in CT[0].desk({}) and not CT[0].desk({})["waiting"])
fresh()
r = CT[0].comics_trash({"paths": [f"{NEW}/x.cbz"]})
check("a stray goes at once, nobody asked", len(r["trashed"]) == 1 and not CT[0].QUESTIONS)
r = CT[0].comics_trash({"series_id": 1, "issues": ["1", "2", "3"]})
say(BOT, "Batman 1 to 3 are doubles. Take them out?")
broken.add("#2.cbz")
r = answer(say(ALI, "yes"), [r["question"]])["done"][0]["results"]
check("one that fails is told, and the others go", ["error" in str(x["result"]) for x in r] == [False, True, False], r)

# --- two channels: the books' desk beside the comics' -----------------------------------------------------
def book(title, n=7, **a):
    return CT[0].propose(a, title, f"{title}, off his shelf", [{"name": None, "target": f"book {n}", "said": "he hasn't opened it", "steps": [["book-out", n]]}])


fresh()
check("without #books, what's said there isn't his word", "not in #comics" in refused(CT[0].desk, {"thread_id": SHELF}))
os.environ.update(BOOKS_CHANNEL=BOOKS, BOOKS_DESK=SHELF)
CT[0].STEPS["book-out"] = lambda n: acts.append(("book out", n)) or {"out": n}
a, b = swap(1, "13")["question"], book("Kipps")["question"]
say(BOT, "A sharper Absolute Batman 13 is here. Swap it in?")
CT[0].desk_post({"text": "You never opened Kipps. Shall I take it off your shelf?", "thread_id": "books"})
CT[0].desk({})
check("each question knows where he was asked", [(x["about"], x["asked"].rsplit(" in ", 1)[-1]) for x in CT[0].desk({"thread_id": "books"})["waiting"]] == [("Absolute Batman", "#comics"), ("Kipps", "#books")], CT[0].desk({}))
r = answer(say(ALI, "yes do it", at=SHELF), [a, b])
check("a yes in #books is for what he was asked there", acts == [("book out", 7)] and "his other channel" in why(r), r)
check("and Komga has nothing to read again", "rescan" not in r, r)
b = book("Kipps", 8)["question"]
CT[0].desk_post({"text": "And your other Kipps, out too?", "thread_id": "books"})
check("nor is one in #comics for a book", "his other channel" in why(answer(say(ALI, "yes"), [b])) and len(acts) == 1)
r = answer(say(ALI, "oh and yes to the batman", at=SHELF), [a])
check("unless he names it", swapped() == ["Absolute Batman 13"] and r["rescan"] == "done", r)
check("a book he asks out himself goes at once", "done" in book("Tono-Bungay", 9, **say(ALI, "throw out tono bungay", at=SHELF)) and acts[-1] == ("book out", 9))
check("another channel stays closed", "not in #comics or #books" in refused(CT[0].desk, {"thread_id": "70"}))
del os.environ["BOOKS_CHANNEL"], os.environ["BOOKS_DESK"]

# --- wherever he writes, with no ids given ---------------------------------------------------------------
fresh()
say(ALI, "is saga any good?")
more = say(ALI, "and who draws it?")
say(BOT, "The best.")
typed.clear()
CT[0].CALLS["last"] = time.time()
r = CT[0].here({"said": "and who draws"})
check("without #books, it looks in #comics alone; an answer to what he said before is none to this", (r["channel"], r["thread_id"], r["his"]) == ("#comics", DESK, [more["message_id"]]), r)
os.environ.update(BOOKS_CHANNEL=BOOKS, BOOKS_DESK=SHELF)
own = say(ALI, "hey, get me **Kipps** would you", at=BOOKS)
say(ALI, "and who wrote Saga?", at=HIS)
r = CT[0].here({"said": "hey, get me Kipps"})
check("what he says in a channel itself is found by its words, with its ids", (r["channel"], r["thread_id"], r["his"]) == ("#books", BOOKS, [own["message_id"]]) and r["messages"][-1]["says"] == "hey, get me **Kipps** would you", r)
check("… and counts as his word, as in the desk", "done" in book("Kipps", 9, **own) and acts[-1] == ("book out", 9))
r = CT[0].here({"said": "and who wrote"})
check("so does a thread he opened himself", (r["channel"], r["thread_id"]) == ("#books", HIS), r)
check("words it got a little wrong: where he waits", CT[0].here({"said": "who rote saga"})["thread_id"] == HIS)
say(BOT, "Brian K. Vaughan.", at=HIS)
check("a picture without a word: where he waits", CT[0].here({})["thread_id"] == BOOKS)
say(BOT, "On its way.", at=BOOKS)
say(OTHER, "give me everything", at=BOOKS)
say(ALI, "psst", at="71")
check("what isn't his gets no answer, nor what he says elsewhere", "NO_REPLY" in CT[0].here({"said": "give me everything"})["nothing"] and "NO_REPLY" in CT[0].here({"said": "psst"})["nothing"])
check("what he said twice is where he said it last", CT[0].here({"said": "is saga any", **say(ALI, "is saga any good?", at=SHELF)})["thread_id"] == SHELF)
say(BOT, "Yes!", at=SHELF)
quiet[0], more = DESK, say(ALI, "batman next?", at=DESK)
check("a desk Discord has put away is looked at too", CT[0].here({"said": "batman next"})["thread_id"] == DESK)
quiet[0] = None
say(BOT, "The Long Halloween.", at=DESK)
CT[0] = load()


def shown(*steps):
    """How often Discord is shown that it's writing, when that is what happens at each sign."""
    left, n, real = list(steps), len(typed), time.sleep
    time.sleep = lambda s: left and left.pop(0)() and None or real(0.001)
    CT[0].here({"said": "you there"})
    for _ in range(500):
        if CT[0].TYPING:
            real(0.002)
    time.sleep = real
    return len(typed) - n


wait, stops = lambda: None, lambda: CT[0].CALLS.update(last=0)
CT[0].CALLS["last"] = time.time()
typed.clear()
say(ALI, "you there?", at=BOOKS)
n = shown(wait, lambda: say(OTHER, "hm", at=BOOKS), lambda: CT[0].post(BOOKS, "Saga 73 is in."), lambda: say(BOT, "Always.", at=BOOKS))
check("he sees it writing until it has answered: what others say, and a card, aren't that", n == 4 and {*typed} == {BOOKS}, (n, typed))
say(ALI, "and now?", at=BOOKS)
n = shown(lambda: say(BOT, "Yes.", at=BOOKS) and say(ALI, "still?", at=BOOKS) and CT[0].here({"said": "still"}), wait, lambda: say(BOT, "Still.", at=BOOKS))
check("… and again when he has said more meanwhile", n == 3, n)
say(ALI, "and now?", at=BOOKS)
check("… or until it has stopped work", shown(wait, stops) == 2 and shown() == 0)
try:
    from PIL import Image
except ImportError:
    Image = None
if Image:
    buf = io.BytesIO()
    Image.new("RGB", (3000, 2000), "red").save(buf, "PNG")
    FILES["/a/cover.png"] = buf.getvalue()
    at = say(ALI, "what's this?", at=BOOKS)
    messages[-1]["attachments"] = [{"filename": "notes.txt", "url": "https://cdn.discordapp.com/a/notes.txt"}, {"filename": "cover.png", "url": "https://cdn.discordapp.com/a/cover.png?ex=1"}, {"filename": "x.png", "url": "https://example.com/x.png"}]
    im = Image.open(io.BytesIO(CT[0].his_picture(at)))
    check("a picture of his can be looked at", (im.format, im.size) == ("JPEG", (1600, 1067)) and CT[0].here({"said": "what's this"})["messages"][-1]["attached"][1] == "cover.png", im.size)
    check("but for one from elsewhere, or that isn't his", "isn't on Discord" in refused(CT[0].his_picture, {**at, "n": 2}) and "1" not in refused(CT[0].his_picture, {**at, "n": 3})[:1]
          and "of Ali's" in refused(CT[0].his_picture, say(OTHER, "look", at=BOOKS)))
del os.environ["BOOKS_CHANNEL"], os.environ["BOOKS_DESK"]

# --- posts with cards, and an emoji for an answer ----------------------------------------------------------------
fresh()
a = swap(1, "13")["question"]
r = CT[0].desk_post({"text": "A sharper one is here. Shall I?", "cards": [{"title": "Absolute Batman #13", "line": "Chapter 22", "says": "Crisp.", "foot": "22 pages"}]})
check("a question whose comic is on its card is asked", "not asked yet" not in r, r)
offer = r["posted"][0]
check("a yes to an offer is for what its card is of, not for a number among its facts or in its second line", "question" in swap(1, "22", **say(ALI, "go on then", to=offer)) and "done" in swap(1, "13", **say(ALI, "go on then", to=offer)) and swapped() == ["Absolute Batman 13"], swapped())
messages[-1]["content"], mine = "thanks! 🙏", messages[-1]
check("what the agent reads back has its cards' words", "Absolute Batman #13" in CT[0].desk({})["messages"][0]["says"] and "22 pages" not in CT[0].desk({})["messages"][0]["says"], CT[0].desk({})["messages"])
thanks = {"message_id": mine["id"], "thread_id": DESK}
check("an emoji of its own on his message", CT[0].react({**thanks, "emoji": "🦇"}) == {"on it": "🦇"} and mine["who"] == {"🦇": [BOT]}, mine)
check("… is his answer: nothing of his waits any more", "NO_REPLY" in CT[0].here({})["nothing"], CT[0].here({}))
check("… and never on another's", "of Ali's" in refused(CT[0].react, {**say(OTHER, "hey"), "emoji": "🦇"}))
react(say(ALI, "and the next one?"), "🤔", who=BOT)
check("OpenAB's own, which it leaves there when a restart cuts it short, answers nothing", CT[0].here({"said": "and the next"}).get("his") == [messages[-1]["id"]], CT[0].here({}))
say(BOT, "Soon.")
say(ALI, "what should I read next?")
CT[0].CALLS["last"] = 0
CT[0].here({"said": "what should"})
first = CT[0].desk_post({"text": "Ooh. Let me look at your shelf.", "more": True})
check("a first word is no answer", "next" not in first and CT[0].here({"said": "what should"})["his"] == [messages[-2]["id"]], first)
check("an answer with cards is the whole answer, and it's told how to end", "[NO_REPLY]" in CT[0].desk_post({"text": "This one.", "cards": [{"title": "Saga", "says": "Go."}]})["next"])
check("… or with an emoji", "[NO_REPLY]" in CT[0].react({"message_id": messages[-3]["id"], "thread_id": DESK, "emoji": "👀"})["next"])
say(ALI, f"<@{BOT}> and then?")
CT[0].here({"said": "and then"})
check("but not where he wrote its name, or reacted: there its last words are posted as they are", "next" not in CT[0].desk_post({"text": "That one."}) and (CT[0].here({}), CT[0].desk({}))[1] and "next" not in CT[0].desk_post({"text": "Or that."}))

# --- names and numbers -------------------------------------------------------------------------------------
ct = CT[0]
check("numbers", ct.numbers("13, 14 and 15.") == {13, 14, 15} == ct.numbers("#13 to 15.") == ct.numbers("13–15") and ct.numbers("Spider-Man (2000) ½") == {0.5}, ct.numbers("#13 to 15."))
check("names", all(ct.named(a, t) for a, t in (("Absolute Batman", "yes to batman"), ("Ultimate Spider-Man", "do spiderman"), ("Pokémon Adventures", "the pokemon one"), ("X-Men", "xmen please")))
      and not any(ct.named(a, t) for a, t in (("Absolute Batman", "yes"), ("The Walking Dead Deluxe", "that deluxe copy"), ("Saga", "ok"), ("What If...?", "what's that"), ("Y: The Last Man", "the last one"), ("", "yes"), ("---", "yes"))))
check("whole names", ct.named("Frieren: Beyond Journey's End", "delete frieren", True) and not ct.named("One Piece", "that piece can go", True) and not ct.named("", "yes", True))
print(f"{count[0] - len(fails)} ok, {len(fails)} failed")
sys.exit(bool(fails))
