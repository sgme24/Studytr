# 작업 인수인계 기록 (Handoff Log)

Antigravity와 Claude Code가 작업을 이어받기 위한 공유 로그입니다. (이전 기록은 `.ai/archive/HANDOFF-2026-11.md` 참조)

---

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

## 2026-12-15 - Claude Code
- Done: Replaced prism rays with a whole-emblem hue cycle for Legendary (60 cached frames, 8s loop; memory flat at ~60MB).
- Files: `emblem.py`, `study_tracker.py`, `tests/test_emblem.py`
- Not verified / next: Restart needed; not pushed.

## 2026-12-15 - Claude Code
- Done: Legendary color cycle now differs by star level (small swing at star 1, wider to star 4, full rainbow at star 5).
- Files: `emblem.py`, `study_tracker.py`, `tests/test_emblem.py`
- Not verified / next: Restart needed; not pushed.

## 2026-12-15 - Claude Code
- Done: Toned down emblem animation (slower, narrower hue swing, dimmer beam/waves, fixed background).
- Files: `emblem.py`, `study_tracker.py`, `tests/test_emblem.py`
- Not verified / next: Restart needed; not pushed.

## 2026-12-15 - Claude Code
- Done: Cleanup: removed the unused standalone study widget app (kept the read-only functions the calendar uses), deduped server rank math, removed unused gradient bundle/locals.
- Files: `study_widget/study_widget.py`, `study_tracker.py`, `tests/test_study_widget.py`
- Not verified / next: `docs/index.html` and calendar internals not reviewed for size. Not pushed.
