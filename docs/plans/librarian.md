# A comics and manga librarian that works alone

Ali, 2026-12-26: review the comics and manga workflow deeply, streamline it, and design a librarian
that runs by itself. The faults with one right answer are fixed in #256; this is the redesign.

## What seven weeks showed (6 November to 26 December)

- **The model did the routine, and the routine found little.** 253 scheduled turns (197 patrols, 49
  morning reports, 7 upgrade runs), 219 of them with nothing new to say, grabbed three issues of The
  Walking Dead Deluxe, 3 to 22 hours before CLU's own nightly search was next due, and five better
  copies that were never filed. They took 5 to 16% of the ChatGPT plan each week.
- **The reports missed what was wrong, or repeated it to nobody.** Ali's four ✅s for those copies came
  to nothing; 128 reports said so and nothing changed. The titles `| jname = TBA` on five chapters were
  told once. The rest was never told: the agent itself at low effort, CLU's series sync never on, its
  ComicVine mirror answering 404, One Piece's source blocked, and Ultimate Spider-Man (2000) #130 without
  five of its pages. Reading the page numbers of all 370 issues finds that in seconds, and one more to
  look at (The Long Halloween #5 has no page 2).
- **What was pending lived in the chat.** On 25 December Codex summarised the desk's conversation, and
  the five swaps were forgotten.
- **What worked was rules:** CLU's patched matcher, `komga-wiki`, Komf.
- **Much of it has no user.** Ali reads in KMReader, from Komga. In 29 days nobody opened CLU's,
  JDownloader's or Suwayomi's page, and Uchiyomi holds no reading at all: here it's a downloader, with
  its engine and Cloudflare solver, at 1.6 GB of memory for three series.

## The design

The library works as the hosts do: a wanted state, a loop that converges on it, and a message when it
can't. **Rules do the routine, the model judges and talks, and a ledger remembers.**

| Part | What it does | Where |
|---|---|---|
| Want list | the series and arcs followed | CLU for comics, the manga app for manga |
| Keeper | an hourly pass, no model (below) | `comics-tools` |
| Ledger | each file's checks, each case, proposal and act, with why; SQLite | `comics-tools`' `/state` |
| Judge | one case in a fresh session: the evidence in, a verdict out | the comics agent, woken by the keeper |
| Desk | talk, recommendations, adding series and arcs | the comics agent, as now |

### The keeper's pass

1. **Is what I know fresh?** CLU's last sync with Metron, each manga source's last good answer, the
   ComicVine copy's age, and a followed series with nothing new for longer than its own rhythm. "Nothing
   wanted" counts only when this passes.
2. **Is each new file the right one, and whole?** The cover against Metron's cover hash (CLU 7.6 has
   it), no gap in the page numbers, as many pages as its series usually has, the page width, its
   ComicInfo. Once per file, kept in the ledger.
3. **The routine:** what the patrol does today, by rule: a wanted issue searched every 6 hours, the next
   post after a failed one, filing, rescans, release dates, an issue left unpacked put back.
4. **A better copy:** for scans, small pages and damaged issues, a few a night, the series Ali is reading
   first. The swap goes through CLU's own replacement, which checks the new file, moves the old one to
   its trash and never leaves the issue missing.
5. **What the rules can't settle is a case:** two volumes of one name, a cover that doesn't match, a post
   no rule recognises, a release they can't find. The keeper @mentions the agent in `#comics`; that opens
   a thread, so a fresh session with that one case in it. The verdict is kept, and the same question
   isn't asked twice.

### A release the rules can't find

Ali, 2026-12-26: the agent then looks for it by hand. An issue is a case once it has been on sale for a
day with no right post; a chapter, once a newer one is out and no followed site has it. The case holds
what the rules tried: the names searched, every post they turned down with its score, what GetComics
had. The agent looks where a rule can't: another name or numbering, a post under the wrong title, a pack
that holds it, what the web says of its release. Its verdict is one of three:
- **a grab**, judged like any other;
- **a new alias** for the series, so the rules find the next ones themselves;
- **not out anywhere:** a line in the digest, and the case comes back after a week, then once a month.

### What it does alone

| | Now | Then |
|---|---|---|
| Grab a wanted issue, file it, retry | alone | alone |
| Look by hand for a release the rules can't find | the patrol, every 6 hours | alone, as a case; a collected edition in its place asks |
| Swap in a better copy of the same issue and edition | ✅ | **alone, once proven:** it passes the checks in 2 above, and its pages are sharper or the missing ones are back; told in the digest, undone on request |
| Swap in a sharper copy of a manga chapter | not done | the same |
| Another edition, an unclear volume, a new series, an arc's tie-ins | asks | asks |
| Remove anything with nothing in its place | ✅ | ✅ |
| A new manga source, an app's settings | Ali's | Ali's |

Every swap can be undone: CLU's trash holds the last 5 GB, and Unraid keeps copies of the whole library
for 14 nights that nothing in the lab can change (ADR-0015).

### What Ali sees

- **A card** when something lands: what, its quality in numbers, the link.
- **A problem,** once when it starts and once when it's over.
- **A digest on Sundays at 11:00:** what landed, what was swapped, what waits for him, what he hasn't read
  yet, and one pick for what's next when he has finished or caught up with something.

No patrol posts and no morning report.

### Led by what he reads

Komga knows what Ali has open. That series' gaps and scans come first; a finished one brings the pick; a
followed one he hasn't opened in 90 days is a question, once: keep following it?

## Steps, a PR each

1. **CLU 7.6, and the trim:** done. Fourteen of our eighteen fixes stay, each with a test that fails
   without it (`stacks/dmz/clu/patches/test/`): 7.6 finds all 15 test issues by itself, but turns down a
   third of the right posts. A swap is one ✅ (`comics/replace`, CLU's own), CLU's trash holds 5 GB,
   JDownloader is gone, Suwayomi keeps its web page (Ali, 2026-12-26), and Komga is on 1.30.
2. **The keeper and its ledger.** Its first run is its test: over today's library and the six copies
   waiting in `processed/` it must flag Ultimate Spider-Man #130 and The Long Halloween #5, pass the five
   swaps, and hold the #½. Then the patrol, morning report and upgrade prompts go, and the digest comes.
   A record replaces ADR-0017.
3. **Cases,** a release the rules can't find first among them: until they come, the patrol's search for
   missing issues stays, once a day. First a test that a webhook's @mention opens a fresh session
   (OpenAB's `trusted_bot_ids`).
   The arena's comics rounds become cases, which also shows whether a smaller model is enough.
4. **Manga: #209's verdict.** [mangarr](https://github.com/Asion001/mangarr) runs beside Uchiyomi for
   two weeks (`stacks/dmz/mangarr`; Ali asked for the trial on 2026-12-26), in a folder of its own, on
   only the sites Ali already allows. It reads them itself, with no engine, replaces a chapter in place
   when a copy it ranks higher comes, and can tell Komga to scan. On its first day it fetched all 78
   of One Piece's latest chapters whole and in order, 55 of them sharper than ours and 3 softer, in
   60 MB.
   It is also three months old with one author, so it has to win: every new chapter whole and within a
   day of its first post, pages at least as good as Uchiyomi's, under 300 MB. Then Uchiyomi
   and `scan-uchiyomi` go, its files move to mangarr's library in Komga's Manga folder, and mangarr
   joins the library's writers in `skynet-merge`. Suwayomi, Uchiyomi's engine until then, stays for its
   web page with its solver, in a stack of its own: about 1.4 GB that nothing else then needs, so the
   verdict names it. Otherwise mangarr goes, and Uchiyomi moves to 0.114.
5. **Arcs.** Metron's and ComicVine's story arcs as CLU reading lists with *Track Wanted* on, so the
   nightly search fills them, and the same list in Komga as a read list, in order, for KMReader.
6. **Close:** the READMEs, and this plan deleted.

## What it saves

| | Now | After 1 to 3 | If mangarr wins |
|---|---|---|---|
| Scheduled model turns a week | 36 | 1, and the cases | the same |
| Posts with nothing new, a week | about 31 | 0 | 0 |
| Containers and jobs | 12 | 11 | 10 (8 without Suwayomi) |
| Memory | 3.0 GB | 2.6 GB | about 2.5 GB (1.1 without Suwayomi) |

## Mature tools looked at

- **Comicarr** (comics and manga, with an MCP server for agents since November): the closest to this
  whole design. Its matcher is still Mylar3's: in November, on our posts, it found 13 of 14 issues, 9 of
  them the best copy, and took one wrong. Its tools for agents, which can never delete, are the model
  for ours.
- **CLU 7.6** does the matching, filing, swaps and tagging. It has no check for missing pages, and its
  health scan says nothing about a sync that is off or a source that is down.
- **Kapowarr:** GetComics only; retired in October.
- **Two more projects are called mangarr:** KiranTheRam's (chapters from sites and torrents; no release
  since 4 November) and OpenTome's (volumes from indexers, in beta; Ali reads chapters).

The keeper is the part none of them has: whether the tools themselves still work, and whether what they
filed is whole. It stays in `comics-tools` (ADR-0017).

## Done when

- Two weeks pass with no model turn that found nothing, and every new issue and chapter is filed within a
  day of being posted.
- Each fault above, planted again (the sync off, a source blocked, a file with pages missing, a restart
  between a proposal and its ✅), is told within the hour.
- Ali has done nothing but read, ask and answer cases.

## What merging this decides

1. Proven swaps need no ✅.
2. The patrol posts and the morning report end; the cards and the Sunday digest replace them.
3. JDownloader goes.
4. Uchiyomi keeps adding a backup extension by itself when a series is stuck, as it does today.

Any of these can be struck in the PR before the merge.
