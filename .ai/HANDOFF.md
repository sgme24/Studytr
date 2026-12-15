# 작업 인수인계 기록 (Handoff Log)

Antigravity와 Claude Code가 작업을 이어받기 위한 공유 로그입니다. (이전 기록은 `.ai/archive/HANDOFF-2026-11.md` 참조)

---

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

## 2026-12-14 - Claude Code
- Done: Nearby (+-10) leaderboard is now a slice of the TOP 100 list (rank <= 90), so live battle ranks match in both views.
- Files: `study_tracker.py`, `tests/test_study_tracker.py`
- Not verified / next: Not checked on screen. Tracker restart needed; not pushed.

## 2026-12-15 - Claude Code
- Done: Badge redesign mockups for Legendary 3-star (Pillow re-render vs Antigravity image); no app code changed, not committed.
- Files: `.worktrees/claude/mockups/`
- Not verified / next: Waiting for the user to choose.

## 2026-12-15 - Claude Code
- Done: New flat cel-shaded emblem for all tiers (user-approved mockup), rendered once by Pillow (new dependency); old canvas effects removed.
- Files: `emblem.py`, `study_tracker.py`, `calendar/calendar_widget.py`, `study_widget/study_widget.py`, `requirements.txt`, `tests/test_emblem.py`
- Not verified / next: Calendar/study widget docks not checked on screen. Restart needed; not pushed. `mockups/` left untracked.

## 2026-12-15 - Claude Code
- Done: Added background effects behind the new emblem (prism rays and rainbow for Legendary, beam, waves, rising particles).
- Files: `study_tracker.py`
- Not verified / next: Restart needed; not pushed.
