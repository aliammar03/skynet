---
status: accepted
date: 2027-01-02
decision-makers: Ali
---

# The librarian tells the news itself, in its own voice and on cards

Adds to ADR-0027 (rules run the library, and a comics agent judges and talks).

## Context and Problem Statement

What a rule brought, `comics-tools` posted by itself, in one fixed wording that cost no model turn, and the agent
answered short and plain. Ali, 2027-01-02: "want the bot to be more expressive, have more personality, overhaul how
the messages look, a couple extra tokens and usage for this can't hurt".

## Considered Options

- **Who tells the news:** the agent, woken for it, or `comics-tools`, with more wordings to draw from. That costs
  nothing, and soon reads like what it is.
- **How a message looks:** Discord's embeds under plain words, its newer components (freer layouts, but the phone's
  notification of such a message is empty), or pictures with the words drawn on them, which can't be tapped, searched
  or read aloud.

## Decision Outcome

Chosen options: **the agent tells it, and `comics-tools` makes the cards**, as Discord's embeds.

- **News waits for the agent,** who tells it in its own words: at once where Ali asked for the thing, else by day, and
  all there is in one post. What it hasn't told within the hour goes out as it stands, so nothing hangs on the model.
- **It's woken up to twelve times a day** for what's new, not eight. Without news it still isn't woken at all.
- **The agent names what a card is of;** its cover, its facts and its link are looked up, not left to what a model
  remembers.
- **Its character** (`stacks/dmz/comics-agent/agent/AGENTS.md` → Who you are) is a person's, with opinions and jokes,
  and true first: what it doesn't know it looks up, or says so.

### Consequences

- Good, because a chat with it reads like one with somebody who knows him, and a cover says at a glance what came.
- Bad, because news costs model turns where it cost none: a little under 1% of the plan's five-hour window each time.
- Bad, because news can be up to an hour later than before when ChatGPT is away.

## More Information

Ali, 2027-01-02, in chat. What a message is made of: `stacks/dmz/comics-agent/README.md` → How it looks.
