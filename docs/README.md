# docs

What isn't one host's or one stack's. Each machine's own facts are in its folder's README; each
stack's in its folder.

- [`lab.md`](lab.md): the lab on one page: the nodes, the VLANs, every guest (ours and Ali's), the
  change flow, and what only Ali applies (OPNsense, Cloudflare, Tailscale).
- [`credentials.md`](credentials.md): who holds what, and the credentials still planned.
- [`decisions/`](decisions/README.md): what was decided, by whom and when, one record each.
- [`plans/`](plans/): projects in flight, one file each; the folder is empty when nothing is.
  - [`autonomy.md`](plans/autonomy.md): the agent merges, verifies and rolls back by itself.
  - [`books.md`](plans/books.md): books ordered in plain words, and a librarian for them.
  - [`librarian.md`](plans/librarian.md): the comics and manga library runs by itself.
  - [`retire-v1.md`](plans/retire-v1.md): v1's last credentials, and disaster recovery proven.

The contracts: `stacks/README.md` (a stack), `hosts/README.md` (a machine), `packages/README.md`
(a program of our own), `AGENTS.md` (the agent). Procedures: `runbooks/`.
