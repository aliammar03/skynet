---
status: accepted
date: 2027-01-02
decision-makers: Ali
---

# MyAnonamouse's books come through the seedbox, from the house's own address

Adds to ADR-0029 (BookOrbit orders books) and ADR-0030 (Z-Library stands behind Usenet).

## Context and Problem Statement

Ali, 2027-01-02: "Also work on myanonamouse support." It's a private tracker for books and audiobooks: one
account a person, got in an interview. What a member takes has to be seeded for 72 hours, only so many torrents
may be waiting for that, and the tracker has to know the address they're seeded from. BookOrbit takes it as a
plugin, and hands the torrent to a torrent client. The lab has one, qBittorrent, which seeds our own releases and
nothing else: anything else shows the house's address, which was left to a decision.

## Considered Options

- **The house's address,** through the qBittorrent that's there.
- **A VPN** in front of it (gluetun): the other members see the VPN's address instead. It's one more
  subscription, and the tracker wants it always on, with one steady address, and its staff told.
- **TorBox,** which fetches the household's torrents: its customers share its addresses, and the tracker wants
  a member's own.
- **A torrent client of its own:** one more app, for what a second folder does.

## Decision Outcome

Chosen option: **the house's address, through the qBittorrent that's there**, because it's a closed club that
wants its members at a steady address of their own, and there's nothing more to pay for or keep running.

- **When it's used:** as the last resort, for ebooks and audiobooks: when neither Usenet nor Z-Library has a good
  copy. The librarian compares its copies with the others' and chooses; none is taken unseen. Z-Library's ten for
  the day being used up is no reason: the book waits for tomorrow's, unless Ali says he can't wait.
- **The account** is Ali's. He makes a session for BookOrbit alone and types it in. No agent opens the
  tracker's site, which forbids them: BookOrbit's plugin asks the interface the tracker offers to programs.
- **What came is seeded on** from docker-dmz, apart from the library's copy.
- **The plugin was read before it went in** (2.5.0): it speaks to the tracker alone. It updates itself, its
  author's signature checked, as Z-Library's does.

### Consequences

- Good, because a book that neither Usenet nor Z-Library has can still come, and audiobooks have a second source.
- Bad, because the members who share a torrent see the house's address, and the tracker sees each book that's
  searched for.
- Bad, because the lab opens no port: it seeds only to members it can reach itself. The 72 hours count all the
  same, but it earns little to spend on large audiobooks.
- Bad, because an AI chooses among what the plugin found. The tracker's rules allow the plugin's calls and no
  AI on the site. Ali, asked about it: "access through book orbit is fine".
- Bad, because the plugin can do all that BookOrbit can, as with ADR-0030's.

## More Information

Ali, 2027-01-02, in chat; he has an account there. The address is his choice, made by merging this record; "use
it as the last resort" is his word of the same day, once it was set up. How
it's set up: `stacks/dmz/bookorbit/README.md` → Ordering, and `stacks/dmz/qbittorrent/README.md`. The tracker's
rules can only be read with an account; these are from members' copies of them.
