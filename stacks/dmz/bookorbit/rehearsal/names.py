"""Does choose.py tell a book's own posts from those of look-alikes? Made-up posts, each of a kind that was met for real.   names.py"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from choose import choose, judge  # noqa: E402

WELLS, SERIES = "H. G. Wells", "Scientific Romances"
OK = [  # (the post, the title ordered, its author, the series it's in)
    ("H. G. Wells - The Sleeper Awakes (epub)", "The Sleeper Awakes", WELLS, ""),
    ("H G Wells - [Scientific Romances 05] - The Sleeper Awakes (retail) (epub)", "The Sleeper Awakes", WELLS, SERIES),
    ("Wells, H G - Scientific Romances 05 The Sleeper Awakes - tr David French (v5.0) (epub, mobi)", "The Sleeper Awakes", WELLS, SERIES),
    ("H.G.Wells.-.Scientific.Romances.and.the.Sleeper.Awakes.2012.Retail.EPUB.eBook-GROUP", "The Sleeper Awakes", WELLS, SERIES),
    ("Herbert.George.Wells.Sleeper.Awakes.2014.RETAiL.ePUB.eBOOK-GROUP", "The Sleeper Awakes", "Herbert George Wells", ""),
    ("H.G.Wells-Tono-Bungay.azw3.epub.mobi", "Tono-Bungay", WELLS, ""),
    ("H.G.Wells-The.Sleeper.Awakes", "The Sleeper Awakes", WELLS, ""),
    ("Sleeper Awakes (Scientific Romances) - H. G. Wells", "The Sleeper Awakes", WELLS, SERIES),
    ("H G Wells - Kipps- The Story of a Simple Soul (epub)", "Kipps", WELLS, ""),
    ("H G Wells - Men, Women, And Martians, The Story Of A Simple Soul (epub)", "Men, Women, and Martians", WELLS, ""),
    ("H G Wells - The Art of Not Giving a F ck (epub)", "The Art of Not Giving a F*ck", WELLS, ""),
]
NO = [
    ("H G Wells - The Sleeper Awakes Revisited (retail) (epub)", "The Sleeper Awakes", WELLS, ""),
    ("H G Wells - The Making of the Sleeper Awakes (epub)", "The Sleeper Awakes", WELLS, ""),
    ("H G Wells - More Kipps (epub)", "Kipps", WELLS, ""),
    ("H G Wells - The History of Kipps John D Smith (retail) (epub)", "Kipps", WELLS, ""),
    ("Wells, H G - Kipps 02 - Ann Veronica", "Kipps", WELLS, "Kipps"),  # the series is named after its first book
    ("H G Wells - Kipps 02 Ann Veronica (v5.0) (epub, mobi)", "Kipps", WELLS, ""),
    ("H G Wells - [Scientific Romances 04-05] - A Modern Sleeper (Kipps & The Sleeper Awakes reordered) (epub)", "The Sleeper Awakes", WELLS, SERIES),
    ("H G Wells - Ann Veronica and Kipps (epub)", "Kipps", WELLS, ""),
    ("H G Wells - Kipps Chapter 5 1st edition variant (epub)", "Kipps", WELLS, ""),
    ("H G Wells - Kipps (German) (epub)", "Kipps", WELLS, ""),
    ("H G Wells - Kipps (pdf)", "Kipps", WELLS, ""),
    ("A Joosr Guide to... Kipps by H G Wells (epub)", "Kipps", WELLS, ""),
    ("Ann Smith - Kipps (epub)", "Kipps", WELLS, ""),
    ("Ann Smith - The Ministry of Kipps- A Biography of Wells&#039;s Kipps (retail) (epub)", "Kipps", WELLS, ""),
    ("Carolyn Wells - Kipps (epub)", "Kipps", WELLS, ""),
]
post = lambda name: {"title": name, "sizeBytes": 2e6}
wrong = [n for n, t, a, s in OK if isinstance(judge(post(n), t, a, s), str)] + [n for n, t, a, s in NO if not isinstance(judge(post(n), t, a, s), str)]
order = ["H G Wells - Kipps (retail) (epub)", "H G Wells - Kipps (epub)", "H G Wells - Kipps", "H G Wells - Kipps (fan translation) (epub)"]
best = [p["title"] for p in choose([post(n) for n in reversed(order)], "Kipps", WELLS)[0]]
if best != order: wrong.append(f"in the order {best}")
print(f"{len(OK) + len(NO) + 1} tried, {len(wrong)} wrong", *wrong, sep="\n  ")
sys.exit(bool(wrong))
