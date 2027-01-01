# Books ordered in plain words, and a librarian for them

Ali, 2027-01-01: "plan a similar agent for books, like we have for comics", written "so it can be worked on
in a fresh agent session". He reads in BookOrbit since that day (`stacks/dmz/bookorbit`). This plan lets it
fetch books, and gives them the librarian comics and manga have: he says what he wants in `#books`, and
minutes later it's on his shelf, checked, with the right series, number and cover.

**To start on it:** read `stacks/dmz/bookorbit/README.md`, `stacks/dmz/comics-agent/README.md` and ADR-0027.
What holds there (Ali's word, what wakes the agent, how it speaks) holds here and isn't repeated. The
ordering was rehearsed from end to end on 2027-01-01; that test is on the branch `books/rehearsal`, and
step 1 takes it in.

## What Ali decided (2027-01-01)

| | |
|---|---|
| Where his books are | side by side: today's 111 stay in Calibre, new ones go into a library of BookOrbit's own |
| Who he talks to | one librarian, two channels: the agent of `#comics` also answers in a new `#books`, and knows all he reads |
| Where he reads | BookOrbit's app on the iPhone and iPad, the computer, a Kindle |
| The next in a series | fetched as he nears the end of the one before |
| A new book in a series he's in, or by an author he follows | fetched from the day it's out, and shown to him |
| One that can't be found | he's told once, and it rests until he asks again |
| Audiobooks | when he asks for one |
| Covers | a matching set for each series, sharp, chosen by looking; Calibre's stay unless he asks |
| When he finishes a book | "how was it?", with one pick for what's next; he may leave it unanswered |
| Sundays | the week in one post in `#books`, if there's something to say |
| "Who is this again?" | in `#books`, from the pages he has read; and in BookOrbit's iPhone app, on an AI account he pays by use |
| Textbooks | left alone |
| Other readers | none |
| First orders | all 111 again, to compare; the rest of *Percy Jackson*; the rest of Stephen Fry's Greek myths; a real copy of *Eat That Frog!* |
| Books sent to the Kindle | later: #322 |

## What's there

- **The books:** 105 EPUBs and 6 PDFs, in English. A program read every EPUB through: none is damaged, but
  *Eat That Frog!* is photographs of its pages, one file holds six novels, and some numbers in Calibre are
  wrong.
- **BookOrbit 3.14.0 orders by itself:** it searches Newznab indexers, hands the best post to SABnzbd, checks
  that what came is the book asked for, and files it. Its website names only NZBGet; SABnzbd works too.
- **The librarian:** Codex on Ali's ChatGPT plan through OpenAB, and `comics-tools`, which holds the keys and
  the rules. Manga joined it the same way.
- **Room on docker-dmz:** 5 GB of memory, 93 GB on `/opt/appdata`, 11 GB on `/` (where downloads go), and 2
  of Docker's 31 networks: step 1 takes one, and the test needs one while it runs there.

## The design

BookOrbit fetches, rules keep watch, the librarian judges and talks.

| Part | What it does | Where |
|---|---|---|
| The shelf | searches, fetches, files; keeps his place, what he finished and how he rated it | BookOrbit |
| The rules | is what came whole? what's next in the series, what's out today, what must the agent see? They hold the keys | `comics-tools`, a books file beside its `eyes.py` |
| The librarian | talks, settles which book, finds what the rules don't, looks at covers | `comics-agent`, a `books` skill beside `comics` |

The stack keeps its name: its folders, its login and its networks hang on it.

### From his words to the shelf

1. **Which book?** The book sites (through BookOrbit: Goodreads, Amazon, Open Library, iTunes) give its
   title, author, series, number and year. He's asked only when two would fit: an abridged edition, another
   translation.
2. **Is it here?** Both libraries are asked first: an order alone doesn't notice. A collection counts for
   every book in it.
3. **The order:** BookOrbit searches NZBGeek and altHUB, takes the best post above the floor, and files the
   book as `Author/Series/02. Title (Year)`. When a post fails, it takes the next, three at most.
4. **Nothing found:** `comics-tools` looks again by the title alone, as many posts leave the author out, then
   by series and number. One sound post is taken; of several, the librarian picks. Only then is he told.
5. **Is it whole?** (below) If not, it goes, and the next post is tried.
6. **Its place and its face:** the number from the series' list, and a cover that matches the others.
7. **The card** in `#books`: its cover, what it is, its link (`https://bookorbit.aliammar.net/book/<id>`).

### Is it the right book, and whole?

BookOrbit holds what doesn't match its title and author. It asks the book sites too, so now and then it holds
a right book because they only know another of that name: the librarian reads its first page and lets it in, or
not. Then `comics-tools` opens each new EPUB once:

- every part its reading order names is in the file. A missing cover page, or a listed picture that no page
  uses, is no damage (four of the 105);
- it has the words its page count calls for. Photographed pages and samples fall far short: *Eat That Frog!*
  has 2,064, the shortest real book here about 10,000;
- its text is in the language asked for, whatever the file says;
- it isn't copy-protected (`META-INF/encryption.xml`, for more than fonts).

An audiobook has all its parts, and lasts about as long as the book sites say.

### What it does alone

| | Alone | Asks |
|---|---|---|
| A book he asked for | all of it, to the card | which one, when two would fit |
| The next in a series | when he's three quarters through the one before, or says so | |
| A new one in a series he's in, or by an author he follows | from its release day, daily for two weeks | |
| A copy that isn't whole | another in its place; his rating and his place stay | |
| Series, numbers, titles | put right in BookOrbit; Calibre is never written to | |
| Covers of new books | chosen, and matched within a series | for the 111 in Calibre |
| Something new to read | one pick after he finishes a book, never fetched unasked | |
| Taking a book out | | always; the file is kept 30 days, and "put it back" works |
| Only a PDF or a MOBI to be had; another edition in place of his | | always |

### What wakes it

Nothing new, no model. Once an hour `comics-tools` asks BookOrbit for both libraries (one call each: every
book's place, status and rating) and looks after its orders. It wakes the agent in the back room there is now,
and its limits stay as they are, comics and books together (08:00 to 23:00, at most every three hours, eight a
day; what he's waiting for, at once):

- an order that found nothing, or was held;
- a book he finished: the note, that day;
- a series it has no list of, once he starts it: the agent looks the list up on the web, and it's kept;
- covers to choose;
- once a month, the new books of the series he's in and the authors he follows, all in one look at the web: no
  source gives this by rule (BookOrbit's own list of coming books is audiobooks alone). Each comes with its
  release day, and from that day the rules order it;
- Sundays at 11:00, when something came, was finished or is due.

On a Kindle his place reaches nobody: he says where he is, and it's marked in his account.

## Talking to it

An order:
- **Ali:** can you get the rest of percy jackson
- **It:** Getting books 2 to 5. There are also later ones, with Percy applying to college: The Chalice of the
  Gods and Wrath of the Triple Goddess. Want those too?
- **It,** some minutes later: Books 2 to 5 are on your shelf, with covers that match the first. *(the four)*

Nearing the end:
- **It:** You're near the end of Heroes, so Troy is on your shelf. *(its cover)*

Finished:
- **It:** That was Troy. How was it? If you want to stay in Greece: Circe by Madeline Miller, told by the
  witch Odysseus runs into. Shall I get it?
- **Ali:** loved it. and yes

From the Kindle:
- **Ali:** finished odyssey on the kindle last night, 4 stars
- **It:** Marked as read, four stars.

Who was that:
- **Ali:** who's ganymede again
- **It:** The Trojan prince Zeus carried off to pour the gods' wine. You met him in chapter 3. *(nothing from
  beyond his place)*

Not to be had:
- **It:** I can't find a proper copy of it: one is in German, the other stops halfway. I'll leave it there.
  Say the word and I'll look again.

### Eyes, ears and hands

Verbs of `comics-tools`, as for comics; a call it doesn't know is refused.

| | Verb | What it's for |
|---|---|---|
| **Eyes** | `GET /books/shelf` | both libraries: each book, its series and number, where he is in it, when he finished, his rating |
| | `GET /books/find` | what the book sites know of a title |
| | `GET /books/posts` | what the indexers have, scored, with the reasons; under any name it tries |
| | `GET /books/look` | one book: its first page, its contents, what the check said |
| | `GET /books/covers` | the covers to be had, numbered on one picture, beside the series' others |
| | `GET /books/upto` | passages that name someone, from the text before his place and no further |
| | `GET /books/jobs` | what's on its way, and how it stands |
| **Ears** | `/desk`, `/answer`, `/rulings`, as they are | his words, replies and reactions in `#books`; a photo ("what's this? get it"); a book file he drops in |
| **Hands** | `POST /books/get` | one book or several: steps 2 to 7 above, while the agent talks on |
| | `POST /books/grab` | a post it picked itself |
| | `POST /books/held` | a held book let in, or turned away |
| | `POST /books/fix`, `/books/cover` | a series, number or title put right; a cover |
| | `POST /books/read` | read or not, where he is, his rating: on his word, in his account |
| | `POST /books/series`, `/books/follow` | a series' list as it was looked up; an author or a series followed, or no longer |
| | `POST /books/trash`, `/books/undo` | out, and back: on his word |

What it reads goes to OpenAI, as the chat does, so ADR-0027's rule holds: nothing from inside a title rated
18+.

## BookOrbit's API, as rehearsed

All under `/api/v1`; the test's `order.py` makes most of these calls.

- **The key** is Ali's, made under his account, so his place and his ratings are his own. BookOrbit holds it
  to the permissions it was given, though he's an administrator. (The agent's own login, `hosts/ops/README.md`,
  is for the settings; it takes five logins a minute.)
- **An order:** `POST /book-requests` `{mediaKind: "ebook", title, authors, language: "en", preferredFormats:
  ["epub"]}`, then `GET /book-requests/<id>` until its `status` is `available` (with `matchedBookId`),
  `needs_review` (held, why in `statusReason`), `failed`, or `approved` with a `statusReason`: nothing was
  good enough. Whether there was nothing at all, only a search by hand tells.
- **By hand:** `POST /admin/book-requests/<id>/releases/search` `{title, authors: []}` gives each post's score
  and reasons; `…/grab` `{indexerId, releaseGuid}`; a held one: `…/review`, `…/force-file`,
  `…/discard-import`.
- **Is it here:** `POST /book-requests/availability` `{items: [{title, author, mediaKind}]}` →
  `ownedBookId`.
- **Scores:** a Usenet post gets 83 at most (61 for its name, 12 for EPUB, 10 for its size), one with the
  series in brackets about 62. The default floor, 80, turns down most ordinary names; the lowest allowed is 50.
- **It searches** "title author", and the title alone only if that gave nothing at all: a German post that
  names the author hides an English one that doesn't.
- **SABnzbd:** each category's folder is mapped to itself; reading it is enough, as BookOrbit copies.
  "Remove completed downloads" stays off: it can't remove a download of one file.
- **His place:** `POST /libraries/<id>/books` `{pagination}` lists every book with its place, status and
  rating; `GET /books/files/<file>/progress` gives `percentage` and `cfi`. `epubcfi(/6/10!…` is the fifth part
  of the `spine` in `GET /epub/<book>/info`; `GET /epub/<book>/file/<part>` is that part's text.
- **The book sites:** `GET /metadata-fetch/stream?title=&author=&mediaKind=ebook`, 9 to 14 seconds. Goodreads
  gives a series and the number in it; nobody gives the whole series.
- **Covers:** `GET /books/cover/search?title=&author=`: 25 in a second, with their sizes, up to 1000×1500.
  `POST /books/<id>/cover/from-url` `{url}` sets one (not tried).
- **A number put right** (`PATCH /books/<id>/metadata` `{seriesIndex: "2"}`) holds when Calibre's library is
  read again, and Calibre's own stays.
- **A better copy:** `POST /books/<id>/files`, then `DELETE /books/files/<old>`. His rating and status stay;
  his place belongs to the old file, so it's read first and set again by percentage.
- **A file of his:** `POST /libraries/<id>/upload` files it under the title inside it.

## Steps, a PR each

1. **BookOrbit can order.** Start from
   `git checkout origin/books/rehearsal -- stacks/dmz/bookorbit/test`.
   - `stacks/dmz/bookorbit`: its own books, `/opt/appdata/bookorbit/books` → `/books/own`, with `ebooks` and
     `audiobooks` in it; SABnzbd's two new folders, `/var/cache/sabnzbd/books` and `…/audiobooks`, read-only
     at `/downloads/…`, SABnzbd's own paths; the network `door-sabnzbd`. Its Postgres's healthcheck asks
     `-h 127.0.0.1`: an empty database once counted as ready too early.
   - `stacks/dmz/clu`: SABnzbd joins `door-sabnzbd`. BookOrbit stays off CLU's network, where CLU has no login.
   - `hosts/docker-dmz`: that network, and the folders: BookOrbit's 1000:1000; SABnzbd's 99:100, emptied of
     what's older than 14 days. The agent makes them by hand before the merge (`runbooks/new-stack.md`).
   - A workflow beside `.github/workflows/clu-patches.yml` runs the test (`run.sh --local`, a minute, no
     internet) when the stack changes, so a BookOrbit update is tried before it merges.
   - **The record, ADR-0029:** BookOrbit orders, and the comics librarian is the books' too (it adds to
     ADR-0027 and ADR-0028). Ruled out: Bindery, Bookshelf and LazyLibrarian, which follow authors and order, as
     a second library app beside BookOrbit; Shelfmark, which only searches and fetches; Calibre-Web Automated,
     which takes in what it's given; Readarr, retired; `bookorbit-mcp`, which would put the key in the agent's
     hands and can't pick a post or let in a held book; an agent for books alone, which wouldn't know his comics
     and needs a login of its own.
   - After the merge, the agent: SABnzbd's categories `books` and `audiobooks`, and its history kept no longer
     than their folders (`stacks/dmz/clu/README.md` → Setup). In BookOrbit: today's library, *Books*, becomes
     *Calibre*, and the new one, with its two folders, is *Books*; NZBGeek and altHUB, each with a stand-in for
     its key, as BookOrbit takes no source without one; SABnzbd; the rules as in the test (the floor at 60 until
     step 2 sets it).
   - **Ali:** the two keys, in BookOrbit → Settings → Server → Requests → Sources: the pencil beside each, its
     *API key*, *Save*. *Test connection* passes with any key, so the agent tries them with a search.
   - **Done when** *Heroes* has come through it and opens in his app.
2. **The 111 again, to compare.** No PR: its numbers go into the next one.
   - Into a library *Trial* (`/books/own/trial`), by the agent's own login. Twenty first, and a look; then the
     rest, spread out: CLU and the household's AIOStreams use the same two accounts, whose daily limits nobody
     has looked up. Meanwhile he sees these books twice, or hides the library (Settings → You → Library
     Visibility).
   - For each, beside Calibre's copy: found, alone or by hand; its score; the same text; whole; the cover; the
     series and number. Then the floor is set.
   - The check above is tried on the 105, and on ten copies spoiled on purpose: cut short, the first tenth
     alone, another book under its name, another language.
   - **The report** is a file for Ali, in chat: the repo is public, so only its numbers go into the README.
   - *Eat That Frog!*, once its new copy is good, comes out of Calibre, through Calibre. Its old folder is kept
     30 days.
   - **Done when** Ali has seen the report. The trial library then goes, on his word.
3. **The librarian in `#books`.** Two PRs at most: first what comics and books share moves out of
   `comics_tools.py`, its tests unchanged; then the books: the verbs, the check (`whole.py`, in the test's
   folder, is its beginning), the skill, the channel.
   - **Ali, before it:** the channel `#books`, a thread in it for the desk, and that thread's link, in chat. In
     BookOrbit → Settings → You → API Keys → *Create key*: name `librarian`, expires *Never*, access *Read and
     write*, all libraries, not *Administrator access*, and under *Extra permissions* Download books, Upload
     books, Edit metadata, Delete books, Request books, Manage book requests, Auto-approve requests, Download
     books directly. It goes into `stacks/dmz/comics-agent/tools.sops.env` as `BOOKORBIT_API_KEY`; the PR has
     the commands.
   - OpenAB: the channel allowed, its desk marked as `#comics`' is, `max_sessions = 3` (two desks, one back
     room).
   - How the two skills speak, and Ali's word, move into `agent/AGENTS.md`, so they're written once.
   - Tests: the verbs against the test of step 1, Ali's word as in `desk.py`. Then the arena: the comics tests
     as they are, and one in `#books`. The agent starts it and stops it.
   - **Done when** Ali has asked for the rest of *Percy Jackson* and of the Greek myths in his own words, and
     they're on his shelf, each with its card.
4. **What it does by itself:** the next in a series, new books, the note when he finishes one, covers, wrong
   numbers, Sundays.
   - **Done when** each has happened once for real, and a week in which he read nothing cost no model turn.
5. **"Who is this again?" in the app.** No PR: a line in the README with step 6.
   - **Ali:** an account with an AI provider that's paid by use (a ChatGPT or Claude subscription doesn't count
     here), with a spending limit. In BookOrbit → Settings → Server → AI: the provider and its key, a model in
     the slot *Fast*, a monthly limit, and the feature *Reading help*. It sends only passages from before his
     place, and stops at a dollar a month unless he raises that. *Story guides* stays off: it sends whole
     books.
   - **Done when** it answers on his iPhone (iOS 26 or later).
6. **Close,** after two weeks: what it took of the ChatGPT plan, what it asked and needn't have; the READMEs;
   this plan and the branch `books/rehearsal` deleted.

Comics' own last step (`docs/plans/librarian.md`, step 8, about 10 January) touches the same stack: the later
of the two starts from the other's merge.

## What could go wrong

- **BookOrbit is young:** begun in May 2026, a release every week or two, most of it one developer's. Its image
  stays pinned, an update passes the test first, and the books are plain files in plain folders. What would be
  lost with it is his places and ratings.
- **Real posts are named worse than the made-up ones.** That's what step 2 measures, before anything
  depends on it.
- **SABnzbd says "Completed" a moment before it says where** (BookOrbit's issue 2884, open): that attempt
  fails. The next post is tried, and the same one can be grabbed again.
- **For whoever builds it:** new code runs against the test, never inside the live containers or with Ali's
  keys. A container started by hand on docker-dmz needs `--label com.docker.compose.project=ct-test`, or
  doco-cd takes it for a live stack's. His list of books stays out of the repo.
