"""The librarian's verbs for books, against a real BookOrbit and sources made up beside it, with a Discord made up here. It's run there,
beside `order.py`, which sets that BookOrbit up (stacks/dmz/bookorbit/test/run.sh), in comics-tools' own image; a minute.
"""
import concurrent.futures
import io
import json
import os
import re
import sys
import threading
import time
import urllib.parse
import urllib.request

from PIL import Image

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "../tools"), os.path.join(HERE, "../../bookorbit/test")]
ALI, BOT, CHANNEL, DESK, BACK, BOOKS, SHELF = "1351", "1567", "10", "20", "30", "50", "60"
os.environ.update(COMICS_ALI=ALI, COMICS_CHANNEL=CHANNEL, COMICS_DESK=DESK, COMICS_BACK=BACK, BOOKS_CHANNEL=BOOKS, BOOKS_DESK=SHELF, DISCORD_BOT_TOKEN="d-token")
API, FAKE, ME = "http://bookorbit:3000/api/v1", "http://ct-books-fake:8080", {"username": "trial", "password": "Trial-of-the-librarian-1"}
MAY = ["library_download", "library_upload", "library_edit_metadata", "library_delete_books", "book_request_access", "manage_book_requests",
       "book_request_auto_approve", "book_request_self_fulfill"]  # the key, as Ali makes it
WELLS = "H. G. Wells"
fails, count, messages, clock = [], [0], [], [0]


def check(name, cond, detail=""):
    count[0] += 1
    if not cond:
        fails.append(name)
    print(("ok    " if cond else "FAIL  ") + name, "" if cond else f"| {json.dumps(detail, ensure_ascii=False, default=str)[:900]}", flush=True)
    return cond


def until(so, seconds=60):
    end = time.time() + seconds
    while time.time() < end:
        if r := so():
            return r
        time.sleep(0.5)
    return None


def admin(method, path, body=None, data=None, kind="application/json"):
    q = urllib.request.Request(API + path, data if data is not None else None if body is None else json.dumps(body).encode(),
                               {"content-type": kind, **({"authorization": f"Bearer {admin.key}"} if admin.key else {})}, method=method)
    try:
        with urllib.request.urlopen(q, timeout=60) as r:
            return json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"{method} {path}: {e.code} {e.read()[:300]}") from None


def set_up():
    """What `order.py` sets last is there."""
    try:
        admin.key = admin.key or admin("POST", "/auth/login", ME)["accessToken"]
        return len(admin("GET", "/admin/book-request-automation")["profiles"]["ebook"]) == 3
    except (RuntimeError, OSError, KeyError, TypeError):
        time.sleep(1)  # five tries a minute, at most, would be too few for more
        return False


admin.key = None
if not until(set_up, 90):
    sys.exit("BookOrbit wasn't set up")
os.environ["BOOKORBIT_API_KEY"] = admin("POST", "/api-keys", {"name": "the librarian", "access": "write", "expiresInDays": None, "libraryIds": None, "permissions": MAY})["token"]
with open(os.path.join(HERE, "../../bookorbit/test/paid.mjs"), "rb") as f:
    admin("POST", "/admin/request-indexers/plugins", data=b'--x\r\ncontent-disposition: form-data; name="file"; filename="index.mjs"\r\ncontent-type: text/javascript\r\n\r\n'
          + f.read() + b"\r\n--x--\r\n", kind="multipart/form-data; boundary=x")
admin("POST", "/admin/request-indexers", {"name": "Z-Library", "adapterType": "made-up", "baseUrl": f"{FAKE}/paid", "enabled": True, "allowPrivateAddress": True})

import books  # noqa: E402
import comics_tools as T  # noqa: E402
import fake  # noqa: E402


# --- Discord ------------------------------------------------------------------------------------------------------------------
def say(who, content, to=None, at=SHELF, files=()):
    clock[0] = max(clock[0] + 1, time.time())
    m = {"id": str((int(clock[0] * 1000) - 1420070400000) << 22), "author": {"id": who, "username": "x"}, "content": content, "at": at, "reactions": [],
         "attachments": [{"filename": name, "url": f"https://cdn.discordapp.com/{name}"} for name in files]}
    if to:
        m["referenced_message"] = next(x for x in messages if x["id"] == to)
    messages.append(m)
    return {"message_id": m["id"], "thread_id": at}


def discord(method, url, body, pictures):
    u = urllib.parse.urlsplit(url)
    ask, path = dict(urllib.parse.parse_qsl(u.query)), u.path.removeprefix("/api/v10")
    if path == "/users/@me":
        return {"id": BOT}
    if m := re.fullmatch(r"/channels/(\d+)", path):
        return {"id": m[1], "parent_id": {DESK: CHANNEL, BACK: CHANNEL, SHELF: BOOKS}.get(m[1])}
    if m := re.fullmatch(r"/channels/(\d+)/messages", path):
        if method == "POST":
            posted.append((m[1], body["content"], len(pictures), [[*T.texts(e)[:-1], e.get("url")] for e in body.get("embeds", ())]))
            out = say(BOT, body["content"], at=m[1])["message_id"]
            messages[-1]["embeds"] = body.get("embeds", [])
            return {"id": out}
        there = [x for x in messages if x["at"] == m[1] and int(x["id"]) < int(ask.get("before") or 2**63)]
        return there[::-1][:int(ask["limit"])]
    m = re.fullmatch(r"/channels/(\d+)/messages/(\d+)", path)
    return next(x for x in messages if x["id"] == m[2] and x["at"] == m[1])


posted, sent, real = [], {"kipps.epub": fake.epub("Kipps, Again", WELLS)}, T.call
T.call = lambda method, url, body=None, timeout=120, raw=False, pictures=(): discord(method, url, body, pictures) if "discord.com" in url else sent[url.rsplit("/", 1)[1]] if "discordapp" in url \
    else real(method, url, body, timeout, raw)


def refused(fn, a):
    try:
        return f"not refused: {fn(a)}"
    except T.Refused as e:
        return str(e)


def verb(method, path, a):
    """A verb as the agent calls it: what it answers, as it reads it."""
    return json.loads(T.scrub(json.dumps(T.VERBS[(method, path)][0](a), ensure_ascii=False, default=str)))


def get(title, **more):
    """He asks for a book, and the agent hears how it ended."""
    return pool.submit(verb, "POST", "/books/get", {"books": [{"title": title, "author": WELLS, **more}], **say(ALI, f"get me {title}"), "wait": 60})


def number(line):
    return int(line.split(" | ")[0])


def on_disk():
    return sorted(os.path.relpath(os.path.join(at, f), "/books/own/ebooks") for at, _, fs in os.walk("/books/own/ebooks") for f in fs)


books.AGAIN = 2
one = {"state": "next", "title": "Kipps", "list": [{"indexerId": 1, "guid": "t", "indexerName": "MyAnonamouse", "delivery": "torrent", "rank": 1}], "looked": time.time(), "request": 1, "picks": [], "tried": {},
       "tries": 0, "fails": 0, "after": 0, "shut": {}, "away": {"Z-Library": "no answer"}}
books.begin(one)
check("only the last resort has it, and a source didn't answer: that one is asked again first", one["state"] == "next" and one["fails"] == 1 and one["after"] > time.time(), one)
threading.Thread(target=books.work, daemon=True).start()
pool = concurrent.futures.ThreadPoolExecutor(8)

# --- one book ----------------------------------------------------------------------------------------------------------------------
several = pool.submit(verb, "POST", "/books/get", {"books": [{"title": t, "author": WELLS} for t in ("The Sea Lady", "Marriage", "The Undying Fire")], **say(ALI, "the sea lady, marriage, undying fire pls")})
ann, bishop = get("Ann Veronica", series="Scientific Romances", number=2), get("The Soul of a Bishop")
his = admin("POST", "/book-requests", {"mediaKind": "ebook", "title": "The Passionate Friends", "authors": [WELLS], "language": "en"})["request"]["id"]  # ordered in the app itself
until(lambda: admin("GET", f"/book-requests/{his}")["status"] == "needs_review", 30)
friends, away = get("The Passionate Friends"), get("The Research Magnificent")


def picks(his):
    """Three copies of one book: it picks the last and the middle one, turns both down, and takes the first after all."""
    r = verb("GET", "/books/posts", {"title": "Bealby", "author": WELLS})
    first, middle, last = (number(x) for x in r["fit, best first"])
    told = [verb("POST", "/books/grab", {"order": r["order"], "copies": [last, middle], **his, "wait": 60}), verb("POST", "/books/wrong", {"order": r["order"], "why": "an old translation", "wait": 60}),
            verb("POST", "/books/wrong", {"order": r["order"], "why": "that one too", "next": False})]
    told.append(r["order"] in books.job_of(r["order"])["told"])  # so `ended`, which the others wait for, has nothing of it
    return [x.split(" | ")[2] for x in r["fit, best first"]], [*told, verb("POST", "/books/grab", {"order": r["order"], "copies": [first], "wait": 60})]


bealby = pool.submit(picks, say(ALI, "get me bealby"))
check("nothing without his word for it", "isn't Ali" in refused(books.books_get, {"books": [{"title": "Marriage", "author": WELLS}], **say(BOT, "get it")}) or "must be a message" in refused(books.books_get, {"books": [{"title": "Marriage", "author": WELLS}], **say(BOT, "get it")}))
r = ann.result()
one = (r.get("ended") or [{}])[0]
check("one that came with parts missing gives way to the next", one.get("is") == "on the shelf" and "parts aren't there" in str(one.get("tried")) and "retail" not in one.get("copy", "retail"), r)
check("with what the librarian reads of it", one.get("check", "").startswith("whole") and "Ann Veronica" in one.get("first pages", "") and one.get("chapters") == 12 and one.get("words", 0) > 50000, one)
here = until(lambda: [x for x in on_disk() if "Ann Veronica" in x and "Scientific Romances" in x], 10)
check("filed under its series and number", here and len(here) == 1 and "02" in here[0], on_disk())
b = books.record(one.get("id") or 1)
check("and so in its record", b["seriesName"] == "Scientific Romances" and books.number(b["seriesIndex"]) == "2", {k: b.get(k) for k in ("seriesName", "seriesIndex")})
r = friends.result()
one = (r.get("ended") or [{}])[0]
check("one he had ordered in the app, held there as it's broken, and there's no other: nowhere", one.get("is") == "nowhere to be had" and "damaged" in str(one.get("tried")), r)
r = get("The Passionate Friends").result()
check("asked for again, what was no good isn't fetched again", r["ended"][0]["is"] == "nowhere to be had" and len(r["ended"][0]["tried"]) == len(one["tried"]), [one, r])

r = away.result()
check("SABnzbd away for a moment: tried again, and the copy isn't held against it", (r.get("ended") or [{}])[0].get("is") == "on the shelf" and "tried" not in r["ended"][0], r)

# --- what costs something: compared, then chosen -----------------------------------------------------------------------------------
spent = lambda: len(books.used("Z-Library"))  # noqa: E731
r = bishop.result()
one = (r.get("ended") or [{}])[0]
check("somebody else's book in the free copy; the rest is the librarian's to choose", "yours to choose" in one.get("is", "") and "someone else" in str(one.get("tried")), r)
fit = one.get("fit, best first") or ["0"]
check("nothing is spent on the way: what it would cost is said", spent() == 0 and len(fit) == 1 and "Cassell, 1917" in fit[0] and one["what one costs"] == {"Z-Library": "one of the 10 downloads left there today"}, one)
r = verb("POST", "/books/grab", {"order": one["order"], "copies": [number(fit[0])], "wait": 60})
check("the one it picked: on the shelf", (r.get("ended") or [{}])[0].get("is") == "on the shelf" and r["ended"][0]["from"] == "Z-Library" and spent() == 1, r)
r = verb("GET", "/books/posts", {"title": "The War in the Air", "author": WELLS})
war, sure = r["order"], r.get("not sure") or {}
check("every copy side by side, a line each: what fits, what may be it, and how many don't", sorted(x.split(" | ", 2)[2] for x in r["fit, best first"]) == ["The War in the Air (George Bell, 1908) | epub | 0.90 MB", "The War in the Air (Penguin, 2005) | epub | 1.6 MB"]
      and [x for why, xs in sure.items() if "doesn't say by whom" in why for x in xs] == ["3 | Z-Library | The War in the Air | epub | 0.70 MB"] and r["not shown"] == {"no EPUB": 1} and "9 downloads" in r["what one costs"]["Z-Library"], r)
second = r["fit, best first"][1]
scan = number(next(x for xs in (verb("GET", "/books/posts", {"order": war, "all": "true"}).get("not sure") or {}).values() for x in xs if "Scan" in x))
im = Image.open(io.BytesIO(books.books_covers({"order": war})))
check("their covers on one picture", im.format == "JPEG" and im.width > 800, im.size)
check("and that has cost nothing", spent() == 1)
check("one nobody asked for isn't fetched", "message_id" in refused(books.books_grab, {"order": war, "copies": [1]}) or "missing" in refused(books.books_grab, {"order": war, "copies": [1]}), refused(books.books_grab, {"order": war, "copies": [1]}))
check("a PDF only on his yes to that", "ask him, naming The War in the Air" in refused(books.books_grab, {"order": war, "copies": [scan], **say(ALI, "get me that one")}))
r = verb("POST", "/books/grab", {"order": war, "copies": [number(second)], **say(ALI, "the war in the air, that second one"), "wait": 60})
check("the second one, as picked", (r.get("ended") or [{}])[0].get("copy") == second.split(" | ")[2], r)

# --- a tracker, his last resort: seeded for three days ---------------------------------------------------------------------------------
LAST = "last resort, when nobody else has the right one"
r = verb("GET", "/books/posts", {"title": "The World Set Free", "author": WELLS})
r = verb("POST", "/books/grab", {"order": r["order"], "copies": [number(r[LAST][0]), number(r["fit, best first"][0])], **say(ALI, "and the world set free"), "wait": 60})
free = (r.get("on its way") or r["ended"])[0]
check("both picked: the tracker's is asked for last, whatever its place, once the other has come and is no good", spent() == 3 and len(free.get("tried", [])) == 1, r)
check("too many wait to be seeded there: it waits, and says so", "still has to be seeded" in free.get("waits", ""), r)
books.BOOKS["orders"][free["order"]].update(after=0, shut={})
books.WAKE.set()
check("and comes once there's room", until(lambda: books.BOOKS["orders"][free["order"]]["state"] == "in") and books.BOOKS["orders"][free["order"]]["copy"]["indexerName"] == "MyAnonamouse", books.BOOKS["orders"][free["order"]])

# --- nothing more to be had today --------------------------------------------------------------------------------------------------------
books.A_DAY["Z-Library"] = 3
r = verb("GET", "/books/posts", {"title": "The Dream", "author": WELLS})
check("when the day's are used up, it's said", "used up" in r["what one costs"]["Z-Library"], r)
r = verb("POST", "/books/grab", {"order": r["order"], "copies": [1], **say(ALI, "get the dream then"), "wait": 60})
dream = (r.get("on its way") or r["ended"])[0]["order"]
check("and it waits, without trying", "used up" in str(r.get("on its way")) and spent() == 3, r)
books.A_DAY["Z-Library"] = 10
books.BOOKS["orders"][dream].update(after=0, shut={})
books.WAKE.set()
check("the source says so itself: it waits too, and the copy isn't held against it", until(lambda: books.BOOKS["orders"][dream]["after"] > time.time() + 3600) and not books.BOOKS["orders"][dream]["tried"], books.BOOKS["orders"][dream])

r = verb("GET", "/books/posts", {"title": "The Wonderful Visit", "author": WELLS})
visit = r["order"]
check("the tracker's stand apart from the others, with how many seed each", [[x.split(" | ", 1)[1] for x in r.get(k, [])] for k in ("fit, best first", LAST)]
      == [["Z-Library | The Wonderful Visit (Dent, 1895) | epub | 0.80 MB"], ["MyAnonamouse | The Wonderful Visit | epub | 0.90 MB | 7 seeders | no cover"]], r)
check("what one costs; and one for VIP members alone, or of several books, doesn't fit", r["what one costs"]["MyAnonamouse"].startswith("three days of seeding") and r["not shown"] == {"only for the VIP members there": 1, "several books in one": 1}, r)
r = verb("POST", "/books/grab", {"order": visit, "copies": [number(r["fit, best first"][0]), number(r[LAST][0])], **say(ALI, "get me the wonderful visit"), "wait": 60})
check("both picked, and the day's downloads are used up: those are waited for", "Z-Library" in (r.get("on its way") or [{}])[0].get("waits", "") and "tried" not in r["on its way"][0], r)
r = verb("GET", "/books/posts", {"order": visit})
check("while it waits, its copies can be looked at, and it waits on", bool(r.get(LAST)) and books.BOOKS["orders"][visit]["state"] == "next" and len(books.BOOKS["orders"][visit]["picks"]) == 2, r)
r = verb("POST", "/books/grab", {"order": visit, "copies": [number(r[LAST][0])], **say(ALI, "cant wait till tomorrow"), "wait": 60})
check("he won't wait: the tracker's alone, and it comes", (r.get("ended") or [{}])[0].get("from") == "MyAnonamouse" and r["ended"][0]["is"] == "on the shelf" and spent() == 3, r)

# --- several, while the agent talks on -------------------------------------------------------------------------------------------------
r = several.result()
check("several: an answer at once", len(r.get("on its way", [])) == 3 and "ended" not in r, r)
r = until(books.ended)
new = json.loads(json.dumps(next(iter((r or {"": {"books": []}}).values()))))
check("and it's woken when the last has ended, with where he asked", [x["is"] for x in new["books"]] == ["on the shelf", "on the shelf", "nowhere to be had"] and new["thread_id"] == SHELF, new)
check("once", not books.ended())
fire = new["books"][2]
check("one whose name leaves the author out is the librarian's to judge", len(fire.get("not sure") or {}) == 1 and "doesn't say by whom" in str(fire["not sure"]) and fire["what one costs"] == {"Geek": "nothing"}, fire)
r = verb("POST", "/books/grab", {"order": fire["order"], "copies": [1], "wait": 60})
check("and to take, as he asked for the book", (r.get("ended") or [{}])[0].get("is") == "on the shelf", r)
sea = new["books"][0]
r = verb("POST", "/books/wrong", {"order": sea["order"], "why": "an old translation", "wait": 60})
check("one that came and isn't it: out again, the next looked for", (r.get("ended") or [{}])[0].get("is") == "nowhere to be had" and "an old translation" in str(r) and not [x for x in on_disk() if "Sea Lady" in x], r)
names, r = bealby.result()
came = [x["ended"][0].get("copy") if "ended" in x else None for x in (r[0], r[1], r[4])]
check("what it turns down gives way to its own next pick, not to a better one it didn't pick", came[:2] == [names[2], names[1]], [names, r])
check("none after that: it's out, and the agent isn't woken for it", "Bealby" in r[2].get("out", "") and r[3], r[2:4])
check("and the list it has seen still counts", came[2] == names[0], [names, r[4]])
shelf = {re.sub(r"^\[\d+\] | by .*$", "", x): int(re.match(r"\[(\d+)", x)[1]) for x in verb("GET", "/books/shelf", {})["Books"]}
check("the jobs, and how each stands", len(verb("GET", "/books/jobs", {})) >= 6, verb("GET", "/books/jobs", {}))

# --- looking, and putting right -------------------------------------------------------------------------------------------------------------
marriage, ann = shelf["Marriage"], shelf["Ann Veronica"]
r = verb("GET", "/books/look", {"book": marriage})
check("a book looked into", r["contents"][:1] == ["Chapter 1"] and r["files"][0].startswith("epub") and r["check"].startswith("whole") and r["cover"] == "400×600", r)
r = verb("POST", "/books/fix", {"book": marriage, "series": "Novels", "number": "1", "title": "Marriage, a Novel"})
check("its record put right, and its folder", r["is"] == "Marriage, a Novel by H. G. Wells (Novels 1)" and until(lambda: [x for x in on_disk() if "/Novels/" in x and "Marriage, a Novel" in x], 10), [r, on_disk()])
check("one in Calibre can't be taken out", "in Calibre itself" in refused(books.books_trash, {"book": next(int(re.match(r"\[(\d+)", x)[1]) for x in verb("GET", "/books/shelf", {})["Calibre"]), **say(ALI, "throw out the sign of the four")}))
im = Image.open(io.BytesIO(books.books_covers({"books": f"{marriage},{ann}"})))
check("covers as they are, side by side", im.format == "JPEG" and im.width > 600, im.size)
at = "https://bookorbit.aliammar.net/book/"
verb("POST", "/desk", {"thread_id": "books", "text": "It's here.", "cards": [{"books": [marriage], "label": "New on your shelf", "says": "Mind the aunt."}]})
check("a card, in #books: its cover, what it is, and where he reads it", posted[-1] == (SHELF, "It's here.", 1, [["New on your shelf", "Marriage, a Novel", "*Novels 1*\nMind the aunt.", f"{at}{marriage}"]]), posted[-1:])
verb("POST", "/desk", {"thread_id": "books", "text": "Two for the weekend.", "cards": [{"books": [marriage, ann]}]})
check("several on one, each with its link", posted[-1] == (SHELF, "Two for the weekend.", 1, [["Two books", f"[Marriage, a Novel](<{at}{marriage}>), {WELLS}\n[Ann Veronica](<{at}{ann}>), {WELLS}", None]]), posted[-1:])
books.SITES[T.plain("Tono-Bungay"), T.plain(WELLS)] = time.time(), [{"title": "Tono-Bungay", "authors": [WELLS], "publishedYear": 2005, "originalPublishedYear": 1909, "pageCount": 8, "description": "<p>A patent medicine.</p>",
                                                                       "coverUrl": "https://covers.example/tono.jpg", "communityRatingCount": 9, "sourceUrl": "https://books.example/tono"},
                                                                      {"title": "Tono-Bungay", "authors": [WELLS], "publishedYear": 1909, "pageCount": 380, "communityRatingCount": 4, "sourceUrl": "https://www.goodreads.com/book/show/77"},
                                                                      *({"title": "Tono-Bungay", "authors": [WELLS], "publishedYear": 1994, "pageCount": n} for n in (400, 1200))]
cover = io.BytesIO()
Image.new("RGB", (400, 600), "#884422").save(cover, "JPEG")
theirs, books.image = books.image, lambda path: cover.getvalue() if path.startswith("/books/cover/proxy?url=https%3A%2F%2Fcovers.example") else theirs(path)
verb("POST", "/desk", {"thread_id": "books", "text": "Try this.", "cards": [{"book": {"title": "Tono-Bungay", "author": WELLS}, "says": "Quack medicine makes a fortune."}]})
books.image = theirs
check("one he hasn't got: as the book sites know it, with the page of its readers", posted[-1] == (SHELF, "Try this.", 1, [["Tono-Bungay", "Quack medicine makes a fortune.", "https://www.goodreads.com/book/show/77"]])
      and messages[-1]["embeds"][0]["footer"]["text"] == "H. G. Wells · 1909 · 400 pages, about 8 hours", (posted[-1:], messages[-1]["embeds"]))

books.SITES[T.plain("Tono-Bungay"), T.plain(WELLS)][1].append({"title": "Tono-Bungay", "authors": [WELLS], "originalPublishedYear": 1583})
check("a year one site alone gives is none", T.faced({"book": {"title": "Tono-Bungay", "author": WELLS}})["facts"] == [WELLS, "400 pages, about 8 hours"], T.faced({"book": {"title": "Tono-Bungay", "author": WELLS}})["facts"])
check("the year a book came out, not its edition's; and eight pages are no book's", (books.year({"originalPublishedYear": 1909, "publishedYear": 2005}), books.year({"publishedYear": 2005}), books.long(8), books.long(300, None), books.long(200, 300)) == (1909, 2005, None, None, "500 pages, about 10 hours"))

# --- what he read ---------------------------------------------------------------------------------------------------------------------------
check("his place and stars only on his word", "ask him" in refused(books.books_read, {"book": ann, "status": "read", **say(ALI, "thanks")}))
r = verb("POST", "/books/read", {"book": marriage, "percent": 40, "stars": 4.5, **say(ALI, "im 40% into marriage, 4.5 stars so far")})
b = books.record(marriage)
check("marked as he said", books.stars(b) == 4.5 and "4.5 stars" in books.stands(b) and "40% in" in books.stands(next(x for x in books.library(books.places()["own"]) if x["id"] == marriage)), [r, {k: v for k, v in b.items() if "ating" in k}, b.get("readStatus")])
r = verb("POST", "/books/read", {"book": marriage, "chapter": "Chapter 7", **say(ALI, "marriage, im at chapter 7 on the kindle")})
check("a chapter is a place too", r["marked"] == ["at 50%"], r)
r = verb("GET", "/books/upto", {"book": marriage, "who": "Marriage"})
check("who is that again: from the pages he has read", r["his place"] == "50%" and {p.get("chapter") for p in r["passages"]} <= {None, *(f"Chapter {i}" for i in range(1, 7))}, r)

# --- out, and back ---------------------------------------------------------------------------------------------------------------------------
r = verb("POST", "/books/trash", {"book": marriage})
check("out only on his word: a question for him", "question" in r and "nothing is done" in r["next"] and "Marriage, a Novel" in str(verb("GET", "/books/shelf", {})), r)
code = r["question"]
r = verb("POST", "/desk", {"thread_id": "books", "text": "Shall I take this one off your shelf?", "cards": [{"books": [marriage]}]})
check("a question whose book is on its card is asked", "not asked yet" not in r, r)
check("his yes in #comics, without naming it, isn't for this", "other channel" in str(verb("POST", "/answer", {"yes": [code], **say(ALI, "yes", at=DESK)})))
r = verb("POST", "/answer", {"yes": [code], **say(ALI, "yes")})
check("his yes: it's out, its file with it", r["done"][0]["results"][0]["result"].get("kept") == "30 days" and "rescan" not in r and not [x for x in on_disk() if "Marriage" in x], [r, on_disk()])
out = verb("GET", "/books/trash", {})
check("and listed", len(out) == 1 and "Marriage, a Novel" in out[0]["book"], out)
r = verb("POST", "/books/undo", {"out": out[0]["out"]})
b = books.record(r["id"])  # put back where one was deleted a moment before, BookOrbit's watcher calls it missing for a second
on = until(lambda: next((x for x in books.library(books.places()["own"]) if x["id"] == r["id"]), None))
check("back as it was: its series, his stars, his place, its cover", set(r) == {"back", "id"} and r["back"] == "Marriage, a Novel by H. G. Wells (Novels 1)" and books.stars(b) == 4.5 and b.get("coverSource") == "custom"
      and on and "50% in" in books.stands(on), [r, on, {k: v for k, v in b.items() if "over" in k or "ating" in k}, b.get("readStatus")])
check("the ledger has it", [x["what"] for x in T.noted()][-2:] == ["book taken out", "book put back"], T.noted())
r = verb("POST", "/books/add", say(ALI, "put this on my shelf", files=["kipps.epub"]))
check("a file of his: on his shelf, looked through", "Kipps, Again" in r[0]["book"] and r[0]["check"].startswith("whole"), r)

# --- the shelf, once `order.py` has its books on it ---------------------------------------------------------------------------------------------
mine = until(lambda: next((x for x in verb("GET", "/books/shelf", {})["Books"] if "The Time Machine" in x and "stars" in x), None)) or ""
r = verb("GET", "/books/shelf", {})
check("the shelf: both libraries, how he stands with each", "by H. G. Wells" in mine and "reading" in mine and "4 stars" in mine and any("Sherlock Holmes 2" in x for x in r["Calibre"]), r)
check("one author's", verb("GET", "/books/shelf", {"q": "jerome"})["Calibre"] == [] and len(verb("GET", "/books/shelf", {"q": "jerome"})["Books"]) == 2, verb("GET", "/books/shelf", {"q": "jerome"}))
r = get("The Time Machine").result()
check("one he has isn't fetched", "he has it already" in r and "ended" not in r, r)
check("no book sites here", "nothing" in verb("GET", "/books/find", {"title": "Kipps"}))

print(f"{count[0] - len(fails)} ok, {len(fails)} failed")
sys.exit(bool(fails))
