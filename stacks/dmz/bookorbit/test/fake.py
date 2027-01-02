"""Two indexers (Newznab), a source that gives its files itself and only so many a day (paid.mjs), a private tracker (seeded.mjs) with the
seed of its torrents, and a SABnzbd, for BookOrbit to order from. The books are old and free, and the text in them is made up.
fake.py (serves them all) | fake.py folders (makes the folders, and a Calibre library of one book, under /d)"""
import functools
import hashlib
import io
import json
import os
import re
import struct
import sys
import urllib.parse
import zipfile
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from xml.sax.saxutils import escape, quoteattr

WELLS, JEROME, DOYLE = "H. G. Wells", "Jerome K. Jerome", "Arthur Conan Doyle"
ME = "http://ct-books-fake:8080"


def png(red, green, blue, wide=400, high=600):
    """A cover, all of one colour."""
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", wide, high, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress((b"\0" + bytes((red, green, blue)) * wide) * high)) + chunk(b"IEND", b""))


def epub(title, author, words=60000, series=None, lang="en", cut=False, lacks=()):
    """`cut`: the file stops short; `lacks`: chapters that aren't in it."""
    b = io.BytesIO()
    z = zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED)
    z.writestr("mimetype", "application/epub+zip", zipfile.ZIP_STORED)
    z.writestr("META-INF/container.xml", '<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles>'
               '<rootfile full-path="c.opf" media-type="application/oebps-package+xml"/></rootfiles></container>')
    line, n = f"{title} chapter words by {author} go on and on. ", 12
    z.writestr("cover.png", png(len(title) * 9 % 256, 90, 120))
    for i in (i for i in range(n) if i not in lacks):
        z.writestr(f"c{i}.xhtml", f'<html xmlns="http://www.w3.org/1999/xhtml"><head><title>{i}</title></head><body><h1>Chapter {i + 1}</h1>'
                   + "".join(f"<p>{i}-{k}: {escape(line)}</p>" for k in range(words // n // len(line.split()) + 1)) + "</body></html>")
    z.writestr("nav.xhtml", '<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops"><body><nav epub:type="toc"><ol>'
               + "".join(f'<li><a href="c{i}.xhtml">Chapter {i + 1}</a></li>' for i in range(n)) + "</ol></nav></body></html>")
    of = f'<meta name="calibre:series" content={quoteattr(series[0])}/><meta name="calibre:series_index" content="{series[1]}"/>' if series else ""
    z.writestr("c.opf", '<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="i"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/">'
               f'<dc:identifier id="i">x-{escape(title)}</dc:identifier><dc:title>{escape(title)}</dc:title><dc:creator>{escape(author)}</dc:creator>'
               f'<dc:language>{lang}</dc:language>{of}</metadata><manifest><item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>'
               '<item id="cover" href="cover.png" media-type="image/png" properties="cover-image"/>'
               + "".join(f'<item id="c{i}" href="c{i}.xhtml" media-type="application/xhtml+xml"/>' for i in range(n))
               + "</manifest><spine>" + "".join(f'<itemref idref="c{i}"/>' for i in range(n)) + "</spine></package>")
    z.close()
    d = b.getvalue()
    return d[:len(d) * 6 // 10] if cut else d


def mp3(title, author, seconds=90):
    """Silence, with its tags."""
    def tag(name, text):
        t = b"\x03" + text.encode()
        return name + len(t).to_bytes(4, "big") + b"\0\0" + t
    tags = tag(b"TIT2", title) + tag(b"TALB", title) + tag(b"TPE1", author)
    size = bytes(len(tags) >> s & 0x7F for s in (21, 14, 7, 0))
    return b"ID3\x03\0\0" + size + tags + (b"\xff\xfb\x90\xc4" + bytes(413)) * (seconds * 38)


# The posts: their names, sizes, what more the indexer says of them, and what comes out of the download.
POSTS = {
    1: ("H. G. Wells - The Time Machine (1895) (epub)", 2_100_000, {}, lambda: {"H. G. Wells - The Time Machine.epub": epub("The Time Machine", WELLS)}),
    2: ("H. G. Wells - Die Zeitmaschine (The Time Machine) German (epub)", 1_900_000, {"language": "German"}, lambda: {"a.epub": epub("Die Zeitmaschine", WELLS, lang="de")}),
    3: ("H. G. Wells - The Invisible Man (epub)", 1_300_000, {}, lambda: {"H. G. Wells - The Invisible Man.epub": epub("Three Men in a Boat", JEROME)}),
    4: ("H. G. Wells - The First Men in the Moon (epub)", 1_300_000, {}, lambda: {"The First Men in the Moon.epub": epub("The First Men in the Moon", WELLS, cut=True)}),
    5: ("The.War.of.the.Worlds.2005.RETAIL.EPUB.eBook-GRP", 1_500_000, {}, lambda: {"wotw.epub": epub("The War of the Worlds", WELLS)}),
    6: ("H. G. Wells - The Island of Doctor Moreau (epub mobi)", 4_300_000, {}, lambda: {
        "The Island of Doctor Moreau.epub": epub("The Island of Doctor Moreau", WELLS), "The Island of Doctor Moreau.mobi": b"BOOKMOBI" * 9000}),
    8: ("H. G. Wells - Der Krieg der Welten (The War of the Worlds) German (epub)", 1_900_000, {"language": "German"}, lambda: {"b.epub": epub("Der Krieg der Welten", WELLS, lang="de")}),
    7: ("Jerome K. Jerome - Three Men in a Boat (MP3)", 90_000_000, {"category": "3030"}, lambda: {
        f"Three Men in a Boat {i:02}.mp3": mp3("Three Men in a Boat", JEROME) for i in (1, 2, 3)}),
    9: ("Jerome K. Jerome - Three Men on the Bummel Annotated (epub)", 1_400_000, {}, lambda: {"c.epub": epub("Three Men on the Bummel", JEROME)}),
    10: ("H. G. Wells - The Sleeper Awakes", 400_000, {}, lambda: {"g.pdf": b"%PDF-1.4"}),
    11: ("H. G. Wells - [Scientific Romances 05] - The Sleeper Awakes (retail) (epub)", 1_500_000, {}, lambda: {"h.epub": epub("The Sleeper Awakes", WELLS)}),
    12: ("H. G. Wells - Tono-Bungay", 500_000, {}, lambda: {"i.epub": epub("Tono-Bungay", WELLS)}),
    # For the librarian (comics-agent/test/books.py).
    31: ("H. G. Wells - Ann Veronica (retail) (epub)", 1_500_000, {}, lambda: {"j.epub": epub("Ann Veronica", WELLS, lacks=(3, 4, 5))}),
    32: ("H. G. Wells - Ann Veronica (epub)", 1_300_000, {}, lambda: {"k.epub": epub("Ann Veronica", WELLS)}),
    33: ("H. G. Wells - The Sea Lady (epub)", 1_300_000, {}, lambda: {"l.epub": epub("The Sea Lady", WELLS)}),
    34: ("H. G. Wells - Marriage (epub)", 1_300_000, {}, lambda: {"m.epub": epub("Marriage", WELLS)}),
    35: ("The.Undying.Fire.1919.RETAIL.EPUB.eBook-GRP", 1_500_000, {}, lambda: {"n.epub": epub("The Undying Fire", WELLS)}),
    36: ("H. G. Wells - The Passionate Friends (epub)", 1_300_000, {}, lambda: {"o.epub": epub("The Passionate Friends", WELLS, cut=True)}),
    37: ("H. G. Wells - The Soul of a Bishop (epub)", 1_300_000, {}, lambda: {"p.epub": epub("Three Men in a Boat", JEROME)}),
    38: ("H. G. Wells - The Research Magnificent (epub)", 1_300_000, {}, lambda: {"q.epub": epub("The Research Magnificent", WELLS)}),
    **{39 + i: (f"H. G. Wells - Bealby{how} (epub)", 1_300_000, {}, lambda: {"r.epub": epub("Bealby", WELLS)}) for i, how in enumerate((" (retail)", " v5.0", ""))},
}
# The second indexer's, which stands behind the first (README → Ordering).
BACKUP = {
    21: ("Jerome K. Jerome - Three Men on the Bummel (epub)", 1_400_000, {}, lambda: {"d.epub": epub("Three Men on the Bummel", JEROME)}),
    22: ("H. G. Wells - The Food of the Gods (epub)", 1_600_000, {}, lambda: {"e.epub": epub("The Food of the Gods", WELLS)}),
    23: ("H. G. Wells - The Wheels of Chance (pdf)", 1_600_000, {}, lambda: {"f.pdf": b"%PDF-1.4"}),
}
# What the third source has: a title, its author, its format and size, what its cover looks like.
PAID = {
    "p1": ("The War in the Air (George Bell, 1908)", WELLS, "epub", 900_000, (200, 60, 60)),
    "p2": ("The War in the Air (Penguin, 2005)", WELLS, "epub", 1_600_000, (60, 120, 200)),
    "p3": ("The War in the Air (Scan, 1908)", WELLS, "pdf", 9_000_000, (90, 90, 90)),
    "p4": ("The War in the Air", "Ann Smith", "epub", 700_000, (20, 20, 20)),
    "p5": ("The Soul of a Bishop (Cassell, 1917)", WELLS, "epub", 800_000, (240, 200, 60)),
    "p6": ("The Dream (Cape, 1924)", WELLS, "epub", 800_000, (30, 160, 90)),
    "p7": ("The Wonderful Visit (Dent, 1895)", WELLS, "epub", 800_000, (90, 30, 160)),
    "p8": ("The World Set Free (Macmillan, 1914)", WELLS, "epub", 800_000, (160, 90, 30)),
}
CUT = ["p8"]  # this one's file ends in the middle
A_DAY, GIVEN = 3, []
# The tracker's: a title, its author, its size, the series it's filed under, and whether only VIP members get it.
SEEDED = {
    "t1": ("The History of Mr Polly", WELLS, 900_000, [], False),
    "t2": ("The Wonderful Visit", WELLS, 900_000, [], False),
    "t3": ("The Wonderful Visit", WELLS, 1_200_000, [], True),
    "t4": ("The Wonderful Visit", WELLS, 9_000_000, [{"name": "Scientific Romances", "position": "1-5"}], False),
    "t5": ("The World Set Free", WELLS, 900_000, [], False),
    "t6": ("The Food of the Gods", WELLS, 900_000, [], False),
}
FULL = ["t5"]  # asked for this, it says once that too many wait to be seeded, in the words of MyAnonamouse's plugin
AWAY = ["researchmagnificent"]  # SABnzbd hangs up once when asked for this
JOBS = {}


def words(s):
    return set(re.findall(r"[a-z0-9]+", s.lower()))


def bencode(x):
    if isinstance(x, int):
        return b"i%de" % x
    if isinstance(x, dict):
        return b"d" + b"".join(bencode(k) + bencode(v) for k, v in sorted(x.items())) + b"e"
    x = x.encode() if isinstance(x, str) else x
    return b"%d:%s" % (len(x), x)


@functools.lru_cache
def seed(which):
    """The book of a torrent: the same bytes each time."""
    return epub(*SEEDED[which][:2])


def torrent(which):
    """Private, of one file, which this server both tracks and seeds (as a web seed)."""
    data, piece = seed(which), 1 << 14
    return bencode({"announce": f"{ME}/announce", "url-list": f"{ME}/seeds/{which}", "info": {
        "name": f"{SEEDED[which][0]}.epub", "length": len(data), "piece length": piece, "private": 1, "pieces": b"".join(hashlib.sha1(data[i:i + piece]).digest() for i in range(0, len(data), piece))}})


def item(whose, i, name, size, more):
    at = f"{ME}/{whose}/api?t=get&amp;id={i}&amp;apikey=k"
    attrs = {"category": "7020", "size": str(size), **more}
    return (f"<item><title>{escape(name)}</title><guid>{ME}/{whose}/details/{i}</guid><link>{at}</link>"
            f'<pubDate>Fri, 01 Jan 2027 10:00:00 +0000</pubDate><enclosure url="{at}" length="{size}" type="application/x-nzb"/>'
            + "".join(f"<newznab:attr name={quoteattr(k)} value={quoteattr(v)}/>" for k, v in attrs.items()) + "</item>")


class Fake(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def send(self, body, kind="application/json", status=200):
        body = body if isinstance(body, bytes) else (body if isinstance(body, str) else json.dumps(body)).encode()
        part, whole = re.fullmatch(r"bytes=(\d+)-(\d*)", self.headers.get("range") or ""), len(body)
        if part:  # a seed is asked for a piece at a time
            body = body[int(part[1]):int(part[2] or whole) + 1]
        self.send_response(206 if part else status)
        if part:
            self.send_header("content-range", f"bytes {part[1]}-{int(part[1]) + len(body) - 1}/{whole}")
        self.send_header("content-type", kind)
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        self.rfile.read(int(self.headers.get("content-length") or 0))
        self.do_GET()

    def do_GET(self):
        u = urllib.parse.urlsplit(self.path)
        q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
        whose = u.path.split("/")[1]
        if whose == "paid":
            return self.paid(*u.path.split("/")[2:], q)
        if whose == "seeded":
            return self.tracker(*u.path.split("/")[2:], q)
        if whose == "announce":
            return self.send(bencode({"interval": 1800, "peers": b""}), "text/plain")
        if whose == "seeds":
            return self.send(seed(u.path.split("/")[2]), "application/epub+zip")
        return self.indexer(q, whose) if whose in ("geek", "backup") else self.sabnzbd(q)

    def paid(self, what, which, q):
        """search/all?q=, cover/<id>, link/<id> (which uses up one of the day's), file/<id>"""
        at = f"{ME}/paid"
        if what == "search":
            asked = words(q.get("q", ""))
            return self.send([{"guid": i, "title": title, "author": author, "format": kind, "sizeBytes": size, "coverUrl": f"{at}/cover/{i}", "language": "en", "seeders": None,
                               "leechers": None, "primaryFileCount": 1} for i, (title, author, kind, size, _) in PAID.items() if asked and asked <= words(title + " " + author)])
        title, author, _, _, colour = PAID[which]
        if what == "cover":
            return self.send(png(*colour), "image/png")
        if what == "link":
            if len(GIVEN) >= A_DAY:
                return self.send({"error": "download limit reached"})
            GIVEN.append(which)
            return self.send({"url": f"{at}/file/{which}"})
        return self.send(epub(title.split(" (")[0], author, cut=which in CUT), "application/epub+zip")

    def tracker(self, what, which, q):
        """search/all?q=, torrent/<id>"""
        if what == "search":
            asked = words(q.get("q", ""))
            return self.send([{"guid": i, "title": title, "author": author, "format": "epub", "sizeBytes": size, "language": "en", "seeders": 7, "leechers": 0, "series": series, "vipOnly": vip,
                               "primaryFileCount": 1} for i, (title, author, size, series, vip) in SEEDED.items() if asked and asked <= words(title + " " + author)])
        if which in FULL:
            FULL.remove(which)
            return self.send("the account already has 20 of its 20 allowed unsatisfied torrents, and the tracker refuses new downloads until some are seeded for 72 hours", status=403)
        return self.send(torrent(which), "application/x-bittorrent")

    def indexer(self, q, whose):
        if q.get("t") == "caps":
            return self.send('<?xml version="1.0"?><caps><server title="Made-up Geek"/></caps>', "application/xml")
        if q.get("t") == "get":
            return self.send('<?xml version="1.0"?><nzb xmlns="http://www.newzbin.com/DTD/2003/nzb"/>', "application/x-nzb")
        asked, cats = words(q.get("q", "")), q.get("cat", "")
        posts = BACKUP if whose == "backup" else POSTS
        hits = [item(whose, i, *p[:3]) for i, p in posts.items() if asked and asked <= words(p[0]) and p[2].get("category", "7020") in cats]
        return self.send('<?xml version="1.0"?><rss version="2.0" xmlns:newznab="http://www.newznab.com/DTD/2010/feeds/attributes/"><channel>'
                         + "".join(hits) + "</channel></rss>", "application/rss+xml")

    def sabnzbd(self, q):
        mode = q.get("mode")
        if mode == "version":
            return self.send({"version": "5.1.3"})
        if mode == "get_config":
            return self.send({"config": {"categories": [{"name": n} for n in ("*", "clu", "books", "audiobooks")]}})
        if mode == "addfile":  # done the moment it's asked for; its name holds the post's
            name, flat = q["nzbname"], lambda s: re.sub(r"[^a-z0-9]", "", s.lower())
            if AWAY and AWAY[0] in flat(name):
                AWAY.clear()
                self.close_connection = True
                return None
            post = next(p for p in [*POSTS.values(), *BACKUP.values()] if flat(p[0]) in flat(name))
            at = f"/downloads/{q['cat']}/{name}"
            os.makedirs(at, exist_ok=True)
            for f, data in post[3]().items():
                with open(f"{at}/{f}", "wb") as out:
                    out.write(data)
            JOBS[name] = {"nzo_id": f"SABnzbd_nzo_{len(JOBS)}", "name": name, "nzb_name": name + ".nzb", "category": q["cat"],
                          "status": "Completed", "storage": at, "bytes": post[1]}
            return self.send({"status": True, "nzo_ids": [JOBS[name]["nzo_id"]]})
        if mode == "queue":
            return self.send({"queue": {"slots": []}})
        if mode == "history":
            return self.send({"history": {"slots": list(JOBS.values())}})
        return self.send({})


def folders():
    """What the host gives BookOrbit (its own two folders, 1000:1000), SABnzbd and qBittorrent (each its two categories', 99:100), and Calibre's library."""
    for path, who in {"own": 1000, "own/ebooks": 1000, "own/audiobooks": 1000, "calibre": 1000, **{f"{at}{of}": 99 for at in ("downloads", "torrents") for of in ("", "/books", "/audiobooks")}}.items():
        os.makedirs(f"/d/{path}")
        os.chown(f"/d/{path}", who, who if who == 1000 else 100)
    at = f"/d/calibre/{DOYLE}/The Sign of the Four (1)"
    os.makedirs(at)
    with open(f"{at}/The Sign of the Four - {DOYLE}.epub", "wb") as f:
        f.write(epub("The Sign of the Four", DOYLE, series=("Sherlock Holmes", 9)))


if __name__ == "__main__":
    os.umask(0o022)
    if sys.argv[1:] == ["folders"]:
        folders()
    else:
        ThreadingHTTPServer(("0.0.0.0", 8080), Fake).serve_forever()
