"""The check of a book's inside, as the librarian's tools will have it.
  found(look, words, order, shelf) -> [(code, sure, in words)]     sure: no proper copy, take another; not sure: the librarian looks
order: {title, author, blurb, pages: [counts the book sites give], language}; shelf: for a word, in how many of the other books it is, and how many those are."""
import re, unicodedata
ascii_ = lambda s: unicodedata.normalize("NFKD", (s or "").replace("’", "'")).encode("ascii", "ignore").decode()
plain = lambda s: re.findall(r"[a-z]+", re.sub(r"\bf[*]c?k", "fuck", ascii_(s).lower().replace("'", "").replace("&", " and ")))
main = lambda t: re.split(r"\s*[:/]\s+|\s+:\s*|\s+-\s+", re.sub(r"\s*[(\[][^)\]]*[)\]]", "", t or ""), maxsplit=1)[0].strip()
SMALL = {"the", "a", "an", "of", "and", "to", "in", "on", "for", "you", "your", "how"}
STOP = set("""the and but for with from his her their this that these those she they you not new york times bestseller bestselling seller sunday washington post guardian book books author novel edition story series world
america american english british penguin classics library award prize winner january february march april may june july august september october november december amazon kindle netflix review introduction volume press
university professor includes now also one two three first second third part chapter""".split())
def names(order):
    mine = set(plain(order["title"] + " " + order["author"]))
    return {m.group(1).lower() for m in re.finditer(r"(?<![.!?:\"“”*—-])\s([A-Z][a-z]{2,})\b", " " + ascii_(order.get("blurb")))} - STOP - mine
def signs(words, order, shelf):
    """What in the text says that this is the book ordered."""
    w = [x.replace("'", "") for x in words]; all_ = " " + " ".join(w) + " "; edge = " " + " ".join(w[:5000]) + "  " + " ".join(w[-5000:]) + " "; out = []
    count, total = shelf; rare = lambda x: count.get(x, 0) <= 0.06 * max(total, 1)
    t, a = plain(main(order["title"])), [x for x in plain(order["author"]) if x not in ("jr", "sr", "md", "phd")]
    if len([x for x in t if x not in SMALL]) >= 2 and " " + " ".join(t) + " " in all_: out.append("title")
    if a and (f" {' '.join(a)} " in edge or f" {a[0]} {a[-1]} " in edge or (rare(a[-1]) and (f" {a[-1]} " in edge or f" {a[-1]}s " in edge))): out.append("author")
    have = {x.split("'")[0] for x in words}; n = {x for x in names(order) if rare(x)}
    if len(n) >= 2 and len(n & have) >= max(2, 0.25 * len(n)): out.append("names")
    return out
def named(words, order):
    """Is its title anywhere in the text? Numbers aside, as the words kept have none."""
    t = [x for x in plain(main(order["title"])) if x]; return not t or " " + " ".join(t) + " " in " " + " ".join(x.replace("'", "") for x in words) + " "
def found(look, words, order, shelf):
    """[(code, sure, in words)]; nothing when it's the book ordered, whole and in English."""
    n, missing = len(words), sum(int(b.split()[0]) for b in look["bad"] if "aren't in the file" in b)
    out = [("damaged", True, b) for b in look["bad"] if "aren't in the file" not in b]
    if out and n < 200: return out
    if missing > 1 or look["listed_gone"]:  # one part alone, which no chapter leads to, is the cover's page
        out.append(("cut", True, f"{max(missing, look['listed_gone'])} of its {max(len(look['parts']) + missing, look['listed'])} parts aren't there"))
    if n < 200: return out + [("no text", True, f"only {n} words")]
    if look["english"] < 0.15: return out + [("language", True, f"not in English: {look['english']:.0%} of its words are the commonest English ones, a book has about a third")]
    pages = sorted(p for p in order.get("pages") or [] if p and p >= 40)
    if pages and n / pages[0] < 45: out.append(("too short", True, f"{n} words, and the book has {pages[0]} pages"))  # the lowest count: the sites' are often far too high
    elif pages and n / pages[0] < 90 or not pages and n < 10000: out.append(("short", False, f"{n} words" + (f", and the book has {pages[0]} pages" if pages else "")))
    if not signs(words, order, shelf): out.append(("another book", False, "neither its title, nor its author, nor the names of its blurb are in the text"))
    elif not named(words, order): out.append(("another book", False, "its title is nowhere in the text: another book by the same author?"))
    return out
