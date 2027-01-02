"""Which copy is the book that was ordered, by what its source says of it; and is the file that came that book, and whole? Rules
alone, tried on 106 books (stacks/dmz/bookorbit/README.md → What it finds); `test/copies.py` has a check for each.

A copy is what BookOrbit lists: title (its name), sizeBytes, format, language, reasons, `delivery`, how it comes, and what a tracker says
of it: seeders, series, abridged, vipOnly. What's wanted:
{title, full (with its subtitle), author, series, subtitles, kind, pages, blurb}."""
import difflib
import html
import re
import unicodedata

TEXT = set("epub mobi azw3 azw azw4 pdf lit html htm txt rtf doc docx djvu fb2 cbr cbz lrf kfx pdb prc".split())
SOUND = set("mp3 m4b m4a flac aac opus ogg".split())
NOISE = set("""retail repost ebook ebooks internal proper repack fixed true real us uk ed edition tr trans translated translation by novel v1 v2 v3
    v4 v5 0 and the a an of xpost unabridged audiobook audiobooks read narrated""".split())
EDITION = set("collectors collector illustrated illus annotated anniversary deluxe special revised updated expanded full color colour".split())  # after a title
FOREIGN = set("""german deutsch dutch nl nederlands french francais spanish espanol italian italiano swedish danish norwegian finnish polish
    portuguese russian turkish hungarian czech greek hebrew arabic chinese japanese korean romanian""".split())
NOT_IT = re.compile(r"(?i)\b(cliff\w* ?notes|sparknotes|study guide|summary of|summary and analysis|workbook|companion|sourcebook|abridged"
                    r"|sample|excerpt|chapter \d+|a joosr guide|comics?|graphic novel)\b")
HEARD = re.compile(r"(?i)\b(audiobook|unabridged)\b")
HOMEMADE = re.compile(r"(?i)\b(feedbooks|gutenberg|marvin|indepen\w*|self[- ]?published|createspace|smashwords|onbekend|unknown|null)\b|www\.")
OTHER, LIKE = "another title", "a title much like it: another name of the same book?"
SMALL = {"the", "a", "an", "of", "and", "to", "in", "on", "for", "you", "your", "how"}
# Words with a capital in a blurb that name nobody in the book.
STOP = set("""the and but for with from his her their this that these those she they you not new york times bestseller bestselling seller sunday
    washington post guardian book books author novel edition story series world america american english british penguin classics library award
    prize winner january february march april may june july august september october november december amazon kindle netflix review introduction
    volume press university professor includes now also one two three first second third part chapter""".split())


def plain(text):
    """Its words: small letters, no accents, no marks; "F*ck", "F ck" and "Fu*k" are one."""
    text = re.sub(r"(?i)\b(un)?f[ *u.-]{1,2}[c*]?[*]?k(ed|ing|er)?\b", r"\1fuck\2", html.unescape(text or ""))
    text = re.sub(r"['’*]", "", html.unescape(text).replace("&", " and "))
    return re.findall(r"[a-z0-9]+", unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower())


def letters(text):
    """The same as a book's text is kept: no numbers."""
    return re.findall(r"[a-z]+", " ".join(plain(text)))


def bare(words):
    return [x for x in words if x not in ("the", "a", "an", "and")]


def main(title):
    """Without its subtitle and what's in brackets: the name a copy is likely to have."""
    return re.split(r"\s*[:/]\s+|\s+:\s*|\s+-\s+", re.sub(r"\s*[(\[][^)\]]*[)\]]", "", title or ""), maxsplit=1)[0].strip()


def same_author(words, author):
    """Whether the author is among these words: the last name, with a first name or its initial beside it."""
    a = [x for x in plain(author) if x not in ("jr", "sr", "md", "phd", "dr")]
    first = {y for x in a[:-1] for y in (x, x[0])}
    return any(x == a[-1] and (len(a) == 1 or any(y in first for y in words[max(0, k - 2):k] + words[k + 1:k + 3])) for k, x in enumerate(words)) if a else False


def parted(name):
    """A copy's name with what's in brackets taken out (each leaves a | behind), and what that was."""
    name = re.sub(r"(?i)\b(?:tr|trans|translated by|translation by)\b\.? +[A-Z][\w.]+(?: [A-Z][\w-]+){0,2}", " tr ", html.unescape(name).strip())  # "tr David French" is no language
    if name.count(" ") < 2 and name.count(".") > 1:  # with dots for spaces, and the name of who posted it
        name = re.sub(r"[._]+", " ", re.sub(r"-[A-Za-z0-9]{2,20}$", "", name))
    name = name.replace("_", " ")
    return re.sub(r"[(\[{][^)\]}]*[)\]}]", " | ", name), re.findall(r"[(\[{]([^)\]}]*)[)\]}]", name)


def ways(text):
    """The name in pieces. One without spaces can mean its hyphens either way ("Kurt.Vonnegut-Slaughterhouse-Five")."""
    def cut(t):
        return [x.strip() for x in re.split(r"\s+-+\s*|\s*-+\s+|\||\s*:\s+|;", t) if x.strip()]
    yield cut(text)
    if " - " not in text and "-" in text:
        yield cut(re.sub(r"(?<=\w)-(?=\w)", " - ", text))


def one_piece(text, title):
    """A name in which a title with a colon or a dash of its own isn't cut there: "Raffles; Further Adventures", "Slaughterhouse-Five"."""
    w = re.findall(r"[^\W_]+(?:['’][^\W_]+)*", title)
    return re.sub(r"(?i)\b" + r"[\W_]+".join(map(re.escape, w)) + r"\b", " ".join(w), text) if len(w) > 1 else text


def like(name, title):
    """Whether two titles differ by a letter or a small word: "Night's Entertainment" and "Nights' Entertainments"."""
    a, b = "".join(bare(plain(name))), "".join(bare(plain(title)))
    return len(b) > 8 and 0.8 < len(a) / len(b) < 1.25 and difflib.SequenceMatcher(None, a, b).ratio() > 0.9


def judge(copy, want):
    """How good a copy of the book wanted it is, or why it's none. The title has to be in its name word for word, with nothing before
    or after it that makes it another book, and the author with it, unless its source keeps that apart and says it fits."""
    title, sound = want["title"], want.get("kind") == "audiobook"
    author = re.split(r"\s*[&;]\s*", want["author"])[0]  # of several, the first
    text, tags = parted(copy["title"])
    text = one_piece(text, title)
    inside = {w for t in tags for w in plain(t)}
    words = plain(text + " " + " ".join(tags))
    told = set(plain(want.get("series") or ""))  # its series, under any name the sites give it
    rest = set(bare(plain(want.get("full")))) - set(bare(plain(title)))  # its subtitle, as it was ordered
    known = {w for s in want.get("subtitles") or () for w in plain(s)} | told | rest  # this book's own, and its title as the sites write it
    fits = {r.get("code") for r in copy.get("reasons") or ()} if copy.get("delivery") not in (None, "usenet") else set()
    flat = re.sub(r"[^A-Za-z0-9]+", " ", html.unescape(copy["title"]))
    if (NOT_IT.search(flat) or copy.get("abridged")) and not NOT_IT.search(title) or not sound and HEARD.search(flat):
        return "not the book itself"
    want_, who = bare(plain(title)), plain(author)
    if want_ not in (w[i:i + len(want_)] for w in [bare(plain(text))] for i in range(len(w))):
        return LIKE if any(like(piece, title) for pieces in ways(text) for piece in pieces) else OTHER
    speaks = (copy.get("language") or "").lower()
    if (set(words) & FOREIGN) - set(want_) - known or speaks and speaks not in ("en", "eng", "english"):
        return "in another language"
    good, other = (SOUND, TEXT) if sound else ({"epub"}, TEXT | SOUND)
    formats = set(words) & (TEXT | SOUND) | {x.lower() for x in [copy.get("format"), *(copy.get("formats") or ())] if x}
    if formats & other and not formats & good:
        return "no " + ("sound" if sound else "EPUB") + ": " + ", ".join(sorted(formats & other))
    mb = (copy.get("sizeBytes") or 0) / 1e6
    if mb and not (20 <= mb <= 8000 if sound else 0.06 <= mb <= 250):
        return f"its size, {mb:.2f} MB" if mb < 1 else f"its size, {mb:.0f} MB"
    names, best = set(who), None
    own = names | TEXT | SOUND | NOISE
    for pieces in ways(text):
        for k, piece in enumerate(pieces):
            head = bare(plain(re.split(r",\s+|\s{2,}", piece)[0]))  # what a comma or a wide gap parts from the title is its subtitle
            w = bare(plain(piece))
            for at in range(len(w) - len(want_) + 1):
                if w[at:at + len(want_)] != want_:
                    continue
                after = w[at + len(want_):]
                if any(x not in names | told | NOISE and not x.isdigit() for x in w[:at]):  # "More …", "The Making of …"
                    continue
                if after and re.fullmatch(r"0?\d{1,2}", after[0]) and (after[1:] or k + 1 < len(pieces)):  # a series and its number: the title comes after
                    continue
                strange = [x for x in after if x not in own | known | EDITION and not re.fullmatch(r"\d+(st|nd|rd|th)?", x)]
                if strange and len(head) > at + len(want_) and w[:len(head)] == head:  # the title goes on: another book
                    continue
                later = [x for p in pieces[k + 1:] for x in bare(plain(p)) if x not in own | known and not x.isdigit()]
                if best is None or -len(strange) - len(later) > best[0]:
                    best = -len(strange) - len(later), pieces
    if best is None:
        return OTHER
    if not same_author(words, author) and not fits & {"authorMatch", "isbnMatch"}:
        return "its name doesn't say by whom, or says someone else"
    if any(re.search(r"\d\s*[-,]\s*\d", x.get("position") or "") for x in copy.get("series") or ()):
        return "several books in one"
    if copy.get("vipOnly"):
        return "only for the VIP members there"
    if copy.get("seeders") == 0:
        return "nobody seeds it"
    more = [x for p in best[1] for x in bare(plain(p)) if x not in own | known | set(want_) and not x.isdigit()]
    return (100 * bool(formats & good) + 60 * ("isbnMatch" in fits) + 30 * ("retail" in words) + 20 * bool(rest and rest <= set(words)) + 15 * bool(re.search(r"(?i)\bv5(\.0)?\b", html.unescape(copy["title"])))
            - 120 * ({"fan", "translation"} <= inside) - 10 * bool(more) - 5 * bool(inside & {"illus", "illustrated", "annotated", "variant"}))


def edition(copy):
    """Which of many copies alike to look at first: a source of uploads names a publisher and a year, and a publisher's own e-book is better
    than a text somebody made or scanned."""
    tags = " ".join(re.findall(r"[(\[]([^)\]]*)[)\]]", html.unescape(copy["title"])))
    mb = (copy.get("sizeBytes") or 0) / 1e6
    return (-2 if HOMEMADE.search(tags) else bool(re.search(r"[^\W\d_]{3}", tags))) - (mb < 0.25) - (mb > 15)


def choose(copies, want):
    """Those that are the book, best first, each with its `rank`; and the others, each with `why` not. The same post at two sources
    counts once."""
    seen, fit, others = set(), [], []
    for c in copies:
        rank = judge(c, want)
        if isinstance(rank, str):
            others.append({**c, "why": rank})
            continue
        key = c.get("delivery"), " ".join(plain(c["title"])), round((c.get("sizeBytes") or 0) / 3e5)
        if key not in seen:
            seen.add(key)
            fit.append({**c, "rank": rank})
    fit.sort(key=lambda c: (-c["rank"], -(c.get("sizeBytes") or 0) if c["rank"] >= 130 else 0, -int((c.get("publishedAt") or "0")[:4] or 0)))
    return fit, others


# --- what came -----------------------------------------------------------------------------------------------------------------------

def signs(look, want):
    """What in the text says that this is the book: its title, its author near its front or its end, the people of its blurb."""
    text, out = f" {look['text'].replace(chr(39), '')} ", []
    edge = text[:30000] + "  " + text[-30000:]
    title, author = letters(main(want["title"])), [x for x in letters(want["author"]) if x not in ("jr", "sr", "md", "phd")]
    if len([x for x in title if x not in SMALL]) >= 2 and f" {' '.join(title)} " in text:
        out.append("title")
    if author and (f" {' '.join(author)} " in edge or f" {author[0]} {author[-1]} " in edge):
        out.append("author")
    mine = set(plain(want["title"] + " " + want["author"]))
    blurb = unicodedata.normalize("NFKD", (want.get("blurb") or "").replace("’", "'")).encode("ascii", "ignore").decode()
    people = {m[1].lower() for m in re.finditer(r"(?<![.!?:\"*-])\s([A-Z][a-z]{2,})\b", " " + blurb)} - STOP - mine
    if len(people & set(look["people"])) >= max(2, 0.25 * len(people)):
        out.append("people")
    return out


def found(look, want):
    """What's wrong with a file that came: [(sure, in words)], nothing when it's the book ordered, whole and in English. Sure: no proper
    copy, so the next is tried. Not sure: the librarian looks."""
    n, out = look["count"], [(True, x) for x in look["bad"]]
    if max(look["missing"] - 1, look["gone"]) > 0:  # one part alone, which no chapter leads to, is the cover's page
        out.append((True, f"{max(look['missing'], look['gone'])} of its {max(look['parts'] + look['missing'], look['listed'])} parts aren't there"))
    if n < 200:
        return out or [(True, f"only {n} words")]
    if look["english"] < 0.15:
        return [*out, (True, "not in English")]
    if look["english"] < 0.25:  # a good book has 0.27 or more
        out.append((False, "few of its words are common English ones: garbled, or not all in English?"))
    pages = sorted(p for p in want.get("pages") or [] if p and p >= 40)
    if pages and n / pages[0] < 45:  # the lowest count: the sites' are often far too high
        out.append((True, f"{n} words, and the book has {pages[0]} pages"))
    elif pages and n / pages[0] < 90 or not pages and n < 10000:
        out.append((False, f"{n} words" + (f", and the book has {pages[0]} pages" if pages else "") + ": short, or photographed pages?"))
    title = letters(main(want["title"]))
    if not signs(look, want):
        out.append((False, "neither its title, nor its author, nor the people of its blurb are in the text: another book?"))
    elif title and f" {' '.join(title)} " not in f" {look['text'].replace(chr(39), '')} ":
        out.append((False, "its title is nowhere in the text: another book by the same author?"))
    return out


def lasts(seconds, parts, want):
    """The same of an audiobook: a page takes about two minutes to read aloud."""
    pages = sorted(p for p in want.get("pages") or [] if p and p >= 40)
    hours = seconds / 3600
    if hours < 0.5:
        return [(False, f"only {max(1, round(seconds / 60))} minutes, in {parts} files")]
    if pages and hours < pages[0] / 50:
        return [(False, f"{hours:.1f} hours, and the book has {pages[0]} pages: abridged, or parts missing?")]
    return []
