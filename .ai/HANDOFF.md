# 작업 인수인계 기록 (Handoff Log)

Antigravity와 Claude Code가 작업을 이어받기 위한 공유 로그입니다. (이전 기록은 `.ai/archive/HANDOFF-2026-11.md` 참조)

---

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
