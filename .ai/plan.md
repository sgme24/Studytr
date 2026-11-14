# Study Motivation Feature Plan (For Claude Code)

Target file: `study_tracker.py` (in `.worktrees/claude`, branch `claude`).
Keep existing RP/tier/settlement/battle logic intact and preserve full backward compatibility with existing `study_data.json` files.

## 1. Focus Session Timer (Pomodoro / Deep-Work Combo)
- **Why**: A pure stopwatch feels endless; timed focus sprints with live combo milestones give immediate short-term closure and dopamine.
- **UI**:
  - In `build_left_panel()` (`top_box`, just below the start/edit buttons): add a compact preset selector row (`자유` / `25m` / `50m` / `90m`) and a 1-line focus status label (e.g., `집중 세션 14:22 / 25:00 · 🔥 워밍업` or `연속 몰입 42m · ⚡ 몰입 구간`).
  - Also reflect remaining/elapsed session state cleanly in `mini_container` if helpful, without enlarging the mini widget.
- **Behavior**:
  - Track `session_elapsed_sec` in memory while `is_running` is True (reset when user stops or switches preset; keep it non-punitive if paused briefly or reset on stop — simplest: track continuous running seconds, reset on stop).
  - Focus tiers: `25m` (`🔥 워밍업`), `50m` (`⚡ 몰입`), `90m` (`👑 딥워크`), `120m+` (`💎 초집중`).
  - When a chosen countdown target (`25m`/`50m`/`90m`) reaches 100%:
    - Increment `daily_focus_sessions` for `current_date_str` in `study_data.json` (and total `focus_sessions_completed`).
    - Call `self.trigger_celebration(...)` and `self.root.bell()` (safe try/except) so the user notices without interrupting the stopwatch (continue counting or auto-mark completed once per sprint).

## 2. Daily Missions & Weekly Goal Tracker
- **Why**: Gives clear, bite-sized daily checkboxes beyond a single daily hour target, plus a weekly consistency bar.
- **Data schema (`load_data` defaults)**:
  - `daily_quests`: dict keyed by `YYYY-MM-DD` storing claimed mission IDs, e.g. `{"2026-11-15": ["check_in", "focus_1"]}`.
  - `weekly_goal_hours`: int default `35` (configurable in modal).
- **Missions (auto-evaluated from existing data, 3 items/day)**:
  1. `check_in`: 오늘 `30m` 이상 순공 달성 → `+10 RP`
  2. `focus_1`: 오늘 집중 세션(25m+) 1회 완주 (또는 연속 25m 이상 공부) → `+15 RP`
  3. `daily_goal`: 오늘 일일 목표(`get_daily_goal_mins()`) 100% 달성 → `+25 RP`
  - Claiming (or auto-claiming) a mission adds its reward once per date to `rp_bonus` and `total_exp` (guarded by `daily_quests[date_str]` so it can never double-count).
- **UI**:
  - Add a compact button in the header or left panel (`🎯 미션 1/3 · 주간 18h/35h`) that opens a clean `Toplevel` modal (`open_missions_dialog`) showing:
    - Today's 3 missions with progress bars, check status, and `+RP` claim/status.
    - This week's (Mon–Sun) total study hours vs `weekly_goal_hours` with a simple progress bar and goal edit input.

## 3. Today's 1-Line Commitment & Achievement Badges
- **Why**: Writing a concrete 1-line goal before starting prevents aimless studying; permanent badges reward streaks and milestones.
- **Data schema (`load_data` defaults)**:
  - `daily_notes`: dict keyed by `YYYY-MM-DD` → `{"text": "...", "done": bool}`.
  - `unlocked_achievements`: list of achievement IDs.
- **1-Line Commitment UI**:
  - Compact 1-row widget in `build_left_panel()` (above `top_box` or right under `top_box`): shows today's commitment text (clickable to edit inline or via small prompt) + a toggle checkbox `[ ]` / `[✔]` to mark today's task done (celebration toast on completion).
- **Achievements (evaluated passively on `refresh_all_ui` / `save_data`)**:
  - Keep ~8 clear badges:
    - `first_hour` (누적 1시간), `streak_3` (3일 연속), `streak_7` (7일 연속), `streak_14` (14일 연속), `streak_30` (30일 연속), `day_6h` (하루 6시간 돌파), `day_10h` (하루 10시간 돌파), `battle_win_1` (라이벌 배틀 첫 승), `tier_master` (Master 이상 달성).
  - Show badge summary (`🏅 업적 4/9`) inside the Missions/Achievements modal or History tab header so existing layouts don't get cluttered.

## Verification & Git Workflow
- Work only inside `.worktrees/claude` (branch `claude`). Do NOT modify `study_data.json` in root.
- Run `py_compile` + headless `tkinter` verification asserting:
  - `StudyTrackerApp` boots cleanly with empty and existing data shapes.
  - Focus preset state, mission rewards (idempotent, no double-claim), weekly calculation, daily note toggle, and achievement unlocking all pass.
- Commit your changes on branch `claude` and append a brief English entry to `.ai/HANDOFF.md`.
