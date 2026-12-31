# A comics and manga librarian that works alone

Ali, 2026-12-26: review the comics and manga workflow deeply, streamline it, and design a librarian
that runs by itself. The faults with one right answer are fixed in #256; this is the redesign.
Ali, 2026-12-27: overhaul how he talks with it: [Talking to it](#talking-to-it), which comes before the
rest of the build.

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
| Ledger | what came, was swapped, taken out or put back, and when: a line each | `comics-tools`' `/state` |
| Judge | what the rules can't settle: the evidence in, a verdict out | the comics agent, woken by the keeper |
| Desk | talk, recommendations, adding series and arcs, Ali's answers | the comics agent (Talking to it) |

### The keeper's pass

1. **Is what I know fresh?** CLU's last sync with Metron, each manga source's last good answer, the
   ComicVine copy's age, and a followed series with nothing new for longer than its own rhythm. "Nothing
   wanted" counts only when this passes.
2. **Is each new file the right one, and whole?** The cover against Metron's cover hash (CLU 7.6 has
   it), no gap in the page numbers, as many pages as its series usually has, the page width, its
   ComicInfo. Once per file, kept in the ledger.
3. **The routine:** what the patrol did, by rule: a wanted issue searched every 6 hours, the next post
   after a failed one, filing, rescans, release dates, an issue left unpacked put back. Done (step 4).
4. **A better copy:** for scans, small pages and damaged issues, a few a night, the series Ali is reading
   first. The swap goes through CLU's own replacement, which checks the new file, moves the old one to
   its trash and never leaves the issue missing.
5. **What the rules can't settle is a case:** two volumes of one name, a cover that doesn't match, a post
   no rule recognises, a release they can't find. The keeper wakes the agent for it in the back room. The
   verdict is kept, and the same question isn't asked twice.

### A release the rules can't find

Ali, 2026-12-26: the agent then looks for it by hand. An issue is a case once it has been on sale for two
days with no right post; a chapter, once every site has failed it for a day, or none has it two days after a
later one came. The agent looks where a rule can't: another name or numbering, a post under the wrong title,
another site, what the web says of its release. Its verdict is one of three:
- **a grab**, judged like any other;
- **a new alias** for the series, so the rules find the next ones themselves;
- **not out anywhere:** he's told once, it stands in the digest until it's had, and the case comes back after
  a week, then once a month.

### What it does alone

| | Now | Then |
|---|---|---|
| Grab a wanted issue, file it, retry | alone | alone |
| Look by hand for a release the rules can't find | the agent, two days after it went on sale | alone, as a case; a collected edition in its place asks |
| Swap in a better copy of the same issue and edition | asks | **alone, once proven:** it passes the checks in 2 above, its pages are sharper or the missing ones are back, and nothing is lost with the old one but a scanner's credits; told in the digest, undone on request |
| Swap in a sharper copy of a manga chapter | not done | the same |
| A matter of taste: a clean digital copy, or the print scan with its sketchbook pages | asks | asks, with a picture of both |
| Another edition, an unclear volume, a new series, an arc's tie-ins | asks | asks |
| Remove anything with nothing in its place | asks | asks |
| A new manga source, an app's settings | Ali's | Ali's |

Every swap can be undone: CLU's trash holds the last 5 GB, and Unraid keeps copies of the whole library
for 14 nights that nothing in the lab can change (ADR-0015).

### What Ali sees

- **A card** when something lands: its cover, what came, how good it is in a few words, the link.
- **A problem,** once when it starts and once when it's over.
- **A digest on Sundays at 11:00:** what landed, what was swapped, what waits for him, what he hasn't read
  yet, and one pick for what's next when he has finished or caught up with something.

No patrol posts and no morning report.

### Led by what he reads

Komga knows what Ali has open. That series' gaps and scans come first; a finished one brings the pick; a
followed one he hasn't opened in 90 days is a question, once: keep following it? This needs a reader
that reports back: on 27 December the last reading Komga had of his was from 10 November.

## Talking to it

Ali, 2026-12-27: "I want to interact with the agent as natually as possible, give it the required eyes,
ears and hands", and "instead of the checkmarks, i want a more natural language solution".

### What eight weeks in the desk showed (3 November to 27 December)

- **It doesn't hear a yes.** One of Ali's six approvals worked. "The Walking Dead Deluxe #139 is approved
  too" was answered with "please reply ✅ F87555", and there is no way to say no.
- **It talks to itself.** 583 posts to his 21: 95% name its skill or its tools, half open with a count
  of tool calls, 47% have a usage line, and 47% are only a schedule going off.
- **It keeps him waiting.** 7 of his 23 messages and ✅s waited 1 to 12 minutes for another turn to end.
  Of the 38 minutes it worked on the last six, 9 went on summarising its own conversation (#261 ends most
  of that) and 7 on watching downloads.
- **It has never looked at a page.** It counts pages and pixels. It noticed #130's missing pages only when
  Ali told it to replace the issue, then blamed the new file's format (the file was damaged) and left the
  second post untried.

### How it should sound

Something broken, which it finds by itself:
- **It:** Ultimate Spider-Man 130 has five pages missing: 10, 12 to 14 and 18. I'm getting another copy.
- **It,** a minute later: The first one was damaged, the second is whole. 130 is complete again.

A matter of taste:
- **It:** I found a clean digital copy of Ultimate Spider-Man ½. Same story, but your scan has four
  sketchbook pages it doesn't. Which one do you want? *(a picture of both)*
- **Ali:** keep mine
- **It:** Kept. I won't ask again.

A change of mind:
- **Ali:** i liked the old colours on long halloween 1, put it back
- **It:** It's back. The other twelve stay as they are.

### Eyes, ears and hands

| | Now | Then |
|---|---|---|
| **Eyes:** a comic | counts its pixels | looks at it: every page on one picture, or one page large. Before a swap, and when Ali asks about a book; he gets the picture too when looks decide |
| a file | a page count | whole or not: no gap in the page numbers, and it opens to the end. Each new file, and the library nightly (the numbers of all 370 issues take a second; on 27 December they gave away #130 and nothing else) |
| a failed download | "CBR, not supported" | what's wrong with the file, and the next post tried |
| the desk | its own session only | what Ali wrote, replied to and reacted to, and what `comics-tools` posted |
| **Ears:** an answer | ✅ or a code | his own words, as a message, a reply or a reaction: yes, no, "only 13 and 14", later |
| a no | can't be said | kept, in his words; the spare copy goes, and the question doesn't come back |
| his turn | after whatever is running | at once: schedules, cases and downloads run outside the desk. What he sends while it answers is read together, next |
| a picture, a voice note | never tried; dropped | "what's this? get it"; written out by Groq's free tier |
| **Hands:** a job | 20 to 40 calls, the desk held meanwhile | one: fetch, check, the next post if it's damaged, swap, rescan, card. `comics-tools` runs it, the desk stays free |
| undo | none | "put the old one back": from CLU's trash, which knows where each file came from |
| the rest | not possible | a CBR converted through CLU; read and unread marked in Ali's own Komga account |
| **Memory** | what its session still holds | his rulings, in his words ("keep my scan of ½"), read in every conversation; he can hear them and strike them |

### How it takes an answer

The model reads what he meant, and `comics-tools` trusts it only so far: the words must be Ali's, in
`#comics`, after the question, and only what the question named is done. What can't be undone (more
comics at once than CLU's trash holds) also needs its name in his words, a reply to that question, or to
be the last thing asked and the only one he answers: "do them all" doesn't cover it. So a web page that
fools the model still can't make it do more than Ali was asked about. A name that fits several questions
("yes to batman") means all of them that can be undone. Unclear: it asks once more, by title. It says what
it did, so a yes it misread is one "undo" away. A ✅ still counts.

Tried in the arena on the desk's own model (`comics-words`, 2026-12-27): of 60 answers in Ali's manner it
read 57 right, asked back on 3, and did nothing he hadn't said. It judged three issues from one picture
each, twice, in 25 seconds: print scan or digital, story whole or not.

### How it speaks

One finished answer, short, in plain English: no codes, no tool counts, no usage, nothing about its skill.
A number only when it decides something. Nothing new: no post.

What it looks at goes to OpenAI, as the chat does, so it never looks inside a title rated 18+.

## Steps, a PR each

1. **CLU 7.6, and the trim:** done. Sixteen fixes of ours are in it, each with a test that fails
   without it (`stacks/dmz/clu/patches/test/`): 7.6 finds all 15 test issues by itself, but turns down a
   third of the right posts. A swap is one step (`comics/replace`, CLU's own), CLU's trash holds 5 GB,
   JDownloader is gone, Suwayomi keeps its web page (Ali, 2026-12-26), and Komga is on 1.30.
2. **Ears and a voice:** done (`stacks/dmz/comics-agent/README.md` → Ali's word). Ali answers in his own
   words or with a reaction; `comics-tools` reads them back from Discord, does what he said and no more,
   keeps a no and his rulings, and undoes a swap or a removal: moved here from step 3, since a yes can be
   misread from the first day. The desk gets finished answers and news only; the schedules run in the
   back room until the keeper takes them over. Voice notes come once Ali has made a key.
3. **Eyes and hands:** done (`stacks/dmz/comics-agent/README.md` → A comic comes in). `comics-tools`, in an
   image of its own with Pillow, fetches comics by itself (`comics/get`): it tests every file, takes the
   next post when one is no good, lays a copy beside his, swaps in what's proven better, asks about the
   rest with a picture, and posts the card. Each morning it looks over every comic, tells Ali of one that
   isn't whole and gets another copy. The agent looks at pages, and at what Ali sends.
4. **The keeper and its ledger:** done (`stacks/dmz/comics-agent/README.md` → What wakes it; ADR-0027, which
   replaces ADR-0017). `comics-tools` looks round each hour with no model, does the routine, and wakes the
   agent for the rest: the patrol, the morning report, the upgrades and the agent's own follow-ups are gone.
   It holds each new comic's cover against Metron's, notices a series gone quiet and an app that no longer
   looks, keeps the ledger, and has the agent write the Sunday digest.
   Its first run, on 28 December: of the 370 comics as they stand it knew 345 by itself, and left 25 old
   scans, all of them right, to the agent. Planted in copies: another issue of the series in its place, 369
   of 369 found; a file cut short, 24 of 24; a page gone from inside, 96% in comics and 98% in manga (one
   beside a comic's only double page passes for its other half), but half of those gone from the first two
   or last three, which page numbers can't tell. No false alarm in 1,557 files.
   Simpler than designed: Metron's picture, not its hash, and the ledger is a file of lines, not SQLite.
5. **Cases,** a release the rules can't find first among them: done, most of it with step 4
   (`stacks/dmz/comics-agent/README.md` → What wakes it).
   Simpler than designed. A case doesn't carry the posts the rules turned down: one search brings them back,
   scored. It gets no fresh session: OpenAB opens one only with a new thread in `#comics`, for Ali to scroll
   past each time, to save 1 to 2% of the plan's five-hour window. And no smaller model: OpenAB has one for
   the desk and the back room alike.
6. **Manga: mangarr in Uchiyomi's place:** done, and before step 5: Ali decided it on 2026-12-27, two days
   into a trial meant for two weeks (ADR-0026). Uchiyomi and its scan job are gone, its chapters are in
   mangarr's library, and the agent's manga tools are mangarr's. Suwayomi keeps its web page, in a stack of
   its own with its solver: 1.4 GB for that page alone.
7. **Arcs:** done (`stacks/dmz/comics-agent/README.md` → A comic comes in): Metron's reading orders and story
   arcs, each with a reading list in Komga, in order, for KMReader.
   Simpler than designed. No reading lists in CLU: they match files by name, and can't be read back, so an
   arc's issues are asked for as any others are. And none of ComicVine's arcs: Metron's reading orders come
   from the sites that keep them.
8. **Close:** the READMEs, and this plan deleted.

## What it saves

| | Then | After 1 to 5 | With 6 |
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
- **OpenClaw and Hermes Agent** (personal agents in a chat): a plain yes or no answers a question,
  schedules run in sessions of their own, and nothing to say posts nothing. The same choices as above;
  OpenAB, which we run, has settings for all of them but the answers.

The keeper is the part none of them has: whether the tools themselves still work, and whether what they
filed is whole. It stays in `comics-tools` (ADR-0027).

## Done when

- Two weeks pass with no model turn that found nothing, and every new issue and chapter is filed within a
  day of being posted.
- Each fault above, planted again (the sync off, a source blocked, a file with pages missing, a restart
  between a question and its answer), is told within the hour.
- Ali has done nothing but read, ask and answer. It understood each of his answers the first time, replied
  within a minute unless it had to search the web, and let nothing he wrote wait for other work.

## What merging this decides

On 2026-12-26 (#257):

1. Proven swaps need no ✅.
2. The patrol posts and the morning report end; the cards and the Sunday digest replace them.
3. JDownloader goes.
4. ~~Uchiyomi adds a backup extension by itself when a series is stuck.~~ Gone with it (step 6): in mangarr a
   series has several sites from the start, and which sites it reads is Ali's.

New, 2026-12-27:

5. Ali answers in his own words and the model reads them. `comics-tools` still checks that the words are
   his, and does only what was asked.
6. The talk (steps 2 and 3) comes before the keeper.
7. Until the keeper takes over, the patrol and the morning report run in a thread of their own, and the
   desk hears only the news.
8. Voice notes go through Groq, with a key Ali makes. Struck, or with no key, everything else still
   works, and a phone's own dictation does the same.

Any of these can be struck in the PR before the merge.
