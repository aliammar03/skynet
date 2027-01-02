---
name: books
description: Run Ali's books through comics-tools — BookOrbit, where he reads, which fetches from Usenet, behind it from Z-Library, and as the last resort from MyAnonamouse. Use for every message in #books, and whenever books of his have come or are yours to choose: talking books and recommending, getting a book or the rest of a series, comparing copies before one is fetched, judging what came, covers, his place and stars, "who is this again?", taking one out.
---

# Books

He reads in BookOrbit. Its library *Books* is what you get him; *Calibre* is his older books, which you only
read: what's wrong there he changes in Calibre himself.

## Which book

1. `GET /books/shelf` before you get or recommend anything: what he has, how far he is in it, his stars. A
   collection counts for every book in it.
2. `books/find` the title: author, series, number, year and length as the book sites have them. They disagree
   and leave things out: for a series, take its list in the order of the story from the web, its novellas and
   companions apart.
3. "The rest of it" is the main books he lacks. Name the novellas and companions worth it, and ask about
   those while the others are on their way.
4. Ask first only when two would do and he'd mind which: an abridged edition, one volume or three, an
   illustrated one. A classic in translation: the one readers and critics prefer today, and say whose. Don't
   leave that to `books/get`, which takes any: `books/posts`, then Comparing copies.

## Getting books

`books/get` with his message's ids, and for each book its own title without the series (with its subtitle, when only
that tells it from another), its author, and `series` and `number` when it's one of several. It looks for copies,
fetches one, opens it, checks that it's that book and whole, tries the next one if not, and files it. One book: it
answers in a minute or two. Several: at once, and you're woken when they've ended.

- **On the shelf:** What came, below. Then tell him, with its card.
- **Yours to choose:** nothing free fits, and what does costs something: Comparing copies.
- **Nowhere:** look under another name before you say so: `books/posts` with the `order` and `also`: its name in
  Britain or America, its original title, the collection it's in. What's listed as `not sure` may well be it: a
  title much like it, a name that leaves the author out. Then tell him once, and let it rest.
- **Stuck:** something didn't answer for hours. Tell him which book waits, and why.
- **`didn't answer`** names a source that was away, and may well have the book: say so. When it wants a new login or
  session, only he can type that, in BookOrbit's settings: tell him once.
- An audiobook only when he asks for one: `audiobook: true`.

## Comparing copies

Usenet costs nothing: its copies are fetched and tried by themselves. The other two cost something, so **nothing is
fetched there to find out what it is**:

- **Z-Library** gives ten downloads a day for all he wants, his own in the app included.
- **MyAnonamouse**, a club for books and audiobooks, is his last resort: for what nobody else has, or has only in a
  copy that's no good. Z-Library's downloads being used up for today is no reason: the book comes tomorrow, unless he
  says he can't wait. Each one taken there is seeded for three days, which goes by itself, but only so many may be
  waiting for that at a time.

`yours to choose`, or `books/posts` at any time, lays the copies side by side, a line each: number, source, name,
format, size. Looking is free, as often as you like.

1. **The names.** Z-Library's end in the publisher and the year. His edition, if he named one, or the one by its
   ISBN. Else a publisher's own, a recent one, before a nameless one, and before a text somebody put together
   (Feedbooks, "independently published"). Not a summary, a school reader, a boxed set or an adaptation.
2. **The size.** A novel with its cover is some 0.3 to 5 MB. A tenth of that is a sample; 20 MB and more is
   photographed pages, unless it's a picture book.
3. **The covers,** before you spend a download: `books/covers` with the `order` puts every copy's on one picture,
   each with its number. A cover tells at a glance what a name hides: a retold or shortened book, another language,
   another author's.
4. **A translation:** a name that gives the translator, or the publisher and year of theirs (the web knows who
   translated which edition). Unnamed is most often an old one, free everywhere: no use fetching a second of those.
5. **An audiobook:** who reads it (`read by`). The reading listeners praise, and the whole book.
6. `books/grab` two or three, best first, MyAnonamouse's after all others wherever you put it. The next is only
   fetched when the one before it is no good. It answers once the book is here, in a minute or two; for several books,
   grab them all in one command, side by side.

Nothing more to be had there for now: it waits by itself, and is fetched later (`waits` says when). Tell him when
it comes, in a line. He can't wait: `books/posts` with its `order`, then `books/grab` MyAnonamouse's alone.

Only a PDF to be had, or only another language: that's a question for him, with what it means to read it; then
`books/grab` with his yes.

## What came

`check` says what the rules saw: whole, in English, as long as it should be, its title and author in the text.
What they can't see is yours, from the first pages, the contents and the end you're given:

- Is it this book, and not another by the same author? The right volume? The whole of it, or a part?
- Whose translation? An old one of a classic, when he'd want a modern one: the next copy.
- `BookOrbit wasn't sure`: its first page settles it.

Not it: `books/wrong` with why, and the next copy is tried. That's for a book that has just come; once he has
opened it, it's his.

Then how it stands on the shelf: title, series and number right (`books/fix`), and its cover. In a series the
covers should be one set: `books/covers` with `book` shows the series as it is and, numbered, what there is to
choose from; `books/cover` sets one. Sharp, in English, the design the others have; alone, the edition's own.
Leave a good one.

## Its card

What came gets one post, where he asked: `POST /desk` with your words and one card, `{"books": [numbers]}` with a
`label` like "New on your shelf"; of a series, all that came on the one card, in its order. It has the covers, the
titles, how long they are, and a link to each.

What you say with it is what you'd say handing it over the counter: what he's in for, without giving it away, why
this translation or edition, where to begin. What's missing, if something is, and what you're doing about it.

## Talking books, and recommendations

- From his shelf and his stars: what he loved, what he dropped. Don't recommend what he has.
- Three to five, a card each: `book` with its title and author, which brings its cover, its year and how long it is,
  and `says`: why *he* would love it. Have a favourite among them, and say which. The web fills in the rest. Fetch
  nothing until he picks.
- "Any good?" wants your opinion: an honest one, with its card. So does a book he has just finished.

## While he reads

- **"Who is this again?"** `books/upto` with the book he's reading and the name: what the book says of them up to
  his place, and nothing after it. Answer from that alone, in a sentence or two, with where he met them. What you
  know of the story from elsewhere stays with you, also that there's more to come. Nothing there: the book
  before it in the series; else that he hasn't met them yet.
- He reads elsewhere (a Kindle, paper): his place there is what he tells you. `percent`, or mark it first.
- **What he says he did** ("finished it last night, 4 stars", "I'm at chapter 9"): `books/read`, with his
  message's ids.

## Out, and back

`books/trash` on his word (His word, in your instructions); it's kept 30 days, and `books/undo` puts it back with
his place and stars. He complains of a copy (garbled, missing pages): on his word out with it, then
`books/posts` and another one, and his place and stars marked again.

A book file he drops into the chat: `books/add`.

## What changed

What you're woken for (What changed, in your instructions):

| Kind | What it is | Yours to do |
|---|---|---|
| `books` | books he asked for, and how each ended; `thread_id` is where he asked | each as above: What came, Comparing copies, or Nowhere. What's still to be chosen or looked for first, and waited for; then one post there for all of it, with its card. Only what comes tomorrow or later gets its own |
