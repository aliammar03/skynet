# Manga in mangarr

mangarr reads a few manga sites itself. A series comes from several of them at once, in an order: the
first that has a chapter gives it, the others stand in where it has none or its copy fails. It fetches
new chapters as they come out. Which sites it reads is Ali's call: tell him what's missing; never ask
for one to be added on your own.

## Choosing the sites and their order

Sites differ from series to series, and from chapter to chapter within one: measure, don't assume.
`manga/compare` reads each site's copy, nothing added: the work, its chapters and who translates which,
and pages of the chapters you name.

- **The same work?** Titles collide: check the author, the status and the chapter range, against
  AniList's under `works` too.
- **The same numbers?** Chapter 40 must be the same chapter everywhere: a site that counts volumes as
  chapters, or by posting order, shows in its `first`, `last` and `chapters`, and in how many pages the
  same number has. Leave that site out altogether: its copy would be filed as another chapter.
- **The official translation first, once it's out:** Ali reads the fans' while a chapter is new, and wants
  the official one in the long run. Weeb Central's copy says which chapters it has that in (`official`):
  with any, it goes first, unless another site's official pages are sharper. What isn't official yet comes
  from the fans all the same: mangarr passes small pages over for the next site's.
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
- **The official translation comes by itself:** a chapter that was the fans' when he got it gives way to Weeb
  Central's official copy once that's there, some weeks after its volume is out in English: for a weekly
  manga that's a year and a half or so after the chapter. `manga/status` says which aren't in it yet. Where
  it was out already, `manga/fill` it from there. He'd rather keep a series in the fans': take Weeb Central
  off its sites (`manga/sources`).
- **A better copy of a chapter he has:** `manga/fill` with its `numbers` and the `source` that has it. His
  old one is kept for a week. No site's copy takes that one's place by itself any more, but for the official
  translation.
- `manga/sources` changes the sites, or their order: name all it's to have. The chapters it follows are
  fetched again where the new first one has them, so for a few chapters `manga/fill` with a `source` is
  the lighter way.
- A chapter's own title and summary come from the series' fan wiki, once it's linked (`manga/wiki`); the
  sites know only the series. A chapter the wiki hasn't written yet is filled in later, by itself.
- Gaps no site fills: report them by number. A series may skip numbers on purpose (an extra, a
  renumbering); say so when the sites agree.
