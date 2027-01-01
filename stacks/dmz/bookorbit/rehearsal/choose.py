"""Which posts are the book ordered, judged by their names alone; best first.   choose(releases, title, author, series, subtitles) -> [post, ...]
Each gets "why" (why not) or "rank". The name has to hold the author and the title, word for word; before the title only the author, the series and a number."""
import html, re, unicodedata
FORMATS = set("epub mobi azw3 azw azw4 pdf lit html htm txt rtf doc docx djvu fb2 cbr cbz mp3 m4b m4a lrf kfx pdb prc".split())
NOISE = set("retail repost ebook ebooks internal proper repack fixed true real us uk ed edition tr trans translated translation by novel v1 v2 v3 v4 v5 0 and the a an of xpost".split())
FOREIGN = set("german deutsch dutch nl nederlands french francais spanish espanol italian italiano swedish danish norwegian finnish polish portuguese russian turkish hungarian czech greek hebrew arabic chinese japanese korean romanian".split())
NOT_IT = re.compile(r"(?i)\b(cliff\w* ?notes|sparknotes|study guide|summary of|summary and analysis|workbook|companion|sourcebook|audiobook|unabridged|abridged|sample|excerpt|chapter \d+|a joosr guide|comics?|graphic novel)\b")
def plain(s):
    s = re.sub(r"(?i)\b(un)?f[ *u.-]{1,2}[c*]?[*]?k(ed|ing|er)?\b", r"\1fuck\2", html.unescape(s or ""))  # F*ck, F ck, Fu*k
    return re.findall(r"[a-z0-9]+", unicodedata.normalize("NFKD", html.unescape(s or "").replace("&", " and ").replace("'", "").replace("’", "").replace("*", "")).encode("ascii", "ignore").decode().lower())
def same_author(w, author):
    """Is the author among these words: the last name, with a first name or its initial beside it?"""
    a = [x for x in plain(author) if x not in ("jr", "sr", "md", "phd", "dr")]
    if not a: return False
    first = {x for x in a[:-1]} | {x[0] for x in a[:-1]}
    return any(x == a[-1] and (len(a) == 1 or any(y in first for y in w[max(0, k - 2):k] + w[k + 1:k + 3])) for k, x in enumerate(w))
def bare(w): return [x for x in w if x not in ("the", "a", "an", "and")]
def read(name):
    """The name with its brackets taken out (each leaves a | behind), and what was in them."""
    n = re.sub(r"(?i)\b(?:tr|trans|translated by|translation by)\b\.? +[A-Z][\w.]+(?: [A-Z][\w-]+){0,2}", " tr ", html.unescape(name).strip())  # "tr David French" is no language
    if n.count(" ") < 2 and n.count(".") > 1: n = re.sub(r"[._]+", " ", re.sub(r"-[A-Za-z0-9]{2,20}$", "", n))  # with the name of who posted it
    n = n.replace("_", " "); tags = re.findall(r"[(\[{]([^)\]}]*)[)\]}]", n)
    return re.sub(r"[(\[{][^)\]}]*[)\]}]", " | ", n), tags
def ways(text):
    """The name in pieces. A name without spaces can mean its hyphens either way ("Kurt.Vonnegut-Slaughterhouse-Five")."""
    cut = lambda t: [x.strip() for x in re.split(r"\s+-+\s*|\s*-+\s+|\||\s*:\s+|;", t) if x.strip()]
    yield cut(text)
    if " - " not in text and "-" in text: yield cut(re.sub(r"(?<=\w)-(?=\w)", " - ", text))
def judge(p, title, author, series="", subtitles=()):
    """series: its series, under any name the sites give it; subtitles: this book's own, and its title as the sites write it."""
    author = re.split(r"\s*[&;]\s*", author)[0]  # of several, the first
    text, tags = read(p["title"]); tag_words = {w for t in tags for w in plain(t)}; words_ = plain(text + " " + " ".join(tags)); all_ = set(words_)
    want, who = bare(plain(title)), plain(author); told = set(plain(series)); known = {w for s in subtitles for w in plain(s)} | told; mb = (p.get("sizeBytes") or 0) / 1e6
    if not same_author(words_, author): return "another author"
    if NOT_IT.search(re.sub(r"[^A-Za-z0-9]+", " ", html.unescape(p["title"]))): return "not the book itself"
    stray = (all_ & FOREIGN) - set(want) - known
    if stray: return "in another language"
    formats = all_ & FORMATS
    if formats and "epub" not in formats: return "no EPUB"
    if mb and not 0.06 <= mb <= 250: return "its size"
    # the title in the name, from a break to a break
    names = set(who); own = names | FORMATS | NOISE; best = None
    for pieces in ways(text):
        for k, piece in enumerate(pieces):
            head = bare(plain(re.split(r",\s+|\s{2,}", piece)[0]))  # what a comma or a wide gap parts from the title is its subtitle
            w = bare(plain(piece))
            for at in range(len(w) - len(want) + 1):
                if w[at:at + len(want)] != want: continue
                before, after = [x for x in w[:at] if x not in names and not x.isdigit()], w[at + len(want):]
                if [x for x in before if x not in told and x not in NOISE]: continue  # "More Scary Stories …", "The Making of the Godfather"
                if after and re.fullmatch(r"0?\d{1,2}", after[0]) and (after[1:] or k + 1 < len(pieces)): continue  # a series and its number; the title comes after
                rest = [x for x in after if x not in own and x not in known and not x.isdigit()]
                if rest and len(head) > at + len(want) and w[:len(head)] == head: continue  # the title goes on: another book
                later = [x for q in pieces[k + 1:] for x in bare(plain(q)) if x not in own and x not in known and not x.isdigit()]
                score = -len(rest) - len(later)
                if best is None or score > best[0]: best = (score, pieces)
    if best is None: return "another title"
    pieces = best[1]
    others = [x for q in pieces for x in bare(plain(q)) if x not in names | FORMATS | NOISE | set(want) and x not in known and not x.isdigit()]
    rank = 100 * ("epub" in formats) + 30 * ("retail" in all_) + 15 * bool(re.search(r"(?i)\bv5(\.0)?\b", html.unescape(p["title"]))) - 120 * ("fan" in tag_words and "translation" in tag_words) - 10 * bool(others) - 5 * bool(tag_words & {"illus", "illustrated", "annotated", "variant"})
    return rank
def choose(releases, title, author, series="", subtitles=()):
    seen, out, no = set(), [], []
    for p in releases:
        j = judge(p, title, author, series, subtitles)
        if isinstance(j, str): no.append({**p, "why": j}); continue
        key = (" ".join(plain(p["title"])), round((p.get("sizeBytes") or 0) / 3e5))
        if key in seen: continue  # the same post at both indexers
        seen.add(key); out.append({**p, "rank": j})
    out.sort(key=lambda p: (-p["rank"], -(p.get("sizeBytes") or 0) if p["rank"] >= 130 else 0, -int((p.get("publishedAt") or "0")[:4] or 0)))
    return out, no
