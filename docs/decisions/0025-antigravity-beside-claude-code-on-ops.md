---
status: accepted
date: 2026-12-27
decision-makers: Ali
---

# Antigravity's CLI beside Claude Code on ops, for Ali by hand

## Context and Problem Statement

Ali wants Google's Antigravity on ops, with sessions like `skynet-claude`'s. The agent stays Claude
Code (ADR-0007).

## Decision Outcome

Chosen option: Antigravity's CLI (`agy`), run as user `skynet` in named sessions (`skynet-agy
<name>`) that only Ali starts, because its IDE needs a desktop and ops has none. It works under
`AGENTS.md`, which it reads itself, and Claude Code's deny rules (`.claude/settings.json`) are its
own too. Discord, the unattended runs and the merge window stay Claude Code's.

### Consequences

- Good, because one contract and one deny list bind both agents.
- Bad, because a second company's agent holds what `skynet` holds: the GitHub token, and root on the
  hosts in ADR-0022. Its sessions can also be driven from Ali's Google account (remote control).
- Bad, because Claude Code's auto-mode check doesn't cover it: what isn't denied is up to Antigravity's
  own check and Ali's answers.

## More Information

Ali, 2026-12-27, in chat; PR #268. Its sessions: `hosts/ops/README.md`.
