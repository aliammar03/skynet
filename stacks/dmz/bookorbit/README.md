# bookorbit

- **Purpose:** Ali's books, to read in the browser and in BookOrbit's iPhone and iPad app, each
  opening where the other left off. The books are Calibre's library (`stacks/dmz/calibre`), read
  only: they are added and edited in Calibre, and BookOrbit follows.
- **URL:** https://bookorbit.aliammar.net (caddy-apps → `bookorbit:3000` on `edge`), not public (no
  tunnel line).
- **Auth mode:** own (BookOrbit's accounts; nobody can sign up). The first visit makes the
  administrator and asks for the setup token:
  `ssh aliammar@10.10.100.10 sudo docker exec bookorbit printenv SETUP_BOOTSTRAP_TOKEN`.
  The agent has an administrator account of its own, `skynet` (ADR-0028), which Ali makes
  (`hosts/ops/README.md`).
- **Library:** the agent makes it through the API, as BookOrbit takes none from git: the folder
  `/books/calibre`, with the defaults but for:
  - Metadata → "Book details come from": `metadata.opf file` first. That file is Calibre's record of
    a book; the tags inside the book file often have a messy title and no series. It has to be so
    when the library is made: a later change doesn't reread the books already in;
  - Automation: "Watch folders" on, which brings a new book in within seconds, and a scan every
    hour, which brings what was edited in Calibre;
  - File updates: "Read-only library" on.
- **Data:** `/opt/appdata/bookorbit` (backup class: data):
  - `data` → `/data` (owner 1000; the image fixes it): covers, and what BookOrbit makes itself;
  - `postgres` → `bookorbit-postgres` (owner 999; the image fixes it): accounts, reading progress and
    what it read about each book.
- **Secrets:** `secret.sops.env`, agent-generated: `POSTGRES_PASSWORD` (both containers read it),
  `JWT_SECRET` (signs logins), `SETUP_BOOTSTRAP_TOKEN` (the first visit), and `EMAIL_ENCRYPTION_KEY`,
  `BOOK_REQUEST_ENCRYPTION_KEY` and `AI_ENCRYPTION_KEY`, which encrypt the credentials typed into its
  settings for a mail server, a book indexer or an AI provider: keep them, or those are lost.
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
