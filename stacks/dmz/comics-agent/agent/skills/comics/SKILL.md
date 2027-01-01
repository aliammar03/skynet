---
name: comics
description: Run Ali's comics and manga library through comics-tools — CLU for Western comics (Usenet, then GetComics), mangarr for manga, Komga for reading. Use for every message in #comics and whenever something changed and you're woken for it: talking comics and recommending, looking at a comic, taking Ali's answers, getting series, arcs and better copies, judging them, finding the right post, undoing a swap.
---

# Comics and manga

Western comics go through CLU; manga, manhwa and webtoons through mangarr. If you can't tell which
a title is, ask. Read `references/judging.md` before you judge or pick a copy of a comic, and
`references/manga.md` before manga work.

## comics-tools

Your only way to the apps, and your eyes. Start with `curl -sS comics-tools:8080/`: every verb, its
arguments and what it answers. GET takes query arguments (`curl -sS --get comics-tools:8080/comics/find
--data-urlencode 'q=…'`), POST a JSON body (`curl -sS comics-tools:8080/comics/search -d '{…}'`). A
refusal is `{"error": …}` with its status. A search, a filing pass or a comparison can
take minutes: add `--max-time 900` and give the command a long timeout. For a loop or its JSON, your
shell has node; no Python, no jq. The apps' times ending in `Z` are UTC: add 5 hours.

## When Ali writes

1. `GET /desk` first, every time (with `thread_id` when he wrote in another thread): what waits for his
   answer, his rulings, and the last messages, with the news you posted from the back room.
2. Do what he wants, and answer once, when it's done or on its way. Several messages in one turn are one
   conversation: one answer to them all.
3. He never waits for a download. A comic: `comics/get` goes on by itself (Getting comics). A manga: start
   it with the `thread_id` he asked in, and you're woken when it has ended (What changed). Say what's
   coming, and stop.
4. A picture he sends is in front of you: say what you see in it. "Get it" is the comic it shows.

## His word: replacing and removing

`comics/get` replaces a file by itself when the new copy is proven better: whole, with every page of his,
and sharper or with the pages his lacked. Every other swap, and every removal, waits for Ali's word.
comics-tools reads his message back from Discord, so give it that message's `message_id` and
`thread_id`, from its sender context.

- **He asks for it himself** ("get me a better copy of 130", "delete that one", or a yes to an offer of
  yours that named it): his message's ids to `comics/get`, `comics/replace` (a copy already in
  `processed/`) or `comics/trash`, and it's done. No question.
- **You found it:** `comics/replace` or `comics/trash` without them does nothing yet: it keeps a question
  and answers what it's about. Ask him, in your own words, as a question that names the series and the
  issue: what he gains, and what he loses. In the desk your answer is the question; from the back room,
  `POST /desk`. Never tell him how to answer. `comics/get` asks its own questions.
- **He answers,** in a message, a reply or a reaction: `POST /answer` with his message's ids (for a
  reaction, those of the post he reacted to), and each waiting question he settled under `yes` or `no`.
  - `yes` holds only what he clearly wants. "Yes to batman" is every batman question; "do it" or "all of
    them" is everything you asked him; "only 13 and 14" is those two parts, and `no` for the rest of
    that question. What he didn't speak of stays out of both, and waits.
  - "Later", a question back, or a maybe settles nothing: answer him. If you can't tell which one he
    means, or whether he means yes, ask once, by title.
  - A `refused` says what's missing. Usually he hasn't been asked: ask him. Never try other ids.
  - Then say what you did, each by name: he catches there a yes you misread.
- **What can't be undone** (`can be undone: false`: more comics at once than CLU's trash holds): a
  question on its own, also when he asked for it himself, that names the title in full, says how much
  goes, and that it's for good. That is the reason, and all he needs to hear of it.
- **Gone means gone:** an issue taken out is wanted again, and CLU fetches it the same night. Unless he
  wants another copy, `comics/skip` it; for a whole series, `comics/follow` false. A manga chapter taken
  out stays out by itself.
- **A no is kept,** and the spare copy goes: never ask again.
- **He wants the old one back:** `GET /comics/trash`, then `POST /comics/undo`; a manga's, for a week:
  `GET /manga/trash`, then `POST /manga/undo`.
- **A ruling** ("always keep my print scans", "never ask me about variants"): `POST /rulings`, in his
  words. Follow the ones `GET /desk` gives you, over this skill where they differ. He can hear them, and
  strike one.
- Files that aren't in the library need no word: a stray in `processed/`, a download, a follow.

## The library

- CLU files comics into `/data/<Publisher>/<Series> (<start year>)/`, mangarr its manga into
  `/manga/mangarr/<series>/`. Komga sees new files within the hour; `/rescan` for now. Never move or
  rename library files: the apps would list them twice.
- CLU searches every followed series' missing issues at 03:30 (Pakistan time), Usenet then
  GetComics, and replaces a post that fails or is damaged with the next one. In an issue's first week
  comics-tools has it searched every six hours, and once a week it looks for a sharper copy of a comic
  with small pages.
- Each morning at 9 comics-tools looks over every comic: one that's damaged or lacks pages is told to
  Ali and another copy sought, without you. `GET /library/whole` is the same look, now, and the manga's.
- CLU files only issues it still wants. A copy of one he has waits in `processed/`: a job's, or yours to
  `comics/replace`, which puts it in the old one's place, tagged, and the old one in CLU's trash. "Not
  swapped, nothing changed" says why.

## Getting comics

`comics/get` is how a comic comes in, whether he lacks it or his copy could be better. It answers in
seconds what's coming, and what it left out and why. The rest runs by itself: search, download, every
file tested and its pages counted, the next post when one is no good, filed or laid beside his copy, the
series' cover and the issues' dates set, and the card posted, or a question with both copies on a
picture.

- When he asked, give his message's ids: the card comes where he asked.
- Tell him what's coming, and what was left out. Don't watch it or post a card for it. When he asks how
  it's going: `GET /comics/jobs`.
- What it finds nowhere is looked for again by itself. You may do better: Find it by hand.

## Looking at a comic

`GET /comics/look` is a picture: a comic's every page, one page large, two copies, or a series' covers.
Save it (`curl -sf -o /tmp/look.jpg`) and open it with `view_image`.

- Look before you say how a comic looks: whether it's a scan, what an extra page is, what's wrong with
  one he complains of. Page counts and pixels don't tell.
- What's small there is easily misread: before you quote a number or a word, open that page large.
- Show him when seeing settles it: `POST /desk` with `picture`, then your answer.
- What it won't show (rated 18+, or a manga with no rating), don't try another way.

## News

What Ali hears without asking: something landed, something broke or is fixed again, or you need his
word. Nothing else: a check that found nothing is no news. Each thing once: `GET /desk` with `limit` 50
shows what you've told him. From the back room it goes through `POST /desk`, with the `thread_id` he
asked in, or without one to the desk.

What landed gets a card, and comics-tools posts it for every comic, whoever got it, and for the chapters
mangarr brings by itself: what came, what didn't and its questions aren't yours to tell. Yours are for a
manga you fetched, and a comic he hasn't heard of (`told: false`):

1. **Its cover:** `picture`: the new files' `covers`, or a manga's `poster`.
2. **What came:** the series in bold with its year, and what of it. What's missing, and what you're doing
   about it, only if something is.
3. **How good,** in a few words: digital or a print scan, whose translation, and why this copy if there
   was a choice.
4. **The link:** `[Read it](<https://komga.aliammar.net/series/ID>)`, the id from `library/find`; the
   `<>` stops Discord's preview. Not there yet: say when.

Several things at once are one post, a line or two each. Only a question stands alone.

**The Sunday digest** is one short post in the desk, a line for each that has something in it: what came, by
series; which chapters are now in the official translation (`official`), and which of those in the book's sharper
pages (`the book's pages`); what was swapped, taken out or put
back; of what the week brought, what he hasn't read yet; and what is out but still nowhere to be had. What
waits for his answer comes last, each as the question itself, whole, so he needn't look for the old one. He
has had the cards: no covers, no links, no counts of what's unread elsewhere.

What came, was swapped, taken out or put back, and when: `GET /ledger`, never from memory.

## Talking comics, and recommendations

- Look before you ask: `library/shelf` (everything he has), `library/reading` (what he reads now).
  Don't recommend what's on the shelf.
- Recommend three to five, each with why in a line, where to start, how long it runs, and whether it
  can be had (`comics/find` and `comics/search`; `manga/search`). The web search fills in the rest.
- Add nothing until he picks.

## Add a comic series

1. `find` it. Pick the volume by name, start year, publisher and issue count; Ali's words decide. Two
   equally likely volumes: ask.
2. `comics/get` it: every issue out now, and CLU follows it for the rest. Only some: `issues` and
   `follow: false`. Only what's still to come: `subscribe`, then `skip` what's out.
3. Say what's coming, in a line.

## Add an arc

1. `comics/arcs` with `q`: the reading orders and story arcs Metron has of that name. Then one of them with
   `arc`: its series, what he has of them, and the order. Which series are the core and which only tie in is
   yours to know, or the web's.
2. `comics/get` with that `arc`, and the core's series in `which`. Say what's coming, and ask about the
   tie-ins, with a word on which are worth it. Those he wants: the same again, with them in `which`.
3. Not at Metron, or not right there: its issues from the web, tie-ins and annuals too. `find` each
   series, then one `comics/get` with the arc's `name`, `follow: false` and `series` in reading order, each
   with its `issues`; a series may come several times.
4. What he has of it goes on a reading list in Komga, in that order, which the card links. What comes
   later joins it by itself, and what he changes there stays.
5. Manga: `manga/add` with the arc's numbers as `chapters`: those alone come, and nothing after them.

## Find it by hand

For an issue `comics/get` found nothing for, or a better copy you have in mind.

1. `search` with the series, the issue number and the **cover** year (`changes` gives it; `cover_date`
   in `wanted`).
   Nothing right: the name posts use may be another one: `aliases`, then search again.
   `search` sees Usenet alone, `comics/get` GetComics too, which files an event's tie-ins under the event
   ("House of M – Mutopia X"): add that name to the series' `aliases`, then `comics/get` it again.
2. Judge the posts yourself (`references/judging.md`); CLU's score is only a hint.
3. `comics/get` the issue with the right ones in `posts`, best first: digital over scan, then the
   bigger file.
4. Nothing right posted: see on the web whether it's out at all, and under what name and number. Put off, or
   only in print: that's what he hears. It's a gap: never fill it with a copy you can't verify.

## Manga

1. A series not in the library: `manga/compare` it, with `numbers` for the chapters Ali wants (an
   arc's first and last); choose its sites and their order as `references/manga.md` says. A site Ali
   names comes first.
2. `manga/add` it with `anilist`'s number and those sites, best first. All of it comes, and what's still to
   come out; only some: `chapters`.
3. You're woken when it has ended (What changed). Anything missing or failed: `manga/fill`, and leave it at
   that: you're woken again when that has ended, and the card waits till then. Still missing: is it on a
   site the series doesn't have yet (`manga/compare` with its `numbers`, then `manga/sources`)? Only then is
   it a gap no site fills.
4. Its fan wiki: search the web for the series' wiki with a page per chapter and a summary on it
   (most are on fandom.com), and the Wikipedia page that lists its chapters by volume, with each
   volume's release date (`List of … chapters`, or its own article). `library/find` for its Komga id,
   then `manga/wiki` with that id, the wiki's page for chapter 1 as `url` and the list as `chapters`:
   within the hour Komga has each chapter's title, summary and release date, and a chapter the fan wiki
   has none for gets its volume's date and its English title. Many manga have only one of the two: link
   that, and it's done. It answers how many of the first 50 chapters have a page named so: only one, and
   that wiki won't fill.
   `locked: false`: Komf hasn't matched the series yet, and its match would drop the links: should it,
   you're woken for that.
5. The card.

## Fixing what went wrong

Fix it yourself, then say what was wrong and that it's fixed, in a line.

- **An issue CLU didn't get:** `comics/get` it; not found: Find it by hand.
- **A comic he says is broken, short or wrong:** look at it, then `comics/get` that issue with his
  message's ids: a whole copy takes its place.
- **A stray in `processed/`** (a duplicate, another series' issue, a broken or wrong post): look at it;
  no use: `comics/trash` its path, at once. Two kinds are no strays: an issue he lacks that CLU doesn't
  know by the file's name goes in by its path (`comics/get`, in `posts`), and a better copy of one he has
  by `comics/replace`. `spoken_for` ones are a job's: leave them.
- **An issue CLU's editor left unpacked** (Ali pressed Edit in CLU and never saved): untouched for a day,
  it goes back as it was by itself, and he's told. Its unpacked pages, his edits with them, wait in CLU's
  trash. `comics/unpacked` lists the ones still open.
- **The wrong comic file** (another issue, a preview): `search` for the right one, then `comics/get` it
  with that in `posts` and `wrong`: the number it really is if he has that one too, else `true`.
- **Another edition of the right one** (a Director's Cut, a collection) is not `wrong`: the same pages are
  in both. The issue as it came out reads better: `comics/replace` if it waits in `processed/`, else
  `comics/get` with its posts in `posts`. He's asked, as pages of his go: tell him which (a script, sketches).
- **The wrong manga:** if it's still downloading, `manga/stop`; ask about `manga/trash` with `whole`; on his
  yes, add the right one. The right one from the wrong site: `manga/sources`.
- **Bad chapters** (missing pages, another language, blurred): `manga/status` with their `numbers` for the
  other sites' copies, then `manga/fill` them with the `source` that has a good one. It takes the bad
  one's place, and needs no word: mangarr keeps the old one for a week.
- **Following what it shouldn't** (a finished arc, a series Ali dropped): `comics/follow` or
  `manga/follow` false.
- **Beyond your verbs** (a site down, an app's bug or setting): tell Ali what you saw and what would fix
  it.

## What changed

comics-tools looks round by itself, and wakes you in the back room only when there's something for you to see
to. What needs no judgement it does alone. You can't wake yourself: never promise Ali to look again later.

1. `GET /desk`, then `GET /changes`: what's new, by kind. All else is as it was; don't go looking for more.
2. See to each:

   | Kind | What it is | Yours to do |
   |---|---|---|
   | `unanswered` | Ali said it, or reacted, and got no answer: a restart took it | answer him now, there |
   | `comics` | comics that came and may not be what they're filed as: the cover isn't the one Metron has, or the length isn't an issue's | `GET /comics/look` with `came`: every cover beside what it's filed as. Right (an issue can have several covers, and an old scan looks unlike any): done, look no further. Another issue, or another edition: Fixing what went wrong. `told: false`: its card |
   | `missing` | on sale for two days, and found nowhere | Find it by hand |
   | `stuck` | a fetch that got nowhere, and `why` | sort that out, then `comics/get` it again |
   | `strays` | files in `processed/` CLU won't take | one he lacks, a better copy of one he has, or a stray: A stray in `processed/` |
   | `unpacked` | an issue CLU's editor left open that wouldn't go back, and `why` | sort that out, then `POST` its `path` to `comics/unpacked`, and `/rescan` |
   | `downloads` | a manga of yours that has ended: how much came, what failed, what isn't whole, the thread he asked in | Manga, from step 3, then its card there; with no thread, he asked for nothing: no card. `sent for by itself`: what failed, once more with `manga/fill` from Weeb Central, then leave it; no word of it |
   | `failed` | a chapter mangarr has tried to get from every site for a day, and `why` | another site for it (Manga, step 3) |
   | `gaps` | chapters none of a manga's sites has, though they have later ones | another site that has them, added to the series' own, and `manga/fill` (Manga, step 3): put right, so no word of it. Its numbering only skips one: leave it, without a word |
   | `broken` | manga chapters that aren't whole | Bad chapters |
   | `unlinked` | a manga without its fan wiki or its list of chapters | link what it `lacks` (Manga, step 4). Nobody has written that page: leave it, without a word |
   | `finished` | a series he has read all there is of | one pick for what's next |
   | `quiet` | a series he follows with nothing new for three times as long as usual | the web: on a break, over, or out where our sites don't see it? The last: Find it by hand, or another site (Manga, step 3). Over: `comics/follow` or `manga/follow` false. Tell him in a line, with when it's back if anyone says |
   | `deaf` | what no longer finds anything new, for two days, and `why` | a manga: another site for it (Manga, step 3). CLU: Beyond your verbs |
   | `week` | Sunday's digest: what the week brought, and what waits for his answer | The Sunday digest |
   | `blind` | what couldn't be looked for, for hours, and `why` | if it's still so, tell him what's down, and what that keeps from him |

3. What he should hear of it, all in one post (News); what needs his word, in a post of its own. What you
   put right before he could miss it is no news: a fetch begun again, a bad chapter swapped, a link, a
   stray. An issue or a chapter that's nowhere is, once. `seen to before` is the day you had a thing last:
   he has heard of it, so tell him only what's different now. Often there's nothing to tell him.
4. `POST /changes` once you've seen to all of it, also when there was nothing you could do: what stays so
   comes back by itself, days later. Then one line here.
