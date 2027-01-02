"""Orders books through BookOrbit's API as the librarian would, and checks what comes of each.   order.py (run.sh starts it)"""
import concurrent.futures
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

API, FAKE, ME = "http://ct-books:3000/api/v1", "http://ct-books-fake:8080", {"username": "trial", "password": "Trial-of-the-librarian-1"}
# What the librarian's key may do; BookOrbit holds it to that, though the person who made it is an administrator.
MAY = ["library_download", "library_upload", "library_edit_metadata", "library_delete_books", "book_request_access", "manage_book_requests",
       "book_request_auto_approve", "book_request_self_fulfill"]
WELLS, JEROME = "H. G. Wells", "Jerome K. Jerome"
BAD = []


def ok(what, so, seen=""):
    if isinstance(seen, dict) and "statusReason" in seen:  # a request: what matters of it
        seen = {**{k: seen[k] for k in ("status", "statusReason", "matchedBookId")}, "download": {k: v for k, v in (seen.get("download") or {}).items() if k in ("releaseTitle", "status", "errorMessage")}}
    print("  ok   " if so else "  NO   ", what, "" if so else f"| saw: {json.dumps(seen, ensure_ascii=False)[:500]}", flush=True)
    if not so:
        BAD.append(what)
    return so


def call(method, path, body=None, tok=None, head=None, data=None, text=False):
    h = {"content-type": "application/json", **({"authorization": f"Bearer {tok}"} if tok else {}), **(head or {})}
    q = urllib.request.Request(API + path, method=method, data=data or (None if body is None else json.dumps(body).encode()), headers=h)
    try:
        with urllib.request.urlopen(q, timeout=60) as r:
            b = r.read()
            return r.status, b.decode() if text else json.loads(b or b"null")
    except urllib.error.HTTPError as e:
        return e.code, e.read()[:600].decode("utf-8", "replace")


def seeding():
    """What the seedbox holds, by its own word: {a torrent's file: how it stands}."""
    at = "http://ct-books-torrents:8080/api/v2"
    with urllib.request.urlopen(f"{at}/auth/login", urllib.parse.urlencode({"username": "admin", "password": os.environ["WEBUI"]}).encode(), timeout=20) as r:
        cookie = r.headers["set-cookie"].split(";")[0]
    with urllib.request.urlopen(urllib.request.Request(f"{at}/torrents/info", headers={"cookie": cookie}), timeout=20) as r:
        return {t["content_path"]: {k: t[k] for k in ("category", "state", "progress", "ratio_limit", "seeding_time_limit")} for t in json.load(r)}


def upload(path, name, data, tok, kind="application/epub+zip"):
    b = "a-line-between"
    body = f'--{b}\r\ncontent-disposition: form-data; name="file"; filename="{name}"\r\ncontent-type: {kind}\r\n\r\n'.encode()
    return call("POST", path, tok=tok, head={"content-type": f"multipart/form-data; boundary={b}"}, data=body + data + f"\r\n--{b}--\r\n".encode())


def order(title, author, kind="ebook", secs=60, **more):
    """Asked for, and followed to where it ends or waits for a person."""
    s, r = call("POST", "/book-requests", {"mediaKind": kind, "title": title, "authors": [author], "language": "en",
                                           **({"preferredFormats": ["epub"]} if kind == "ebook" else {}), **more}, KEY)
    if s != 201:
        return {"status": f"refused: {r}"}
    return follow(r["request"]["id"], secs)


def follow(rid, secs=60):
    end, r = time.time() + secs, {}
    while time.time() < end:
        r = call("GET", f"/book-requests/{rid}", tok=KEY)[1]
        if r["status"] in ("available", "needs_review", "failed", "rejected") or (r["status"] == "approved" and r.get("statusReason")):
            break
        time.sleep(1)
    return r


def shelf(library):
    r = call("POST", f"/libraries/{library}/books", {"pagination": {"page": 0, "size": 50}}, KEY)[1]
    return {b["title"]: b for b in r.get("items") or r.get("books") or r.get("data") or []}


def until(so, secs=20):
    end = time.time() + secs
    while not (r := so()) and time.time() < end:
        time.sleep(0.5)
    return r


end = time.time() + 90
while True:
    try:
        if call("GET", "/health")[0] == 200:
            break
    except OSError:
        pass
    if time.time() > end:
        sys.exit("BookOrbit didn't come up")
    time.sleep(1)
s, r = call("POST", "/auth/setup", {**ME, "name": "Trial", "email": "trial@example.com"}, head={"x-setup-token": os.environ["SETUP"]})
s, r = call("POST", "/auth/login", ME)
if not ok("the first account logs in", s == 200, r):
    sys.exit(1)
ADMIN = r["accessToken"]

# The book sites can't answer here, and each order would wait 15 seconds for them. Here only: live, they give a book its series.
s, r = call("PUT", "/metadata-preferences/providers", {k: {"enabled": False} for k in ("amazon", "goodreads", "openLibrary", "itunes")}, ADMIN)
ok("the book sites off", s == 200, r)

print("set up, as README → Ordering has it")
s, r = call("POST", "/libraries", {"name": "Calibre", "icon": "BookOpen", "folders": ["/books/calibre"], "readOnly": True, "watch": True}, ADMIN)
ok("Calibre's library, read only", s == 201, r)
CALIBRE = r["id"]
s, r = call("POST", "/libraries", {"name": "Books", "icon": "BookOpen", "folders": ["/books/own/ebooks", "/books/own/audiobooks"], "watch": True}, ADMIN)
ok("a library of its own, with two folders", s == 201 and len(r["folders"]) == 2, r)
OWN, AT = r["id"], {os.path.basename(f["path"]): f["id"] for f in r["folders"]}
s, r = call("POST", "/api-keys", {"name": "librarian", "access": "write", "expiresInDays": None, "libraryIds": None, "permissions": MAY}, ADMIN)
ok("the librarian's key", s == 201 and r.get("token", "").startswith("bok_"), sorted(r) if s == 201 else r)
KEY = r["token"]
s, r = call("POST", "/admin/request-indexers", {"name": "Geek", "adapterType": "newznab", "baseUrl": f"{FAKE}/geek", "credential": "k", "enabled": True,
                                                "allowPrivateAddress": True}, ADMIN)
ok("an indexer", s == 201 and call("POST", f"/admin/request-indexers/{r['id']}/test", {}, ADMIN)[0] in (200, 201), r)
FIRST = r["id"]
s, r = call("POST", "/admin/request-indexers", {"name": "Backup", "adapterType": "newznab", "baseUrl": f"{FAKE}/backup", "credential": "k", "enabled": True,
                                                "allowPrivateAddress": True}, ADMIN)
ok("another, to stand behind it", s == 201, r)
BEHIND = r["id"]
with open("/t/seeded.mjs", "rb") as f:
    s, r = upload("/admin/request-indexers/plugins", "index.mjs", f.read(), ADMIN, "text/javascript")
ok("a tracker's plugin", s in (200, 201), r)
s, r = call("POST", "/admin/request-indexers", {"name": "MyAnonamouse", "adapterType": "made-up-tracker", "baseUrl": f"{FAKE}/seeded", "enabled": True, "allowPrivateAddress": True}, ADMIN)
ok("the tracker, to stand behind both", s == 201, r)
TRACKER = r["id"]
s, r = call("POST", "/admin/download-clients", {"name": "SABnzbd", "adapterType": "sabnzbd", "baseUrl": FAKE, "password": "k", "enabled": True, "category": "books",
                                                "audiobookCategory": "audiobooks", "useHardlinks": False, "removeCompletedDownloads": False,
                                                "allowPrivateAddress": True,
                                                "pathMappings": [{"remotePath": p, "localPath": p} for p in ("/downloads/books", "/downloads/audiobooks")]}, ADMIN)
ok("SABnzbd, its folders under the same names here", s == 201, r)
if s == 201:
    t = call("POST", f"/admin/download-clients/{r['id']}/test", {}, ADMIN)
    ok("its test", t[0] in (200, 201) and "false" not in json.dumps(t[1])[:60], t)
s, r = call("POST", "/admin/download-clients", {"name": "qBittorrent", "adapterType": "qbittorrent", "baseUrl": "http://ct-books-torrents:8080", "username": "admin", "password": os.environ["WEBUI"],
                                                "enabled": True, "category": "books", "audiobookCategory": "audiobooks", "useHardlinks": False, "removeCompletedDownloads": False, "allowPrivateAddress": True,
                                                "pathMappings": [{"remotePath": p, "localPath": p} for p in ("/torrents/books", "/torrents/audiobooks")]}, ADMIN)
ok("qBittorrent, the same", s == 201, r)
if s == 201:
    t = call("POST", f"/admin/download-clients/{r['id']}/test", {}, ADMIN)
    ok("and its test", t[0] in (200, 201) and "false" not in json.dumps(t[1])[:60], t)
s, r = call("PUT", "/admin/book-request-automation", {
    "autoGrabEnabled": True, "autoGrabMinScore": 50, "autoRetryEnabled": True, "maxAutoGrabAttempts": 3, "autoSearchEnabled": False, "verificationEnabled": True,
    "verificationThreshold": 70, "importFormats": "preferred",
    "profiles": {"ebook": [{"id": "usenet", "name": "Usenet", "conditions": {"indexerIds": [FIRST], "formats": ["epub"]}},
                           {"id": "backup", "name": "Backup", "conditions": {"indexerIds": [BEHIND], "formats": ["epub"]}},
                           {"id": "tracker", "name": "MyAnonamouse", "conditions": {"indexerIds": [TRACKER], "formats": ["epub"]}}],
                 "audiobook": [{"id": "usenet", "name": "Usenet", "conditions": {"indexerIds": [FIRST]}}, {"id": "tracker", "name": "MyAnonamouse", "conditions": {"indexerIds": [TRACKER]}}]},
    "destinations": {"ebook": {"libraryId": OWN, "folderId": AT["ebooks"]}, "audiobook": {"libraryId": OWN, "folderId": AT["audiobooks"]}}}, ADMIN)
ok("the rules", s == 200, r)

print("what the key may not do")
ok("see the sources' settings, or the people", (call("GET", "/admin/request-indexers", tok=KEY)[0], call("GET", "/users", tok=KEY)[0]) == (403, 403))

# What takes a while by itself goes on beside the orders: a file he sends, and a wrong number in Calibre, put right in BookOrbit alone.
sys.path.insert(0, "/t")
import fake  # noqa: E402
sent = upload(f"/libraries/{OWN}/upload", "kipps_final(1).epub", fake.epub("Kipps", WELLS, series=("Wells", 3)), KEY)
four = until(lambda: shelf(CALIBRE).get("The Sign of the Four")) or {}
right = call("PATCH", f"/books/{four.get('id')}/metadata", {"seriesIndex": "2"}, KEY)
call("POST", f"/scanner/libraries/{CALIBRE}/scan", {}, ADMIN)

print("orders")
with concurrent.futures.ThreadPoolExecutor(4) as pool:
    went = {title: pool.submit(order, title, *more) for title, *more in (
        ("The Time Machine", WELLS), ("The Invisible Man", WELLS), ("The First Men in the Moon", WELLS), ("The War of the Worlds", WELLS), ("The Island of Doctor Moreau", WELLS),
        ("The Sleeper Awakes", WELLS), ("Tono-Bungay", WELLS), ("Three Men on the Bummel", JEROME), ("The Food of the Gods", WELLS), ("The Wheels of Chance", WELLS),
        ("Three Men in a Boat", JEROME, "audiobook"), ("The History of Mr Polly", WELLS))}
went = {title: f.result() for title, f in went.items()}
r = went["The Time Machine"]
ok("a well-named post: on the shelf", r["status"] == "available" and "The Time Machine" in shelf(OWN), r)
found = [os.path.relpath(os.path.join(a, f), "/books/own/ebooks") for a, _, fs in os.walk("/books/own/ebooks") for f in fs]
ok("its file, under the author's name", any(f.endswith(".epub") and "Wells" in f.split("/")[0] for f in found), found)
r = went["The Invisible Man"]
ok("another book inside: held, not on the shelf", r["status"] == "needs_review" and "The Invisible Man" not in shelf(OWN), r)
ok("discarded", call("POST", f"/admin/book-requests/{r.get('id')}/discard-import", {}, KEY)[0] in (200, 201))
r = went["The First Men in the Moon"]
ok("a file cut short: held", r["status"] == "needs_review", r)
r = went["The War of the Worlds"]
ok("a German post that names the author hides an English one that doesn't", r["status"] == "approved" and bool(r.get("statusReason")), r)
s, x = call("POST", f"/admin/book-requests/{r['id']}/releases/search", {"title": "The War of the Worlds", "authors": []}, KEY)
posts = x.get("releases", []) if s in (200, 201) else []
if ok("found by hand, by its title alone", bool(posts) and "RETAIL" in posts[0]["title"] and posts[0]["score"] >= 60, x):
    s, x = call("POST", f"/admin/book-requests/{r['id']}/grab", {"indexerId": posts[0]["indexerId"], "releaseGuid": posts[0]["guid"]}, KEY)
    time.sleep(2)
    r = follow(r["id"])
    ok("and fetched", r["status"] == "available", r)
r = went["The Island of Doctor Moreau"]
b = shelf(OWN).get("The Island of Doctor Moreau", {})
ok("an EPUB with a MOBI beside it: the EPUB alone", r["status"] == "available" and "mobi" not in {f.get("format") for f in b.get("files", [])}, [r.get("statusReason"), b.get("files")])
r = went["The Sleeper Awakes"]
ok("a post that says EPUB, though one that doesn't has a better score", r["status"] == "available" and "epub" in r["download"]["releaseTitle"], r)
r = went["Tono-Bungay"]
ok("only a post that doesn't say what it is: left for a person", r["status"] == "approved" and bool(r.get("statusReason")), r)
r = went["Three Men on the Bummel"]
ok("the first indexer's post, though the one behind has a better named one", r["status"] == "available" and "Annotated" in r["download"]["releaseTitle"], r)
r = went["The Food of the Gods"]
ok("the one behind has it, and the tracker too: from the one behind", r["status"] == "available" and r["download"]["indexerName"] == "Backup", r)
r = went["The History of Mr Polly"]
ok("only the tracker has it: from there", r["status"] == "available" and "The History of Mr Polly" in shelf(OWN), r)
r = seeding().get("/torrents/books/The History of Mr Polly.epub") or {}
ok("and its torrent is seeded on, for good, out of its category's folder", r.get("category") == "books" and r.get("progress") == 1 and r["state"] in ("uploading", "stalledUP") and r["ratio_limit"] < 0 and r["seeding_time_limit"] < 0, r)
r = went["The Wheels of Chance"]
ok("only a PDF there: left for a person", r["status"] == "approved" and bool(r.get("statusReason")), r)
r = went["Three Men in a Boat"]
ok("an audiobook, in three parts: on the shelf", r["status"] == "available" and "Three Men in a Boat" in shelf(OWN), r)
s, r = call("POST", "/book-requests/availability", {"items": [{"title": t, "author": a, "mediaKind": "ebook"} for t, a in (
    ("the time machine", WELLS), ("The Sign of the Four", "Arthur Conan Doyle"), ("Anticipations", WELLS))]}, KEY)
ok("what's here already, in either library, is known", s in (200, 201) and [bool(x.get("ownedBookId")) for x in (r if isinstance(r, list) else r["items"])] == [True, True, False], r)

print("reading")
b = shelf(OWN)["The Time Machine"]
book, file = b["id"], b["files"][0]["id"]
ok("his place", call("POST", f"/books/files/{file}/progress", {"percentage": 31.5, "cfi": "epubcfi(/6/10!/4/20)"}, ADMIN)[0] == 201)
call("PATCH", f"/books/{book}/personal-rating", {"rating": 4}, ADMIN)
s, r = call("GET", f"/books/files/{file}/progress", tok=KEY)
ok("the key sees it", s == 200 and round(float(r["percentage"]), 1) == 31.5 and r["cfi"].startswith("epubcfi(/6/10"), r)
s, r = call("GET", f"/epub/{book}/info", tok=KEY)
ok("and the book's parts", s == 200 and len(r["spine"]) == 12, r)
s, r = call("GET", f"/epub/{book}/file/c4.xhtml", tok=KEY, text=True)
ok("and the text of one", s == 200 and "Chapter 5" in r, r[:200])

print("a better copy")
s, r = upload(f"/books/{book}/files", "better.epub", fake.epub("The Time Machine", WELLS, words=90000), KEY)
ok("a second file in the same book", s == 201, r)
ok("the old one out", call("DELETE", f"/books/files/{file}", tok=KEY)[0] == 204)
s, r = call("GET", f"/books/{book}", tok=KEY)
ok("his rating and that he's reading it stay", r.get("rating") == 4 and (r.get("readStatus") or {}).get("status") == "reading", {k: r.get(k) for k in ("rating", "readStatus", "files")})
ok("a file he sends: on the shelf under its own name", sent[0] == 201 and until(lambda: "Kipps" in shelf(OWN)), sent)

print("a wrong number in Calibre, put right in BookOrbit alone")
ok("as Calibre has it", str(four.get("seriesIndex")) in ("9", "9.0"), four)
ok("put right", right[0] == 200, right)
r = call("GET", f"/books/{four.get('id')}", tok=KEY)[1]
ok("and still right after a scan", str(r.get("seriesIndex")) in ("2", "2.0"), r.get("seriesIndex"))

print(f"{len(BAD)} went wrong" if BAD else "all as it should be")
sys.exit(1 if BAD else 0)
