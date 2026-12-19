# Our own releases, on top of AIOStreams' results

Ali, 2026-12-19: for shows no release gets right, the household makes its own copy, numbered and
named the way the TV asks for it, and AIOStreams puts it first. The pilot is Time Squad (2001). Its
only 1080p release (Krisu's Max WEB-DL) is numbered by half-hour (26 files), but IMDb and TVDB both
number it by story (31 + 22). So today the TV plays 480p and 360p files at most numbers.

**Route: TorBox, through a private torrent** (Ali, 2026-12-19). AIOStreams' Library addon, already
on, reads TorBox's torrents and usenet (not its web downloads), and our file plays from TorBox's
CDN like every other result, outside the house too. Google Drive was the other route: its
AIOStreams addon wants scope `drive` (all of an account's Drive), and its files need a sign-in
header that Infuse may not send, which would leave them playable only at home, through AIOStreams'
proxy.

## What the checks found (2026-12-19)

- **Nobody seeds from the lab.** OPNsense lets Skynet's VLANs out on 80 and 443 only (rules 810,
  950), so a seeder on docker-dmz reaches no tracker and no TorBox peer.
- **TorBox downloads from web seeds.** A private torrent whose only source was an HTTPS address
  (BEP 19 `url-list`, kernel.org) finished in TorBox. So the torrent needs no seeder at all: TorBox
  fetches our files over HTTPS, once, and keeps them.
- **The HTTPS address can't be our tunnel.** Cloudflare's terms bar serving video through its CDN on
  the free plan, and a tunnel's public hostnames go through that CDN. A bucket in Cloudflare R2 is
  the product made for it: free egress, 10 GB free, then $0.015 per GB a month.
- **TorBox drops what nobody touches for 30 days** (a staff answer, 2024; no current policy page).
  With the files in R2, re-adding the `.torrent` refills TorBox from R2 with no step but the add.
- **Krisu's files have no chapters.** Each story opens on a "Mission …" title card after a black
  gap of about 3 s. ffmpeg's `blackdetect` finds the gap; one frame confirms it. The Polish
  re-release in TorBox has a Polish dub as its default track; our copies keep English only.

## The files

- **Split by story** with `mkvmerge --split timestamps:<t>` (no re-encode), at the black gap before
  each title card. Tested: Krisu's first half-hour gives our S01E01 (14:52) and S01E02 (7:20),
  1080p, English audio and subtitles.
- **Named the IMDb way, with our group:** `Time Squad (2001) - S01E03 - Napoleon the
  Conquered.1080p.MAX.WEB-DL.H.264-SKYNET.mkv`. Each show has a list of IMDb's numbers and titles,
  in order, which the renaming follows. These names pass AIOStreams' season, episode and title
  checks as they are, so nothing gets a passthrough.
- **Kept in R2,** one folder per show, in a bucket Ali makes with public access on. The torrent (one
  per show, private flag, the bucket's URL as its web seed) is made from the same folder.
- **Boosted** by one ranked rule in AIOStreams (ADR-0023): `pin(keyword(streams, 'releaseGroup',
  'SKYNET'))` puts our file first, above the live-action resolution bonuses too.
- No program of our own: ffmpeg, mkvmerge, `mv` from the list, mktorrent, rclone. If the splitting
  turns into a script, its decision record comes with it (rule 6).

## Steps

1. **Checks, no PR.** Done, above, but one: a two-file torrent from a web seed (the shape of a show
   pack), sent to Ali to add in TorBox.
2. **R2, Ali's** (Cloudflare is his): a bucket `skynet-releases` with its r2.dev public URL on, and
   an R2 token for that bucket only (Object Read & Write), typed in with
   `nix run .#secret -- <file> <KEY>` in a PR that also holds the decision record letting the agent
   upload to that bucket and add our own torrents to TorBox with Ali's key (create-torrent only).
   Without that record, Ali uploads and adds each show himself, from exact commands.
3. **Time Squad, no PR.** Split and named as above, uploaded, one torrent for the show, added in
   TorBox. The `pin` rule goes in. Checked: every number from the meta list gives our file first,
   the right story, at home and outside.
4. **Closing PR:** a runbook, `runbooks/own-release.md`, says how a show is added, and this plan is
   deleted.

## Undo

- The `pin` rule: one rollback in the agent's configuration tool.
- The torrent removed in TorBox.
- The bucket and its token stay, unless Ali deletes them.
