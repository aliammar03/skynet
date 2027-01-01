"""What's in an EPUB: its parts, its words, what's missing. Nothing is unpacked to disk."""
import html
import posixpath
import re
import unicodedata
import urllib.parse
import xml.etree.ElementTree as ET
import zipfile

WORD = re.compile(r"[^\W\d_]+(?:'[^\W\d_]+)?")
ENGLISH = set("the of and to a in is it that was he for his with as on at by had not but be they she from which or have you her were an all we are been him "
              "would when there who their".split())


def tag(e):
    return e.tag.rsplit("}", 1)[-1] if isinstance(e.tag, str) else ""


def strip(text):
    text = re.sub(r"(?is)<(script|style|head)\b.*?</\1\s*>", " ", text)
    text = re.sub(r"(?i)</?(?:span|i|b|em|strong|small|a|font|sup|sub|u)\b[^>]*>", "", text)  # no gap inside a word
    return html.unescape(re.sub(r"<[^>]+>", " ", text))


def words(text):
    for a, b in (("’", "'"), ("‘", "'"), ("­", "")):
        text = text.replace(a, b)
    return WORD.findall(unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower())


def english(w):
    """The share of the commonest English words: about 0.35 to 0.45 in English prose, near nothing in another language."""
    return round(sum(1 for x in w if x in ENGLISH) / max(1, len(w)), 3)


def chapters(toc):
    """The chapters alone: not its list of printed pages, which often leads nowhere."""
    m = re.search(r"(?is)<(?:\w+:)?navMap\b.*?</(?:\w+:)?navMap>", toc) or re.search(r"""(?is)<nav\b[^>]*["']toc["'].*?</nav>""", toc)
    return m.group(0) if m else toc


def look(path):
    r = {"bad": [], "words": [], "parts": [], "inside": {}, "pictures": 0, "pictures_gone": 0, "contents": 0, "styles": 0, "listed": 0, "listed_gone": 0}
    try:
        z = zipfile.ZipFile(path)
        if z.testzip():
            r["bad"].append("damaged inside")
        names = set(z.namelist())
        lower = {n.lower(): n for n in names}
        opf = next(e.get("full-path") for e in ET.fromstring(z.read("META-INF/container.xml")).iter() if tag(e) == "rootfile")
        base, pkg = posixpath.dirname(opf), ET.fromstring(z.read(opf))
        items = {e.get("id"): e for e in pkg.iter() if tag(e) == "item"}

        def at(href):
            n = posixpath.normpath(posixpath.join(base, urllib.parse.unquote((href or "").split("#")[0])))
            return n if n in names else lower.get(n.lower())

        def meta(name):
            return [(e.text or "").strip() for e in pkg.iter() if tag(e) == name and (e.text or "").strip()]

        calibre = {e.get("name"): e.get("content") for e in pkg.iter() if tag(e) == "meta" and e.get("name")}
        r["inside"] = {"title": (meta("title") or [None])[0], "authors": meta("creator"), "language": (meta("language") or [None])[0],
                       "publisher": (meta("publisher") or [None])[0], "date": (meta("date") or [None])[0],
                       "series": [calibre.get("calibre:series"), calibre.get("calibre:series_index")] if calibre.get("calibre:series") else None}
        missing = unread = 0
        for ref in (e for e in pkg.iter() if tag(e) == "itemref"):
            item = items.get(ref.get("idref"))
            n = at(item.get("href")) if item is not None else None
            if n is None:
                missing += 1
                continue
            try:
                w = words(strip(z.read(n).decode("utf-8", "replace")))
            except Exception:
                unread += 1
                continue
            r["parts"].append(len(w))
            r["words"] += w
        pics = [at(i.get("href")) for i in items.values() if (i.get("media-type") or "").startswith("image/")]
        r["pictures"], r["pictures_gone"] = len(pics), sum(1 for n in pics if n is None)
        r["styles"] = sum(1 for i in items.values() if "css" in (i.get("media-type") or ""))
        toc = next((at(i.get("href")) for i in items.values() if "ncx" in (i.get("media-type") or "") or "nav" in (i.get("properties") or "").split()), None)
        r["contents"] = len(re.findall(rb"<(?:\w+:)?navPoint\b|<li\b", z.read(toc))) if toc else 0
        listed = {h.split("#")[0] for h in re.findall(r"""<(?:\w+:)?(?:content\b[^>]*?\bsrc|a\b[^>]*?\bhref)\s*=\s*["']([^"'#][^"']*)""", chapters(z.read(toc).decode("utf-8", "replace")))} if toc else set()
        def there(h):
            n = posixpath.normpath(posixpath.join(posixpath.dirname(toc), urllib.parse.unquote(html.unescape(h))))
            return n in names or n.lower() in lower
        gone = [h for h in listed if "://" not in h and not h.startswith("mailto:") and not there(h)]
        r["listed"], r["listed_gone"] = len(listed), len(gone)  # files the table of contents leads to, and how many of them aren't there
        if missing:
            r["bad"].append(f"{missing} parts aren't in the file")
        if unread:
            r["bad"].append(f"{unread} parts can't be read")
        if "META-INF/encryption.xml" in names and b"font" not in z.read("META-INF/encryption.xml").lower():
            r["bad"].append("copy-protected")
    except Exception as e:
        r["bad"].append(f"{type(e).__name__}: {str(e)[:80]}")
    return r
