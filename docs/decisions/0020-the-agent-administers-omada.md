---
status: accepted
date: 2026-12-05
decision-makers: Ali
---

# The agent administers Omada through its API

## Context and Problem Statement

Ali asked (2026-12-05) for his phone, laptop and Steam Deck to be fast on Wi-Fi. He gave the agent
"full access, diagnose and fix everything: tell me what you'd change and why, then I approve and
you implement it."

Omada's controller (CT 525) runs the Wi-Fi, the two APs and the switch. Its settings live in its own
database, not in files git could hold. Until now the agent had only the exporter's viewer account,
and the controller's config was Ali's alone (`docs/lab.md`).

## Decision Outcome

Chosen option: the agent **administers Omada** through the controller's API, the one its web UI
calls. It uses an administrator account of its own, and covers the Wi-Fi networks, the radios and
roaming, the APs and the switch, and firmware.
- **The account:** Ali creates it and types its password in (`hosts/ops/omada.sops.yaml`). ops
  renders the login body for the agent's calls.
- **Each change is a PR first.** The PR says what changes, why, what it should gain and what it
  interrupts, and records the setting in `hosts/omada/`. Ali's merge approves it. The agent then
  applies it and measures it, and puts it back if it does worse.
- **Changes that drop clients or links** run at a time the PR names: a radio's channel or width, a
  network's security, a reboot, firmware.
- **The switch's ports and VLANs** carry every trunk and the agent's own way in. They change only
  with Ali at hand.
- **What stays Ali's:** other admin accounts, the site, and the controller's own data. Changing or
  deleting any of them asks him each time.

### Consequences

- Good, because Ali approves a reason and the agent does the clicking, measuring before and after.
- Good, because the settings that matter get written down in git, where they weren't.
- Bad, because what the agent sets lives in the controller's database. It comes back with CT 525's
  backup, and `hosts/omada/` only says what it should be.
- Bad, because a wrong radio or switch setting reaches the whole house. The PR names what it
  interrupts, and switch changes wait for Ali.

## More Information

Ali, 2026-12-05, with the Wi-Fi plan (`docs/plans/wifi.md`). The account: `hosts/ops/README.md`,
`hosts/omada/README.md`.
