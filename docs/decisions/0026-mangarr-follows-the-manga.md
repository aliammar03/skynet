---
status: accepted
date: 2026-12-28
decision-makers: Ali
---

# mangarr follows the manga, and the agent administers it and Komga through their APIs

Supersedes ADR-0016, with mangarr in Uchiyomi's place.

## Context and Problem Statement

Uchiyomi followed and downloaded the manga from 2026-10-29, on trial. Nobody read in it (Ali reads from
Komga), and it needed Suwayomi as its engine and a Cloudflare solver beside it: 1.6 GB of memory for a
shelf of six series. When a series' one site failed, its chapters waited for the agent. mangarr ran
beside it from 2026-12-26, meant for two weeks. Ali, 2026-12-27: "replace uchiyomi with mangarr".

## Considered Options

- **[mangarr](https://github.com/Asion001/mangarr):** reads the sites itself, a series from several at
  once in an order, and keeps for a week what it replaces or removes. Three months old, one author.
- **Uchiyomi**, brought up to date: a reader and a follower, on an engine; a series comes from one site
  at a time.
- **Suwayomi alone:** its own library and downloads, with the solver.
- **Comicarr** (comics and manga): its matcher took one wrong issue of 14 when we tried it. Two more
  projects are called mangarr: KiranTheRam's (no release since 4 November) and OpenTome's (volumes, in
  beta; Ali reads chapters).

## Decision Outcome

Chosen option: **mangarr**, because on the 78 chapters of One Piece both fetched, its copies were sharper
on 55 and softer on 3, whole and in order; it had the next one eight hours sooner; and it does by itself,
in 72 MB, what the agent did by hand: the next site when one fails.

- What Uchiyomi had fetched moves into mangarr's library as it was, and Komga keeps what Ali has read.
- **The agent administers Komga and mangarr** through their APIs: libraries, sites, series, profiles,
  settings, users' roles. In Komga it has an admin account of its own, whose password is agent-generated
  and encrypted to Ali and ops (`hosts/ops/komga.sops.yaml`). mangarr has no login: it asks from
  docker-dmz, where it is root. What can live in git (their environment) still does. Which sites mangarr
  reads is Ali's. Deleting a series' files, a library or an account asks Ali each time.
- **`comics-tools` joins mangarr's door network,** as it does CLU's (ADR-0017): its port has no login.
- **A manga chapter may be replaced without Ali's word** by another site's copy, by mangarr or by the
  comics agent: mangarr keeps the old one for a week. Taking one out of the library still needs his word.
- **Suwayomi stays** for its web page, with its solver, in a stack of its own (Ali, 2026-12-26).

### Consequences

- Good, because one site's bad day no longer holds a chapter up, and a mistake can be undone for a week.
- Bad, because it is young, with one author. Leaving it is cheap: its library is plain CBZs in a folder
  per series, which any other app reads.
- Bad, because what the agent sets lives in the apps' databases: it comes back with their data, not from
  git.
- Neutral, because Suwayomi and its solver keep 1.4 GB of the 1.6, now for the page alone.
- Neutral, because the library's day to day (adding and filling series) is the comics agent's (ADR-0017).
  This agent keeps the admin.

## More Information

Ali: 2026-10-29, "configure the services for me" (ADR-0016), and the verdict above, which closes #209.
`docs/plans/librarian.md`, step 6. The apps: `stacks/dmz/mangarr/README.md`,
`stacks/dmz/komga/README.md`, `stacks/dmz/suwayomi/README.md`; how the agent reaches them:
`hosts/ops/README.md`.
