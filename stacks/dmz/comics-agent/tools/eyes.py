"""comics-tools' eyes: what's in a comic's file. Its pages, by their names and by their looks: which are
missing, which of one copy's another copy holds, and all of them on one picture. Reads files, changes none.

Pillow does the pictures (./Dockerfile); without it only the names of the pages are read.
"""
import collections
import colorsys
import io
import math
import os
import re
import statistics
import zipfile

try:
    from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps
except ImportError:
    Image = None

IMAGES = (".jpg", ".jpeg", ".png", ".gif", ".webp", ".avif", ".jxl")
SAME = 0.8  # how alike two pictures of one page are at least: a scan and a digital copy of it 0.84 to 0.94, two digital
#             ones 0.93 and up; a page the other copy lacks finds at most 0.55 there (measured on 19 pairs of ours)
HUES = 2.5  # so many times the other's colour a copy has at most, unless one of them is in black and white: up to 1.5 between two
#             copies of ours; against the same in black and white 8 and up, scanned from yellowed paper 4 (2 for our most muted)
AREA = 2600  # a picture's width and height at most
BACK, INK, MARK = "#202225", "#ffffff", "#ff9f1a"


def natural(name):
    return [int(x) if i % 2 else x for i, x in enumerate(re.split(r"(\d+)", name.lower()))]


def pages(z):
    """A comic's pages, in reading order."""
    return sorted((n for n in z.namelist() if n.lower().endswith(IMAGES) and not os.path.basename(n).startswith(".")), key=natural)


def numbered(z):
    """How a comic's pages are numbered: ({page: the numbers it stands for, (first, last)}, the numbers no page stands for).

    Most pages are named alike, and the number that runs is theirs ("Batman 001-004.jpg": 4). A page can stand for two: it's
    named so ("006-007", or "0607" among pages of two digits), or it's wider than tall beside a hole, in a comic where every such
    page has one: where one hasn't, they're numbered as one each, and the hole is a page that's gone. The others (a cover, a
    scanner's credit page) have no number. ({}, []) when most aren't named alike."""
    names = pages(z)
    stem = {n: os.path.splitext(n)[0] for n in names}
    digits = {n: re.findall(r"\d+", stem[n]) for n in names}
    shapes = collections.defaultdict(list)
    for n in names:
        shapes[re.sub(r"\d+", "#", stem[n])].append(n)
    most = max(shapes.values(), key=len, default=[])
    runs = [i for i in range(len(digits[most[0]])) if len({digits[n][i] for n in most}) > 1] if most else []
    if len(most) < 3 or len(most) < len(names) / 2 or not runs:
        return {}, []
    said = {n: digits[n][runs[-1]] for n in most}
    usual = collections.Counter(map(len, said.values())).most_common(1)[0][0]
    single = {int(d) for d in said.values() if len(d) < 2 * usual}
    number, there = {}, set()
    for n in names:
        d = said.get(n) or "".join(digits[n][-1:])
        joined = (int(d[:usual]), int(d[usual:])) if len(d) == 2 * usual >= 4 else (0, 0)
        apart = tuple(map(int, digits[n][-2:])) if n not in said and len(digits[n]) > 1 else (0, 0)
        if joined[1] == joined[0] + 1:
            number[n] = joined
        elif apart[1] == apart[0] + 1 and not single & {*apart}:
            number[n] = apart
        elif n in said:
            number[n] = (int(d), int(d))
        else:
            there |= {int(x) for x in digits[n]}  # "005b", named unlike the others: it may be page 5
    there |= {i for two in number.values() for i in two}
    gone = [i for i in range(min(single, default=0), max((b for _, b in number.values()), default=0)) if i not in there]
    wide = {a: n for n, (a, b) in number.items() if a == b and double(z, n)} if gone else {}
    if all({a - 1, a + 1} & {*gone} for a in wide if a > min(single)):  # a cover can go round the comic
        for hole in list(gone):
            at = next((a for a in (hole - 1, hole + 1) if a in wide), None)
            if at is not None:
                number[wide.pop(at)] = min(at, hole), max(at, hole)
                gone.remove(hole)
    return number, gone


def signed(z):
    """The pages a scanner signs with: behind the comic's last one, and not named as its own are ("zWater.jpg"). A cover or a
    certificate that's only named a little differently isn't one."""
    names, number, base = pages(z), numbered(z)[0], lambda n: os.path.basename(n).lower()
    own = [n for n in names if n in number]
    head = os.path.commonprefix([base(n) for n in own]).rstrip("0123456789")
    return [n for n in names[names.index(own[-1]) + 1:] if not (base(n).startswith(head) if head else base(n)[0].isdigit())] if own else []


def double(z, name):
    try:
        with z.open(name) as f:
            w, h = Image.open(f).size
        return w > h
    except Exception:  # no Pillow, or a page it can't read: not known to be one
        return False


def missing(path):
    """The numbers of a comic's missing pages: the holes in how its pages are numbered."""
    with zipfile.ZipFile(path) as z:
        return numbered(z)[1]


def runs(numbers):
    """Numbers in words, a part for each run: ["10", "12 to 14", "18"]."""
    out = []
    for n in sorted(numbers):
        if out and n == out[-1][1] + 1:
            out[-1][1] = n
        else:
            out.append([n, n])
    return [w for a, b in out for w in ([str(a)] if a == b else [str(a), str(b)] if b == a + 1 else [f"{a} to {b}"])]


def together(parts):
    """Words in a row: "10, 12 to 14 and 18"."""
    return ", ".join(parts[:-1]) + " and " + parts[-1] if len(parts) > 1 else "".join(parts)


def opened(z, name, size, mode="RGB"):
    """A page, decoded at about the size asked for (a JPEG many times faster than whole), and its real width and height."""
    im = Image.open(io.BytesIO(z.read(name)))
    real = im.size
    im.draft(mode, size)
    return im.convert(mode), real


# --- one copy against another ---------------------------------------------------------------------

def looks(im):
    """A page as 24 by 36 greys, whole and without its margin (a scan and a digital copy are cut differently)."""
    w, h, out = *im.size, []
    for m in (0, 0.04, 0.08):
        v = im.resize((24, 36), Image.Resampling.BOX, box=(w * m, h * m, w * (1 - m), h * (1 - m))).tobytes()
        mean = sum(v) / len(v)
        v = [x - mean for x in v]
        size = math.sumprod(v, v) ** 0.5
        out.append([x / size for x in v] if size > 200 else None)  # None: one colour all over
    return out


def alike(a, b):
    return max((math.sumprod(x, y) for x in a if x for y in b if y), default=0.0)


def hue(im):
    """How much colour a page has, 0 to 1, the tint of its paper aside."""
    parts = [b.tobytes() for b in im.resize((24, 36), Image.Resampling.BOX).split()]
    white = [max(sorted(b)[int(len(b) * 0.95)], 1) for b in parts]
    return statistics.fmean(max(p) - min(p) for p in ([min(v / w, 1) for v, w in zip(px, white)] for px in zip(*parts)))


def hues(old, new, same):
    """How much colour the new copy has against the old one, by up to nine of the pages both have."""
    with zipfile.ZipFile(old) as a, zipfile.ZipFile(new) as b:
        some = [(hue(opened(a, x, (240, 360))[0]), hue(opened(b, y, (240, 360))[0])) for x, y in same[::max(len(same) // 8, 1)][:9]]
    return statistics.median([(y + 0.005) / (x + 0.005) for x, y in some] or [1])


def wears(path, picture):
    """Whether a comic wears this cover, on its first page or, behind a scanner's own, its second. One that wraps round the comic
    counts by its halves too: the picture is the front alone. And how many pages the comic has."""
    def faces(im):
        w, h = im.size
        return looks(im) + (looks(im.crop((w // 2, 0, w, h))) + looks(im.crop((0, 0, w // 2, h))) if w > h else [])
    im = Image.open(io.BytesIO(picture))
    im.draft("L", (240, 360))
    cover = faces(im.convert("L"))
    with zipfile.ZipFile(path) as z:
        names = pages(z)
        return any(alike(cover, faces(opened(z, n, (240, 360), "L")[0])) >= SAME for n in names[:2]), len(names)


def halves(path):
    """[(page, how it looks, its width)], a double page as its two; one that doesn't open looks like nothing."""
    out = []
    with zipfile.ZipFile(path) as z:
        for n in pages(z):
            try:
                im, (wide, high) = opened(z, n, (240, 360), "L")
            except Exception:  # a broken page, or a format Pillow doesn't know
                out.append((n, [None], 0))
                continue
            w, h = im.size
            if wide <= high:
                out.append((n, looks(im), wide))
            else:
                out += [(n, looks(im.crop(box)), wide // 2) for box in ((0, 0, w // 2, h), (w // 2, 0, w, h))]
    return out


def compare(old, new):
    """Two copies of an issue, by how their pages look; pages by their names, in order.

    `same`: those both have, in pairs. `lost`: the old one's that the new one lacks. `won`: the reverse. `credits`: of the old
    one's lost, those a scanner signed with, which are no loss. `share`: how much of the old one is in the new
    one. `twin`: whether those are the very same pictures. `wider`: the new one's pages against the old one's. `other`: how
    the new one is and the old one isn't, "in colour" or "in black and white", or None. A page of one colour, or that doesn't
    open, counts nowhere."""
    a, b = halves(old), halves(new)
    pairs = sorted(((alike(x, y), i, j) for i, (_, x, _) in enumerate(a) for j, (_, y, _) in enumerate(b)), reverse=True)
    found, taken, close = {}, {}, []
    for s, i, j in pairs:
        if s < SAME:
            break
        if i in found:
            continue
        # A page is found once: a second one like it is another page, unless the copy holds the same page twice.
        if j in taken and alike(a[i][1], a[taken[j]][1]) < 0.9:
            continue
        found[i] = j
        taken.setdefault(j, i)
        close.append(s)
    seen = [i for i in range(len(a)) if any(a[i][1])]
    lost = list(dict.fromkeys(a[i][0] for i in seen if i not in found))
    won = list(dict.fromkeys(b[j][0] for j in range(len(b)) if j not in taken and any(b[j][1])))
    credit = []
    for path in (old, new):
        with zipfile.ZipFile(path) as z:
            credit.append(signed(z))
    width = [statistics.median([w for _, _, w in x if w] or [1]) for x in (a, b)]
    same = [(a[i][0], b[j][0]) for i, j in sorted(found.items())]
    more = hues(old, new, same)
    return {"same": same, "other": "in colour" if more > HUES else "in black and white" if more < 1 / HUES else None, "lost": [n for n in lost if n not in credit[0]],
            "won": [n for n in won if n not in credit[1]], "credits": [n for n in lost if n in credit[0]], "share": len(found) / max(len(seen), 1),
            "twin": statistics.median(close or [0]) > 0.995, "wider": width[1] / width[0]}


# --- pictures -------------------------------------------------------------------------------------

def label(z):
    """{page: what to call it}: its own number where the pages are numbered, else its place."""
    number = {n: str(a) if a == b else f"{a}-{b}" for n, (a, b) in numbered(z)[0].items()}
    return {n: number.get(n, "·" if number else str(i)) for i, n in enumerate(pages(z), 1)}


def strip(tiles, high, wide=AREA):
    """Pages side by side, in rows. A tile: (a picture, or a word in an empty frame; what it's called; framed or not)."""
    font, head = ImageFont.load_default(max(high // 16, 13)), max(high // 13, 17)
    rows, row, w = [], [], 0
    for im, name, framed in tiles:
        across = high * 2 // 3 if isinstance(im, str) else im.width
        if row and w + across + 8 > wide:
            rows.append(row)
            row, w = [], 0
        row.append((im, name, framed or isinstance(im, str), across))
        w += across + 8
    rows.append(row)
    out = Image.new("RGB", (max(sum(t[3] + 8 for t in r) for r in rows), len(rows) * (high + head + 8)), BACK)
    draw = ImageDraw.Draw(out)
    for y, r in enumerate(rows):
        x, top = 4, y * (high + head + 8)
        for im, name, framed, across in r:
            while len(name) > 1 and font.getlength(name) > across:
                name = name[:-1]
            draw.text((x + 2, top + 1), name, fill=MARK if framed else INK, font=font)
            if isinstance(im, str):
                draw.text((x + across // 2, top + head + high // 2), im, fill=MARK, font=font, anchor="mm")
            else:
                out.paste(im, (x, top + head))
            if framed:
                draw.rectangle((x, top + head, x + across - 1, top + head + high - 1), outline=MARK, width=max(high // 90, 3))
            x += across + 8
    return out


def titled(text, im, wide):
    out = Image.new("RGB", (wide, im.height + 44), BACK)
    ImageDraw.Draw(out).text((8, 6), text, fill=INK, font=ImageFont.load_default(28))
    out.paste(im, (0, 44))
    return out


def tile(z, name, high):
    try:
        im, _ = opened(z, name, (high * 2, high * 2))
    except Exception:  # a broken page, or a format Pillow doesn't know
        return "won't open"
    im.thumbnail((high * 4, high))
    return im


def jpeg(im):
    out = io.BytesIO()
    im.save(out, "JPEG", quality=82)
    return out.getvalue()


def photo(data, size=1600):
    """A picture from outside, upright, no larger than it's looked at."""
    im = Image.open(io.BytesIO(data))
    im.draft("RGB", (size, size))  # a JPEG is read small, not whole first: a phone's would take 140 MB
    if im.width * im.height > 4e7:
        raise OSError("it's too large")
    im = ImageOps.exif_transpose(im).convert("RGB")
    im.thumbnail((size, size))
    return im


def stacked(parts):
    """Titled pictures, one above the other."""
    wide = max(im.width for _, im in parts)
    parts = [titled(t, im, wide) for t, im in parts]
    out = Image.new("RGB", (wide, sum(p.height for p in parts)), BACK)
    y = 0
    for p in parts:
        out.paste(p, (0, y))
        y += p.height
    return out


def fit(count, room):
    """How high each of so many pages can be, for all of them to fit the room."""
    sizes = (420, 340, 270, 210, 160, 120)
    return next((h for h in sizes if -(-count // (AREA // (h * 2 // 3 + 8))) * (h + h // 13 + 8) <= room), sizes[-1])


def sheet(path, room=AREA, framed=()):
    """Every page of a comic on one picture, in order; a missing one is an empty frame."""
    with zipfile.ZipFile(path) as z:
        names, called, (number, gone) = pages(z), label(z), numbered(z)
        high = fit(len(names) + len(gone), room)
        tiles = [(tile(z, n, high), called[n], n in framed) for n in names]
        for hole in gone:
            at = next((i for i, n in enumerate(names) if n in number and number[n][0] > hole), len(names))
            tiles.insert(at + sum(g < hole for g in gone), ("missing", str(hole), True))
    return strip(tiles, high)


def both(old, new):
    """Two copies, every page of each, the pages only one of them has framed."""
    c = compare(old, new)
    return stacked([("Yours", sheet(old, AREA // 2, c["lost"] + c["credits"])), ("The new one", sheet(new, AREA // 2, c["won"]))])


def beside(old, new):
    """Two copies for Ali, who may not have read it: the cover and one early page of each, then the pages only that one has."""
    c, parts = compare(old, new), []
    early = [p for p in c["same"][3:4] or c["same"][-1:]] or [(None, None)]
    for title, path, only, page in (("Yours", old, c["lost"], early[0][0]), ("The new one", new, c["won"], early[0][1])):
        with zipfile.ZipFile(path) as z:
            names, called = pages(z), label(z)
            show = [n for n in dict.fromkeys([names[0] if names else None, page, *only[:8]]) if n]
            parts.append((title, strip([(tile(z, n, 560), called[n] if n in only else "", n in only) for n in show], 560)))
    return stacked(parts)


def one(path, page):
    """A page, large: by the number it's named with, or else by its place in the comic; None when there's no such page."""
    with zipfile.ZipFile(path) as z:
        names, (number, _) = pages(z), numbered(z)
        name = next((n for n, (a, b) in number.items() if a <= page <= b), None) if number else dict(enumerate(names, 1)).get(page)
        if not name:
            return None
        im, _ = opened(z, name, (AREA, AREA))
        im.thumbnail((AREA, 2000))
        return im


def cover(path, high):
    """A comic's first page, or None."""
    with zipfile.ZipFile(path) as z:
        im = next((tile(z, n, high) for n in pages(z)[:1]), "")
    return None if isinstance(im, str) else im


def tint(im):
    """The colour one remembers a picture by, light enough to be seen on dark and on white; None for one in black and white."""
    best, out = 0, None
    for many, rgb in im.convert("RGB").resize((60, 90)).quantize(16).convert("RGB").getcolors(5400):
        h, s, v = colorsys.rgb_to_hsv(*(c / 255 for c in rgb))
        if s > 0.3 and v > 0.25 and s * v * many ** 0.5 > best:
            best, out = s * v * many ** 0.5, colorsys.hsv_to_rgb(h, s, max(v, 0.75))
    return out and int.from_bytes(round(c * 255) for c in out)


def rounded(size, by=12):
    """A mask with round corners."""
    w, h = size
    im = Image.new("L", (w * 4, h * 4), 0)
    ImageDraw.Draw(im).rounded_rectangle((0, 0, w * 4 - 1, h * 4 - 1), by * 4, fill=255)
    return im.resize(size, Image.Resampling.LANCZOS)


def soft(im, by, size):
    """A picture blurred, and as large as that."""
    return im.filter(ImageFilter.GaussianBlur(by)).resize(size, Image.Resampling.BICUBIC)


BANNER = 8  # covers on one banner, at most


def banner(covers, more=0, done=None):
    """Covers for a card, on a dim and blurred look of themselves: one or two large, up to four in a row, the rest in two. `more`: how
    many there are besides; `done`: how far it is, (39, 64), as a bar."""
    n, gap, edge = len(covers), 40 if len(covers) < 3 else 34, 46
    per, wide, foot = n if n < 5 else (n + 1) // 2, 900 if n < 3 else 1200, 92 if done else 0
    w = min(390, (wide - 2 * edge - gap * (per - 1)) // per)
    h = w * 3 // 2
    size = wide, h * -(-n // per) + gap * ((n - 1) // per) + 2 * edge + foot
    small, thick = Image.new("RGB", (n * 8, 12)), (size[0] // 8, size[1] // 8)
    for i, c in enumerate(covers):
        small.paste(c.resize((8, 12)), (i * 8, 0))
    out = Image.blend(ImageEnhance.Color(soft(small.resize(thick, Image.Resampling.BICUBIC), 14, size)).enhance(1.25), Image.new("RGB", size, "#101114"), 0.5)
    at = [((wide - k * w - (k - 1) * gap) // 2 + i % per * (w + gap), edge + i // per * (h + gap)) for i in range(n) for k in [min(per, n - i // per * per)]]
    shade = Image.new("L", (size[0] // 4, size[1] // 4), 0)
    for x, y in at:
        ImageDraw.Draw(shade).rounded_rectangle((x // 4, y // 4 + 3, (x + w) // 4, (y + h) // 4 + 4), 4, fill=190)
    out.paste("#000000", (0, 0), soft(shade, 5, size))
    for i, (c, xy) in enumerate(zip(covers, at)):
        c = ImageOps.fit(c, (w, h), Image.Resampling.LANCZOS, centering=(1 if c.width > c.height else 0.5, 0.5))  # of one that goes round the comic, the front
        if more and i == n - 1:
            c = ImageEnhance.Brightness(c).enhance(0.3)
            ImageDraw.Draw(c).text((w // 2, h // 2), f"+{more + 1}", fill=INK, font=ImageFont.load_default(w // 4), anchor="mm")
        out.paste(c, xy, rounded((w, h)))
    if done:
        draw, font, words = ImageDraw.Draw(out, "RGBA"), ImageFont.load_default(40), f"{done[0]} of {done[1]}"
        y, end = size[1] - foot + 8, wide - edge - int(font.getlength(words)) - 28
        draw.rounded_rectangle((edge, y, end, y + 18), 9, fill=(255, 255, 255, 60))
        draw.rounded_rectangle((edge, y, edge + max(18, (end - edge) * done[0] // done[1]), y + 18), 9, fill=f"#{tint(covers[0]) or 0xC9CDD4:06x}")
        draw.text((wide - edge, y + 9), words, fill=INK, font=font, anchor="rm")
    return out


def small(cover):
    """A cover for beside a card's words."""
    im = ImageOps.contain(cover, (320, 480))
    out = Image.new("RGB", im.size, "#242429")
    out.paste(im, (0, 0), rounded(im.size, 14))
    return out


def face(data, high):
    """A cover as it came, so many pixels high; or None when it won't open."""
    try:
        im = Image.open(io.BytesIO(data))
        im.draft("RGB", (high * 2, high * 2))
        return ImageOps.contain(im.convert("RGB"), (high * 3, high))
    except Exception:  # a broken one, or a format Pillow doesn't know
        return None


def faces(covers):
    """Covers on one picture, each with what it's called, the ones to choose from framed: [(its bytes, or a word, name, framed)]."""
    high = large(len(covers))
    return strip([(im if isinstance(im, str) else face(im, high) or "won't open", name, framed) for im, name, framed in covers], high)


def large(count):
    """How high so many covers can be: a few of them large."""
    return next((h for h in (760, 520) if count * (h * 2 // 3 + 8) <= 2048), 0) or fit(count, AREA)


def shelf(comics):
    """The covers of a series on one picture, each with its number, and a few of them large: [(file, number)]."""
    high = large(len(comics))
    return strip([(cover(p, high) or "won't open", n, False) for p, n in comics], high)
