---
status: accepted
date: 2027-01-01
decision-makers: Ali
---

# The agent administers BookOrbit through its API, with an admin account of its own

## Context and Problem Statement

BookOrbit (`stacks/dmz/bookorbit`) keeps its accounts, libraries and settings in its database and
takes none of them from git. With BookOrbit up, Ali asked the agent to "add my books" (2027-01-01).
It couldn't: only an administrator makes a library, and the one account was his.

## Considered Options

- **Ali makes each change in the app,** from the agent's steps. It works, but everything waits on him.
- **An API key made under Ali's account.** BookOrbit has them, full admin rights included. What the
  agent did with it would go down as Ali's doing.
- **Writing to its database** as root on docker-dmz. That goes round the app's own checks and its
  audit log, and can break with any update.
- **An administrator account of the agent's own,** as it has in Komga (ADR-0026).

## Decision Outcome

Chosen option: **an administrator account of the agent's own, `skynet`**, because BookOrbit then
shows who did what, and Ali can end it in the app.

- **What it does with it:** makes the library, and sets up the rest as Ali asks in chat. What can
  live in git (the stack's environment) still does.
- **What stays Ali's:** his account and his reading, and the login of any outside service (a mail
  server, a book indexer, an AI provider). Deleting a library, a book's entry or an account asks him
  each time, since the reading progress in it goes too.
- **The books are out of its reach here:** BookOrbit has Calibre's library read only.
- **The password** is agent-generated, in `hosts/ops/bookorbit.sops.yaml`, encrypted to Ali and ops.
  Only an administrator makes another, so Ali makes the account, once, and its invitation takes that
  password.

### Consequences

- Good, because what Ali asks for in chat gets done there.
- Bad, because BookOrbit has a second administrator, whose password is on ops. Ali ends it under Users
  in BookOrbit.
- Bad, because what the agent sets lives in BookOrbit's database: it comes back with the stack's
  backup, not from git.

## More Information

Ali, 2027-01-01: "open a PR that gives you your own admin login to BookOrbit". The account:
`hosts/ops/README.md`, `stacks/dmz/bookorbit/README.md`.
