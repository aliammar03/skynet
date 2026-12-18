---
status: accepted
date: 2026-12-18
decision-makers: Ali
---

# The agent tunes the household's aiometadata configuration through its API

## Context and Problem Statement

aiometadata gives Infuse its titles, seasons and episode numbers through AIOStreams. On the four test
shows (Courage the Cowardly Dog, The Powerpuff Girls, SpongeBob, Johnny Bravo), many of the misses
left after tuning AIOStreams (ADR-0023) are numbering. For example, Infuse's S5E4 is one story while
the releases' S05E04 is another, because the releases follow another TVDB episode order. aiometadata
sets that order per show, but only in its own configuration, which ADR-0023 doesn't cover. Ali
(2026-12-18): "let's add access to aiometadata, tune that shit too".

aiometadata keeps each configuration under a UUID with its own password. Its API loads and saves a
configuration with that pair (`POST /api/config/load/<uuid>`, `PUT /api/config/update/<uuid>`). An
account can own a configuration instead, but accounts sign in only through Authelia (OIDC).

## Considered Options

- Ali sets each episode order in the configure page while the agent scores it. It works, but every
  round waits on Ali.
- An Authelia identity for the agent, owning the configuration. Ali would add a user to the apps'
  Authelia, and each session would need a browser's sign-in flow scripted.
- The configuration's UUID and password, held in sops for the agent.

## Decision Outcome

Chosen option: **the configuration's UUID and password, held in sops for the agent**.
- **How it changes:** toward the goals Ali sets in chat, such as an episode order per show, one change
  at a time. Each is tested before and after on the four test shows (episode titles against the
  releases', and the AIOStreams bench), and reported with what moved. The configuration's keys stay
  inside the process that changes and saves it: never printed, never in a file. Only the old values of
  the fields a change touches are kept, so it can be put back.
- **What stays Ali's:** the configuration's API keys and services, its password, aiometadata's
  instance settings (the stack's compose, by PR), and deleting a configuration.
- **The pair:** in `hosts/ops/aiometadata.sops.yaml`, which Ali types in. ops renders it as the body
  of the agent's calls.

### Consequences

- Good, because a numbering fix is tested and applied at the speed of a chat.
- Bad, because one more holder of the configuration's password: the agent's host. Changing the
  password in aiometadata ends it.
- Bad, because what the agent sets lives in aiometadata's database. It comes back with the stack's
  backup; git records the access, not the settings.

## More Information

Ali, 2026-12-18. The access: `hosts/ops/README.md`.
