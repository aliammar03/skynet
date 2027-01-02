# Decisions

What the lab decided, and who decided it when: one file per decision, in
[MADR 4.0](https://adr.github.io/madr/)'s form. Code and docs cite a record as `ADR-0011`.

| # | Decision | Status | Date |
|---|---|---|---|
| [0001](0001-stacks-are-compose-deployed-by-doco-cd.md) | Stacks are Docker Compose, deployed by doco-cd | accepted | 2026-10-21 |
| [0002](0002-hosts-are-nixos-kept-current-by-comin.md) | Hosts are NixOS, kept current by comin | accepted | 2026-10-26 |
| [0003](0003-public-repo-the-lab-pulls.md) | The repo is public, the lab pulls, and CI is static checks | accepted | 2026-10-21 |
| [0004](0004-authelia-one-per-door.md) | Authelia, one per door, with an auth mode per app | accepted | 2026-10-24 |
| [0005](0005-technitium-is-the-only-dns.md) | Technitium is the only DNS, configured from git | accepted | 2026-10-28 |
| [0006](0006-two-docker-hosts.md) | Two Docker hosts: docker-dmz for apps, docker-admin for the rest | accepted | 2026-10-21 |
| [0007](0007-the-agent-is-claude-code-on-ops.md) | The agent is Claude Code on ops, reached through Discord and the Claude app | accepted | 2026-10-21 |
| [0008](0008-all-alerts-go-to-discord.md) | Every alert goes to Discord `#alerts` | accepted | 2026-10-27 |
| [0009](0009-offsite-is-google-drive.md) | Offsite is Google Drive, through rclone with Ali's own OAuth client | accepted | 2026-10-24 |
| [0010](0010-vms-from-proxmox-sh.md) | No OpenTofu: VMs come from `proxmox.sh` | accepted | 2026-10-23 |
| [0011](0011-the-agent-is-root-where-it-works.md) | The agent is root on the hosts it works on, and never merges | superseded by ADR-0022 | 2026-11-15 |
| [0012](0012-v1-archived-fresh-repo.md) | v1 archived, a fresh repo, and the new ops built beside the old | accepted | 2026-10-21 |
| [0013](0013-write-access-and-a-ruleset.md) | The bot has Write; `main` takes a PR with CI green, and Ali's review on what he owns | accepted | 2026-11-15 |
| [0014](0014-remote-access-is-tailscale.md) | Remote access is Tailscale, with OPNsense as the subnet router | accepted | 2026-10-31 |
| [0015](0015-backups.md) | Backups: restic from btrfs snapshots, PBS's datastore to Drive, and Unraid's copies out of reach | accepted | 2026-11-15 |
| [0016](0016-the-agent-administers-komga-and-uchiyomi.md) | The agent administers Komga and Uchiyomi through their APIs | superseded by ADR-0026 | 2026-10-29 |
| [0017](0017-a-comics-agent-of-its-own.md) | A comics agent of its own runs the library's day to day | superseded by ADR-0027 | 2026-11-05 |
| [0018](0018-the-arena.md) | The arena: a bench for testing agents on Ali's subscriptions | accepted | 2026-11-05 |
| [0019](0019-one-layout-and-how-work-is-tracked.md) | One layout, and work tracked as issues, plans and records | accepted | 2026-11-16 |
| [0020](0020-the-agent-administers-omada.md) | The agent administers Omada through its API, each change on Ali's go in chat | accepted | 2026-12-05 |
| [0021](0021-the-window-is-ours-around-mature-tools.md) | The merge window is three small programs of our own, around mature tools | accepted | 2026-12-16 |
| [0022](0022-the-agent-is-root-where-it-works-with-power-on-its-guests.md) | The agent is root on the hosts it works on, with power over their guests, and never merges | accepted | 2026-12-16 |
| [0023](0023-the-agent-tunes-the-households-aiostreams-configuration.md) | The agent tunes the household's AIOStreams configuration through its API, with an admin login of its own | accepted | 2026-12-17 |
| [0024](0024-the-agent-tunes-the-households-aiometadata-configuration.md) | The agent tunes the household's aiometadata configuration through its API, with the instance's admin key | accepted | 2026-12-18 |
| [0025](0025-antigravity-beside-claude-code-on-ops.md) | Antigravity's CLI beside Claude Code on ops, for Ali by hand | accepted | 2026-12-27 |
| [0026](0026-mangarr-follows-the-manga.md) | mangarr follows the manga, and the agent administers it and Komga through their APIs | accepted | 2026-12-28 |
| [0027](0027-rules-run-the-library-and-a-comics-agent-judges.md) | Rules run the library day to day, and a comics agent judges and talks | accepted | 2026-12-28 |
| [0028](0028-the-agent-administers-bookorbit.md) | The agent administers BookOrbit through its API, with an admin account of its own | accepted | 2027-01-01 |
| [0029](0029-bookorbit-orders-books.md) | BookOrbit orders books, and the comics librarian is the books' too | accepted | 2027-01-01 |
| [0030](0030-z-library-stands-behind-usenet.md) | Z-Library stands behind Usenet, through a plugin in BookOrbit that updates itself | accepted | 2027-01-02 |
| [0031](0031-myanonamouse-through-the-seedbox.md) | MyAnonamouse's books come through the seedbox, from the house's own address | accepted | 2027-01-02 |
| [0032](0032-the-librarian-tells-the-news.md) | The librarian tells the news itself, in its own voice and on cards | accepted | 2027-01-02 |

## A new record

- **When:** a decision changes (a tool, a lane, what is trusted), a project's plan decides
  something lasting, or a program of our own is proposed: its record names the mature tools it
  ruled out (`AGENTS.md`, rule 6).
- **How:** the next number, `NNNN-title-with-dashes.md`, shaped like the others: front matter
  (`status`, `date` of the last change, `decision-makers`), then Context and Problem Statement,
  Considered Options where there were any, Decision Outcome with its Consequences, and More
  Information (who decided, when, which PR). Add its row here in the same PR.
- **A change to a decision** is a new record. The old one's status becomes
  `superseded by ADR-NNNN`, and the new one says what it replaces. A record's own text changes only
  to correct it.
- Ali's merge accepts a record: this folder is his to review (`.github/CODEOWNERS`).
