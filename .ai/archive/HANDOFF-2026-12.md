
## 2026-12-01 08:38 - Antigravity
- Done: Added Windows single-instance mutex + window-raise event (`_acquire_single_instance`) and startup `.bak` backup (`study_data.json.bak`) in `study_tracker.py`, plus `.gitignore` update, to prevent duplicate instances from overwriting `study_data.json`.
- Files: `study_tracker.py`, `.gitignore`, `.ai/HANDOFF.md`
- Not verified / next: Verified `py_compile`, mutex duplicate rejection, and headless app init; live OneDrive version-history restore of user's `2026-12-01` morning session cannot be performed without user's Microsoft auth.

## 2026-12-01 09:01 - Antigravity
- Done: Hardened `_acquire_single_instance()` with `WinDLL("kernel32", use_last_error=True)`, `c_void_p` handle typing, `ctypes.get_last_error()`, and `FindWindowW(None, "Study Tracker")` check so pre-patch instances also block duplicates.
- Files: `study_tracker.py`, `.ai/HANDOFF.md`
- Not verified / next: Verified `py_compile` and duplicate mutex rejection; user needs to close existing duplicate windows and relaunch once.

## 2026-12-02 16:35 - Antigravity
- Done: Removed `fg_cls in ("WorkerW", "Progman", "SHELLDLL_DefView")` topmost promotion in `_apply_pin_mode()` (`calendar/calendar_widget.py`) so clicking the secondary monitor's desktop no longer raises the calendar widget above open windows on the primary monitor; `Win+D` still keeps it visible via `lowest == 0`. Archived 10 older entries to `.ai/archive/HANDOFF-2026-11.md`.
- Files: `calendar/calendar_widget.py`, `.ai/HANDOFF.md`, `.ai/archive/HANDOFF-2026-11.md`
- Not verified / next: Multi-monitor live click behavior should be checked by user after relaunching the widget.

## 2026-12-03 05:56 - Antigravity
- Done: Updated `format_server_rank`, header/profile rank badges, leaderboard rows, and emblem rank plate in `study_tracker.py` so Master+ (`>= 3,000 RP`) displays exact server rank (`N위` / `N등` / `#N`) instead of percentage.
- Files: `study_tracker.py`, `.ai/HANDOFF.md`
- Not verified / next: Verified `py_compile`, `format_server_rank()` assertions, and headless UI refresh; live GUI screenshot not checked.

## 2026-12-03 06:40 - Antigravity
- Done: Removed the subject dropdown button/menu (`subject_btn`, `subject_menu`, `_fill_subject_menu`) from the left panel in `study_tracker.py` while keeping underlying subject data helpers intact for stats/tests compatibility.
- Files: `study_tracker.py`, `.ai/HANDOFF.md`
- Not verified / next: Verified with `unittest discover -s tests` and headless app init.

## 2026-12-03 14:33 - Antigravity
- Done: Added GitHub Gist cloud sync (`cloud_sync.py`, `study_tracker.py` `☁ 동기화` button/modal + auto pull/push, `.gitignore` for `cloud_sync_config.json`) and mobile PWA (`docs/index.html`, `docs/manifest.json`, `docs/icon.svg`) with `tests/test_cloud_sync.py`.
- Files: `cloud_sync.py`, `study_tracker.py`, `docs/index.html`, `docs/manifest.json`, `docs/icon.svg`, `tests/test_cloud_sync.py`, `.gitignore`, `.ai/HANDOFF.md`
- Not verified / next: `unittest discover -s tests` passed; live GitHub Gist API roundtrip and GitHub Pages mobile browser rendering require user's GitHub repo/PAT setup.

## 2026-12-03 15:01 - Antigravity
- Done: Added SVG tier emblem badge, LP/RP bar, and tier color card to mobile PWA (`docs/index.html`) and included `tier_idx`, `leg_lv`, `cur_lp`, `base_color` in `study_tracker.py`'s `_build_cloud_summary()`.
- Files: `docs/index.html`, `study_tracker.py`, `.ai/HANDOFF.md`
- Not verified / next: Verified with `unittest discover -s tests`; needs push to GitHub `Studytr` (`main`) for live GitHub Pages update.

## 2026-12-03 15:13 - Antigravity
- Done: Removed the daily goal progress bar from `docs/index.html` and added a monthly heatmap calendar plus today/selected-date time-edit modal with Gist push.
- Files: `docs/index.html`, `.ai/HANDOFF.md`
- Not verified / next: Needs GitHub `Studytr` push and live mobile check.

## 2026-12-03 15:20 - Antigravity
- Done: Added live mobile RP/rank/tier recalculation (`synced_total_sec`, `n_pop`, `s_eff`) and mobile 1:1 battle victory claim (`claimed_battles` synced back to PC `_apply_remote_sync`) in `docs/index.html` and `study_tracker.py`.
- Files: `docs/index.html`, `study_tracker.py`, `.ai/HANDOFF.md`
- Not verified / next: Run `unittest discover -s tests` and push to `Studytr` (`main`).

## 2026-12-03 16:28 - Antigravity
- Done: Removed `목표 N%` subtitle text from `study_widget/study_widget.py` (keeping battle gap and hint messages intact).
- Files: `study_widget/study_widget.py`, `.ai/HANDOFF.md`
- Not verified / next: Verified with `unittest discover -s tests`; user needs to restart the desktop study widget to see the updated UI.

## 2026-12-03 19:53 - Antigravity
- Done: Moved `sub_lbl` (battle gap / hint) to its own row below `timer_lbl` in `study_widget/study_widget.py` so long rival names no longer overlap or get clipped by the timer.
- Files: `study_widget/study_widget.py`, `.ai/HANDOFF.md`
- Not verified / next: Verified with `test_study_widget.py`; user needs to restart the desktop study widget.

## 2026-12-03 21:50 - Antigravity
- Done: Excluded sibling widgets (`Desktop Calendar`, `Study Status Widget`) in `_find_lowest_normal_window()` of both `study_widget/study_widget.py` and `calendar/calendar_widget.py` to stop 600ms Z-order ping-pong border flicker, and cached `root.configure(bg=...)` in `study_widget.py`.
- Files: `study_widget/study_widget.py`, `calendar/calendar_widget.py`, `.ai/HANDOFF.md`
- Not verified / next: Run `unittest discover -s tests`; user needs to restart both widgets to apply.

## 2026-12-03 22:09 - Antigravity
- Done: Removed `이름 변경` / `이름변경` buttons in `study_tracker.py` (click name label directly to rename) and shortened left-panel LP bar/tier line, leaderboard summary, pinned battle text, and rival row status labels to prevent text clipping at default 940x600 window size.
- Files: `study_tracker.py`, `.ai/HANDOFF.md`
- Not verified / next: Run `unittest discover -s tests`.

## 2026-12-03 22:15 - Antigravity
- Done: Compacted leaderboard top summary, percentage column (`0.01%` without `상위`), right-side RP/gap text, and moved studying/awake indicator to a compact dot/icon before rival names in `study_tracker.py` so nothing clips at 940x600.
- Files: `study_tracker.py`, `.ai/HANDOFF.md`
- Not verified / next: Run `unittest discover -s tests`.

## 2026-12-03 06:15 - Antigravity
- Done: Built standalone Windows 11 desktop Study Status Widget (`study_widget/study_widget.py`, `study_widget/스터디위젯_실행.bat`) rendering live CODM tier emblem/RP/server rank, 1s live stopwatch + subject, remote `▶ 시작 / ⏸ 정지` (`AntigravityStudyTrackerToggleEvent` + `--minimized --autostart`), and `본체 열기` without ever writing to `study_data.json`. Added `_write_live_status()` sidecar (`study_data.json.status`) and toggle event hook in `study_tracker.py`, plus 4 unit tests in `tests/test_study_widget.py` (25/25 passing).
- Files: `study_tracker.py`, `study_widget/study_widget.py`, `study_widget/스터디위젯_실행.bat`, `tests/test_study_widget.py`, `.gitignore`, `.ai/HANDOFF.md`
- Not verified / next: User should restart any already-open `Study Tracker` instance once to activate `AntigravityStudyTrackerToggleEvent` and `study_data.json.status` live updates; interactive desktop rendering not visually inspected from agent shell.

## 2026-12-03 06:23 - Antigravity
- Done: Handled Google OAuth 7-day testing refresh-token expiry (`invalid_grant`) in `calendar/calendar_widget.py` by clearing the expired token file (preserving cached events), surfacing a clear re-login + "앱 게시" message, and auto-opening Settings on manual sync failure. Aligned `study_widget/study_widget.py` default position directly beneath `calendar_data.json`'s geometry so it doesn't overlap resized calendars.
- Files: `calendar/calendar_widget.py`, `study_widget/study_widget.py`, `tests/test_calendar_widget.py`, `.ai/HANDOFF.md`
- Not verified / next: User needs to re-authenticate Google Calendar once (and optionally click "앱 게시" in Google Cloud Console Audience page to remove 7-day expiry) and launch `study_widget/스터디 위젯.lnk`.

## 2026-12-04 06:56 - Antigravity
- Done: Updated `_apply_pin_mode()` in both `study_widget/study_widget.py` and `calendar/calendar_widget.py` to skip sibling widget HWNDs when checking `GW_HWNDNEXT` below `lowest`, stopping the 600ms Z-order tug-of-war flicker.
- Files: `study_widget/study_widget.py`, `calendar/calendar_widget.py`, `.ai/HANDOFF.md`
- Not verified / next: Verified with widget & calendar unit tests; user needs to restart both widgets.

## 2026-12-04 11:44 - Antigravity
- Done: Repaired git worktree paths after OneDrive->Desktop move and skipped redundant `SetWindowPos(..., HWND_TOPMOST)` when `WS_EX_TOPMOST` is already set (`lowest == 0` / startup grace / `is_own`) in `study_widget/study_widget.py` and `calendar/calendar_widget.py`.
- Files: `study_widget/study_widget.py`, `calendar/calendar_widget.py`, `.ai/HANDOFF.md`
- Not verified / next: Verified with widget & calendar unit tests; user should open IDE workspace at `C:\Users\tmdgu\Desktop\G` and restart both widgets.

## 2026-12-04 11:53 - Antigravity
- Done: Integrated the Study Status Widget (tier emblem, LP bar, live timer, battle status, start/stop & open tracker buttons) directly into the bottom dock of `calendar/calendar_widget.py` so both run in a single window with zero Z-order flicker.
- Files: `calendar/calendar_widget.py`, `.ai/HANDOFF.md`
- Not verified / next: Verified with `test_calendar_widget.py` and `test_study_widget.py`; user should close the standalone study widget and relaunch `calendar/캘린더 위젯.lnk`.

## 2026-12-04 11:57 - Antigravity
- Done: Added missing self.anim_tick = 0 to CalendarWidgetApp.__init__ so Master/GM/Legendary emblems render without AttributeError.
- Files: calendar/calendar_widget.py, .ai/HANDOFF.md
- Not verified / next: Verified live launch with user Grandmaster data; merged to main.

## 2026-12-08 15:12 - Antigravity
- Done: Fixed `_resync_settled_date()` in `study_tracker.py` so editing/syncing one day no longer triggers `_reconcile_all_settlements()` (which retroactively bumped 17 past absent days from -60 to -100 RP once user reached 5400+ RP).
- Files: `study_tracker.py`, `.ai/HANDOFF.md`
- Not verified / next: Run `test_study_tracker.py`, restore user's 680 RP in `study_data.json`, and sync Gist.

## 2026-12-08 15:30 - Claude Code
- Done: Followed up Antigravity's resync fix: full suite passes (31); added regression test (fails on pre-fix code with -100). Checked live study_data.json: all 17 absent days already back at -60, rp_bonus 2358 = battle 1465 + settled 783 + quest 110, so the 680 RP is restored.
- Files: tests/test_study_tracker.py, .ai/HANDOFF.md
- Not verified / next: Gist not pushed by agent; the app pushes local RP on its next sync (pull only merges study seconds + claimed battles).

## 2026-12-10 - Claude Code
- Done: User left timer running overnight; set live study_data.json 2026-12-10 to 7200s (was 45703), season_seconds -38503, and lowered the same day in the Gist so sync won't re-add it. Backup: study_data.before-overnight-fix-20261210.json.
- Files: study_data.json (live, git-ignored), Gist records
- Not verified / next: 2026-12-09 (10762s, already settled) left unchanged; today's rival battle is still active.

## 2026-12-12 18:45 - Claude Code
- Done: User retired the Roblox macro; removed it, the standalone study widget launcher/shortcut/config (merged into calendar), stale data copies and caches. Archived old handoff entries.
- Files: `roblox_afk_macro.py`, `매크로_실행.bat`, `study_widget/스터디위젯_실행.bat`, `.ai/HANDOFF.md`, `.ai/archive/`
- Not verified / next: Keep `study_widget/study_widget.py` (calendar imports it). Startup shortcuts still point at the old OneDrive path.

## 2026-12-12 19:10 - Claude Code
- Done: Read-only improvement review with Antigravity and Codex. Agreed top 3 (not implemented): sync must propagate lowered times; surface save/sync failures and pull before push; keep multiple backups.
- Files: none (`.ai/HANDOFF.md` only)
- Not verified / next: Awaiting user decision; sync issues found by code reading, not reproduced (`cloud_sync.py`, `study_tracker.py`, `docs/index.html`).


## 2026-12-12 19:40 - Claude Code
- Done: Implemented .ai/plan-sync-20261212.md (PC by Claude, PWA/calendar by Antigravity, Codex review: no bugs); phone 3h prompt also checks while visible; tests isolated from real sync config.
- Files: `study_tracker.py`, `cloud_sync.py`, `docs/index.html`, `calendar/calendar_widget.py`, `tests/`, `.gitignore`
- Not verified / next: Not pushed (PWA goes live only after push); apps need restart; no real phone/Gist round-trip or visual check done.

## 2026-12-12 20:00 - Claude Code
- Done: Calendar widget split into 일정 / 시간 tabs (time tab: per-day study time heatmap and month total); pushed main.
- Files: `calendar/calendar_widget.py`, `tests/test_calendar_widget.py`
- Not verified / next: No visual check; widget and tracker need restart; verify PWA on phone after Pages deploy.

## 2026-12-12 20:40 - Claude Code
- Done: Automatic seasons (semester = 16 weeks from 3/2 or 9/1, shifted past weekend/3·1 substitute holiday; vacation until next start). Old season archived, records kept.
- Files: `study_tracker.py`, `tests/test_seasons.py`, `tests/`
- Not verified / next: Full `unittest discover` crashes in Tk teardown (also at 5e24a35); 42 tests pass per class in separate processes. Not pushed.

## 2026-12-12 20:55 - Claude Code
- Done: Vacation seasons are looser: daily goal 2/3 of tier goal, absence penalty halved.
- Files: `study_tracker.py`, `tests/test_seasons.py`
- Not verified / next: 43 tests pass per class; not pushed.

## 2026-12-13 - Claude Code
- Done: Fixed tracker memory leak (~1GB/h): Tk 9.0 does not return memory of deleted canvas items, so the badge canvas now reuses items (ReusingCanvas).
- Files: `study_tracker.py`, `tests/test_reusing_canvas.py`
- Not verified / next: Flat over 100s only (not hours); other canvases still delete/create but rarely redraw. Not pushed.

## 2026-12-14 - Claude Code
- Done: Save retries os.replace when a reader locks the file (WinError 5); leaderboard re-sorts by live battle-rival RP so ranks match scores.
- Files: `study_tracker.py`, `tests/test_study_tracker.py`
- Not verified / next: Badge/header rank outside the leaderboard ignores live battle RP. Tracker restart needed; not pushed.

