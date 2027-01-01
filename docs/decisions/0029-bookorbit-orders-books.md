---
status: accepted
date: 2027-01-01
decision-makers: Ali
---

# BookOrbit orders books, and the comics librarian is the books' too

Adds to ADR-0027 (the comics agent) and ADR-0028 (the agent's admin account in BookOrbit).

## Context and Problem Statement

Ali reads his books in BookOrbit (`stacks/dmz/bookorbit`), from Calibre's library, where he adds each one by
hand. Of comics and manga he says what he wants, and it's fetched, checked and on his shelf (ADR-0027). Ali,
2027-01-01: "plan a similar agent for books, like we have for comics".

## Considered Options

- **What finds, fetches and files a book:**
  - **BookOrbit itself:** it searches Newznab indexers, hands the best post to SABnzbd, checks what came
    against the order and files it. Rehearsed from end to end (`stacks/dmz/bookorbit/test`).
  - **[Bindery](https://github.com/vavallee/bindery),
    [Bookshelf](https://github.com/pennydreadful/bookshelf) or
    [LazyLibrarian](https://gitlab.com/LazyLibrarian/LazyLibrarian):** they follow authors, order and file.
    A second library app beside BookOrbit, and the two to be kept in step.
  - **[Shelfmark](https://github.com/calibrain/shelfmark)** only searches and fetches;
    **[Calibre-Web Automated](https://github.com/crocodilestick/Calibre-Web-Automated)** takes in what it's
    given; **Readarr** is retired.
- **Who Ali talks to:** the comics agent, in one more channel; or an agent for books alone, which wouldn't
  know his comics and needs a login of its own.
- **Its hands:** verbs in `comics-tools`, as for comics; or an MCP server for BookOrbit
  ([`bookorbit-mcp`](https://github.com/joshstrange/bookorbit-mcp), and others of that name), which would put
  the key in the agent's hands, and can't pick a post or let in a held book.

## Decision Outcome

Chosen option: **BookOrbit orders, and the comics librarian is the books' too, through `comics-tools`**,
because one app then holds the shelf, his place and the orders, and one agent knows all he reads.

- **A library of its own:** what BookOrbit fetches goes into a library beside Calibre's. The books he has stay
  in Calibre, which BookOrbit still can't write to.
- **SABnzbd downloads,** as for comics (`stacks/dmz/clu`). BookOrbit reaches it on a network only the two
  share: on SABnzbd's other one sits CLU, which has no login.
- **The agent's admin account sets it up** (ADR-0028): the libraries, the sources, SABnzbd, the rules. Ali types
  in the indexers' keys. ADR-0028 has the books out of its reach; the new library isn't, so taking a book or
  the library itself out asks Ali each time.
- **The librarian** gets a channel more, `#books`, and a skill for books. `comics-tools` holds BookOrbit's key,
  which Ali makes under his own account, and the rules: is what came whole, what's next in a series, what's out
  today. What ADR-0027 says of Ali's word, of what wakes the agent and of what it may look at holds for books.
- **Without his word:** all it takes to shelve a book he asked for; the next in a series he's reading; a new one
  in a series he's in or by an author he follows, from its release day; another copy for one that isn't whole;
  series, numbers and titles put right in BookOrbit, never in Calibre; the covers of new books. Taking a book out
  always asks, and its file is kept 30 days.
- **An update to BookOrbit is tried before it merges:** CI has it order books from a pretend indexer.

### Consequences

- Good, because a book he asks for needs no hand of his, and there are no two apps to keep in step.
- Good, because it needs no new agent, login or subscription.
- Bad, because BookOrbit is young: begun in May 2026, most of it one developer's. The books are plain files in
  plain folders; his places and ratings would go with it.
- Bad, because `comics-tools`, a program of our own, grows by a part for books.
- Bad, because the same two indexer accounts serve CLU, the household's AIOStreams and now BookOrbit: their daily
  limits are shared.

## More Information

Ali, 2027-01-01: his sixteen answers, in #323. The apps: `stacks/dmz/bookorbit/README.md`,
`stacks/dmz/clu/README.md`; the librarian: `stacks/dmz/comics-agent/README.md`.
