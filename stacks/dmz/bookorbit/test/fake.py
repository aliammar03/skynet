"""Two indexers (Newznab) and a SABnzbd for BookOrbit to order from. The books are old and free, and the text in them is
made up.   fake.py (serves both) | fake.py folders (makes the folders, and a Calibre library of one book, under /d)"""
import io
import json
import os
import re
import sys
import urllib.parse
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from xml.sax.saxutils import escape, quoteattr

WELLS, JEROME, DOYLE = "H. G. Wells", "Jerome K. Jerome", "Arthur Conan Doyle"


def epub(title, author, words=60000, series=None, lang="en", cut=False):
    b = io.BytesIO()
    z = zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED)
    z.writestr("mimetype", "application/epub+zip", zipfile.ZIP_STORED)
    z.writestr("META-INF/container.xml", '<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles>'
               '<rootfile full-path="c.opf" media-type="application/oebps-package+xml"/></rootfiles></container>')
    line, n = f"{title} chapter words by {author} go on and on. ", 12
    for i in range(n):
        z.writestr(f"c{i}.xhtml", f'<html xmlns="http://www.w3.org/1999/xhtml"><head><title>{i}</title></head><body><h1>Chapter {i + 1}</h1>'
                   + "".join(f"<p>{i}-{k}: {escape(line)}</p>" for k in range(words // n // len(line.split()) + 1)) + "</body></html>")
    z.writestr("nav.xhtml", '<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops"><body><nav epub:type="toc"><ol>'
               + "".join(f'<li><a href="c{i}.xhtml">Chapter {i + 1}</a></li>' for i in range(n)) + "</ol></nav></body></html>")
    of = f'<meta name="calibre:series" content={quoteattr(series[0])}/><meta name="calibre:series_index" content="{series[1]}"/>' if series else ""
    z.writestr("c.opf", '<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="i"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/">'
               f'<dc:identifier id="i">x-{escape(title)}</dc:identifier><dc:title>{escape(title)}</dc:title><dc:creator>{escape(author)}</dc:creator>'
               f'<dc:language>{lang}</dc:language>{of}</metadata><manifest><item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>'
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
}
# The second indexer's, which stands behind the first (README → Ordering).
BACKUP = {
    21: ("Jerome K. Jerome - Three Men on the Bummel (epub)", 1_400_000, {}, lambda: {"d.epub": epub("Three Men on the Bummel", JEROME)}),
    22: ("H. G. Wells - The Food of the Gods (epub)", 1_600_000, {}, lambda: {"e.epub": epub("The Food of the Gods", WELLS)}),
    23: ("H. G. Wells - The Wheels of Chance (pdf)", 1_600_000, {}, lambda: {"f.pdf": b"%PDF-1.4"}),
}
JOBS = {}


def words(s):
    return set(re.findall(r"[a-z0-9]+", s.lower()))


def item(whose, i, name, size, more):
    at = f"http://ct-books-fake:8080/{whose}/api?t=get&amp;id={i}&amp;apikey=k"
    attrs = {"category": "7020", "size": str(size), **more}
    return (f"<item><title>{escape(name)}</title><guid>http://ct-books-fake:8080/{whose}/details/{i}</guid><link>{at}</link>"
            f'<pubDate>Fri, 01 Jan 2027 10:00:00 +0000</pubDate><enclosure url="{at}" length="{size}" type="application/x-nzb"/>'
            + "".join(f"<newznab:attr name={quoteattr(k)} value={quoteattr(v)}/>" for k, v in attrs.items()) + "</item>")


class Fake(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, body, kind="application/json"):
        body = (body if isinstance(body, str) else json.dumps(body)).encode()
        self.send_response(200)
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
        return self.indexer(q, whose) if whose in ("geek", "backup") else self.sabnzbd(q)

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
    """What the host gives BookOrbit (its own two folders, 1000:1000) and SABnzbd (its two categories', 99:100), and Calibre's library."""
    for path, who in {"own": 1000, "own/ebooks": 1000, "own/audiobooks": 1000, "calibre": 1000, "downloads": 99, "downloads/books": 99, "downloads/audiobooks": 99}.items():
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
