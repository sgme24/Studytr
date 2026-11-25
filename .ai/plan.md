# Next Study Motivation & Utility Features Plan (For Claude Code)

Target file: `study_tracker.py` (work in `.worktrees/claude`, branch `claude`).
Keep all existing RP/tier/settlement/battle/quest logic intact and preserve 100% backward compatibility with existing `study_data.json`.

## 1. Subject / Tag Study Breakdown (`과목별 공부 시간 기록 & 통계`)
- **Why**: Total study time alone doesn't show *what* the user spent hours on. Seeing per-subject balance boosts purposeful studying.
- **Data schema (`load_data` defaults)**:
  - `subjects`: list of strings, default `["일반", "수학", "영어", "전공", "코딩"]` (editable: add/remove in dialog, `"일반"` cannot be removed).
  - `current_subject`: string, default `"일반"`.
  - Inside `records[date_str]`: keep `"seconds": int` unchanged, and add optional `"subjects": {subject_name: seconds}` (auto-initialized cleanly if missing).
- **Behavior**:
  - In `add_study_seconds(date_str, sec_to_add, is_live=...)`:
    - When `actual_diff > 0`, add `actual_diff` to `rec["subjects"][current_subject]`.
    - When `actual_diff < 0` (manual reduction), deduct proportionally or from `current_subject` clamped at `>= 0` so per-subject sum never goes negative.
- **UI**:
  - In `build_left_panel()` (`top_box`, compact row): add a subject selector pill/button or `ttk.Combobox` + small `+` button (or click to cycle / manage subjects). Keep it single-line and dark-themed.
  - Add a compact **📊 통계 (Stats)** button (e.g. in Header or Calendar/History tab) opening `open_stats_dialog()` showing:
    - Today / This Week (Mon–Sun) / This Month / Season total breakdown by subject with horizontal proportion bars and `format_mins_hm` labels.

## 2. Mini Widget HUD Upgrade (`미니 위젯 집중 HUD`)
- **Why**: Users keep the mini widget floating while studying, so showing focus sprint progress / daily goal bar and today's 1-line note directly in mini mode makes it genuinely motivating.
- **UI & Behavior**:
  - In `build_mini_widget_ui()` and `refresh_timer_and_character_labels()`:
    - Keep mini widget compact (`~240x132` scaled by `self.S(...)`).
    - Show a tiny 1-line status above/below the timer:
      - If focus preset (`25m`/`50m`/`90m`) is active: `🔥 14:22 / 25:00` (or `✔ 세션 완주!`)
      - Else: `오늘 목표 68% · 🔥 3일 연속`
    - Add a thin `4px` (`self.S(5)`) progress `Canvas` bar reflecting focus session progress (if timed preset) or today's daily goal progress (if free mode).
    - If `daily_notes[today]["text"]` exists, show it truncated cleanly in 1 small muted line (e.g., `📌 미적분 2회독`).

## 3. Streak Freeze (`연속 출석 보호권`) & Weekly Review Card (`주간 회고`)
- **Why**: Losing a 14-day or 30-day streak because of one unavoidable rest day kills motivation; Streak Freeze prevents rage-quitting while rewarding weekly consistency.
- **Data schema (`load_data` defaults)**:
  - `streak_freezes`: int default `1` (max cap `2`).
  - `freeze_used_dates`: list of `YYYY-MM-DD` strings where a freeze was consumed to bridge a missed day.
  - `freeze_awarded_weeks`: list of ISO week keys (e.g. `"2026-W46"`) so weekly goal completion awards `+1` freeze (up to cap 2) at most once per week.
- **Behavior**:
  - Update `calculate_streak()` so if a past day has `< 60s` study:
    - If that date is already in `freeze_used_dates`, it counts as bridged (does not break streak, though doesn't add +1 study day unless desired — or clearly bridge without breaking!).
    - On app launch / midnight check (only for past dates strictly `< today`, never today), if yesterday was missed and `streak_freezes > 0` and there was an active streak before it, automatically consume `1` freeze, record the date in `freeze_used_dates`, and notify the user (`❄️ 연속 출석 보호권 1개 사용으로 스트릭 유지!`).
  - When this week's total hours reach `weekly_goal_hours`, award `+1` freeze (max 2) once per ISO week key.
- **Weekly Review UI**:
  - Inside `open_stats_dialog()` (or `open_missions_dialog()`), include a **이번 주 vs 지난 주 요약 카드**: total hours delta (`+3h 15m ▲` / `-1h 10m ▼`), best study day of the week, battle W/L this week, and current `❄️ 보호권 X/2` badge.

## Verification & Git Workflow
- Work only inside `.worktrees/claude` (branch `claude`). Do NOT modify `study_data.json` in root.
- Run `py_compile` + headless `tkinter` verification asserting:
  - `StudyTrackerApp` boots cleanly with legacy `study_data.json` (without new keys).
  - Subject tracking accumulates and stays non-negative on manual edits.
  - Mini widget progress/note labels update without errors.
  - `calculate_streak()` + `freeze_used_dates` + max-2 freeze cap + weekly comparison work deterministically.
- Commit on branch `claude` and append an English entry to `.ai/HANDOFF.md`.


---

# Windows 11 Desktop Calendar Widget Plan (Antigravity)

Target files: `calendar_widget.py`, `캘린더위젯_실행.bat`, `tests/test_calendar_widget.py` (work in `.worktrees/antigravity`, branch `antigravity`).
- **UI**: Borderless dark Windows 11 desktop widget (`overrideredirect(True)`, `WS_EX_TOOLWINDOW`, `Win+D`-safe desktop Z-order pin mode, opacity slider, position/size lock, drag & resize). Matches the dark monthly grid aesthetic (`YYYY년 M월`, `∧`/`∨`, `오늘`, search `🔍`, settings `⚙`, agenda drawer `»`, `+` FAB, rounded multi-day/timed pills).
- **Google Calendar v3 Sync**: Pure stdlib OAuth 2.0 Desktop PKCE flow (`urllib.request` + `http.server`) with background worker threads, local `google_cache` for instant startup, two-way CRUD, and offline local events fallback (`calendar_data.json`).
- **Safety**: `calendar_data.json`, `calendar_token.json`, and `google_credentials.json` are git-ignored; JSON writes are atomic `.tmp` + `os.replace`, with `.broken-*.bak` backups on corruption.
