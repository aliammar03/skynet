"""Is each EPUB whole?  Reads every one under the folder given and prints what's odd. Not part of the test: the seed of the
librarian's own check (docs/plans/books.md, step 3). Over the 105 EPUBs of 2027-01-01 it named six, and only one was no
real copy (photographed pages): a missing cover page and pictures no page uses are no damage.   whole.py <folder>"""
import html, json, posixpath, re, sys, urllib.parse, zipfile, pathlib
import xml.etree.ElementTree as ET
root, out = pathlib.Path(sys.argv[1]), []
tag = lambda e: e.tag.rsplit("}", 1)[-1]
for p in sorted(root.rglob("*.epub")):
    r = {"f": p.parent.parent.name + " / " + p.parent.name[:60], "kb": p.stat().st_size // 1024, "bad": []}
    out.append(r)
    try:
        z = zipfile.ZipFile(p)
        broken = z.testzip()
        if broken: r["bad"].append("damaged inside: " + broken[:60])
        names = set(z.namelist())
        opf = next(e.get("full-path") for e in ET.fromstring(z.read("META-INF/container.xml")).iter() if tag(e) == "rootfile")
        base, pkg = posixpath.dirname(opf), ET.fromstring(z.read(opf))
        items = {e.get("id"): e for e in pkg.iter() if tag(e) == "item"}
        r["lang"] = next((e.text for e in pkg.iter() if tag(e) == "language"), None)
        words = missing = unread = 0
        for ref in (e for e in pkg.iter() if tag(e) == "itemref"):
            item = items.get(ref.get("idref"))
            if item is None: missing += 1; continue
            name = posixpath.normpath(posixpath.join(base, urllib.parse.unquote(item.get("href").split("#")[0])))
            if name not in names: missing += 1; continue
            try: text = z.read(name).decode("utf-8", "replace")
            except Exception: unread += 1; continue
            text = re.sub(r"(?s)<(script|style|head).*?</\1>", " ", text)
            words += len(re.findall(r"[^\W\d_]+", html.unescape(re.sub(r"<[^>]+>", " ", text))))
        r["words"] = words
        pics = [posixpath.normpath(posixpath.join(base, urllib.parse.unquote(i.get("href")))) for i in items.values() if (i.get("media-type") or "").startswith("image/")]
        gone = [n for n in pics if n not in names]
        if missing: r["bad"].append(f"{missing} of the book's parts aren't in the file")
        if unread: r["bad"].append(f"{unread} parts can't be read")
        if gone: r["bad"].append(f"{len(gone)} of {len(pics)} pictures aren't in the file")
        if "META-INF/encryption.xml" in names and b"font" not in z.read("META-INF/encryption.xml").lower(): r["bad"].append("encrypted")
        if words < 15000: r["bad"].append(f"only {words} words")
    except Exception as e:
        r["bad"].append(f"{type(e).__name__}: {str(e)[:80]}")
bad = [r for r in out if r["bad"]]
print(len(out), "EPUBs;", len(bad), "with something to say")
for r in bad: print(" -", r["f"], f'({r["kb"]} KB, {r.get("words")} words, {r.get("lang")}):', "; ".join(r["bad"]))
print("languages:", {l: sum(1 for r in out if r.get("lang") == l) for l in {r.get("lang") for r in out}})
