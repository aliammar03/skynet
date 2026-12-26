# Our own release of a show

For a show whose releases don't match the episode list the TV asks by (IMDb's, through AIOStreams),
the household makes its own copy: cut and named the IMDb way, group `SKYNET`, seeded to TorBox by the
seedbox (`stacks/dmz/qbittorrent`). AIOStreams' Library addon offers it from Ali's TorBox, and one
ranked-first rule puts it at the top. The first was Time Squad (2001): Krisu's 26 Max half-hours cut
into IMDb's 53 stories.

The agent does every step but adding the torrent in TorBox, which is Ali's (his account).

## 1. The list and the source (agent)

- **The list:** the show's episodes as the TV gets them: AIOStreams' meta for the IMDb id, through
  the household's manifest (`/meta/series/<imdb id>.json`), each number with its title.
- **The source:** the best release's files, downloaded through the household's results (cached in
  TorBox), their links kept in-process, never printed. Each download's size is checked against the
  result's.
  - Files numbered another way don't come up at the list's numbers. For the minutes the links take,
    an included expression lets that pack alone past the episode checks, rolled back right after:
    `title == '<Show>' ? passthrough(keyword(library(streams), 'folderName', '<its folder>'), 'episode') : []`.
  - The search API takes 5 requests per 10 s.
- **The map:** each source file's stories go to the list's numbers by the titles in its name, in the
  name's order. A release's order can differ from IMDb's (Krisu's S01E04 is IMDb's 1:16 and 1:17).

## 2. The cuts (agent)

A story ends on black; the next opens on its title card (Time Squad's: `MISSION …: <title>`).

1. **The blacks:** every black of 0.5 s or more in the whole file, reference frames only (about 30 s
   a half-hour), and the video's real end, its last packet (a stray late subtitle can make the file
   longer):
   `ffmpeg -skip_frame noref -skip_loop_filter all -i <file> -map 0:v:0 -vf blackdetect=d=0.5:pix_th=0.10 -an -f null -`
   `ffprobe -v error -select_streams v:0 -show_entries packet=pts_time,duration_time -of csv=p=0 -read_intervals <length - 3 min>% <file>`
2. **The break is the black the next card follows.** For the 8 longest blacks between 10% and 95% of
   the video, the frames 1, 2 and 3 s after each one's end, cropped to the card, read by tesseract:
   `ffmpeg -ss <black end + 1> -i <file> -frames:v 1 -vf crop=iw*0.6:ih*0.7:iw*0.2:ih*0.1,scale=1400:-1,format=gray,negate <n>.png`
   `tesseract <n>.png - --psm 11`
   The black whose card holds half the title's words (a quarter, with `MISSION`) is the break.
3. **A story with no card, or a black under 0.5 s** (Time Squad's Recruitment Ad and Killing Time):
   blacks of 0.1 s on a full decode and a card read once a second, in one pass, then the English
   subtitles around the candidates, which say where a story ends:
   `ffmpeg -i <file> -filter_complex "[0:v]split[a][b];[a]blackdetect=d=0.1:pix_th=0.10[ao];[b]fps=1,crop=iw*0.6:ih*0.7:iw*0.2:ih*0.1,scale=900:-1,format=gray,negate[bo]" -map "[ao]" -f null - -map "[bo]" %04d.png`
   `mkvextract <file> tracks <English subtitles>:en.srt`
4. **On a key frame.** mkvmerge starts a part at the first key frame at or after the time it's
   given, so the cut is a key frame: the last one inside the black; with none inside, the first
   after it if that is within 0.5 s, else the last before it (a short card would be lost). Given as
   that key frame's time less 10 ms. The key frames around a cut:
   `ffprobe -v error -select_streams v:0 -show_entries packet=pts_time,flags -of csv=p=0 -read_intervals <cut - 8>%<cut + 8> <file>`
   (flags with `K`).

## 3. The files (agent)

- **Cut** without re-encoding, by ranges that end at the video's end, keeping the video, the English
  audio (default) and the English subtitles (not default; `--no-subtitles` when there are none):
  `mkvmerge -o part.mkv --split parts:00:00:00.000-<cut 1>,<cut 1>-<cut 2>,<cut 2>-<video end + 0.5 s> --title '' --video-tracks <v> --audio-tracks <English> --subtitle-tracks <English> --language <v>:en --default-track-flag <English audio>:yes --default-track-flag <subtitles>:no --no-attachments <file>`
  Each piece's length and tracks (`mkvmerge -J`), and the pieces adding up to the file.
- **Every cut seen:** the frame 2 s into each piece that starts at a cut, from the cut files, on
  contact sheets; each opens on its own card (a long black can push it to 4 s):
  `ffmpeg -ss 2 -i <piece> -frames:v 1 -vf scale=480:-1,format=yuvj420p <n>.jpg`, then
  `ffmpeg -i %02d.jpg -frames:v 1 -vf tile=3x3:padding=4 sheet.jpg`.
- **Named** `<Show> (<year>) - S01E03 - <Title>.1080p.MAX.WEB-DL.DDP2.0.H.264-SKYNET.mkv` (the
  source's tags; `DDP` for E-AC-3, `DD` for AC-3), the title without `<>:"/\|?*` and without `...`,
  all in one folder, `<Show>.<year>.S01-S02.1080p.MAX.WEB-DL.DDP2.0.H.264-SKYNET`. AIOStreams'
  parser ends an episode title at `...`, and the household's episode-title check (0.85 alike) then
  drops the file. A name is fixed before the torrent is made: renaming after it makes a new torrent.
- **One private torrent** for the folder:
  `mktorrent -p -l 22 -a udp://tracker.opentrackr.org:1337/announce -a udp://open.stealth.si:80/announce -c skynet -o <folder>.torrent <folder>`
- **On Unraid:** the folder and its `.torrent` into `/mnt/storage/Media/Releases/` on docker-dmz,
  then into the seedbox (`stacks/dmz/qbittorrent/README.md` → Adding a release). It checks the files
  and seeds (`stalledUP`).

## 4. Into TorBox

1. Ali: TorBox → Add → the `.torrent`, which the agent sends him. Not a magnet: the seedbox doesn't
   hand out a private torrent's file list (libtorrent leaves metadata exchange off for private
   torrents), so TorBox would connect and wait for it forever.
2. The agent: a re-announce, so the seedbox learns TorBox's address and dials it (it isn't reachable
   from outside):
   `docker exec qbittorrent curl -fsS -X POST -d hashes=<hash> http://127.0.0.1:8080/api/v2/torrents/reannounce`.
   `/api/v2/torrents/info` shows `uploaded` reach the size, at about Ali's upload speed (8 GB in
   about half an hour). If it stops while TorBox stays connected, the connection has stalled: the
   torrent stopped and started (`torrents/stop`, `torrents/start`) and re-announced.
3. The agent, once TorBox has it all: the household's search
   (`/api/v1/search?type=series&id=<imdb id>:<s>:<e>`) at every number of the list: our file
   first, and the right story. A file missing there was dropped by a check (the config's
   statistics say which, for a minute: `statistics.enabled`); Time Squad's S01E04 has a pass of its
   own, for that number only (a pass for every SKYNET file lets a pack's fallback file show at the
   numbers it lacks). One plays: a range request answers `206`, Matroska.

The rule that puts our files first covers every release, so nothing changes per show: an excluded
expression in the household's config, `pin(releaseGroup(library(streams), 'SKYNET'), 'top')`.

## Keeping it alive

- The seedbox seeds every release for good, from Unraid. Its torrent list is in `/opt/appdata`
  (backed up), and the releases are in `Media/Releases`.
- TorBox removes a download nobody has played for 30 days, and doesn't allow tools that keep items
  artificially. A show the household watches stays; one nobody watches drops out, and the search
  falls back to the other releases. Re-adding its `.torrent` (in `Media/Releases`) brings it back
  from the seedbox, in about half an hour for 8 GB.

## Taking one away

- Ali removes it in TorBox.
- The agent, from the seedbox:
  `docker exec qbittorrent curl -fsS -X POST -d "hashes=<hash>&deleteFiles=false" http://127.0.0.1:8080/api/v2/torrents/delete`.
- The folder on Unraid stays, unless Ali says to delete it.
