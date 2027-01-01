# Manga in mangarr

mangarr reads a few manga sites itself. A series comes from several of them at once, in an order: the
first that has a chapter gives it, the others stand in where it has none or its copy fails. It fetches
new chapters as they come out.

Which of its sites a series comes from is yours to choose, and to change when they fall short: a site more
for one series needs no word. Which sites mangarr can read at all is Ali's: tell him what's missing; never
ask for one more there on your own.

## Choosing the sites and their order

Sites differ from series to series, and from chapter to chapter within one: measure, don't assume.
`manga/compare` reads each site's copy, nothing added: the work, its chapters and who translates which,
and pages of the chapters you name.

- **The same work?** Titles collide: check the author, the status and the chapter range, against
  AniList's under `works` too.
- **The same numbers?** Chapter 40 must be the same chapter everywhere: a site that counts volumes as
  chapters, or by posting order, shows in its `first`, `last` and `chapters`, and in how many pages the
  same number has. Leave that site out altogether: its copy would be filed as another chapter.
- **The official translation, once it's out:** Ali reads the fans' while a chapter is new, and wants the
  official one as soon as there is one, also where the fans' pages are sharper. Weeb Central's copy says which
  chapters it has that in (`official`), in the book's full-size pages. With any, name it among the sites:
  those chapters come from there, wherever it stands, so put it last. Leave it out only where another site has
  the official translation too, and sharper: then that one goes first.
- **For a manga that's still coming out, a site with the publisher's own copies first:** among its translators
  are MANGA Plus, VIZ Media or Official (MangaDot has most). There the fans' copy comes first, and the
  publisher's takes its place within days.
- **Then the sharpest real pages:** the most pixels; at the same pixels, the bigger file (one site can
  re-encode another's pages smaller). A copy far bigger than every other is enlarged, no sharper.
- **One translator** over a patchwork; English unless Ali says otherwise.
- **The others after it,** best first, also when they have only some of the chapters.

Add it with all of them in that order, and say in a line what's coming, from which site and why that one.
Comics go through CLU, never here.

## After adding

- `manga/status`: what he has, what it lacks and why, and what nobody asked for. With `numbers`, which
  site his copy of each is from, and every other site's. "On its way, after this: …" is a site that
  doesn't answer for now: mangarr keeps asking.
- `manga/fill` fetches what's lacking, from every site in order, the copies it had given up on too.
- **The official translation comes by itself,** in two steps. A chapter in the fans' gives way to the publisher's
  own copy within a day of a site having it: for a weekly manga that's days after the chapter, in small pages
  (784 px wide). Those give way to the book's full-size pages once Weeb Central has them, some weeks after the
  volume is out in English, a year and a half or so after the chapter. `manga/status` says which aren't in it
  yet, and which are in the small pages.
- **The small pages are too soft for him,** or he'd rather have the fans': `manga/official` with `soon: false`
  brings the fans' back, and the official waits for the book's pages. In the fans' for good: Weeb Central off
  its sites too (`manga/sources`).
- **A better copy of a chapter he has:** `manga/fill` with its `numbers` and the `source` that has it. His
  old one is kept for a week. No site's copy takes that one's place by itself any more, but for the official
  translation.
- `manga/sources` changes the sites, or their order: name all it's to have. The chapters it follows are
  fetched again where the new first one has them: a site added for a gap goes last, and what he has stays. For
  a better copy of a few chapters, `manga/fill` with a `source` is the lighter way.
- A chapter's own title and summary come from the series' fan wiki, once it's linked (`manga/wiki`); the
  sites know only the series. A chapter the wiki hasn't written yet is filled in later, by itself.
- Gaps no site fills: report them by number. A series may skip numbers on purpose (an extra, a
  renumbering); say so when the sites agree.
