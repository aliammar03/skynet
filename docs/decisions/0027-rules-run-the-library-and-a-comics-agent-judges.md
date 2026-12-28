---
status: accepted
date: 2026-12-28
decision-makers: Ali
---

# Rules run the library day to day, and a comics agent judges and talks

Supersedes ADR-0017, and holds its rulings since in one place.

## Context and Problem Statement

From 2026-11-05 a comics agent, Codex on Ali's idle ChatGPT subscription, ran CLU and the manga app through
a fixed list of verbs, by prompts on a schedule, and took a ✅ for a yes. In seven weeks 219 of its 253
scheduled turns found nothing new, what was broken went unnoticed or was reported 128 times to nobody, and
one of Ali's six approvals came to anything. Ali, 2026-12-27: "I want to interact with the agent as natually
as possible, give it the required eyes, ears and hands", and "If nothing changed then no point running."

## Considered Options

- **Who does the routine:** rules, in `comics-tools`; the model, on a schedule; CLU alone (it matches,
  files, swaps and tags, with no check for missing pages, a wrong cover, or its own sync being off);
  Comicarr (comics and manga, with tools for agents; its matcher took one wrong issue of 14 on our posts).
- **How Ali reaches the agent:** OpenAB (a thread per conversation, a Codex session per thread,
  allowlists); codex-discord-mcp (one session per channel); a bot of our own.
- **The model's home:** Codex on Ali's ChatGPT subscription; the Skynet agent, whose budget is Ali's Claude
  plan.
- **Its hands:** `comics-tools`, a program of our own with a fixed list of verbs; the agent on CLU's network
  with curl (CLU's internal port has no login, and one route rewrites every setting); an MCP server (more
  code).

## Decision Outcome

Chosen option: **`comics-tools` runs the library by rule, and a comics agent judges and talks**, because the
routine has one right answer, which costs no model turn and can be tested; what's left is what a model is
for.

- **The agent** is Codex on Ali's ChatGPT subscription, in `#comics` through OpenAB, its model chosen in the
  arena (ADR-0018). Its skill holds rules, not cases. It holds no app's key, runs when Ali writes or when
  something has changed that needs it, and can schedule nothing itself.
- **`comics-tools`** holds the keys and offers the agent a fixed list of verbs, at most 360 grabs an hour.
  It's the one thing besides the doors on CLU's network, and on mangarr's (ADR-0026). By itself it fetches,
  tests, files and swaps comics, looks round for what has changed, and wakes the agent for what no rule
  settles. It keeps a ledger of what came, was swapped, taken out or put back.
- **Ali's word** is his own words, or a reaction. The agent reads what he means; `comics-tools` reads the
  message back from Discord, and does only what he asked for himself or was asked about by name. A no is
  kept, an undo is his for the asking, and what can't be undone is always asked first.
- **Without his word:** an issue he lacks; a copy proven better (whole, in colour if his was, nothing of his
  lost but a scanner's credits, and his wasn't whole, was less sharp, or was a second copy of another
  issue); a file that isn't in the library, out of CLU's `processed/`.
- **He hears** what landed, what broke or is fixed again, what needs his word, and on Sundays the week in
  one post. Nothing else.
- **Nobody looks inside a title rated 18+:** what the agent sees goes to OpenAI, what he's shown to Discord.
- **No door, no DNS name, no Gatus row:** its containers' health checks watch it, and `comics-tools` tells Ali
  when the agent can't be woken.

### Consequences

- Good, because a week in which nothing changes costs no model turn, and each rule has a check that CI runs.
- Good, because a page that fools the model can take nothing out of the library that Ali wasn't asked about.
- Bad, because `comics-tools` is a large program of our own (3,000 lines), beside CLU's patches
  (`stacks/dmz/clu/patches`, until CLU ships them).
- Bad, because it is a second agent with its own contract (`stacks/dmz/comics-agent/agent/`). Library changes
  are its work; the Skynet agent's are read-only checks, PRs, and the apps' admin (ADR-0026).

## More Information

Ali: 2026-10-30 (the agent; its exit test passed 2026-11-04), and his rulings from 2026-11-03 to 2026-12-27.
The seven weeks and the design: #257 and #264; what carried it out: #256, #261, #270, #271, #272, and the PR
that adds this record. The stack: `stacks/dmz/comics-agent`.
