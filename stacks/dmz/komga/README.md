# komga

- **Purpose:** the comics and manga library: a series per folder at any depth, a web reader
  (right to left, double pages, webtoon scroll), and feeds for iPad apps: OPDS
  (`/opds/v1.2/catalog`, for Panels) and its own API (Komic).
  - `komf` (Komf 2.1, `komf.yml`): the Manga library's metadata and covers,
    through Komga's API only: no file is touched (they're mangarr's). AniList, then MangaUpdates,
    then MangaDex, each filling what the one before lacks: summary, status, genres, tags, authors,
    score, links, alternative titles, and the series' cover art. Series
    titles stay as the folders name them; a chapter gets the series' authors and links, not a title
    or the series' summary. A series added is matched when Komga reports it, which Komf hears only if Komga
    was up when Komf started: so it waits for Komga, and starts again after Komga's updates (`compose.yaml`).
  - `komga-wiki` (`wiki/wiki.py`): a manga chapter's own title, summary and release
    date, from the series' fan wiki and Wikipedia, which the comics agent links (Komga's links
    labelled "Wiki", to the fan wiki's page for chapter 1, and "Chapters", to the Wikipedia page that lists
    them by volume: "List of … chapters", or its own article; comics-tools' `manga/wiki`). Hourly, it reads each chapter's page through the wiki's
    MediaWiki API (a request a second), takes the infobox's title, the short summary as plain text
    and the day it came out (from the rendered infobox, where a template like One Piece's shows
    it), and writes them into Komga, locked: nothing overwrites them, and a chapter with all three
    is never read again. A chapter the fan wiki gives no date gets the day its volume came out in
    Japan, and one it gives no title its English title, from the Wikipedia list (and its sub-pages,
    for a long series), read at each start and weekly; an exact date found later replaces the
    volume's, and a volume's date the list now gives otherwise is put right. A chapter in no volume
    yet, or only in one announced for later, has no date. What the wiki hasn't written yet is read
    again a week later, or a day later in a chapter's first two weeks, when its page is filled in. Links a later Komf match drops are put back, locked (below). It also clears
    the series' description from every manga chapter, linked or not: each chapter's
    ComicInfo has it, and Komga reads it from there. A chapter shows its own summary or none.
  - Comics need neither: each issue's ComicInfo (Metron, through CLU) is right, and every series'
    cover is its issue #1's, `folder.png` from CLU (its folder art set to Single Image;
    a pinned issue in CLU replaces it). An issue's release date is the day it went on
    sale, set and locked by comics-tools' `comics/dates` from CLU's Metron data;
    one Metron has no such day for keeps its ComicInfo's cover month. An arc's reading list is
    comics-tools' too (`stacks/dmz/comics-agent`).
- **URL:** https://komga.aliammar.net (caddy-apps → `komga:25600` on `door-komga`). Inside and over
  Tailscale; not public.
- **Auth mode:** own, plus oidc: sign-in through the apps' Authelia (client `komga`, policy `admins`).
  The first sign-in makes the account, matched by email, as a plain user; the agent makes Ali's an
  admin. The agent's own admin (`skynet@aliammar.net`) claimed the server first (ADR-0026; its password
  is `hosts/ops/komga.sops.yaml`). iPad apps use an API key (`X-API-Key`), one per app, made in the
  account's settings.
- **Network:** `door-komga`, an internal bridge it shares with caddy-apps alone (from
  `hosts/docker-dmz`), and the stack's internal `backend`, which it shares with Komf alone: nothing
  else reaches it, and it has no way out. It reaches its issuer as `login.aliammar.net`, caddy-apps'
  alias there; it doesn't start until that answers. Komf: `backend` (Komga, by name) and the stack's
  `egress` (the providers). Its API has no login, so no other container shares a network with it.
- **Libraries:** on Unraid's `Storage`, read-only (`hosts/docker-dmz`: `/mnt/storage`):
  `Books/Manga` → `/books/Manga` and `Books/Comics` → `/books/Comics`, a library each (a Komga
  library is one folder, at any depth). Each holds Ali's own files (`library/`) and the
  downloaders' (`mangarr/`, `suwayomi/`, `clu/`). Both scan hourly and empty their trash after a
  scan (the agent sets it through the API, ADR-0026: `PATCH /api/v1/libraries/<id>`
  `{"scanInterval": "HOURLY", "emptyTrashAfterScan": true}`), so CLU's new issues show within the
  hour and a file renamed or removed leaves no entry behind. A library folder it can't read stops
  the scan and marks the library unavailable, so an unreachable share doesn't empty it.
  - **Books, for now:** a third library, `/config/books`, for Ali to see how his Calibre books read in
    KMReader. It's a copy by hand of 2027-01-01, laid out by series, single books in `_oneshots`, each with
    Calibre's cover beside it; it shares its blocks with Calibre's files (`stacks/dmz/calibre`), which it
    leaves alone. Scanned once; titles, authors and numbers are set to Calibre's. Library and folder
    (`/opt/appdata/komga/config/books`) go once he has decided on books.
- **Data:** `/opt/appdata/komga/config` → `/config`: its database, thumbnails (Komf's covers among
  them), search index and sessions (backup class: data), and `logs/` (cache:
  `stacks/dmz/backup/excludes.txt`). `/opt/appdata/komga/komf` → Komf's `/config`: its matches
  (`database.sqlite`; data). `/opt/appdata/komga/wiki` → komga-wiki's `/data`: each series' links,
  when a chapter or list was last read, and which chapters carry their volume's date (`state.json`;
  data).
- **Secrets:**
  - `oidc.sops.env`: `SPRING_SECURITY_OAUTH2_CLIENT_REGISTRATION_AUTHELIA_CLIENT_SECRET`
    (agent-generated; its digest is in `stacks/dmz/authelia/oidc-clients.yml`).
  - `komf.sops.env`, Komf's and komga-wiki's: `KOMF_KOMGA_PASSWORD` (their Komga account,
    `komf@aliammar.net`, an administrator: only an admin edits metadata), Ali's. It also holds Ali's
    `KOMF_METADATA_PROVIDERS_COMIC_VINE_API_KEY`, which Komf no longer uses.
- **Setup (Komf, once):** Ali makes the account (Komga → Server → Users → add `komf@aliammar.net`,
  Administrator) and puts its password into `komf.sops.env`
  (`nix shell nixpkgs#sops -c sops stacks/dmz/komga/komf.sops.env`). After the deploy the agent
  matches what's already there and spot-checks the result:
  `docker exec komf curl -fsS -X POST http://127.0.0.1:8085/komga/match/library/0S2GKXTMMD47G`
  (the Manga library).
- **Upstream:** [Komga](https://komga.org/docs/introduction) ·
  [Authelia's Komga guide](https://www.authelia.com/integration/openid-connect/clients/komga/) ·
  [Komf](https://github.com/Snd-R/komf)

**Gotchas**
- An unclaimed Komga makes whoever claims it (`POST /api/v1/claim`) its admin. A fresh
  `/opt/appdata/komga` is unclaimed until the agent claims it again.
- The OIDC settings are Spring properties, as environment variables: `KOMGA_OAUTH2_ACCOUNT_CREATION`
  and `SPRING_SECURITY_OAUTH2_CLIENT_…_AUTHELIA_…` in compose.
- Its heap is pinned (`-Xmx512m`): a JVM would size it from the container's limit.
- Komf's API is under `/komga/…` (`providers`, `search`, `identify`, `match/library/<id>[/series/<id>]`,
  `reset/library/<id>[/series/<id>]`); every other path is its web page, which answers 200 to
  anything. A wrong match is fixed with `identify` (the series and the provider's id), or undone
  with `reset`.
- Komf's `reset` also gives the chapters Komga's defaults: the file's name as title, and their
  position as number (1, 2, 3…, wrong for a series that starts at chapter 1126). A metadata refresh
  of the series in Komga reads the files' numbers back (`POST /api/v1/series/<id>/metadata/refresh`);
  until then komga-wiki leaves those chapters alone.
- Komf matches a series by its name; a match is checked against the series' author after the first
  pass.
- Komf's covers are uploaded thumbnails, selected in Komga; Komga's own (the first book's first
  page) stays, a click away. A comics series' cover is a sidecar (`folder.png`), which Komga
  selects at its next scan.
- Komf's Comic Vine provider can't read Comic Vine's answers since Comic Vine changed a field from
  text to a number (Komf #350, open since 2026-10-23); it would only offer smaller copies of the
  covers CLU already gives.
- A wiki is linked by its page for chapter 1, and that page's name gives every other's: `Chapter_1` →
  `Chapter_1126`, `Chapter_001` → `Chapter_007`, `Chapter_1_(webtoon)` → `Chapter_28_(webtoon)`. A
  wiki that names its pages otherwise doesn't fill, and few wikis have a page for every chapter. A
  series filed by volume is linked by its page for volume 1 (Bulbapedia's `Pokémon_Adventures_volume_1`:
  its title, blurb and day of release).
- A chapter's title, summary or release date edited and locked by hand in Komga stays: komga-wiki
  writes only what isn't locked (or a volume's date it set itself). So does an issue's release date:
  `comics/dates` sets only one that isn't locked.
- Wikipedia's lists number chapters four ways: `{{Numbered list|start=…}}` through the series,
  `*001.` or `* Chapter 001:` at a line's start (`*008–011.` for a run under one title: dates, no
  titles), each volume's from 1 (20th Century Boys: counted on from the volumes before, a sequel's
  table starting again), or not at all: a volume whose chapters aren't numbered gets nothing
  (Berserk's first ones).
- Komf matches a series again each time Komga's scan adds chapters to it, and replaces its links
  unless they're locked. `manga/wiki` locks them once Komf's own are in (before Komf's first match,
  it doesn't, or that match would bring none), and komga-wiki locks those it puts back. Locked,
  a later Komf match keeps the old links: unlock them in Komga (the series' edit dialog, Links)
  for Komf to replace them.
