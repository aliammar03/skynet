---
status: accepted
date: 2027-01-02
decision-makers: Ali
---

# Z-Library stands behind Usenet, through a plugin in BookOrbit that updates itself

Adds to ADR-0029 (BookOrbit orders books).

## Context and Problem Statement

BookOrbit orders books from two Usenet indexers, and can't get what neither has. It takes more sources as
plugins: one file of someone else's code each. Ali, 2027-01-01: "add this plugin too", of
[bookorbit-zlib-plugin](https://github.com/thetoadsage/bookorbit-zlib-plugin).

## Considered Options

- **Where it stands:** behind Usenet, or beside it. Its releases state their title and author, which scores
  them above nearly every Usenet post: beside it, it would come first, and its accounts have a daily limit.
- **Its updates:** installed by BookOrbit as they come out, or by hand, each read first, as the agent advised.

## Decision Outcome

Chosen option: **behind Usenet, updating itself**, because Ali wants it as a backup, and kept current without
him.

- **When it's used:** BookOrbit takes a book from it only when no Usenet release is good enough, and then an
  EPUB alone. A PDF or a MOBI there waits for a person.
- **The account** is Ali's, and he types its login into BookOrbit.
- **The plugin was read before it went in** (0.1.14): it speaks to the Z-Library address in its settings and to
  its cover server, and to nothing else. BookOrbit checks each update against its author's signature.

### Consequences

- Good, because a book that isn't on Usenet can still come.
- Bad, because BookOrbit doesn't wall a plugin off: it can do what BookOrbit can, the other sources' keys and
  the library *Books* included, and whoever holds its author's signing key can change it from one day to the
  next. Calibre's books are read only even so.
- Bad, because Z-Library sees each book that's searched for, and has its addresses seized now and then. Without
  it, orders go on from Usenet.

## More Information

Ali, 2027-01-02, in chat: "install the Z-Library plugin as a backup to usenet. keep automatic updates." How it's
set up: `stacks/dmz/bookorbit/README.md` → Ordering.
