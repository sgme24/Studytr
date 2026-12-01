# 작업 인수인계 기록 (Handoff Log)

Antigravity와 Claude Code가 작업을 이어받기 위한 공유 로그입니다. (이전 기록은 `.ai/archive/HANDOFF-2026-11.md` 참조)

---

## 2026-11-24 21:19 - Claude Code
- Done: Tier cutoffs: Grandmaster = top 500, Legendary = top 100 with pyramid stars (★1 51-100, ★2 26-50, ★3 11-25, ★4 4-10, ★5 1-3; ★0 removed; RP minimums 5400..9000 kept). Leaderboard "TOP 20" tab is now "Legendary" (top 100, 5 pages of 20). Tier guide texts updated. Merged to main.
- Files: study_tracker.py, tests/test_study_tracker.py, .ai/HANDOFF.md
- Not verified / next: leaderboard refresh is ~0.75s per rebuild (both tabs, pre-existing cost of row widgets); battle underdog bonus still keyed to top 20.

## 2026-11-24 21:29 - Claude Code
- Done: Battle underdog multiplier now 1.0 + min(1, max(0, rival RP - my RP) / 2000) (max x2.0), replacing rank-based tiers. Leaderboard tab renamed "👑 TOP 100". Merged to main.
- Files: study_tracker.py, .ai/HANDOFF.md
- Not verified / next: existing active battle keeps its stored win_rp.

## 2026-11-24 21:31 - Claude Code
- Done: At user's request, edited live study_data.json (app closed): today's active battle vs OUG.Tectonic re-priced to mult 2.0 / win_rp 300 (was 1.5 / 225). Backup at %TEMP%/study_data.before-battle-fix.json.
- Files: study_data.json (live, untracked), .ai/HANDOFF.md
- Not verified / next: none.

## 2026-11-24 21:36 - Claude Code
- Done: Fixed battle claim/forfeit paying repeatedly: callers passed (rival_name, slot_rank) swapped, so _record_battle_result crashed after adding RP and left the battle active. Fixed arg order and made _record_battle_result validate first and clear active_battle before paying. Repaired live data: removed 8 duplicate +300 payouts (rp_bonus 3264 -> 864), recorded the single win. Test added.
- Files: study_tracker.py, tests/test_study_tracker.py, .ai/HANDOFF.md, study_data.json (live)
- Not verified / next: pre-fix backup copy failed (wrong cwd); older backup %TEMP%/study_data.before-battle-fix.json exists.

## 2026-11-25 09:12 - Antigravity
- Done: Built Windows 11 dark desktop calendar widget (`calendar_widget.py`) + launcher (`캘린더위젯_실행.bat`) with stdlib OAuth2 PKCE Google Calendar v3 two-way sync, local fallback, Win+D-safe desktop Z-order pin mode, opacity/lock settings, search, and agenda drawer. Added 9 headless unit tests (`tests/test_calendar_widget.py`, 21/21 total tests passing) and archived 12 older handoff entries to `.ai/archive/HANDOFF-2026-11.md`.
- Files: `calendar_widget.py`, `캘린더위젯_실행.bat`, `tests/test_calendar_widget.py`, `.gitignore`, `.ai/plan.md`, `.ai/HANDOFF.md`, `.ai/archive/HANDOFF-2026-11.md`
- Not verified / next: Live Google OAuth browser sign-in and on-screen Windows 11 Win+D / visual rendering were not run interactively (OAuth requires user's `google_credentials.json`).

## 2026-11-25 12:52 - Antigravity
- Done: Moved calendar widget files (`calendar_widget.py`, `캘린더위젯_실행.bat`) into `calendar/` subfolder, updated `ICON_FILE` fallback, made launcher batch check `pythonw`/`pyw`/`python`, and updated `tests/test_calendar_widget.py` import path.
- Files: `calendar/calendar_widget.py`, `calendar/캘린더위젯_실행.bat`, `tests/test_calendar_widget.py`, `.ai/HANDOFF.md`
- Not verified / next: Live Google OAuth browser sign-in and interactive Win+D desktop behavior remain unverified without `google_credentials.json`.

## 2026-11-25 12:57 - Antigravity
- Done: Fixed desktop widget disappearing behind File Explorer / Wallpaper Engine immediately on launch (`calendar/calendar_widget.py`): added 4s startup grace, kept active widget/owned dialogs on top, anchored desktop mode right above `Progman`/`WorkerW` (`SHELLDLL_DefView`) instead of blind `HWND_BOTTOM`, and added Windows single-instance mutex (`_acquire_single_instance`).
- Files: `calendar/calendar_widget.py`, `.ai/HANDOFF.md`
- Not verified / next: Interactive desktop Z-order above Wallpaper Engine still requires user check on live desktop.

## 2026-11-25 13:02 - Antigravity
- Done: Updated `calendar/calendar_widget.py` so desktop mode raises to `HWND_TOPMOST` during the 5s startup grace, on re-launch (`AntigravityDesktopCalendarRaiseEvent`), when interacting with widget/dialogs, and on `Win+D`/desktop (`Shell_TrayWnd`/null fg), while tucking right below `_find_lowest_normal_window()` when other apps are active.
- Files: `calendar/calendar_widget.py`, `.ai/HANDOFF.md`
- Not verified / next: User should re-run `캘린더위젯_실행.bat` or `캘린더 위젯.lnk` on live desktop after killing PID 13648.

## 2026-11-25 13:15 - Antigravity
- Done: Added `client_secret_*.json` to `.gitignore` to protect Google OAuth desktop client secrets stored in `calendar/`.
- Files: `.gitignore`, `.ai/HANDOFF.md`
- Not verified / next: Live widget + Google Calendar sync confirmed active (`calendar_token.json` and `calendar_data.json` populated).

## 2026-11-25 13:20 - Antigravity
- Done: Fixed taskbar clicks (`Shell_TrayWnd`/`Shell_SecondaryTrayWnd`/null fg) raising the calendar widget to `HWND_TOPMOST`; added DWM cloaked check (`DWMWA_CLOAKED`) in `_find_lowest_normal_window()` and skipped redundant `SetWindowPos` calls when already placed below `lowest`.
- Files: `calendar/calendar_widget.py`, `.ai/HANDOFF.md`
- Not verified / next: Live taskbar click behavior should be confirmed by user after restarting the widget.

## 2026-11-26 14:37 - Antigravity
- Done: Fixed calendar widget rising above its own Settings/Event/Search `Toplevel` modals (`_open_modal_hwnds()`, `attributes("-topmost", True)` on modals, and placing `_hwnd` behind open modal HWNDs in `_apply_pin_mode()`).
- Files: `calendar/calendar_widget.py`, `.ai/HANDOFF.md`
- Not verified / next: Verified modal Z-order programmatically; live user restart needed if an old `pythonw.exe` instance is running.

## 2026-11-26 22:09 - Antigravity
- Done: Removed the mandatory post-battle-start extra study requirement (`req_extra` / `지금부터 +n분 추가 공부`) from 1:1 rival battles in `study_tracker.py` so battle win targets use the rival's daily target (`rv_base_target_min`) directly even when started late at night.
- Files: `study_tracker.py`, `.ai/HANDOFF.md`
- Not verified / next: Verified `py_compile` and headless `_get_active_battle_snapshot()` target calculation; interactive battle dialog click-through was not tested visually.

## 2026-12-01 08:38 - Antigravity
- Done: Added Windows single-instance mutex + window-raise event (`_acquire_single_instance`) and startup `.bak` backup (`study_data.json.bak`) in `study_tracker.py`, plus `.gitignore` update, to prevent duplicate instances from overwriting `study_data.json`.
- Files: `study_tracker.py`, `.gitignore`, `.ai/HANDOFF.md`
- Not verified / next: Verified `py_compile`, mutex duplicate rejection, and headless app init; live OneDrive version-history restore of user's `2026-12-01` morning session cannot be performed without user's Microsoft auth.

## 2026-12-01 09:01 - Antigravity
- Done: Hardened `_acquire_single_instance()` with `WinDLL("kernel32", use_last_error=True)`, `c_void_p` handle typing, `ctypes.get_last_error()`, and `FindWindowW(None, "Study Tracker")` check so pre-patch instances also block duplicates.
- Files: `study_tracker.py`, `.ai/HANDOFF.md`
- Not verified / next: Verified `py_compile` and duplicate mutex rejection; user needs to close existing duplicate windows and relaunch once.
