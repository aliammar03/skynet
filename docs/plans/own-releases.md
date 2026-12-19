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

## The files

- **Split by story.** Shows whose files are numbered differently get split, so each file holds one
  story. mkvtoolnix's `mkvmerge --split chapters:<n>` cuts at a chapter without re-encoding, if the
  release has chapters (step 1).
- **Named the IMDb way, with our group:** `Time Squad (2001) - S01E03 - Napoleon the
  Conquered.1080p.MAX.WEB-DL.H.264-SKYNET.mkv`. Each show has a list of IMDb's numbers and titles,
  in order, which the renaming follows. These names pass AIOStreams' season, episode and title
  checks as they are, so nothing gets a passthrough.
- **Kept on Unraid,** in a share of its own that Ali makes (Unraid is his), beside the show's
  `.torrent`. A copy TorBox drops is re-added from there.
- **Boosted** by one ranked rule in AIOStreams (ADR-0023): `pin(keyword(streams, 'releaseGroup',
  'SKYNET'))` puts our file first, above the live-action resolution bonuses too.
- No program of our own: mkvmerge, `mv` from the list, mktorrent. If the splitting turns into a
  script, its decision record comes with it (rule 6).

## Steps

1. **Checks, no PR.**
   - Krisu's files: chapters per half-hour, from one downloaded through TorBox.
   - A private test torrent (mktorrent, private flag, one open tracker) of one short episode, seeded
     by a throwaway seeder on docker-dmz and added in TorBox by Ali. Do we reach TorBox with no port
     forward, and does it finish and show in the Library addon's results?
   - How long TorBox keeps a finished torrent, and whether it counts against the plan.
2. **qBittorrent, one PR** (`runbooks/new-stack.md`): `stacks/dmz/qbittorrent`, no route outside
   the lab, the media share from Unraid. It seeds only our torrents, and stops once TorBox has each.
   If step 1 needed a port forward, Ali adds it on OPNsense, from the PR's exact steps.
3. **Time Squad, no PR.** Split and named as above, one private torrent for the show, seeded until
   TorBox has it. Ali adds it in TorBox (or the agent, with step 4). The `pin` rule goes in.
   Checked: every number from the meta list gives our file first, the right story.
4. **Optional, one PR:** a decision record that lets the agent add our own torrents to TorBox with
   Ali's key (create-torrent only), so each new show needs no step from Ali.
5. **Closing PR:** the stack's README describes how a show is added, and this plan is deleted.

## Undo

- The `pin` rule: one rollback in the agent's configuration tool.
- The torrent removed in TorBox; the stack removed by `runbooks/retire.md`.
- The copies on Unraid stay, unless Ali says to delete them.
