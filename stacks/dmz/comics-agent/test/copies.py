"""The librarian's judgement of a copy, before it's fetched (by its name) and after (by what's in the file): made-up copies, each of a kind
that was met for real, and EPUBs made here, whole and spoiled. No network, a few seconds; CI runs it (.github/workflows/check.yml).

    python3 -I stacks/dmz/comics-agent/test/copies.py
"""
import io
import os
import random
import sys
import tempfile
import zipfile

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../tools"))
import copies  # noqa: E402
import epubs  # noqa: E402

WELLS, ROMANCES = "H. G. Wells", "Scientific Romances"
fails, count = [], [0]


def check(name, cond, detail=""):
    count[0] += 1
    if not cond:
        fails.append(name)
    print(("ok    " if cond else "FAIL  ") + name, "" if cond else detail)


def want(title, author=WELLS, series="", **more):
    return {"title": title, "author": author, "series": series, **more}


def post(name, **more):
    return {"title": name, "sizeBytes": 2e6, "delivery": "usenet", **more}


# --- by its name ----------------------------------------------------------------------------------------------------------------
for name, *w in (
        ("H. G. Wells - The Sleeper Awakes (epub)", "The Sleeper Awakes"),
        ("H G Wells - [Scientific Romances 05] - The Sleeper Awakes (retail) (epub)", "The Sleeper Awakes", WELLS, ROMANCES),
        ("Wells, H G - Scientific Romances 05 The Sleeper Awakes - tr David French (v5.0) (epub, mobi)", "The Sleeper Awakes", WELLS, ROMANCES),
        ("H.G.Wells.-.Scientific.Romances.and.the.Sleeper.Awakes.2012.Retail.EPUB.eBook-GROUP", "The Sleeper Awakes", WELLS, ROMANCES),
        ("Herbert.George.Wells.Sleeper.Awakes.2014.RETAiL.ePUB.eBOOK-GROUP", "The Sleeper Awakes", "Herbert George Wells"),
        ("H.G.Wells-Tono-Bungay.azw3.epub.mobi", "Tono-Bungay"),
        ("H.G.Wells-The.Sleeper.Awakes", "The Sleeper Awakes"),
        ("Sleeper Awakes (Scientific Romances) - H. G. Wells", "The Sleeper Awakes", WELLS, ROMANCES),
        ("H G Wells - Kipps- The Story of a Simple Soul (epub)", "Kipps"),
        ("H G Wells - Kipps; The Story of a Simple Soul (epub)", "Kipps: The Story of a Simple Soul"),
        ("H G Wells - Kipps 100th Anniversary Edition (retail) (epub)", "Kipps"),
        ("H G Wells - Men, Women, And Martians, The Story Of A Simple Soul (epub)", "Men, Women, and Martians"),
        ("H G Wells - The Art of Not Giving a F ck (epub)", "The Art of Not Giving a F*ck"),
        ("H G Wells - The Martian Companion (epub)", "The Martian Companion")):
    check(f"it is the book: {name}", isinstance(copies.judge(post(name), want(*w)), int), copies.judge(post(name), want(*w)))
for name, why, *w in (
        ("H G Wells - The Sleeper Awakes Revisited (retail) (epub)", copies.OTHER, "The Sleeper Awakes"),
        ("H G Wells - The Making of the Sleeper Awakes (epub)", copies.OTHER, "The Sleeper Awakes"),
        ("H G Wells - More Kipps (epub)", copies.OTHER, "Kipps"),
        ("H G Wells - The Illustrated Kipps and Others (epub)", copies.OTHER, "Kipps"),
        ("H G Wells - The History of Kipps John D Smith (retail) (epub)", copies.OTHER, "Kipps"),
        ("Wells, H G - Kipps 02 - Ann Veronica", copies.OTHER, "Kipps", WELLS, "Kipps"),  # the series is named after its first book
        ("H G Wells - Kipps 02 Ann Veronica (v5.0) (epub, mobi)", copies.OTHER, "Kipps"),
        ("H G Wells - [Scientific Romances 04-05] - A Modern Sleeper (Kipps & The Sleeper Awakes reordered) (epub)", copies.OTHER, "The Sleeper Awakes", WELLS, ROMANCES),
        ("H G Wells - Ann Veronica and Kipps (epub)", copies.OTHER, "Kipps"),
        ("H G Wells - Island Nights' Entertainments (epub)", copies.LIKE, "An Island Night's Entertainment"),
        ("H G Wells - Kipps Chapter 5 1st edition variant (epub)", "not the book itself", "Kipps"),
        ("A Joosr Guide to... Kipps by H G Wells (epub)", "not the book itself", "Kipps"),
        ("H G Wells - Kipps (German) (epub)", "in another language", "Kipps"),
        ("H G Wells - Kipps (pdf)", "no EPUB", "Kipps"),
        ("Ann Smith - Kipps (epub)", "its name doesn't say by whom", "Kipps"),
        ("Carolyn Wells - Kipps (epub)", "its name doesn't say by whom", "Kipps"),
        ("Kipps.2005.RETAIL.EPUB.eBook-GRP", "its name doesn't say by whom", "Kipps"),
        ("Ann Smith - The Ministry of Kipps- A Biography of Wells&#039;s Kipps (retail) (epub)", "", "Kipps")):
    r = copies.judge(post(name), want(*w))
    check(f"it isn't: {name}", isinstance(r, str) and r.startswith(why), r)
best = ["H G Wells - Kipps (retail) (epub)", "H G Wells - Kipps (epub)", "H G Wells - Kipps", "H G Wells - Kipps (fan translation) (epub)"]
fit, others = copies.choose([post(n) for n in [*reversed(best), best[1], "H G Wells - Kipps (pdf)"]], want("Kipps"))
check("the best first, the same post once", [c["title"] for c in fit] == best and len(others) == 1, [c["title"] for c in fit])
two = [post("H G Wells - Kipps- A Play (epub)"), post("H G Wells - Kipps- The Story of a Simple Soul (epub)")]
check("of two that go on, the one with the subtitle ordered", copies.choose(two, want("Kipps", full="Kipps: The Story of a Simple Soul"))[0][0]["title"] == two[1]["title"])
by = {"delivery": "file", "format": "epub", "reasons": [{"code": "authorMatch"}]}
check("a source that keeps the author apart", isinstance(copies.judge(post("Kipps (Macmillan, 1905)", **by), want("Kipps")), int))
check("and one that only knows the title", isinstance(copies.judge(post("Kipps (Macmillan, 1905)", delivery="file", format="epub", reasons=[{"code": "titleMatch"}]), want("Kipps")), str))
check("the very edition, by its ISBN, before the others", copies.choose([post("Kipps", **by), post("Kipps (Dover)", **{**by, "reasons": [{"code": "isbnMatch"}]})], want("Kipps"))[0][0]["title"] == "Kipps (Dover)")
seeded = {**by, "delivery": "torrent"}
check("a tracker's, and one of its packs, which goes by the name of the first book", isinstance(copies.judge(post("Kipps", **seeded, series=[{"name": "Kipps", "position": "1"}]), want("Kipps")), int)
      and [copies.judge(post("Kipps", **seeded, series=[{"name": "Kipps", "position": x}]), want("Kipps")) for x in ("1-5", "1, 3")] == ["several books in one"] * 2)
check("one that only its VIP members get, and one that nobody seeds", [copies.judge(post("Kipps", **seeded, **x), want("Kipps")) for x in ({"vipOnly": True}, {"seeders": 0})] == ["only for the VIP members there", "nobody seeds it"])
aloud = want("Kipps", kind="audiobook")
check("a shortened reading", copies.judge(post("Kipps", **{**seeded, "format": "m4b"}, sizeBytes=3e8, abridged=True), aloud) == "not the book itself")
looks = [copies.edition(post(f"Kipps{tag}", sizeBytes=mb * 1e6)) for tag, mb in ((" (Penguin Classics, 2005)", 1.2), (" (2011)", 1.2), (" (Feedbooks, 1905)", 1.2), (" (Penguin Classics, 2005)", 0.1))]
check("of copies alike, a publisher's own before the others", looks[0] > looks[1] > looks[2] and looks[0] > looks[3], looks)
check("an audiobook", isinstance(copies.judge(post("H G Wells - Kipps (Unabridged) (mp3)", sizeBytes=3e8), aloud), int) and "no sound" in copies.judge(post("H G Wells - Kipps (epub)", sizeBytes=3e8), aloud))

# --- by what's in the file ------------------------------------------------------------------------------------------------------------
PEOPLE = "Arthur Helen Chitterlow Coote Walshingham Masterman".split()
dice = random.Random(1)


def chapter(n, title, author, size, lang="en", gone=0):
    say = {"en": "the of and to a in is it that was he for his with as on at by had not but they she from which walked slowly towards old house again",
           "de": "der die und in den von zu das mit sich des auf ist im dem nicht ein eine als auch es an werden aus er hat langsam haus wieder"}[lang].split()
    lines, left = [], size
    while left > 0:
        words = [dice.choice(say) for _ in range(20)]
        words[10] = dice.choice(PEOPLE)
        words = ["".join(c for c in w if dice.random() >= gone) or "x" for w in words]
        lines.append(f"<p>{words[0].capitalize()} {' '.join(words[1:])}.</p>")
        left -= 20
    return f'<html xmlns="http://www.w3.org/1999/xhtml"><head><title>{n}</title></head><body><h1>{title}</h1>{"".join(lines)}</body></html>'


def epub(title="Kipps", author=WELLS, words=60000, parts=12, without=(), lang="en", front=None, lock=False, cut=1.0, mark=None, gone=0):
    """An EPUB: a cover, a title page, and its chapters; `without`: parts its reading order names and the file lacks; `gone`: the share of
    its letters that are."""
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("mimetype", "application/epub+zip")
        z.writestr("META-INF/container.xml", '<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="o/c.opf"/></rootfiles></container>')
        pages = {"cover": "<html><body><img src='c.jpg'/></body></html>",
                 "c0": f'<html xmlns="http://www.w3.org/1999/xhtml"><body><p>{front if front is not None else f"{title}<br/>{author}"}</p></body></html>',
                 **{f"c{i}": mark if mark and i == 3 else chapter(i, f"Chapter {i}", author, words // parts, lang, gone) for i in range(1, parts + 1)}}
        for name, page in pages.items():
            if name not in without:
                z.writestr(f"o/{name}.xhtml", page)
        z.writestr("o/toc.ncx", '<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/"><navMap>' + "".join(
            f'<navPoint><navLabel><text>Chapter {i}</text></navLabel><content src="c{i}.xhtml"/></navPoint>' for i in range(1, parts + 1)) + "</navMap></ncx>")
        z.writestr("o/c.opf", '<package xmlns="http://www.idpf.org/2007/opf"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/">'
                   f"<dc:title>{title}</dc:title><dc:creator>{author}</dc:creator><dc:language>{lang}</dc:language></metadata>"
                   '<manifest><item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>' + "".join(f'<item id="{n}" href="{n}.xhtml" media-type="application/xhtml+xml"/>' for n in pages)
                   + "</manifest><spine>" + "".join(f'<itemref idref="{n}"/>' for n in pages) + "</spine></package>")
        if lock:
            z.writestr("META-INF/encryption.xml", "<encryption><EncryptedData/></encryption>")
    data = b.getvalue()
    return data[:int(len(data) * cut)]


def opened(data, fn, *a):
    with tempfile.NamedTemporaryFile(suffix=".epub") as f:
        f.write(data)
        f.flush()
        return fn(f.name, *a)


BLURB = "Arthur Kipps is an orphan. When he inherits, Helen Walshingham and her friend Coote teach him manners, and Masterman doubts them."
KIPPS = want("Kipps", pages=[320, 900], blurb=BLURB)


def verdict(data, order=KIPPS):
    r = copies.found(opened(data, epubs.look), order)
    return ("no good" if any(sure for sure, _ in r) else "look" if r else "good"), r


for name, data, order, should in (
        ("a whole copy", epub(), KIPPS, "good"),
        ("without its cover's page", epub(without=["cover"]), KIPPS, "good"),
        ("its title nowhere, but its people", epub(front=""), KIPPS, "look"),
        ("cut off in the middle", epub(cut=0.6), KIPPS, "no good"),
        ("three chapters not there", epub(without=["c4", "c5", "c6"]), KIPPS, "no good"),
        ("a sample", epub(words=4000), KIPPS, "no good"),
        ("photographed pages", epub(words=300), KIPPS, "no good"),
        ("half as long as it should be", epub(words=24000), KIPPS, "look"),
        ("in German", epub(lang="de"), KIPPS, "no good"),
        ("half its letters gone", epub(gone=0.5), KIPPS, "look"),
        ("copy-protected", epub(lock=True), KIPPS, "no good"),
        ("no EPUB at all", b"%PDF-1.4" * 900, KIPPS, "no good"),
        ("another book by the same author", epub(title="Ann Veronica"), want("The Food of the Gods", pages=[300], blurb="Bensington and Redwood feed Caterham's giants."), "look"),
        ("another author's book", epub(title="Emma", author="Jane Austen"), want("The Food of the Gods", pages=[300], blurb="Bensington and Redwood feed Caterham's giants."), "look")):
    got = verdict(data, order)
    check(f"{name}: {should}", got[0] == should, got)
bomb = io.BytesIO()
with zipfile.ZipFile(bomb, "w", zipfile.ZIP_DEFLATED) as z:
    z.writestr("META-INF/container.xml", b"<a>" + b" " * 40_000_000)
check("a file far bigger inside than it looks isn't read", verdict(bomb.getvalue())[0] == "no good")
seen = opened(epub(front="Kipps<br/>H. G. Wells<br/>Copyright 1905<br/>English translation by Nobody Inparticular"), epubs.look)
check("who translated it", seen["translated"] == "English translation by Nobody Inparticular", seen["translated"])
check("its contents", seen["contents"][:2] == ["Chapter 1", "Chapter 2"] and len(seen["contents"]) == 12, seen["contents"])
check("how long an audiobook is", not copies.lasts(9 * 3600, 12, KIPPS) and "abridged" in copies.lasts(3 * 3600, 4, KIPPS)[0][1] and "minutes" in copies.lasts(600, 1, KIPPS)[0][1])

# --- up to his place ----------------------------------------------------------------------------------------------------------------------
MARK = ('<html xmlns="http://www.w3.org/1999/xhtml"><head><title>3</title></head><body><h1>Chapter 3</h1><p>He met Ganymede first.</p>'
        "<p>The old man was <i>Ganymede</i>, a Trojan. Zeus took him.</p><p>Later Ganymede dies.</p></body></html>")
story = epub(mark=MARK)
before = opened(story, epubs.upto, "epubcfi(/6/10!/4/6/3:10)")  # the fifth part; body, second paragraph, ten letters after its second tag
check("up to his place, and not a word further", before[-1] == ("Chapter 3", "Chapter 3\nHe met Ganymede first.\nThe old man was Ganymede, a Trojan") and len(before) == 4, before[-1])
said = epubs.passages(before, "ganymede")
check("who is that again", said == [{"chapter": "Chapter 3", "says": "Chapter 3 He met Ganymede first. The old man was Ganymede, a Trojan"}], said)
check("nobody of that name yet", not epubs.passages(before, "Hera"))
whole = opened(story, epubs.upto, None, 100.5)
check("a book he has finished: all of it", "Later Ganymede dies." in whole[3][1] and len(whole) == 13, len(whole))
half = opened(story, epubs.upto, None, 50)
check("by how far he is, a little less to be sure", 0.48 < sum(len(t) for _, t in half) / sum(len(t) for _, t in whole) < 0.5, [n for n, _ in half])
check("a mark that can't be read", epubs.place("epubcfi(nonsense)") is None and epubs.place(None) is None and epubs.place("epubcfi(/6/10[c5]!/4/2,/1:0,/1:9)") == (4, [4, 2, 1], 0), epubs.place("epubcfi(/6/10[c5]!/4/2,/1:0,/1:9)"))

print(f"{count[0] - len(fails)} ok, {len(fails)} failed")
sys.exit(bool(fails))
