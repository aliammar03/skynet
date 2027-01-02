# bookorbit

- **Purpose:** Ali's books, to read in the browser and in BookOrbit's iPhone and iPad app, each
  opening where the other left off; and where new ones are ordered: it finds a book on Usenet, has
  SABnzbd fetch it, and puts it on the shelf (ADR-0029). What Usenet doesn't have, it gets from
  Z-Library (ADR-0030). Ali orders in `#books`, in plain words: the librarian chooses the copy, looks into
  what came, and tells him (`stacks/dmz/comics-agent/README.md` → A book comes in). The app's own *Requests*
  work too, by the rules below.
- **URL:** https://bookorbit.aliammar.net (caddy-apps → `bookorbit:3000` on `edge`), not public (no
  tunnel line).
- **Auth mode:** own (BookOrbit's accounts; nobody can sign up). The first visit makes the
  administrator and asks for the setup token:
  `ssh aliammar@10.10.100.10 sudo docker exec bookorbit printenv SETUP_BOOTSTRAP_TOKEN`.
  The agent has an administrator account of its own, `skynet` (ADR-0028), which Ali makes
  (`hosts/ops/README.md`).
- **Network:** `edge`; `backend`, with its Postgres; and `door-sabnzbd` (internal, from
  `hosts/docker-dmz`), with SABnzbd alone.
- **Libraries:** two, side by side. The agent makes them through the API, as BookOrbit takes none
  from git, with the defaults but for:
  - *Calibre*, the folder `/books/calibre`: Calibre's library (`stacks/dmz/calibre`), read only. Its
    books are added and edited in Calibre, and BookOrbit follows:
    - Metadata → "Book details come from": `metadata.opf file` first. That file is Calibre's record
      of a book; the tags inside the book file often have a messy title and no series. It has to be
      so when the library is made: a later change doesn't reread the books already in;
    - Automation: "Watch folders" on, which brings a new book in within seconds, and a scan every
      hour, which brings what was edited in Calibre;
    - File updates: "Read-only library" on.
  - *Books*, the folders `/books/own/ebooks` and `/books/own/audiobooks`: what BookOrbit fetched, each
    book in `<author>/<series>/<number>. <title> (<year>)/`. "Watch folders" on.
- **Ordering:** an order (the app's *Requests*, or the API) is searched for, its best release goes to
  SABnzbd, and what came is checked against the order and filed in *Books*. All of it is under
  Settings → Server → Requests, and the agent sets it through the API, but for the sources' logins:
  - *Sources*: NZBGeek (`https://api.nzbgeek.info`) and altHUB (`https://api.althub.co.za`), Newznab
    both. Ali types their API keys. And for ebooks Z-Library (`https://z-lib.sk`, its *Languages*
    `english`), which BookOrbit downloads from itself. It comes as a plugin,
    [bookorbit-zlib-plugin](https://github.com/thetoadsage/bookorbit-zlib-plugin): the `index.mjs` of
    its latest release, its automatic updates on, and *Enhanced release titles*, which puts a copy's
    publisher and year into its name: what tells sixty copies of one book apart. Ali types his account's
    e-mail and, in the field *API key*, its password.
  - *Download clients*: SABnzbd, `http://sabnzbd:8080` with its API key, its categories `books` and
    `audiobooks` (`stacks/dmz/clu/README.md` → Setup). Each one's folder is mounted here under
    SABnzbd's own path, and mapped to itself, as BookOrbit wants a mapping. "Remove completed
    downloads" is off: the mounts are read only, and the host empties the folders after 14 days.
  - *Automation*, as it ships but for: "Download the best release automatically" on, from a score of
    50, the lowest there is (80, the default, turns down most ordinary names); "Import formats"
    *Preferred only* (an EPUB with a MOBI beside it: the EPUB alone); *Books*' two folders as the
    default destinations; and two tiers for ebooks, *Usenet* (the two indexers), then *Backup* (any
    other source), each for a release that says it's an EPUB. One of the second is taken only when the
    first has none that scores enough, and one that fits neither only by hand: of eleven it took that
    didn't say what they are, four were the book wanted. As it ships, a release that fails gives way to
    the next, three in all, and what doesn't match the title and author asked for waits in the Library
    Dock.
- **What it finds** (January 2027: 106 books Ali has, ordered again, without Z-Library): 89 came as an
  EPUB, about 70 of them by itself, the rest with someone choosing by the names or letting in what it
  held. 2 are there only as a PDF, 1 only in an older edition, and 14 not at all. Of the 89, 58 are word
    for word what he has, and 24 another edition of it. It doesn't look inside: a damaged file whose title
    can be read goes on the shelf like any other (the librarian does look). Z-Library lists an EPUB of 14 of
    the 17 that Usenet has none of.
- **The librarian's key** is Ali's, made under his account, so his place and his stars are his own, and held
  to the permissions it was given (`stacks/dmz/comics-agent/README.md` → Secrets).
- **Test:** `test/run.sh`, from ops, a minute: the pinned images beside two pretend indexers, one in each
  tier, a pretend SABnzbd, and a pretend source that gives its files itself and two downloads a day, with no
  way out, set up as above. Two tests run against them at once. `test/order.py` orders old, free books whose
  text is made up, as the app does: one named as it should be, another book under the name asked for, one
  cut short, one found only by its title, one that doesn't say what it is, one that only the backup has, an
  audiobook. The librarian's own (`stacks/dmz/comics-agent/test/books.py`) tries every verb it has. CI runs
  both whenever this folder or the librarian's tools change, so an update is tried before it merges. The
  plugin isn't in it.
- **Data:** `/opt/appdata/bookorbit` (backup class: data):
  - `books` → `/books/own` (owner 1000; `hosts/docker-dmz` makes it): the library *Books*, whose files
    are nowhere else;
  - `data` → `/data` (owner 1000; the image fixes it): covers, the plugin, and what BookOrbit makes
    itself;
  - `postgres` → `bookorbit-postgres` (owner 999; the image fixes it): accounts, settings, orders,
    reading progress and what it read about each book;
  - outside it, read only: Calibre's library, and SABnzbd's `/var/cache/sabnzbd/books` and
    `/var/cache/sabnzbd/audiobooks`, which aren't backed up.
- **Secrets:** `secret.sops.env`, agent-generated: `POSTGRES_PASSWORD` (both containers read it),
  `JWT_SECRET` (signs logins), `SETUP_BOOTSTRAP_TOKEN` (the first visit), and `EMAIL_ENCRYPTION_KEY`,
  `BOOK_REQUEST_ENCRYPTION_KEY` and `AI_ENCRYPTION_KEY`, which encrypt the credentials typed into its
  settings for a mail server, a book indexer or an AI provider: keep them, or those are lost. In its
  database, so encrypted: the two indexers' keys and Z-Library's password (Ali's; its e-mail is there in
  the clear), and SABnzbd's API key (the agent copies it in).
- **Upstream:** [BookOrbit](https://bookorbit.app) ·
  [bookorbit/bookorbit](https://github.com/bookorbit/bookorbit)

**Gotchas**
- BookOrbit migrates its database on upgrade, one way: going back needs a copy from before.
- Its Postgres stays on `-pg18-trixie`, which Renovate reads as part of the tag and keeps to: a new
  major can't open the old data directory, and a new Debian can sort text differently, which leaves
  indexes wrong until they are rebuilt (upstream's `docs/POSTGRES_COLLATION.md`).
- A book taken out of Calibre stays listed here, marked missing, until it is deleted here too.
- A library's "How files become books" can't be changed later; "Folder as Book", the default, is
  Calibre's layout (a folder per book, with its formats, `metadata.opf` and `cover.jpg`).
- A source's *Test connection* says nothing of its key: it asks only what the indexer can do, which
  both tell anyone. A search does: a source whose key is wrong says so there. BookOrbit adds no source
  without a key, so the agent gives each a stand-in, for Ali to type over. Z-Library's does log in, and
  says how many downloads are left that day.
- A plugin runs inside BookOrbit and can do all BookOrbit can, the other sources' keys included: read one
  before it goes in.
- Z-Library's releases score higher than nearly every Usenet post: the tiers alone keep them behind. A new
  Usenet indexer goes into the first.
- Z-Library's addresses get seized now and then. The current one is in the profile of
  [its own account](https://mastodon.social/@Z_Lib_official); what a web search finds (`z-lib.id`) is often a
  copy that collects logins.
- It knows a release's job in SABnzbd by name, and takes one that the history calls completed for a
  download that's still there. So SABnzbd archives its completed jobs after 14 days, when the host
  empties the folders; else a book ordered again later would fail as "not readable".
- SABnzbd calls a job completed a moment before it says where it is (BookOrbit's issue 2884). A
  download caught in that moment fails, and the next release is tried.
