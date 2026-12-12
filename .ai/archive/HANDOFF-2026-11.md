# Archived Handoff Log (2026-11)

### [2026-11-13] 초기 세팅
- **작성 에이전트**: Antigravity
- **한 일**: Antigravity ↔ Claude Code 공유 협업 설정 (`AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `.ai/HANDOFF.md`) 생성
- **바꾼 파일**: `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `.ai/HANDOFF.md`
- **남은 일 / 다음 단계**: 필요한 기능 개발 또는 리팩토링 진행

## 2026-11-15 06:42 - Antigravity
- Done: Simplified `study_tracker.py` (-896 lines) and initialized Git repository (`main`) with dual worktrees (`.worktrees/claude` on `claude`, `.worktrees/antigravity` on `antigravity`) and `.gitignore` protecting `study_data.json`.
- Files: `.gitignore`, `AGENTS.md`, `.ai/HANDOFF.md`, `study_tracker.py`
- Not verified / next: Ready for parallel work in `.worktrees/claude` and `.worktrees/antigravity`.

## 2026-11-15 06:48 - Claude Code
- Done: Added focus session presets + combo label, auto-claimed daily missions (quest_rp kept separate so settlement reconcile no longer wipes it), weekly goal bar, 1-line daily note, 9 achievements (all in study_tracker.py, branch claude).
- Files: study_tracker.py, .ai/HANDOFF.md
- Not verified / next: headless logic test passed, but not visually checked on screen; mini widget unchanged; not merged into main yet.

## 2026-11-15 09:08 - Claude Code
- Done: Implemented plan.md v2 in study_tracker.py: per-subject tracking + stats dialog (header button), mini widget HUD (status line, progress bar, note), streak freeze (auto-use for yesterday, weekly-goal award, cap 2) + weekly review card. Merged claude into main.
- Files: study_tracker.py, .ai/HANDOFF.md
- Not verified / next: headless tests passed (legacy boot, subjects, HUD, freeze, review) but no on-screen visual check; left-panel emblem canvas is shorter now at default window size; antigravity branch needs git rebase main.

## 2026-11-15 09:14 - Claude Code
- Done: Redrew tier emblems in _draw_codm_rank_emblem (gradient metal shield, layered feather wings, per-tier crests, folded ribbon, glow, serif numerals); added _mix color helper. Committed on claude, not merged to main yet.
- Files: study_tracker.py, .ai/HANDOFF.md
- Not verified / next: rendered all tiers to PNG and checked by eye, ~2ms/frame at top tier; not checked inside leaderboard rows / tier guide on screen; awaiting user OK to merge.

## 2026-11-15 09:20 - Claude Code
- Done: Replaced the "M"/"GM" text on Master/Grandmaster emblems with drawn symbols (cut diamond / 8-point compass star). Previous emblem redesign (71ce1a2) is already merged to main; this commit is on claude only.
- Files: study_tracker.py, .ai/HANDOFF.md
- Not verified / next: checked via PNG render only; awaiting user OK to merge into main.

## 2026-11-24 20:50 - Claude Code
- Done: Atomic save (tmp + os.replace) and corrupt-file guard (moved to .broken-*.bak, never overwritten). Removed daily note, check_in/daily_goal missions (duplicated midnight settlement), dead keys coins/owned_items/equipped_items/daily_goal_hours/memo. Added tests/ (8 headless tests) + AGENTS.md rule 7. Merged to main.
- Files: study_tracker.py, tests/test_study_tracker.py, .gitignore, AGENTS.md, .ai/HANDOFF.md
- Not verified / next: booted a copy of live data (records/RP unchanged, quest_rp kept); no on-screen check; antigravity branch still needs git rebase main.

## 2026-11-24 20:53 - Claude Code
- Done: Added exam D-day badge to header (EXAM_START/EXAM_END constants, exam 2026-12-15~17; hides after exam) + test. Merged to main.
- Files: study_tracker.py, tests/test_study_tracker.py, .ai/HANDOFF.md
- Not verified / next: dates are hardcoded on purpose; change the constants for the next exam.

## 2026-11-24 20:56 - Claude Code
- Done: Removed focus sessions and the mission system (no missions left; earned quest_rp kept). Header D-day replaced by a date-based exam progress bar in the left panel (EXAM_PREP_START 11-24 -> EXAM_START 12-15, hidden after 12-17). Mission button is now weekly goal + achievements. Merged to main.
- Files: study_tracker.py, tests/test_study_tracker.py, .ai/HANDOFF.md
- Not verified / next: old data keys daily_quests/daily_focus_sessions left untouched in study_data.json (unused); exam dates are constants.

## 2026-11-24 20:59 - Claude Code
- Done: Removed leaderboard "티어표" and "+ 친구배치" buttons and the whole friend-placement feature (_existing_db_names, auto_place_friends, open_bulk_friend_dialog). Tier guide still opens from profile/emblem/rank bar. Merged to main.
- Files: study_tracker.py, .ai/HANDOFF.md
- Not verified / next: slot renaming (open_rename_dialog) kept; tests pass, leaderboard header checked by screenshot.

## 2026-11-24 21:02 - Claude Code
- Done: Main emblem canvas background is now a tier-colored radial vignette (dark_color/base_color); emblem's own glow is skipped on that canvas only. Tier guide/leaderboard emblems unchanged. Merged to main.
- Files: study_tracker.py, .ai/HANDOFF.md
- Not verified / next: checked all tiers via screenshot render; not watched live for a rank-up transition.

## 2026-11-24 21:12 - Claude Code
- Done: Virtual server population x10 (~169k; top % unchanged, rank-gated GM/Legendary harder; live data now #1840, still Master). Main emblem shows a plate under the ribbon: "#rank" if <=200, else plain "1.1%". Merged to main.
- Files: study_tracker.py, .ai/HANDOFF.md
- Not verified / next: nearby leaderboard names/slot_rp_mods now map to different slots (cosmetic); next-season difficulty tuning not done.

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
