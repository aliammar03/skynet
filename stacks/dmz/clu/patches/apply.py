"""Nineteen fixes to CLU v7.6 until CLU ships its own (stacks/dmz/clu/README.md → Patches).

The container runs this as root before CLU's entrypoint. Each fix replaces one exact piece of
CLU's code. A file is rewritten only when all its fixes apply and the result compiles; when CLU's
code has changed (an update), the fix is reported in the log and that file runs as shipped. With
--strict (the test, so CI on an update's PR) that is an error: one line CLU moved in usenet.py would
otherwise drop its six fixes in silence. --without <name> leaves one out: the test then has to
fail, or CLU no longer needs it (test/run.sh --each).
"""

import sys

USENET = "/app/models/usenet.py"
APP = "/app/app.py"
SCORER = "/app/models/getcomics.py"
SERIES_ROUTES = "/app/routes/series.py"
LIST_ROUTES = "/app/routes/reading_lists.py"
DOWNLOAD_ROUTES = "/app/routes/download_clients.py"
DOWNLOAD_RUNS = "/app/core/download_runs.py"
COLLECTION = "/app/helpers/collection.py"
TRASH = "/app/helpers/trash.py"
SABNZBD = "/app/models/download_clients/sabnzbd_client.py"

# Among results with the same score, the bigger post wins: CLU kept the first one the indexers
# returned, often a small, low-resolution copy.
BIGGER_WINS = (
    "bigger-post-wins-ties",
    "    for r in raw_results:\n"
    "        details = score_result(\n",
    "    # Skynet patch: among equal scores CLU keeps the first, so the biggest (the better copy) goes first.\n"
    "    for r in sorted(raw_results, key=lambda r: r.size or 0, reverse=True):\n"
    "        details = score_result(\n",
)

# An issue with no on-sale date is out by its cover date: CLU's sweep skipped it as unreleased
# (Metron lacks on-sale dates for many older issues), while its filing pass accepts it.
UNDATED_SEARCHED = (
    "search-undated-issues",
    "                status = issue_status.get(issue_num, {})\n"
    '                store_date = issue.get("store_date")\n',
    "                status = issue_status.get(issue_num, {})\n"
    "                # Skynet patch: no on-sale date -> its cover date.\n"
    '                store_date = issue.get("store_date") or issue.get("cover_date")\n',
)

# A filed issue is named from CLU's own record of it (the series' start year), not from the
# release's name, whose year is the cover year: CLU renamed from metadata only when it fetched
# some, and it fetches none for a release that arrives tagged.
NAME_FROM_SERIES = (
    "name-from-series",
    "                new_filename = get_renamed_filename(filename, file_path=temp_dest)\n",
    "                new_filename = _skynet_series_filename(issue, filename) or get_renamed_filename(\n"
    "                    filename, file_path=temp_dest\n"
    "                )\n",
)
NAME_FROM_SERIES_HELPER = (
    "name-from-series",
    "@app_state.single_flight_target_sweep\ndef process_incoming_wanted_issues():\n",
    '''def _skynet_series_filename(issue, filename):
    """Skynet patch: the custom pattern filled from the wanted issue's own series record."""
    try:
        from cbz_ops.rename import (
            _format_issue_month,
            _pad_issue_number,
            apply_custom_pattern,
            apply_filename_cleanup,
            load_custom_rename_config,
            load_issue_pad_width,
        )

        enabled, pattern = load_custom_rename_config()
        if not enabled or not pattern:
            return None
        cover = str(issue.get("cover_date") or "")
        month_name, month_num = _format_issue_month(cover[5:7] or None)
        number = _pad_issue_number(str(issue.get("number") or "").replace("½", ".5"), load_issue_pad_width())
        stem = apply_custom_pattern(
            {
                "series_name": issue.get("series_name") or "",
                "volume_number": "",
                "volume_year": str(issue.get("volume_year") or ""),
                "year": cover[:4],
                "issue_year": cover[:4],
                "issue_month_M": month_name,
                "issue_month_m": month_num,
                "issue_number": number,
                "issue_title": "",
            },
            pattern,
        )
        return apply_filename_cleanup(stem) + os.path.splitext(filename)[1] if stem else None
    except Exception as e:
        app_logger.warning(f"Skynet patch: no series-based name for {filename}: {e}")
        return None


@app_state.single_flight_target_sweep
def process_incoming_wanted_issues():
''',
)

# A hyphen is a space when a release's series name is compared with the wanted one: CLU scored
# "All-Star Superman" 0 against Metron's "All Star Superman" and took the scans named the
# other way. Tried only when the names don't match as written.
HYPHEN_IS_SPACE = (
    "hyphen-is-space",
    "    # Series name matching — must happen before range rejection logic\n"
    "    delta, series_match, sub_series_type, remaining, used_the_swap, detected_variant = \\\n"
    "        _score_series_match(title_lower, title_normalized, search)\n",
    "    # Series name matching — must happen before range rejection logic\n"
    "    delta, series_match, sub_series_type, remaining, used_the_swap, detected_variant = \\\n"
    "        _score_series_match(title_lower, title_normalized, search)\n"
    '    # Skynet patch: a hyphen is a space ("All-Star Superman" is "All Star Superman").\n'
    '    if not series_match and "-" in title_lower + search.series_name:\n'
    "        import dataclasses\n"
    "\n"
    "        delta, series_match, sub_series_type, remaining, used_the_swap, detected_variant = (\n"
    "            _score_series_match(\n"
    '                title_lower.replace("-", " "),\n'
    '                title_normalized.replace("-", " "),\n'
    '                dataclasses.replace(search, series_name=search.series_name.replace("-", " ")),\n'
    "            )\n"
    "        )\n",
)

# When the download client fails a post (articles missing), CLU records it, never takes it again,
# and grabs the next-best accepted post for the issue. CLU stopped at a failed post, and for one issue
# in the nightly search held off for a week.
FAILOVER_HELPERS = (
    "failover",
    "def try_download_for_issue(\n",
    '''_SKYNET_FAILED_FILE = "/config/skynet_failed_posts.json"
_skynet_failed_lock = threading.Lock()


def _skynet_failed_keys():
    """Skynet patch: posts a download client has failed, as (title, size)."""
    import json

    try:
        with open(_SKYNET_FAILED_FILE, encoding="utf-8") as f:
            return {tuple(k) for k in json.load(f)}
    except (OSError, ValueError):
        return set()


def _skynet_failed_before(r):
    return (r.title, r.size or 0) in _skynet_failed_keys()


def _skynet_mark_failed(title, size):
    import json

    with _skynet_failed_lock:
        keys = _skynet_failed_keys() | {(title, size or 0)}
        try:
            with open(_SKYNET_FAILED_FILE, "w", encoding="utf-8") as f:
                json.dump(sorted(keys), f)
        except OSError as e:
            app_logger.warning(f"Skynet patch: could not record failed post {title}: {e}")


def _skynet_remember_alternates(download_id, res, chosen, series_name, issue_num):
    """Skynet patch: the other accepted posts, best first, for when this one fails."""
    ranked = sorted(
        (r for r in res["all_results"] if r["decision"] == "ACCEPT" and r["nzb_url"] != chosen.nzb_url),
        key=lambda r: (-r["score"], -(r["size"] or 0)),
    )
    with _jobs_lock:
        job = usenet_downloads.get(download_id)
        if job is not None:
            job["skynet_post"] = (chosen.title, chosen.size or 0)
            job["skynet_alternates"] = ranked
            job["skynet_issue"] = (series_name, issue_num)


def _skynet_try_next(download_id):
    """Skynet patch: a post the client failed is recorded, and the next-best one grabbed."""
    with _jobs_lock:
        job = dict(usenet_downloads.get(download_id) or {})
    post = job.get("skynet_post")
    if not post:
        return  # a manual grab: nothing to fall back to
    _skynet_mark_failed(*post)
    failed = _skynet_failed_keys()
    left = [a for a in job.get("skynet_alternates") or [] if (a["title"], a["size"] or 0) not in failed]
    series_name, issue_num = job["skynet_issue"]
    if not left:
        app_logger.warning(f"Skynet patch: {post[0]} failed at the client; no other post for {series_name} #{issue_num}")
        return
    nxt = left[0]
    app_logger.info(f"Skynet patch: {post[0]} failed at the client; trying {nxt['title']} ({len(left) - 1} more left)")
    filename = _make_filename(series_name, issue_num, None, "direct match")
    new_id = grab_nzb(nxt["nzb_url"], filename, series=series_name, issue=issue_num)
    if new_id:
        with _jobs_lock:
            new_job = usenet_downloads.get(new_id)
            if new_job is not None:
                new_job["skynet_post"] = (nxt["title"], nxt["size"] or 0)
                new_job["skynet_alternates"] = left[1:]
                new_job["skynet_issue"] = (series_name, issue_num)


def try_download_for_issue(
''',
)
FAILOVER_REMEMBER = (
    "failover",
    "    download_id = grab_nzb(result.nzb_url, filename, series=series_name, issue=issue_num)\n",
    "    download_id = grab_nzb(result.nzb_url, filename, series=series_name, issue=issue_num)\n"
    "    if download_id:\n"
    "        _skynet_remember_alternates(download_id, res, result, series_name, issue_num)\n",
)
FAILOVER_ON_FAILED = (
    "failover",
    '            elif status.status == "failed":\n'
    '                _set_status(download_id, "failed", error="Download failed at client")\n',
    '            elif status.status == "failed":\n'
    '                _set_status(download_id, "failed", error="Download failed at client")\n'
    "                _skynet_try_next(download_id)\n",
)
FAILOVER_SKIP_FAILED = (
    "failover",
    '        if decision == "ACCEPT" and not issue_matched:\n            decision = "REJECT"\n',
    '        if decision == "ACCEPT" and not issue_matched:\n            decision = "REJECT"\n'
    "        # Skynet patch: a post the download client failed before is not taken again.\n"
    '        if decision == "ACCEPT" and _skynet_failed_before(r):\n'
    '            decision = "REJECT"\n',
)

# A post can be damaged before it was posted: every article of it comes, so the client calls it complete.
# CLU can't unpack such a CBR, moves it on as it is, and files it for a wanted issue as a comic that
# doesn't open. Each finished download is tested whole first; a damaged one has failed, and the next post
# is taken (failover). The nightly search and comics-tools' own grabs both go through here.
DAMAGED_POSTS_HELPER = (
    "damaged-posts",
    "def _poll_loop():\n",
    '''def _skynet_damaged(storage_path):
    """Skynet patch: what's wrong with a finished download, or None: the comic in it can't be unpacked whole.
    A damaged one is removed, as the client removes what failed; a download of several counts as damaged only
    when none of them is whole."""
    import subprocess
    import zipfile

    from helpers import archive_extract_timeout, run_archive_tool, sniff_archive_format

    found = [storage_path] if os.path.isfile(storage_path or "") else [
        os.path.join(root, f) for root, _, files in os.walk(storage_path or "") for f in files
    ]
    comics = [p for p in found if os.path.splitext(p)[1].lower() in _COMIC_EXTS - {".pdf", ".cbt"}]
    wrong = {}
    for path in comics:
        if sniff_archive_format(path):  # a RAR or a 7z, whatever its name says: whole if any tool can read it all
            said = []
            for tool in (["unrar", "t", "-p-", "-y"], ["7z", "t", "-y"], ["lsar", "-t"]):
                try:
                    said.append(run_archive_tool([*tool, path], archive_extract_timeout(path)).returncode)
                except (OSError, subprocess.TimeoutExpired):
                    continue
            if said and 0 not in said:
                wrong[path] = "its archive can't be unpacked whole"
            continue
        try:
            with zipfile.ZipFile(path) as z:
                bad = z.testzip()
            if bad:
                wrong[path] = f"{os.path.basename(bad)} in it is broken"
        except (zipfile.BadZipFile, EOFError) as e:
            wrong[path] = str(e)
        except Exception as e:  # not a fault of the post: a mount, a kind of zip Python can't read
            app_logger.warning(f"Skynet patch: could not test {path}: {e}")
    if not wrong or len(wrong) < len(comics):
        return None
    for path in wrong:
        try:
            os.remove(path)
        except OSError:
            pass
    return next(iter(wrong.values()))


def _poll_loop():
''',
)
DAMAGED_POSTS = (
    "damaged-posts",
    '            if status.status == "complete":\n'
    '                imported = _import_completed(status.storage_path, job["filename"])\n',
    '            if status.status == "complete":\n'
    "                broken = _skynet_damaged(status.storage_path)  # Skynet patch: complete, and damaged\n"
    "                if broken:\n"
    '                    _set_status(download_id, "failed", error=f"The post is damaged: {broken}")\n'
    "                    _skynet_try_next(download_id)\n"
    "                    continue\n"
    '                imported = _import_completed(status.storage_path, job["filename"])\n',
)

# SABnzbd tells of its last ten finished downloads unless asked for more. When more than that end between
# two looks, CLU never hears of the others and shows them as downloading until it restarts; one that came is
# never filed. A search takes at most 150 (MAX_DOWNLOADS_PER_SWEEP).
WHOLE_HISTORY = (
    "whole-history",
    '                params={"mode": "history", "output": "json", "apikey": cfg.api_key},\n',
    "                # Skynet patch: SABnzbd tells of the last ten unless asked for more.\n"
    '                params={"mode": "history", "output": "json", "apikey": cfg.api_key, "limit": 200},\n',
)

# CLU sends an alert for each download that ends: with the failover, one for every dead post of every issue,
# 143 in ten minutes for an arc of 64. What its own search takes is told by comics-tools, and by CLU's digest
# of what it filed; only a download started by hand alerts.
QUIET_SEARCH = (
    "quiet-search",
    '    _notify_terminal_status(status, filename, error, "Usenet")\n',
    '    if not (job or {}).get("skynet_post"):  # Skynet patch: not for what its own search took\n'
    '        _notify_terminal_status(status, filename, error, "Usenet")\n',
)

# A series' search aliases are searched on Usenet too, not only used to score: Metron's
# "TMNT: The Last Ronin" is posted as "Teenage Mutant Ninja Turtles - The Last Ronin", and CLU
# found nothing for #2-#5 under the short name.
ALIASES_SEARCHED = (
    "aliases-searched",
    "    queries = _build_queries(series_name, issue_num)\n",
    "    queries = _build_queries(series_name, issue_num)\n"
    "    # Skynet patch: the series' search aliases are searched too.\n"
    "    for _alias in series_aliases or []:\n"
    '        queries += [q for q in _build_queries(" ".join(_alias.split()), issue_num) if q not in queries]\n',
)

# A series' search aliases are filled from ComicVine (the local copy), on subscribing and before
# the scheduled search first searches it (a series mapped any other way): its volume's name when
# it differs from Metron's, and its aliases. Each name is offered once, so one deleted on the
# series page stays deleted. ComicVine lists "Teenage Mutant Ninja Turtles: The Last Ronin" for
# Metron's "TMNT: The Last Ronin", the name the releases are posted under.
SEED_ALIASES = (
    "aliases-from-comicvine",
    "        save_series_mapping(series, path)\n"
    '        app_logger.info(f"Subscribed series {series_id} to {path}")\n',
    "        save_series_mapping(series, path)\n"
    '        app_logger.info(f"Subscribed series {series_id} to {path}")\n'
    "        _skynet_seed_aliases(series)\n",
)
SEED_ALIASES_HELPER = (
    "aliases-from-comicvine",
    '@series_bp.route("/api/series/<int:series_id>/subscribe", methods=["POST"])\n'
    "def subscribe_series(series_id):\n",
    '''_SKYNET_OFFERED_FILE = "/config/skynet_offered_aliases.json"
_skynet_offered_lock = threading.Lock()


def _skynet_seed_aliases(series):
    """Skynet patch: ComicVine's name and aliases for the series' volume, added to its aliases;
    each only once (kept by series id), so one deleted on the series page stays deleted."""
    try:
        import sqlite3

        from models.comicvine_sqlite import get_connection_params
        from models.getcomics import get_series_aliases, update_series_aliases

        name, cv_id = series.get("name") or "", series.get("cv_id")
        db = (get_connection_params() or {}).get("database_path")
        if not (name and cv_id and db and os.path.exists(db)):
            return
        with _skynet_offered_lock:
            try:
                with open(_SKYNET_OFFERED_FILE, encoding="utf-8") as f:
                    offered_all = json.load(f)
            except (OSError, ValueError):
                offered_all = {}
            con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
            row = con.execute(
                "SELECT name, aliases FROM cv_volume WHERE id = ?", (int(cv_id),)
            ).fetchone()
            con.close()
            if not row:
                return
            found = [a for a in (row[1] or "").splitlines() + [row[0] or ""] if a.strip()]
            clean = lambda a: " ".join(a.replace(",", " ").replace(":", " ").split())
            norm = lambda a: clean(a.lower().replace("-", " "))
            offered = set(offered_all.get(str(series["id"]), []))
            if {norm(a) for a in found} <= offered:
                return
            current = [a for a in (get_series_aliases(name) or "").split(",") if a.strip()]
            have = {norm(a) for a in current} | {norm(name)} | offered
            new = [clean(a) for a in found if norm(a) not in have]
            if new:
                update_series_aliases(name, ",".join(current + new))
                app_logger.info(f"Skynet patch: search aliases for {name} from ComicVine: {new}")
            offered_all[str(series["id"])] = sorted(offered | {norm(a) for a in found})
            with open(_SKYNET_OFFERED_FILE, "w", encoding="utf-8") as f:
                json.dump(offered_all, f)
    except Exception as e:
        app_logger.warning(f"Skynet patch: no ComicVine aliases for {series.get('name')}: {e}")


@series_bp.route("/api/series/<int:series_id>/subscribe", methods=["POST"])
def subscribe_series(series_id):
''',
)
SEED_ALIASES_BEFORE_SEARCH = (
    "aliases-from-comicvine",
    "            series_aliases = get_series_alias_list(series_name)\n",
    "            try:  # Skynet patch: ComicVine's names for the series first (routes/series.py)\n"
    "                from routes.series import _skynet_seed_aliases\n"
    "\n"
    "                _skynet_seed_aliases(series)\n"
    "            except ImportError:\n"
    "                pass\n"
    "            series_aliases = get_series_alias_list(series_name)\n",
)

# An issue's search window searches and scores Usenet under the series' aliases too, as the
# scheduled search does: it searched "TMNT: The Last Ronin" alone and showed nothing posted as
# "Teenage Mutant Ninja Turtles - The Last Ronin".
ALIASES_IN_SEARCH_WINDOW = (
    "aliases-in-search-window",
    "            res = search_usenet_for_issue(\n"
    "                series, issue,\n"
    "                issue_year=_as_year(data.get('issue_year')),\n"
    "                series_volume=data.get('series_volume'),\n"
    "            )\n",
    "            # Skynet patch: the series' search aliases, as the scheduled search uses them.\n"
    "            from models.getcomics import get_series_alias_list\n"
    "\n"
    "            res = search_usenet_for_issue(\n"
    "                series, issue,\n"
    "                issue_year=_as_year(data.get('issue_year')),\n"
    "                series_volume=data.get('series_volume'),\n"
    "                series_aliases=get_series_alias_list(series),\n"
    "            )\n",
)

# The scheduled search dates an issue by its cover year, the year its posts carry: it used the
# on-sale year, and took 30 points off any other, so an issue on sale in October to December was
# rejected (Ultimate Spider-Man (2000) #15, on sale 2001-11, cover 2002-01, posted as "(2002)").
COVER_YEAR = (
    "cover-year",
    '                    "issue_year": int(store_date[:4]) if store_date else series_year,\n',
    "                    # Skynet patch: the cover year, as posts carry it.\n"
    '                    "issue_year": int((issue.get("cover_date") or store_date)[:4]) if store_date else series_year,\n',
)

# A post's name is read as its poster meant it. A scene-style one
# ("Absolute.Batman.001.2024.Webrip.The.Last.Kryptonian-DCP") gets its spaces, a decimal issue
# ("001.5") keeps its dot; CLU matched none. A trailing "REPOST" says nothing about the issue.
POST_NAMES_HELPER = (
    "post-names",
    "def _make_filename(series_name, issue_num, chosen_result, tier) -> str:\n",
    '''def _skynet_post_name(title):
    """Skynet patch: a post's name as the scorer needs it."""
    import re

    title = re.sub(r"\\s*[\\[(]?\\bre-?post\\b[\\])]?\\s*$", "", title or "", flags=re.IGNORECASE)
    if " " in title or title.count(".") < 2:
        return title
    return re.sub(r"(?<!\\d)\\.|\\.(?!\\d{1,2}(?!\\d))", " ", title)


def _make_filename(series_name, issue_num, chosen_result, tier) -> str:
''',
)
POST_NAMES = (
    "post-names",
    "        details = score_result(\n"
    "            r.title, series_name, issue_num, issue_year,\n",
    "        details = score_result(\n"
    "            _skynet_post_name(r.title), series_name, issue_num, issue_year,\n",
)

# A download that failed outright (every mirror dead or rate-limited, every post broken) leaves its
# issue to the next scheduled search: CLU held any queued issue off for its seven-day cooldown, so
# The Lost Years #3-#5, failed at GetComics on 11-02, would have waited until 11-09. The cooldown
# still holds an issue whose download completed but wasn't filed (the repeat-download guard).
RETRY_FAILED = (
    "retry-failed-downloads",
    '                    "UPDATE download_run_items SET download_status = ?, updated_at = ? "\n'
    '                    "WHERE download_id = ?",\n'
    "                    (status, _now(), download_id),\n"
    "                )\n"
    "            conn.commit()\n",
    '                    "UPDATE download_run_items SET download_status = ?, updated_at = ? "\n'
    '                    "WHERE download_id = ?",\n'
    "                    (status, _now(), download_id),\n"
    "                )\n"
    "            conn.commit()\n"
    "            # Skynet patch: a failed download left nothing to re-fetch: search again next run.\n"
    '            if status == "failed":\n'
    "                row = conn.execute(\n"
    '                    "SELECT series_id, issue_number FROM download_run_items WHERE download_id = ?",\n'
    "                    (download_id,),\n"
    "                ).fetchone()\n"
    "                if row and row[0] is not None:\n"
    "                    from core.database import clear_wanted_queue_stamp\n"
    "\n"
    "                    clear_wanted_queue_stamp(row[0], row[1])\n",
)

# Another edition of an issue is not the issue, whatever it scores: a director's cut, a preview, a
# mobile or work-in-progress reformat, a noir or facsimile edition, or one in another language than
# English. They join CLU's own list of what never is (a fan edit, a bootleg), read after the series'
# name, so a series that is such an edition keeps its posts. With the regular post absent CLU took The
# Last Ronin #1's Director's Cut and a preview of Absolute Batman #1; "Absolute Batman 002 (2024)
# (French)" scored as high as the English one. A language counts where a release says it, at the end
# or before its format: a story called The Russian Connection is no translation.
OTHER_EDITIONS = (
    "other-editions",
    "|\\bbootleg\\b|\\bcustom\\s+omnibus\\b',\n"
    "    re.IGNORECASE)\n",
    "|\\bbootleg\\b|\\bcustom\\s+omnibus\\b'\n"
    "    # Skynet patch: nor is another edition of the issue, or one in another language.\n"
    "    r\"|\\bdirector'?s\\s+cut\\b|\\bpreview\\s+edition\\b|\\bdigital-mobile\\b|\\bw\\.\\s?i\\.\\s?p\\.\"\n"
    "    r'|\\bnoir\\s+edition\\b|\\bfacsimile\\b'\n"
    "    r'|\\b(?:german|french|spanish|italian|ita|portuguese|brazilian|dutch|polish|russian|czech|hungarian|turkish|swedish'\n"
    "    r'|danish|norwegian|finnish|greek|romanian|croatian|serbian|bulgarian|ukrainian|japanese|korean|chinese)'\n"
    "    r'(?=[\\W_]*(?:$|retail|hybrid|comic|manga|e-?book|digital|web|scan|c2c|bd\\b))',\n"
    "    re.IGNORECASE)\n",
)

# A half issue is one number however it's written: Metron's "½", a post's or a renamed
# download's "000.5", "1/2". The filing pass compared "½" with ".5" and never matched, so
# Ultimate Spider-Man (2000) #½ sat in processed/ as "Ultimate Spider-Man #000.5.cbz". A
# file already named with "½" still counts, and the filed name is "#000.5" (name-from-series), which
# sorts before #1; CLU's padding wrote "00½".
HALF_NUMBERS = (
    "half-issues",
    '    return sign + (text.lstrip("0") or "0")\n',
    '    # Skynet patch: a half issue is one number however it\'s written ("½", "1/2", "000.5").\n'
    '    text = ".5" if text == "1/2" else text.replace("½", ".5")\n'
    '    return sign + (text.lstrip("0") or "0")\n',
)
HALF_FILENAMES = (
    "half-issues",
    '    body = r"0*" + re.escape(digits) + r"(?!\\d)(?!\\.\\d)"\n',
    '    body = r"0*" + re.escape(digits) + r"(?!\\d)(?!\\.\\d)"\n'
    '    # Skynet patch: a half issue\'s file may write "½" (CLU\'s own padding made it "00½").\n'
    '    if digits.endswith(".5"):\n'
    '        body = rf"(?:{body}|0*{re.escape(digits[:-2])}½)"\n',
)

# Each filed issue's file with Metron's dates for it, the cover month and the day it went on sale,
# read-only: Komga's release date is the day it went on sale (comics-tools' comics/dates), and
# an issue's ComicInfo holds only the cover month. No route of CLU's gives the day.
ISSUE_DATES = (
    "issue-dates",
    '@series_bp.route("/api/series/<int:series_id>/check-collection", methods=["GET"])\n'
    "def check_series_collection(series_id):\n",
    '''@series_bp.route("/api/skynet/issue-dates", methods=["GET"])
def skynet_issue_dates():
    """Skynet patch: each filed issue's file and series, with Metron's cover date, store (on-sale) date and cover."""
    from core.database import get_db_connection

    conn = get_db_connection()
    if conn is None:
        return jsonify({"error": "database unavailable"}), 503
    try:
        rows = conn.execute(
            "SELECT cs.file_path, i.number, i.cover_date, i.store_date, i.series_id, i.image FROM collection_status cs"
            " JOIN issues i ON i.id = cs.issue_id WHERE cs.found = 1 AND cs.file_path IS NOT NULL"
        ).fetchall()
    finally:
        conn.close()
    keys = ("path", "number", "cover_date", "store_date", "series_id", "image")
    return jsonify([dict(zip(keys, r)) for r in rows])


@series_bp.route("/api/series/<int:series_id>/check-collection", methods=["GET"])
def check_series_collection(series_id):
''',
)

# An arc's issues in reading order, read-only (comics-tools' comics/arcs): CLU finds Metron's reading lists and
# story arcs by name, but gives their issues only by importing them as lists of its own, matched by name.
ARC_ISSUES = (
    "arc-issues",
    "@reading_lists_bp.route('/api/reading-lists/metron-browse')\ndef metron_browse():\n",
    '''@reading_lists_bp.route('/api/skynet/arc/<kind>/<int:arc_id>')
def skynet_arc(kind, arc_id):
    """Skynet patch: a Metron reading list's issues in its own order, or a story arc's by the day they came out."""
    api, listed = get_flask_api(), kind == 'list'
    about = (fetch_reading_list_detail if listed else fetch_arc_detail)(api, arc_id)
    found = (fetch_reading_list_items if listed else fetch_arc_issues)(api, arc_id)
    if not about or not found:
        return jsonify({'error': 'Metron has nothing there, or does not answer'}), 404
    if listed:
        found = [{**i['issue'], 'part': i['issue_type']} for i in sorted(found, key=lambda i: (i['order'] is None, i['order'] or 0))]
    else:
        day = 'store_date' if all(i['store_date'] for i in found) else 'cover_date'
        found.sort(key=lambda i: str(i[day]))
    return jsonify({'name': about['name'], 'by': about.get('attribution_source'), 'issues': [
        {'series_id': i['series']['id'], 'series': i['series']['name'], 'year': i['series']['year_began'], 'number': i['number'],
         'cover_date': str(i['cover_date']), 'store_date': str(i['store_date'] or ''), 'part': i.get('part')} for i in found]})


@reading_lists_bp.route('/api/reading-lists/metron-browse')
def metron_browse():
''',
)

# A full trash gives up first what went into it first: CLU went by each file's own date, so a comic from
# October that was swapped out a minute ago went before others trashed weeks back.
TRASH_IN_ORDER = (
    "trash-in-order",
    '    items.sort(key=lambda x: x["mtime"])\n    return items\n',
    "    # Skynet patch: oldest by when it was trashed, not by the file's own date.\n"
    '    trashed = {name: entry.get("deleted_at") for name, entry in _load_manifest().items()}\n'
    '    items.sort(key=lambda x: trashed.get(x["name"]) or x["mtime"])\n    return items\n',
)

FIXES = {
    USENET: [
        BIGGER_WINS,
        FAILOVER_HELPERS,
        FAILOVER_REMEMBER,
        FAILOVER_ON_FAILED,
        FAILOVER_SKIP_FAILED,
        DAMAGED_POSTS_HELPER,
        DAMAGED_POSTS,
        QUIET_SEARCH,
        ALIASES_SEARCHED,
        POST_NAMES_HELPER,
        POST_NAMES,
    ],
    APP: [
        UNDATED_SEARCHED,
        NAME_FROM_SERIES,
        NAME_FROM_SERIES_HELPER,
        SEED_ALIASES_BEFORE_SEARCH,
        COVER_YEAR,
    ],
    SCORER: [HYPHEN_IS_SPACE, OTHER_EDITIONS],
    SERIES_ROUTES: [SEED_ALIASES, SEED_ALIASES_HELPER, ISSUE_DATES],
    LIST_ROUTES: [ARC_ISSUES],
    DOWNLOAD_ROUTES: [ALIASES_IN_SEARCH_WINDOW],
    DOWNLOAD_RUNS: [RETRY_FAILED],
    COLLECTION: [HALF_NUMBERS, HALF_FILENAMES],
    TRASH: [TRASH_IN_ORDER],
    SABNZBD: [WHOLE_HISTORY],
}


def patch(path, fixes):
    """Whether the file runs with its fixes."""
    with open(path, encoding="utf-8") as f:
        text = original = f.read()
    for name, old, new in fixes:
        if new in text:
            continue  # applied at an earlier start of this container
        if text.count(old) != 1:
            print(f"clu-patch: {path}: {name} doesn't match CLU's code; the file runs as shipped")
            return False
        text = text.replace(old, new)
    names = ", ".join(dict.fromkeys(name for name, _, _ in fixes))
    if text == original:
        print(f"clu-patch: {path}: {names} (already applied)")
        return True
    try:
        compile(text, path, "exec")
    except SyntaxError as e:
        print(f"clu-patch: {path}: the patched code doesn't compile ({e}); the file runs as shipped")
        return False
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    print(f"clu-patch: {path}: {names}")
    return True


if "--names" in sys.argv:
    sys.exit(print(*dict.fromkeys(name for fixes in FIXES.values() for name, _, _ in fixes)))
skipped = sys.argv[sys.argv.index("--without") + 1] if "--without" in sys.argv else None
if skipped and not any(skipped == name for fixes in FIXES.values() for name, _, _ in fixes):
    sys.exit(f"clu-patch: no fix named {skipped}")
failed = False
for path, fixes in FIXES.items():
    fixes = [f for f in fixes if f[0] != skipped]
    try:
        failed |= not patch(path, fixes)
    except Exception as e:
        print(f"clu-patch: {path}: {e}; the file runs as shipped")
        failed = True
if failed and "--strict" in sys.argv:
    sys.exit("clu-patch: not every fix applies to this CLU (README → Patches)")
