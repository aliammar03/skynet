---
status: superseded by ADR-0027
date: 2026-11-05
decision-makers: Ali
---

# A comics agent of its own runs the library's day to day

## Context and Problem Statement

CLU needed eight fixes and still needed judgment: which volume, a series posted under another name,
a post damaged at upload against its repost, the right edition, digital over scan. Ali
(2026-10-30): "comics are really just gonna need a nanny llm agent". His Codex subscription sat
idle.

## Considered Options

- **Discord to the agent:** OpenAB (a thread per conversation, a Codex session per thread,
  allowlists, scheduled prompts); codex-discord-mcp (one session per channel); a bot of our own.
- **The model's home:** Codex CLI on Ali's ChatGPT subscription; the Skynet agent through its
  Discord plugin (its budget is Ali's Claude plan).
- **Its hands:** `comics-tools`, a program of our own with a fixed list of verbs; the agent on CLU's
  network with curl (CLU's internal port has no login, and one route rewrites every setting); an
  MCP server (more code).

## Decision Outcome

Chosen option: a **comics agent** of its own: Codex CLI on Ali's ChatGPT subscription, in Discord
through **OpenAB** (`#comics`, its desk thread), with a skill for comics and manga. It adds and
fills series and grabs by itself, at most 360 grabs an hour; swaps and deletions wait for Ali's ✅.
It holds no key: **`comics-tools`**, beside it, holds them and offers a fixed list of verbs, and is
the one thing besides the doors on CLU's network. Because the judgment calls need a model, and
Ali's idle subscription runs it, not the Skynet agent's budget.

### Consequences

- Good, because the agent itself stays off CLU's network and holds no key.
- Bad, because `comics-tools` and CLU's patches (`stacks/dmz/clu/patches`, until CLU ships them)
  are programs of our own.
- Bad, because it is a second agent with its own contract (`stacks/dmz/comics-agent/agent/`).
  Library changes are its work; the Skynet agent's are read-only checks and PRs.

## More Information

Ali, 2026-10-30; the plan PR #138 (2026-11-03); its exit test passed 2026-11-04. Its model is Sol at
high effort, chosen in the arena (ADR-0018; Ali, 2026-11-05). The stack: `stacks/dmz/comics-agent`.

Ali's rulings since:
- 2026-11-03: no door, no DNS name and no Gatus row for its stack; its containers' health checks
  and the morning report watch it.
- 2026-11-04: a stray in CLU's `processed/` (a duplicate, another series' issue) goes to CLU's
  trash without a ✅, since nothing in the library is removed.
- 2026-11-05: its skill holds rules, not cases; a case it once met becomes a round of the arena's
  comics test.
- 2026-12-27: no more ✅. He says it in his own words and the agent reads them; `comics-tools` reads them
  back from Discord, and does only what he asked for himself or was asked about by name. What can't be
  undone is always asked first. A no is kept, and an undo is his for the asking. Its schedules run in a
  thread of their own, and the desk hears only the news.
- 2026-12-27: a copy proven better goes in without his word: whole, in colour if his was, nothing of his
  lost with the old one but a scanner's credits, and his wasn't whole, was less sharp, or was a second copy
  of another issue. `comics-tools` proves it, by looking at both page by page, which takes Pillow beside
  the standard library, in an image of its own. What it or the agent looks at is never rated 18+: the
  agent's looks go to OpenAI.
- 2026-12-27: it's woken only when something has changed that needs it: "If nothing changed then no point
  running." `comics-tools` looks round without a model, does what a rule can do, and writes one prompt
  for the rest. The patrol, the morning report, the weekly upgrades and the agent's own follow-ups are
  gone, and it can schedule nothing itself. `comics-tools` also tells Ali when it can't be woken.
