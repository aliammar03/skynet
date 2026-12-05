---
status: accepted
date: 2026-12-05
decision-makers: Ali
---

# The agent administers Omada through its API

## Context and Problem Statement

Ali asked (2026-12-05) for his phone, laptop and Steam Deck to be fast on Wi-Fi. He gave the agent
"full access, diagnose and fix everything: tell me what you'd change and why, then I approve and
you implement it." He also asked for no PR per change: "we only PR when a configuration is stable
and known to be working."

Omada's controller (CT 525) runs the Wi-Fi, the two APs and the switch. Its settings live in its own
database, not in files git could hold. Until now the agent had only the exporter's viewer account,
and the controller's config was Ali's alone (`docs/lab.md`).

## Decision Outcome

Chosen option: the agent **administers Omada** through the controller's API, the one its web UI
calls. It uses an administrator account of its own, and covers the Wi-Fi networks, the radios and
roaming, the APs and the switch, and firmware.
- **The account:** Ali creates it and types its password in (`hosts/ops/omada.sops.yaml`). ops
  renders the login body for the agent's calls.
- **Each change goes ahead on Ali's go in chat.** The agent says what it would change, why, what it
  should gain and what it interrupts. After Ali's go it applies the change and measures it, and puts
  it back if it does worse. Omada's audit log records each change.
- **Git records the result, not each step.** Once a configuration is stable and known to work, one
  PR writes it down in `hosts/omada/`, each setting with its reason.
- **Changes that drop clients or links** say so before Ali's go: a radio's channel or width, a
  network's security, a reboot, firmware.
- **The switch's ports and VLANs** carry every trunk and the agent's own way in. They change only
  with Ali at hand.
- **What stays Ali's:** other admin accounts, the site, and the controller's own data. Changing or
  deleting any of them asks him each time.

### Consequences

- Good, because tuning moves at the speed of a chat, not a PR per experiment. Ali approves a reason,
  and the agent does the clicking and measures before and after.
- Good, because the settled settings get written down in git, where they weren't.
- Bad, because git doesn't describe Omada between a change and its PR. Until then, Omada's audit
  log and the agent's reports do.
- Bad, because what the agent sets lives in the controller's database. It comes back with CT 525's
  backup, and `hosts/omada/` only says what it should be.
- Bad, because a wrong radio or switch setting reaches the whole house. Each proposal names what it
  interrupts, and switch changes wait for Ali.

## More Information

Ali, 2026-12-05, with the Wi-Fi plan (#235). The account: `hosts/ops/README.md`,
`hosts/omada/README.md`.
