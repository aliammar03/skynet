"""What's in an EPUB: its parts in reading order, its contents, its text, and its text up to a place in it. Nothing is unpacked to
disk, and a file that claims to hold more than a book does isn't read."""
import collections
import html
import html.entities
import posixpath
import re
import unicodedata
import urllib.parse
import xml.etree.ElementTree as ET
import zipfile

PART, ALL = 30_000_000, 1_500_000_000  # bytes a part of text, and all of a book, has at most
WORD = re.compile(r"[^\W\d_]+(?:'[^\W\d_]+)?")
NAME = re.compile(r"(?<=[a-z,;] )([A-Z][a-z]{2,})\b")  # a word with a capital in the middle of a sentence
ENGLISH = set("""the of and to a in is it that was he for his with as on at by had not but be they she from which or have you her were an all we
    are been him would when there who their""".split())


def tag(e):
    return e.tag.rsplit("}", 1)[-1] if isinstance(e.tag, str) else ""


def words(text):
    """Its words, in small letters without accents, numbers left out."""
    return WORD.findall(unicodedata.normalize("NFKD", text.replace("’", "'").replace("‘", "'").replace("\xad", "")).encode("ascii", "ignore").decode().lower())


def readable(page):
    """A part's text as one reads it: no markup, a line for each paragraph."""
    page = re.sub(r"(?is)<(script|style|head)\b.*?</\1\s*>", " ", page)
    page = re.sub(r"\s+", " ", page)
    page = re.sub(r"(?i)</?(?:span|i|b|em|strong|small|a|font|sup|sub|u)\b[^>]*>", "", page)  # no gap inside a word
    page = html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?i)<(?:/p|/h\d|/div|/li|/tr|br\b[^>]*)>", "\n", page)))
    return "\n".join(line for line in (re.sub(r"\s+", " ", x).strip() for x in page.split("\n")) if line)


class Epub:
    def __init__(self, path):
        self.z = zipfile.ZipFile(path)
        if sum(i.file_size for i in self.z.infolist()) > ALL:
            raise ValueError("far bigger inside than a book")
        self.names = set(self.z.namelist())
        self.lower = {n.lower(): n for n in self.names}
        opf = next(e.get("full-path") for e in ET.fromstring(self.read("META-INF/container.xml")).iter() if tag(e) == "rootfile")
        self.base, self.package = posixpath.dirname(opf), ET.fromstring(self.read(opf))
        self.items = {e.get("id"): e for e in self.package.iter() if tag(e) == "item"}
        refs = [self.items.get(e.get("idref")) for e in self.package.iter() if tag(e) == "itemref"]
        self.spine = [None if i is None else self.at(i.get("href")) for i in refs]  # None: a part that isn't in the file
        self.toc = next((self.at(i.get("href")) for i in self.items.values() if "ncx" in (i.get("media-type") or "") or "nav" in (i.get("properties") or "").split()), None)

    def read(self, name):
        if self.z.getinfo(name).file_size > PART:
            raise ValueError(f"a part far bigger than a book's: {name}")
        return self.z.read(name)

    def at(self, href, base=None):
        """The file a link leads to, or None."""
        name = posixpath.normpath(posixpath.join(self.base if base is None else base, urllib.parse.unquote(html.unescape(href or "").split("#")[0])))
        return name if name in self.names else self.lower.get(name.lower())

    def text(self, name):
        return readable(self.read(name).decode("utf-8", "replace"))

    def meta(self, name):
        return [(e.text or "").strip() for e in self.package.iter() if tag(e) == name and (e.text or "").strip()]

    def contents(self):
        """[(a chapter's name, the link it has)] as its contents page lists them; not its list of printed pages, which often leads
        nowhere."""
        if not self.toc:
            return []
        page = self.read(self.toc).decode("utf-8", "replace")
        if m := re.search(r"(?is)<(?:\w+:)?navMap\b.*?</(?:\w+:)?navMap>", page):
            found = re.findall(r"""(?is)<(?:\w+:)?text[^>]*>(.*?)</(?:\w+:)?text>.*?<(?:\w+:)?content\b[^>]*?\bsrc\s*=\s*["']([^"']*)""", m[0])
        else:
            m = re.search(r"""(?is)<nav\b[^>]*["']toc["'].*?</nav>""", page)
            found = [(name, link) for link, name in re.findall(r"""(?is)<a\b[^>]*?\bhref\s*=\s*["']([^"']*)["'][^>]*>(.*?)</a>""", m[0] if m else page)]
        return [(re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", name))).strip(), link) for name, link in found]


def look(path):
    """What a file is, and what's wrong with it."""
    out = {"bad": [], "missing": 0, "parts": 0, "listed": 0, "gone": 0, "count": 0, "english": 0.0, "pictures": 0, "contents": [], "title": None, "authors": [],
           "language": None, "text": "", "people": [], "front": "", "begins": "", "ends": "", "translated": None}
    try:
        e = Epub(path)
        if e.z.testzip():
            out["bad"].append("damaged inside")
        out.update(title=next(iter(e.meta("title")), None), authors=e.meta("creator"), language=next(iter(e.meta("language")), None),
                   pictures=sum((i.get("media-type") or "").startswith("image/") for i in e.items.values()))
        kept, common, unread, longest, called = [], 0, 0, [], collections.Counter()
        for name in e.spine:
            if name is None:
                out["missing"] += 1
                continue
            try:
                page = e.text(name)
            except Exception:  # noqa: BLE001 - whatever it was, that part can't be read
                unread += 1
                continue
            w = words(page)
            out["parts"] += 1
            common += sum(x in ENGLISH for x in w)
            out["count"] += len(w)
            kept.append(" ".join(w))
            called.update(NAME.findall(unicodedata.normalize("NFKD", page).encode("ascii", "ignore").decode()))
            if len(out["front"]) < 1500:
                out["front"] = (out["front"] + "\n" + page).strip()[:1500]
            if len(w) > 400:
                longest = longest or [page]
                out["ends"] = page[-300:]
        often = collections.Counter(x for page in kept for x in page.split() if x.capitalize() in called)
        out.update(text=" ".join(kept), begins=longest[0][:500] if longest else "", english=round(common / max(1, out["count"]), 3),
                   people=sorted(x.lower() for x, n in called.items() if n > 1 and n > 0.3 * often[x.lower()]))  # who and where: a word that seldom goes without its capital
        early = "\n".join(e.text(n) for n in [n for n in e.spine if n][:12])[:60000]
        if m := re.search(r"(?im)^(?=.{0,200}$).*\btranslat(?:ed|ion|or)\b.*(?:\bby\b|©|copyright).*$", early):
            out["translated"] = m[0].strip()
        contents = e.contents()
        out["contents"] = [name for name, _ in contents if name]
        links = {link.split("#")[0] for _, link in contents} - {""}
        links = {x for x in links if "://" not in x and not x.startswith("mailto:")}
        out.update(listed=len(links), gone=sum(e.at(x, posixpath.dirname(e.toc)) is None for x in links))
        if unread:
            out["bad"].append(f"{unread} of its parts can't be read")
        if "META-INF/encryption.xml" in e.names and b"font" not in e.read("META-INF/encryption.xml").lower():
            out["bad"].append("copy-protected")
    except Exception as x:  # noqa: BLE001 - a file made to break this is a broken file too
        out["bad"].append(f"it doesn't open ({type(x).__name__}: {str(x)[:80]})")
    return out


# --- up to a place ------------------------------------------------------------------------------------------------------------------

def place(cfi):
    """A reader's mark, "epubcfi(/6/10!/4/20/1:35)": the part it's in, from 0, then the steps to the spot inside it, and how many
    letters further. Of a range, where it starts. None when it can't be read."""
    m = re.fullmatch(r"\s*epubcfi\((.*)\)\s*", cfi or "", re.S)
    if not m:
        return None
    path, *ends = re.sub(r"\[(?:\^.|[^\]])*\]", "", m[1]).split(",")
    path += ends[0] if ends else ""
    head, _, rest = path.partition("!")
    steps = re.findall(r"/(\d+)", head)
    if len(steps) < 2 or not int(steps[1]) or int(steps[1]) % 2:
        return None
    spot = re.search(r":(\d+)", rest)
    return int(steps[1]) // 2 - 1, [int(x) for x in re.findall(r"/(\d+)", rest.partition("!")[0])], int(spot[1]) if spot else 0


def until(page, steps, letters):
    """A part's text before a spot in it. A mark counts a tag's children: text before the first is 1, the first is 2, text after it 3."""
    page = re.sub(r"&(\w+);", lambda m: m[0] if m[1] in ("amp", "lt", "gt", "quot", "apos") else html.entities.html5.get(m[1] + ";", " "), page)
    root, out = ET.fromstring(page), []
    flow = {"p", "div", "li", "br", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "section", "blockquote"}

    def whole(e):
        if tag(e) not in ("script", "style", "head"):
            out.append(e.text or "")
            for c in e:
                whole(c)
                out.append(c.tail or "")
        if tag(e) in flow:
            out.append("\n")

    def walk(e, steps):
        if not steps:
            return
        if steps[0] == 1:
            out.append((e.text or "")[:letters])
            return
        out.append(e.text or "")
        for i, c in enumerate(e, 1):
            if steps[0] == 2 * i:
                return walk(c, steps[1:])
            whole(c)
            if steps[0] == 2 * i + 1:
                out.append((c.tail or "")[:letters])
                return
            out.append(c.tail or "")
    walk(root, steps)
    return "\n".join(line for line in (re.sub(r"\s+", " ", x).strip() for x in "".join(out).split("\n")) if line)


def upto(path, cfi=None, percent=None):
    """[(chapter, its text)] of a book up to a place in it, and not a word further: by the reader's mark, or else by how far that is
    of the whole, a little less to be sure."""
    e, chapter, names, out = Epub(path), "", {}, []
    for name, link in e.contents():
        names.setdefault(e.at(link, posixpath.dirname(e.toc)), name)
    at = place(cfi)
    if at:
        parts = e.spine[:at[0] + 1]
    else:
        parts = e.spine
    for i, name in enumerate(parts):
        if name is None:
            continue
        chapter = names.get(name) or chapter
        if at and i == at[0]:
            try:
                text = until(e.read(name).decode("utf-8", "replace"), at[1], at[2]) if at[1] else ""
            except ET.ParseError:  # not proper XHTML: that chapter stays out
                text = ""
        else:
            text = e.text(name)
        if text:
            out.append((chapter, text))
    if at:
        return out
    left = int(sum(len(t) for _, t in out) * max(0.0, (percent or 0) - 1) / 100)
    kept = []
    for chapter, text in out:
        if left <= 0:
            break
        kept.append((chapter, text[:left]))
        left -= len(text)
    return kept


def passages(parts, name, most=12):
    """What's said of someone: the sentences that name them, with the one before and after, the first few and the last ones."""
    found, want = [], re.compile(r"(?i)(?<!\w)" + r"\W+".join(re.escape(x) for x in name.split()) + r"(?!\w)")
    for chapter, text in parts:
        said, last = re.split(r"(?<=[.!?…”’\"])\s+|\n", text), -1
        for i, x in enumerate(said):
            if i > last and want.search(x):
                last = i + 1
                found.append({"chapter": chapter, "says": " ".join(said[max(0, i - 1):i + 2])[:600]})
    early = (most + 1) // 2
    return found if len(found) <= most else found[:early] + [{"left out": len(found) - most}] + found[-(most - early):]
