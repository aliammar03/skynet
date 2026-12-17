---
status: accepted
date: 2026-12-17
decision-makers: Ali
---

# The agent tunes the household's AIOStreams configuration through its API

## Context and Problem Statement

Ali asked (2026-12-17) for "the ultimate aiostreams setup". He built the configuration himself from
the agent's steps (TorBox, Infuse on the Apple TV and the phones, Tamtaro's template), then asked
the agent to test the sorting and "how much of this shit can you configure yourself?". After the
answer: "write the account PR".

The configuration lives in AIOStreams' database, encrypted with its own password, and it holds the
household's service keys. On this instance a save also needs a signed-in session: the configure page
requires sign-in, which turns on AIOStreams' config-write gate. A configuration's UUID and password
read it, but a save without a session is refused. The agent had no session, so it could test, and
Ali had to click every change.

## Considered Options

- Ali saves each change in the configure page while the agent tests. It works, but every round waits
  on Ali.
- The agent uses Ali's own sign-in. That is an admin session over the whole instance.
- The save gate off. On a public instance, anyone could then create configurations.
- An Authelia identity for the agent, signing in to AIOStreams by OIDC. Ali would still add it to
  Authelia's users file, and each session would need a browser's sign-in flow.
- A local login of the agent's own with permission `none`: sign-in and saves, no dashboard. Ali
  wanted the dashboard too ("add the ability to open the dashboard's settings. That could help with
  tuning further"), and AIOStreams has no permission between the two.
- A local login of the agent's own, an admin.

## Decision Outcome

Chosen option: a **local login `skynet`, an admin**.
- **What it does with it:** reads the dashboard (settings, analytics, logs, live streams) and edits
  the configurations it holds the password of. An instance setting changes in the stack's compose,
  by PR, so git keeps describing the instance (rule 2); in the dashboard, only what changes nothing
  lasting, such as running a task now. A throwaway instance confirmed before this record that a
  save needs a signed-in session, which is what the login is for.
- **The household's configuration** is saved to that account once, with the password Ali gave in
  chat. Afterwards the account opens it without asking him again.
- **How it changes:** toward the goals Ali sets in chat (what should rank first, what to drop), one
  change at a time. Each is tested before and after on a fixed set of titles through the Search API,
  and reported with what moved. The configuration's keys stay inside the process that changes and
  saves it: never printed, never in a file. Only the old values of the fields a change touches are
  kept, so it can be put back.
- **What stays Ali's:** the services and their keys, the password and the share alias, Infuse's
  settings, and deleting a configuration.
- **The password:** agent-generated into `hosts/ops/aiostreams.sops.yaml`; Ali copies it into
  `AIOSTREAMS_AUTH`. ops renders the sign-in body for the agent's calls.

### Consequences

- Good, because tuning moves at the speed of a chat, measured before and after, without Ali clicking,
  with the dashboard's numbers (each addon's timings and failures) behind each change.
- Bad, because an admin login of the agent's own sits on a public instance. Its password is 48
  random hex characters, and taking `skynet` out of `AIOSTREAMS_AUTH` ends it; removing its saved
  entry takes the household's configuration back.
- Bad, because an admin could change instance settings in the dashboard, where git wouldn't see
  them. This record keeps those in compose.
- Bad, because one more credential can edit the household's configuration, keys included.
- Bad, because what the agent sets lives in AIOStreams' database. It comes back with the stack's
  backup; git records the account, not the settings.

## More Information

Ali, 2026-12-17. The account: `hosts/ops/README.md`, `stacks/dmz/aiostreams/README.md`.
