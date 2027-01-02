# docker-dmz

Apps Docker host: doco-cd (target `dmz`), the apps, their doors caddy-apps (10.10.100.35) and
cloudflared (.33), and the apps' own Authelia (portal `login`) (ADR-0006).
VMID 10010 · 10.10.100.10 · server-proxmox-core · 6 vCPU / 12 GB (10 guaranteed) / 193 GB.

- **NIC** (MAC pinned in `proxmox.sh`, matched in `net.nix`): `dmz` = net0, tag 100. It carries the
  host IP and is the parent of the `dmz` macvlan. The host and the macvlan's containers can't reach
  each other directly, and nothing needs them to.
- **Install / rebuild:** `runbooks/new-vm.md`: the installer ISO (`nix build .#installer-docker-dmz`)
  boots first, then nixos-anywhere installs with `--copy-host-keys` so the host keeps the key its
  sops recipient was made from. The ISO comes up on 10.10.100.10 with only the agent's key for root;
  the installed system has no root login, and takes that key for user `skynet` alone (Agent
  access, below).
- **Disk** (`disk.nix`, 193 GiB thin on `local-lvm`): ESP, a 64 GiB ext4 root (NixOS, the Nix
  store, Docker's images), and 128 GiB of btrfs for the apps' data: its top level at
  `/mnt/appdata-pool`, subvolume `@appdata` at `/opt/appdata`, subvolume `@snapshots`. PBS's
  backup freezes both mounts through the guest agent, which ignores the second freeze's `EBUSY` (one
  filesystem, mounted twice).
- **Data:** `/opt/appdata` began as v1's, copied over on 2026-10-24. It comes back from
  a snapshot or Drive now (`runbooks/restore.md`).
- **Snapshots** (btrbk, `skynet.docker.appdataSnapshots`): `@appdata`, read-only, at 04:20, as
  `@snapshots/@appdata.<YYYYMMDDThhmm>`, with `latest` pointing at the newest. Every one is kept for
  2 days, then one a day for 7. The backup job copies `latest` at 04:30; `skynet-restore local`
  restores from any (`stacks/dmz/backup/README.md`).
- **Memory:** the core node holds this VM at its 10 GB floor whenever the node passes 80% (9.6 GiB
  visible, `node_memory_MemTotal_bytes`). There, the containers' idle memory goes to zram swap
  (`modules/base.nix`). A new stack takes its room from that floor (`runbooks/new-stack.md` → Room).
- **Docker:** `modules/docker-host.nix`, with journald logs and a weekly image prune. The
  `docker-networks` unit creates `edge` (bridge), `dmz` (macvlan on NIC `dmz`, 10.10.100.0/24) and
  the door networks `door-calibre`, `door-clu`, `door-komga`, `door-mangarr`, `door-suwayomi` and
  `door-zilean` (internal, each shared by caddy-apps and one app; `comics-tools` is on `door-mangarr` too),
  and `door-sabnzbd` and `door-qbittorrent` (internal, each that app's and BookOrbit's); stacks only join
  them, and every container on `dmz` sets a fixed `ipv4_address`.
- **Storage:** Unraid's share `Storage` (`10.10.20.20:/mnt/user/Storage`) at `/mnt/storage`, NFS
  4.2, mounted on first access and kept (the containers' bind mounts hold it), `hard`, and
  `lookupcache=positive` (`/etc/nfsmount.conf`, from the share's next mount): a folder looked up
  while Unraid boots isn't remembered as missing. Unraid's
  export admits this host read-write and writes everything as `nobody:users` (99:100, all_squash);
  OPNsense rule 300 carries it. Comics and manga live in `Books/Manga/` and `Books/Comics/`, each
  with Ali's own files in `library/` and the downloaders' beside them (`suwayomi/`, `Manga/mangarr/` and
  `Comics/clu/`). The share isn't in this host's backups. A container's mount of a folder on it goes
  stale once nothing has read the folder for a while, so `storage-keepalive` lists every container's
  share mounts, as it sees them, every 2 minutes; a mount it finds stale already is a warning in the
  journal (`stale: <container> <path>`), and that container needs a restart.
- **Undo:** Unraid's dated copies of `Storage` (`10.10.20.20:/mnt/user/undo-Storage`, 14 nights)
  at `/mnt/undo`, `ro` and `soft`, mounted on use and let go after 10 idle minutes. Unraid exports
  them read-only to this host, so not even root here can change one; no container mounts them.
  Putting a folder back: `runbooks/restore.md`, case 8.
- **doco-cd** (`modules/docker-host.nix`): polls `main` every 60 s, target `dmz` → `.doco-cd.dmz.yml`
  → every folder in `stacks/dmz/`. API, `/mcp` and `/v1/health` on :8080 are for ops only (MCP
  `doco-dmz`). Deploy notices go to `#alerts` via Apprise (loopback :8000).
- **Observability:** node-exporter :9100, cAdvisor :9338, comin :4243 and doco-cd's :9120,
  for docker-admin only (`modules/observability.nix`). The journal goes to docker-admin's vlagent
  (:9429): the DMZ's one opening into the management VLAN, write-only.
- **Secrets** (`hosts/docker-dmz/secret.sops.yaml`): `doco_api_secret`, `discord_alerts_webhook`.
- **Agent access:** user `skynet`, the agent's key from 10.10.90.91 only, groups `systemd-journal`
  and `wheel`: **root via passwordless sudo** (ADR-0011), Docker included (`sudo docker …`). Every sudo
  command lands in the journal (`journalctl _COMM=sudo`). Its host key is `ssh_host.pub`, pinned in
  ops's known_hosts. MCP `doco-dmz` may also restart stacks and run jobs (`hosts/ops/README.md`).
