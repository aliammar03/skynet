# Our own releases, on top of AIOStreams' results, from our own seedbox

Ali, 2026-12-19: for shows no release gets right, the household makes its own copy, numbered and
named the way the TV asks for it, and AIOStreams puts it first. The pilot is Time Squad (2001). Its
only 1080p release (Krisu's Max WEB-DL) is numbered by half-hour (26 files), but IMDb and TVDB both
number it by story (31 + 22). So today the TV plays 480p and 360p files at most numbers.

**Route: a private torrent in TorBox, seeded by a seedbox on docker-dmz** (Ali, 2026-12-19).
AIOStreams' Library addon, already on, reads TorBox's torrents (not its web downloads), and our
file plays from TorBox's CDN like every other result, outside the house too. The seedbox reads the
masters from Unraid and seeds them for good: TorBox drops what nobody touches for 30 days, and
re-adding the `.torrent` refills it from the seedbox, with no other step.

Ruled out:
- **Google Drive:** its AIOStreams addon wants scope `drive` (all of an account's Drive), and its
  files need a sign-in header that Infuse may not send.
- **A web seed through our tunnel:** TorBox does fetch a torrent from an HTTPS address (tested), but
  Cloudflare's terms bar serving video through its CDN on the free plan, and the tunnel goes
  through it.
- **A web seed in Cloudflare R2:** $15 a TB a month kept, or an upload per show and per refill
  staged.
- **A web seed through a port forward:** the lab's first inbound opening (ADR-0010), and only if
  PTCL gives us a public IPv4.

## What the checks found (2026-12-19)

- **A seeder needs an egress rule.** OPNsense lets Skynet's VLANs out on 80 and 443 only (rules
  810, 950), so today a seeder reaches no tracker and no TorBox peer.
- **Krisu's files have no chapters.** Each story opens on a "Mission …" title card after a black
  gap of about 3 s. ffmpeg's `blackdetect` finds the gap; one frame confirms it. The Polish
  re-release in TorBox has a Polish dub as its default track; our copies keep English only.
- **TorBox's retention:** it drops what nobody watches or touches for 30 days (a staff answer, 2024;
  no current policy page). A finished torrent doesn't count as an active download on a paid plan.

## The seedbox: `stacks/dmz/qbittorrent`

- **Image:** `lscr.io/linuxserver/qbittorrent`, pinned, run as 99:100 (`PUID`/`PGID`) like
  everything Unraid writes.
- **Network:** only the `dmz` macvlan at **10.10.100.67**, the way the usenet clients are
  (`stacks/README.md` → Networks), so OPNsense can name it. caddy-apps reaches it there.
- **Firewall (Ali's, OPNsense):** the alias `ROLE_TORRENT_CLIENTS` (10.10.100.67, in place) and
  a rule **840**, floating like 820: pass TCP and UDP from it to any address and port. Rule 700
  above it still blocks the private ranges, so it reaches the internet only. Outbound only: no
  port forward. Our seeder dials TorBox, which accepts incoming connections, as datacenter clients
  do.
- **Data:**
  - `/opt/appdata/qbittorrent/config`, data (its settings and torrent list, a few MB).
  - The masters, `/mnt/storage/Media/Releases/<show>/`, on Unraid, mounted read-only, each show's
    `.torrent` beside its folder. The agent adds a torrent through qBittorrent's API from inside
    the container, where localhost needs no login, so adding needs no credential.
- **Settings:** a fixed listening port, UPnP off, no queue, no ratio or time limit (it seeds for
  good; a private torrent only TorBox knows costs nothing idle). DHT, PEX and LSD are off for
  private torrents anyway.
- **Web UI:** `torrent.aliammar.net`, inside the lab only (no tunnel line), auth mode `forward`
  (Authelia). qBittorrent skips its own login only for the door, 10.10.100.35.
- **Room:** 9 MiB in a trial, after checking a 338 MB pack; `mem_limit` 512 MiB, within docker-dmz's
  lowest memory left last week (3.0 GiB, less 1.2 GiB for `MemoryLow`).

**Beyond our own torrents:** what BookOrbit orders from MyAnonamouse (ADR-0031). Anything else (public
torrents) would leave from the house's IP, so it waits for a decision record. Mature answer: the
seedbox behind gluetun with a VPN account (Ali's credential).

## The files

- **Split by story** with `mkvmerge --split timestamps:<t>` (no re-encode), at the black gap before
  each title card. Tested: Krisu's first half-hour gives our S01E01 (14:52) and S01E02 (7:20),
  1080p, English audio and subtitles.
- **Named the IMDb way, with our group:** `Time Squad (2001) - S01E03 - Napoleon the
  Conquered.1080p.MAX.WEB-DL.H.264-SKYNET.mkv`. Each show has a list of IMDb's numbers and titles,
  in order, which the renaming follows. These names pass AIOStreams' season, episode and title
  checks as they are, so nothing gets a passthrough.
- **One private torrent per show** (mktorrent, private flag, two open trackers), made from the
  show's folder.
- **Boosted** by one ranked rule in AIOStreams (ADR-0023): `pin(keyword(streams, 'releaseGroup',
  'SKYNET'))` puts our file first, above the live-action resolution bonuses too.
- No program of our own: ffmpeg, mkvmerge, `mv` from the list, mktorrent. If the splitting turns
  into a script, its decision record comes with it (rule 6).

## Steps

1. **Checks, no PR.** Done, above.
2. **The seedbox, one PR** (`runbooks/new-stack.md`): the stack, its site file, DNS record, Gatus
   row and `docs/lab.md` lines (the address, the alias, rule 840). The PR gives Ali the OPNsense
   steps, exact. He applies them after the merge.
3. **The test, no PR.** The two-file Time Squad test (our S01E01 and S01E02) is seeded and Ali adds
   its `.torrent` in TorBox. Checked:
   - it finishes, with no port forward;
   - the Library addon gives each file at its number;
   - the `pin` rule puts it first.
   If TorBox can't reach us, a port forward to the seedbox is the next question, Ali's.
4. **Time Squad, no PR.** The whole show, split and named, one torrent, added in TorBox. Checked:
   every number from the meta list gives our file first, the right story, at home and outside.
5. **Optional, one PR:** a decision record that lets the agent add our own torrents to TorBox with
   Ali's key (create-torrent only, and re-adding what TorBox dropped), so each show needs no step
   from Ali.
6. **Closing PR:** a runbook, `runbooks/own-release.md`, says how a show is added, and this plan is
   deleted.

## Undo

- The `pin` rule: one rollback in the agent's configuration tool.
- The torrents removed in TorBox; the seedbox removed by `runbooks/retire.md`, and rule 840 and its
  alias by Ali.
- The masters on Unraid stay, unless Ali says to delete them.
