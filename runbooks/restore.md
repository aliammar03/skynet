# Restores

Git rebuilds the system (`AGENTS.md`, rule 2). Backups bring back what git doesn't hold: the
apps' data, and the guests git doesn't describe (OPNsense, HAOS, Omada, athena). A NixOS guest
restored whole is a shortcut: comin then brings it to `main`. Six cases, smallest first, then two
from Unraid's copies, which the lab can't delete (7, 8). **Agent** steps run on ops as
`skynet`; **Ali** steps are his.

## The copies

| Copy | Of | Taken | Kept | Readable with |
|---|---|---|---|---|
| btrbk snapshots, each Docker host's `/mnt/appdata-pool/@snapshots/` | its `/opt/appdata` | 04:20 | each 2 days, then one a day for 7 | — |
| restic, `gdrive:skynet/restic/<host>` | each Docker host's `/opt/appdata`, caches left out (`excludes.txt`) | 04:30 | 7 daily, 4 weekly, 12 monthly | its restic password |
| PBS, datastore `skynet` on Unraid's share `pbs` | every guest but Unraid (2020) and PBS (2040) | network node 02:00, core 03:30 | 14 daily, 8 weekly, 12 monthly | the node's PVE encryption key |
| `gdrive:skynet/pbs` | that datastore, mirrored | 07:30 | as the datastore; what it drops stays 30 days in Drive's trash | the same keys |
| Unraid's `undo-pbs/<date>`, PBS `/mnt/undo` | that datastore, whole | 04:00 | 14 nights | the same keys; read-only to PBS |
| Unraid's `undo-Storage/<date>`, docker-dmz `/mnt/undo` | the share `Storage` | 04:00 | 14 nights | read-only to docker-dmz |

The passwords and keys are in the survival kit (`survival-kit.md`).

## Before any restore

- **Smallest first:** one app's folder before a whole host, a local snapshot before Drive.
- **Alerts:** the agent silences what its own planned restore will trip (a host or target down), for
  at most 4 hours, the comment naming the restore.
- **Cap a guest restore:** `--bwlimit 51200` (KiB/s: 50 MiB/s). Uncapped, it takes the node's disk,
  and every guest on that node slows, OPNsense too on the network node.
- **Over the original, or beside it:** a restore over an existing guest replaces its disks. That
  destroys it: Ali's call. Beside it means a free VMID.

## 1. An app, from a local snapshot (either Docker host)

**Agent** (root there, ADR-0011; `<host>` is docker-dmz's 10.10.100.10 or docker-admin's 10.10.50.40):
```sh
ssh skynet@<host> sudo skynet-restore list <stack>
ssh skynet@<host> sudo skynet-restore local <stack> <snapshot>
```
- `list` shows the local snapshots (`@appdata.<YYYYMMDDThhmm>`; `latest` is the newest) and Drive's.
- Name the snapshot, with or without `@appdata.`. Never "the newest": after a restore, that's the undo
  snapshot taken just before it.
- In seconds, it:
  1. takes the undo snapshot;
  2. holds doco-cd: it takes `/opt/appdata/.data-ready` away, so nothing starts doco-cd again, then
     stops it;
  3. stops the stack's containers;
  4. makes `/opt/appdata/<stack>` equal to the snapshot (`rsync --delete --checksum`), leaving the
     stack's cache folders (`excludes.txt`) as they are;
  5. puts the marker back, starts the containers, then doco-cd.

  It ends by printing the undo: `skynet-restore local <stack> <undo snapshot>`.
- A rollback after a bad update: `--whole` puts the cache folders back too, since an old version
  can't read a newer one's cache (an older Redis, a newer dump). It loses only what the new version
  wrote (`docs/plans/autonomy.md` → Verify and roll back).
- One file: `--to <dir>` copies the stack's folder there, with nothing stopped; take the file from it.
- Check: the app's Gatus row, and `journalctl CONTAINER_NAME=<container> -n 50 -o cat`.
- A stack whose search index is a cache (karakeep's meilisearch) may need a reindex in the app.

## 2. An app, from Drive

`skynet-restore drive <stack> [<snapshot>]`: case 1's steps, from restic (`latest` by default).
- **Who:** the agent, on either Docker host (root on both, ADR-0011), e.g.
  `ssh skynet@10.10.50.40 sudo skynet-restore …` on docker-admin. Both take an undo snapshot first.
- `list <stack>` shows Drive's snapshots, and how many entries each one changed in the stack. Pick
  the one before the change.
- Minutes: librespeed took 26 s in place; karakeep's 1.79 GiB took 75 s into a folder.
- Sundays at 10:00 the `check` job prunes, and restic's lock refuses a restore meanwhile. Run it
  again after.
- docker-admin's metrics, logs, and Grafana's and Gatus's data are caches, not in the backup.

**A failed restore holds the host** (cases 1 and 2):
- One that fails before any file changed puts everything back.
- One that fails later leaves the stack stopped and doco-cd held: the folder is part one snapshot,
  part the other. `skynet-restore list` says so.
- The first of these to succeed ends the hold: the same restore again (any snapshot), its undo, or
  `--all`. A restore of another stack is refused meanwhile.
- To accept the data as it is, as root:
  `rm /var/lib/skynet/restore-held && touch /opt/appdata/.data-ready && systemctl start docker-doco-cd`.
- While doco-cd is held its jobs wait too, so healthchecks.io pages the host's heartbeat.

## 3. A host, rebuilt from git

`runbooks/new-vm.md` → Rebuild. The rest comes back from:

| Host | Not in git | From |
|---|---|---|
| docker-dmz, docker-admin | `/opt/appdata` | `skynet-restore drive --all [<snapshot>]` while doco-cd is held (Rebuild, step 4), or the copy on ops if the old host still ran |
| ops | `~skynet/.claude` (logins, the Discord plugin, memory) and the agent's SSH key | only its guest backup: restore the guest (case 4). Rebuilt, it logs in again and has new keys: `hosts/ops/agent.pub` and `cache.pub` change in the PR (`hosts/ops/README.md`), and Ali puts the new agent key on PBS (`answer.toml` and root's `authorized_keys`) |
| technitium-network, technitium-core | nothing | — |
| PBS | nothing on its disk | case 5 |

- `--all` restores every stack from one snapshot, takes the host's first local snapshot, then
  writes the marker and starts doco-cd, which deploys the stacks onto their data. A failed `--all`
  writes no marker, so nothing starts on half the data.
- docker-admin's metrics and logs start empty.
- **Rebuild, or restore the guest?** Rebuild when the VM itself changes (its disk layout, its NICs) or
  can't be trusted. Restoring the guest (case 4) brings it back faster, as it was the night before.

## 4. A guest, from PBS

**Ali**, on the guest's node. Each node's storage `pbs` sees only its own namespace:
```sh
pvesm list pbs --vmid <vmid>     # its backups: pbs:backup/vm/<vmid>/<time>
qm stop <vmid> && qmrestore pbs:backup/vm/<vmid>/<time> <vmid> --force 1 --bwlimit 51200
pct stop <vmid> && pct restore <vmid> pbs:backup/ct/<vmid>/<time> --force 1 --bwlimit 51200   # a container
```
Beside the original (a drill, or files out of it): a free VMID and `--unique 1` (new MACs), then
`qm set <new vmid> --delete net0 --onboot 0` before it starts, so it can't take the original's
address.

After a VM comes back from an older backup:
- **Its PVE config is the backup's.** Re-apply what `hosts/<h>/proxmox.sh` (or
  `hosts/pbs/proxmox.sh`) sets differently now, e.g. docker-admin's `qm set 5040 --balloon 0`.
- **A NixOS guest boots the backup's generation.** comin then builds `main` and switches to it
  (docker-admin: 7 minutes at a load of 10 on its 2 vCPUs). Judge the host after the switch.
- **A Docker host whose backup predates the marker** (before 2026-10-27) waits with doco-cd held. As
  root: `touch /opt/appdata/.data-ready && systemctl start docker-doco-cd`.
- **Job metrics** (`/var/lib/node-exporter/*.prom`) stay the backup's until each job runs again.
  docker-admin's metrics and logs lose everything after the backup.

## 5. PBS, rebuilt from `hosts/pbs/etc/`

`hosts/pbs/README.md` → Rebuild. A fresh VM 2040 from `answer.toml`, then `setup.sh` (agent) brings
back `etc/` and mounts the datastore on Unraid as it is, so every backup is still there. Then:
- **Ali** regenerates the three tokens' secrets: `pve@pbs!core` and `pve@pbs!network` into each node's
  storage `pbs`, with the new fingerprint, and `metrics@pbs!exporter` into
  `stacks/admin/metrics/secret.sops.env`;
- **Agent**, in the same PR: `ssh_host.pub` and its pin, caddy-admin's `certs/pbs.pem`, pbs-exporter's
  `skynet.pinned-cert` label.
- **Check:** each node's `pvesm list pbs` lists its guests' backups; the next 07:00 drift check is
  quiet; that night's backups, verify and offsite copy succeed.
- Only PBS's task history is lost. The encryption keys are PVE's, so nothing else changes.

## 6. From Drive, with nothing else left

**Needs:**
- the repo (public, `github.com/aliammar03/skynet`);
- the survival kit: the age master key, each node's PVE encryption key, the restic passwords, the
  OAuth client's ID and secret, PBS's root password;
- a workstation with Nix.

**Order.** NixOS installers take only the agent's key, which lives on ops, so ops comes back from its
guest backup before any host is rebuilt.
1. **Ali:** a Proxmox node and a network. Neither is in this repo: a node is installed by hand, and
   OPNsense's config is in `skynet-opnsense`.
2. **Ali:** rclone. The repo's `rclone.sops.conf` files hold a working token unless it was revoked;
   otherwise make a new one from the kit's client (`drive-access.md` → A token).
   Any token of that client sees what the client created (`drive.file`).
3. **Ali:** PBS (case 5), its ISO built on the workstation
   (`nix build github:aliammar03/skynet#installer-pbs`). It accepts his key as well as the agent's.
   Its datastore needs a new, empty Unraid share `pbs` with room for `rclone size gdrive:skynet/pbs`
   (`hosts/pbs/README.md` → Install, step 2): `setup.sh` makes a new datastore there. Anything else
   needs `etc/`'s mount units changed first (a PR).
4. **The datastore back,** as root on PBS, into the new one: `apt-get install -y rclone`, `rclone
   config` (remote `gdrive`), then
   `rclone copy gdrive:skynet/pbs /mnt/datastore/skynet --transfers 8 && chown -R backup:backup /mnt/datastore/skynet`,
   then `proxmox-backup-manager verify skynet`. Hours: Drive serves about 10 requests a second, one
   per file. Copying into a datastore PBS made matters: Drive's copy lacks the empty chunk folders
   (rclone skips them), which PBS's own has.
5. **Ali**, on each node: storage `pbs` with its token and the kit's key (a file; it asks for the
   token's secret):
   `pvesm add pbs pbs --server <PBS> --datastore skynet --namespace <core|network> --username 'pve@pbs!<node>' --fingerprint <PBS's> --encryption-key <key file>`.
6. **Guests:** ops first (case 4, Ali), which brings the agent back. Then the rest, restored (case
   4) or rebuilt (case 3), the DNS VMs before the Docker hosts. A rebuilt Docker host's data comes
   from restic (`skynet-restore drive --all`).

**One guest, without copying it all** (a drill, or the first guest): mount Drive's copy read-only and
give a scratch datastore its chunks, so only the guest's chunks are fetched (technitium-core: 888
chunks, 918 MiB).
- **Ali**, as root on PBS: `rclone config`. A new remote `gdrive`, type `drive`, the kit's client ID
  and secret, scope `drive.file`, no auto config. Run the `rclone authorize "drive" "…"` line it
  prints on the workstation (`nix shell nixpkgs#rclone -c rclone authorize …`), log in, and paste
  the token back. `rclone lsd gdrive:skynet` then lists `pbs` and `restic`.
- **Agent**, as root on PBS (`<s>` the scratch datastore, `<node>` core or network):
  ```sh
  mkdir -p /mnt/drive-pbs
  systemd-run --unit=rclone-drill --property=Type=notify rclone mount gdrive:skynet/pbs /mnt/drive-pbs \
    --config /root/.config/rclone/rclone.conf --read-only --allow-other --uid 34 --gid 34 \
    --vfs-cache-mode full --cache-dir /var/cache/rclone-drill --vfs-cache-max-size 5G --tpslimit 8
  proxmox-backup-manager datastore create <s> /mnt/datastore/<s> --tuning chunk-order=none
  mount --bind /mnt/drive-pbs/.chunks /mnt/datastore/<s>/.chunks
  proxmox-backup-debug api create /admin/datastore/<s>/namespace --name <node> --output-format json
  mkdir -p /mnt/datastore/<s>/ns/<node>/vm/<vmid>
  cp -r /mnt/drive-pbs/ns/<node>/vm/<vmid>/owner /mnt/drive-pbs/ns/<node>/vm/<vmid>/<time> /mnt/datastore/<s>/ns/<node>/vm/<vmid>/
  chown -R backup:backup /mnt/datastore/<s>/ns/<node>/vm
  proxmox-backup-manager acl update /datastore/<s> DatastoreReader --auth-id pve@pbs
  proxmox-backup-manager acl update /datastore/<s> DatastoreReader --auth-id 'pve@pbs!<node>'
  proxmox-backup-manager verify <s> --read-threads 8
  ```
  - Each chunk is about 2 s away on Drive, so reads must run side by side. PBS's defaults don't:
    the verify reads with one thread, and first stats every chunk, one at a time, to sort them by
    inode (good for a disk; here, minutes of Drive lookups before the first read).
    `chunk-order=none` and `--read-threads 8` fix both.
  - The verify leaves every chunk in rclone's cache (on PBS's disk, capped at 5 GiB), so the
    restore after it reads locally.
- **Ali**, as root on the node: storage `<s>` with the node's own token and key, and PBS's
  fingerprint (storage `pbs`'s, in `/etc/pve/storage.cfg`); then the guest beside the original
  (case 4), without its NIC or installer ISO, booted and asked its name; then both gone:
  ```sh
  pvesm add pbs <s> --server 10.10.50.24 --datastore <s> --namespace <node> \
    --username 'pve@pbs!<node>' --password "$(cat /etc/pve/priv/storage/pbs.pw)" \
    --fingerprint <fingerprint> --encryption-key /etc/pve/priv/storage/pbs.enc
  pvesm list <s>
  qmrestore <s>:backup/vm/<vmid>/<time> <new vmid> --unique 1 --bwlimit 51200 --storage local-lvm
  qm set <new vmid> --delete net0,ide2 --boot order=scsi0 --onboot 0 --name drill-<vmid>
  qm start <new vmid>
  sleep 60; qm guest cmd <new vmid> get-host-name
  qm stop <new vmid> && qm destroy <new vmid>
  pvesm remove <s>
  ```
  Done before the node's next backup job, which would take the new VM too.
- **Agent**, last: the scratch datastore's grants and the datastore go (on Ali's go, ADR-0011: the
  drill's go covers it), then the mount and its cache, then Ali's rclone config:
  ```sh
  umount /mnt/datastore/<s>/.chunks
  proxmox-backup-manager acl update /datastore/<s> DatastoreReader --auth-id pve@pbs --delete true
  proxmox-backup-manager acl update /datastore/<s> DatastoreReader --auth-id 'pve@pbs!<node>' --delete true
  proxmox-backup-manager datastore remove <s>
  rm -r /mnt/datastore/<s>
  systemctl stop rclone-drill; systemctl reset-failed rclone-drill
  rm -r /var/cache/rclone-drill && rmdir /mnt/drive-pbs
  rm /root/.config/rclone/rclone.conf
  ```
  Unmount the bind first: Drive's copy must never sit under a folder being removed. A stopped
  mount's unit stays `failed`, which `UnitFailed` reports after 5 minutes, hence `reset-failed`.

## 7. A backup, from Unraid's copy (PBS)

What PBS lost (a prune, a delete, a broken datastore) is in Unraid's copy of a night before: the
whole datastore as it was at 04:00, read-only at `/mnt/undo/<YYYY-MM-DD>/` (`undo-pbs`, 14 nights).
**Agent**, as root on PBS (putting a backup back deletes nothing):
```sh
ls /mnt/undo                                   # the nights kept
ls /mnt/undo/<date>/ns/<ns>/<vm|ct>/<vmid>     # a guest's backups that night
d=/mnt/undo/<date> s=ns/<ns>/<vm|ct>/<vmid>/<time>
cp -r --preserve=mode,ownership --update=none "$d/.chunks/." /mnt/datastore/skynet/.chunks/
cp -a "$d/$s" "/mnt/datastore/skynet/$s"
```
- **The chunks first:** only those the datastore lacks are copied (garbage collection removes a
  deleted backup's own chunks), each with the time of the copy, so a collection running meanwhile
  keeps it. Minutes: it checks every chunk the night had.
- **A group gone whole** needs its folder and its `owner` file too:
  `mkdir -p "/mnt/datastore/skynet/${s%/*}" && cp -a "$d/${s%/*}/owner" "/mnt/datastore/skynet/${s%/*}/"`.
- **Then verify it.** The copy still says it was verified, so ask for a fresh one:
  ```sh
  proxmox-backup-debug api create /admin/datastore/skynet/verify --ns <ns> --backup-type <vm|ct> \
    --backup-id <vmid> --backup-time "$(date -d <time> +%s)" --ignore-verified false --output-format text
  ```
  It follows the task to its end: each archive `(0 errors)`, then `TASK OK`. JSON output would
  print only the task's UPID, escaped so that `task log` refuses it as printed.
- The node sees it at once (`pvesm list pbs --vmid <vmid>`); bringing the guest back is case 4.

## 8. A folder, from Unraid's copy (docker-dmz)

What `Storage` lost is in Unraid's copy of a night before, read-only at docker-dmz's
`/mnt/undo/<YYYY-MM-DD>/` (`undo-Storage`, 14 nights). **Agent**, as root there:
```sh
ssh skynet@10.10.100.10 ls /mnt/undo
ssh skynet@10.10.100.10 ls '/mnt/undo/<date>/<path>'
ssh skynet@10.10.100.10 sudo cp -r --preserve=timestamps --update=none '/mnt/undo/<date>/<path>' '/mnt/storage/<its parent>/'
```
- `--update=none` adds what's missing and replaces nothing. An older version of a file that's still
  there means moving the current one aside first: whose file it is decides that.
- Unraid writes what comes back as `nobody:users`, like everything on the share.
- **Under `Books/`** the apps index by path, so once the files are back Komga and CLU each re-sync: the comics
  agent's work, which Ali asks for in `#comics` (ADR-0027). mangarr sees only files it still lists: one it
  had already missed goes through its recycle bin (`stacks/dmz/mangarr/README.md` → Gotchas).

## Last done

| Case | When, what | Result |
|---|---|---|
| 1 | 2026-11-15, gatus in place on docker-admin, from its first btrbk snapshot (2026-10-25 on docker-dmz: librespeed, 8 s) | 2 s, its undo snapshot first; back as in the snapshot, all 42 Gatus rows passing again within a minute |
| 2 | 2026-10-25, librespeed in place; karakeep into a folder | 26 s and 75 s; each equal to its snapshot |
| 3 | 2026-10-25, docker-dmz rebuilt, its data from ops; `--all` from Drive not yet | under 3 minutes each way, no difference |
| 4 | 2026-10-27, docker-admin over itself, from its 10-25 backup | back; case 4's after-steps come from it |
| 5 | not yet; PBS's first install (2026-10-25) took the same steps | — |
| 6, one guest | 2026-10-27, technitium-core as 99051, from Drive's copy of its 10-27 03:30 backup | verify 0 errors (916 MiB of chunks in 300 s); restored in 110 s; booted and answered as technitium-core |
| 6, all of it | not yet | — |
| 7 | 2026-11-15, Omada's (CT 525) 11-11 02:00 backup deleted on PBS, then put back from the 11-15 copy | chunks in 363 s, the folder in under a second; its five files equal to before; verify 0 errors (1632 MiB of chunks in 18 s); root's delete on the copy refused |
| 8 | 2026-11-15, a throwaway folder (`.skynet-drill`, 4 MiB) deleted from `Storage`, then put back from the 11-15 copy (made after that day's copy, so Ali added it to the copy by hand) | 3 s; its files, times and owner equal to before; root's delete on the copy refused |
