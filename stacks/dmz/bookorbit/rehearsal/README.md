# What the librarian for books starts from

From step 2 of `docs/plans/books.md`, kept on this branch until step 3 takes it into `comics-tools`. It ran against the
live BookOrbit in January 2027, over 106 books ordered again.

| | |
|---|---|
| `choose.py` | which of the posts are the book ordered, by their names alone, best first |
| `names.py` | its test: made-up posts, each of a kind that was met for real |
| `epub_look.py` | what's in an EPUB: its parts, its words, what's missing |
| `inside.py` | the check: whole, in English, as long as it should be, the book ordered |
| `get.py` | one book from the order to the shelf, with both |

What they did is in the plan, under *Which post* and *Is it the right book, and whole?*

Not done yet:
- `choose.py` can't know a book's other name (Britain and America differ), or who really wrote it. The librarian can.
- `inside.py` often misses another book by the same author under this one's name, and a text cut so cleanly that its
  contents page is cut too. The librarian reads the first page and the contents.
- Audiobooks: neither was tried on one.
- The rules for PDFs: none is opened.
