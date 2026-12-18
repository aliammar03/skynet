---
status: accepted
date: 2026-12-18
decision-makers: Ali
---

# The agent tunes the household's aiometadata configuration through its API, with the instance's admin key

## Context and Problem Statement

aiometadata gives Infuse its titles, seasons and episode numbers through AIOStreams. On the four test
shows (Courage the Cowardly Dog, The Powerpuff Girls, SpongeBob, Johnny Bravo), many of the misses
left after tuning AIOStreams (ADR-0023) are numbering. For example, Infuse's S5E4 is one story while
the releases' S05E04 is another, because the releases follow another TVDB episode order. aiometadata
sets that order per show, but only in its own configuration, which ADR-0023 doesn't cover. Ali
(2026-12-18): "let's add access to aiometadata, tune that shit too".

aiometadata keeps each configuration under a UUID with its own password. Its API loads and saves a
configuration with that pair (`POST /api/config/load/<uuid>`, `PUT /api/config/update/<uuid>`). But
this instance sets `AUTH_REQUIRE_SIGNIN`: its config API answers only a signed-in session, or a request
carrying the instance's admin key (`x-admin-key`). The pair alone is refused ("Sign-in required").
Accounts sign in only through Authelia (OIDC).

## Considered Options

- Ali sets each episode order in the configure page while the agent scores it. It works, but every
  round waits on Ali.
- An Authelia identity for the agent, owning the configuration. Ali would add a user to the apps'
  Authelia, and each session would need a browser's sign-in flow scripted.
- The configuration's UUID and password, with the instance's admin key (`ADMIN_KEY`, in
  `stacks/dmz/aiometadata/secret.sops.env`), held in sops for the agent.

## Decision Outcome

Chosen option: **the configuration's UUID and password, with the instance's admin key**.
- **What the key opens:** the whole instance, every configuration and the dashboard. The agent uses it
  only to pass the sign-in gate on the household configuration, which it loads and saves with that
  configuration's own password. No other configuration is read or changed, and nothing changes in the
  dashboard: an instance setting changes in the stack's compose, by PR.
- **How it changes:** toward the goals Ali sets in chat, such as an episode order per show, one change
  at a time. Each is tested before and after on the four test shows (episode titles against the
  releases', and the AIOStreams bench), and reported with what moved. The configuration's keys stay
  inside the process that changes and saves it: never printed, never in a file. Only the old values of
  the fields a change touches are kept, so it can be put back.
- **What stays Ali's:** the configuration's API keys and services, its password, the admin key,
  aiometadata's instance settings (the stack's compose, by PR), and deleting a configuration.
- **The three values:** in `hosts/ops/aiometadata.sops.yaml`. Ali types in the pair and copies the
  key from the stack's file. ops renders them for the agent's calls.

### Consequences

- Good, because a numbering fix is tested and applied at the speed of a chat.
- Bad, because the agent's host holds an instance-admin key, wider than the task. Rotating
  `ADMIN_KEY` in the stack's file ends it, as does changing the configuration's password.
- Bad, because what the agent sets lives in aiometadata's database. It comes back with the stack's
  backup; git records the access, not the settings.

## More Information

Ali, 2026-12-18 (#249). Amended the same day, before it took effect: the pair alone met the sign-in
gate, and Ali chose the admin key over an Authelia identity for the agent. The access:
`hosts/ops/README.md`.
