# Our own releases, on top of AIOStreams' results

Ali, 2026-12-19: for shows no release gets right, the household makes its own copy, numbered and
named the way the TV asks for it, and AIOStreams puts it first. The pilot is Time Squad (2001). Its
only 1080p release (Krisu's Max WEB-DL) is numbered by half-hour (26 files), but IMDb and TVDB both
number it by story (31 + 22). So today the TV plays 480p and 360p files at most numbers.

Two routes. Ali picks one in review, and this file keeps only that one before it merges.

## How the two compare

| | A. TorBox (a private torrent) | B. Google Drive (AIOStreams' Drive addon) |
|---|---|---|
| How AIOStreams sees it | The Library addon, already on: it reads TorBox's torrents and usenet, not its web downloads | A new built-in addon, `Stremio GDrive` |
| Playback | TorBox's CDN, like every other result: direct, cached, works outside the house | Drive's API, which needs a sign-in header. Infuse gets the file only if it says it sends headers, or through AIOStreams' proxy, which answers 403 through the tunnel |
| Getting files in | We seed a private torrent until TorBox has it, then stop | rclone uploads to a folder |
| Access it needs | Ali's TorBox key to add the torrent (Ali in TorBox's web app, or a new record for the agent) | A Google OAuth client on the instance, and a token with scope `drive` (all of the account's Drive). So it gets an account of its own, sharing one folder |
| Storage | Within TorBox's plan, while the item stays in the list (to check). The copies stay on Unraid | Ali's 2 TiB, shared with the backups |
| New pieces | qBittorrent (a stack) and mkvtoolnix | The Drive addon's client in compose, a Google account, rclone |
| Limits | 60 uncached torrents an hour (third-party docs). One torrent per show | 750 GiB uploaded a day, shared with the backups' nightly copy |
| Ali's part | The port forward, if TorBox can't connect out to us; adding each torrent in TorBox, unless a record lets the agent do it | The Google account, the OAuth client, signing it in twice (AIOStreams, rclone) |
| Main risk | TorBox not taking a private torrent, or dropping items | Infuse not sending headers: then it plays only at home, through the proxy |

**Recommendation: A.** It plays exactly like everything else, outside the house too, and adds
nothing to the Google account. B is worth it only if TorBox won't take or keep our torrent.

## Both routes: the files

- **Split by story.** Shows whose files are numbered differently get split, so each file holds one
  story. mkvtoolnix's `mkvmerge --split chapters:<n>` cuts at a chapter without re-encoding. Max
  WEB-DLs usually carry chapters, and step 1 checks Krisu's.
- **Named the IMDb way, with our group:** `Time Squad (2001) - S01E03 - Napoleon the
  Conquered.1080p.MAX.WEB-DL.H.264-SKYNET.mkv`. Each show has a list of IMDb's numbers and titles,
  in order, which the renaming follows. These names pass AIOStreams' season, episode and title
  checks as they are, so nothing gets a passthrough.
- **Kept on Unraid,** in a share of their own that Ali makes (Unraid is his), with the torrent or
  the Drive folder they went into. A dropped copy is re-added from there.
- **Boosted** by one ranked rule in AIOStreams (ADR-0023): `pin(keyword(streams, 'releaseGroup',
  'SKYNET'))` puts our file first, above the live-action resolution bonuses too.
- No program of our own: mkvmerge, `mv` from the list, mktorrent or rclone. If the splitting turns
  into a script, its decision record comes with it (rule 6).

## Route A: TorBox

1. **Checks, no PR.**
   - Krisu's files: chapters per half-hour (`mkvmerge -J`), from one downloaded through TorBox.
   - A private test torrent of a few MB (mktorrent, private flag, one open tracker), seeded from a
     throwaway qBittorrent container on docker-dmz and added in TorBox by Ali. Do we reach TorBox
     with no port forward, and does it finish and show in the Library addon's results?
   - How long TorBox keeps a finished private torrent, and whether it counts against the plan.
2. **qBittorrent, one PR** (`runbooks/new-stack.md`): `stacks/dmz/qbittorrent`, no route outside
   the lab, the media share from Unraid. It seeds only our torrents, and stops once TorBox has each.
   If step 1 needed a port forward, Ali adds it on OPNsense, from the PR's exact steps.
3. **Time Squad, no PR.** Split and named as above, one private torrent for the show, seeded until
   TorBox has it. Ali adds it in TorBox (or the agent, with step 4). The `pin` rule goes in.
   Checked: every number from the meta list gives our file first, the right story.
4. **Optional, one PR:** a decision record that lets the agent add our own torrents to TorBox with
   Ali's key (create-torrent only), so each new show needs no step from Ali.
5. **Closing PR:** the stack's README describes how a show is added, and this plan is deleted.

## Route B: Google Drive

1. **Checks, no PR.**
   - Krisu's chapters, as in A.
   - Does Infuse send `EnableRequiredHttpHeaders`? A test file in a test Drive, a header-carrying
     stream in AIOStreams' Jellyfin results, played at home and over the phone's mobile data.
2. **Ali's accounts.**
   - A Google account for media (`skynet.media@…` or similar). It owns nothing: Ali's account shares
     one folder, `aiostreams-media`, with it read-only, so the files count against Ali's 2 TiB.
   - An OAuth client in Google Cloud for that account, published to production (a client in
     Testing loses its tokens after 7 days, ADR-0009), redirect
     `https://aiostreams.aliammar.net/oauth/callback/gdrive`.
3. **One PR: the decision record and the instance's settings.** The new record: media on Drive
   through AIOStreams' addon, scope `drive` on an account that holds nothing else, beside ADR-0009.
   `BUILTIN_GDRIVE_CLIENT_ID` in compose, and `BUILTIN_GDRIVE_CLIENT_SECRET` (Ali, `nix run
   .#secret`) in `stacks/dmz/aiostreams/`. Then Ali signs in once on the addon's configure page,
   which stores the token in the household's configuration.
4. **Time Squad, no PR.** Split and named as above, uploaded by rclone (a `drive.file` remote of
   Ali's account, `runbooks/drive-access.md`) into the shared folder. The addon goes on, and the
   `pin` rule goes in. Checked as in A, and played outside the house.
5. **Closing PR:** `stacks/dmz/aiostreams/README.md` describes the addon and how a show is
   added, and this plan is deleted.

## Undo

- The `pin` rule and the addon: one rollback each in the agent's configuration tool.
- A: the torrent removed in TorBox, the stack removed by `runbooks/retire.md`.
- B: the folder unshared, the client deleted, the variables removed from compose.
- The copies on Unraid stay, unless Ali says to delete them.
