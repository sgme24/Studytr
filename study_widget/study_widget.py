"""트래커 상태를 읽기만 하는 함수 모음 (캘린더 위젯의 공부 패널이 사용)."""

import ctypes
import datetime
import json
import os
import sys

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import study_tracker as st  # noqa: E402

TRACKER_DATA_FILE = os.path.join(ROOT_DIR, "study_data.json")
TRACKER_SCRIPT = os.path.join(ROOT_DIR, "study_tracker.py")


def _read_json_readonly(path: str) -> dict:
    if not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            obj = json.load(f)
        return obj if isinstance(obj, dict) else {}
    except Exception:
        return {}


def is_tracker_running() -> bool:
    """Study Tracker 본체 프로세스가 실행 중인지 확인."""
    if sys.platform != "win32":
        return False
    k32 = ctypes.windll.kernel32
    m = k32.OpenMutexW(0x00100000, False, "AntigravityStudyTrackerMutex")  # SYNCHRONIZE
    if m:
        k32.CloseHandle(m)
        return True
    return bool(ctypes.windll.user32.FindWindowW(None, "Study Tracker"))


def _pythonw_executable() -> str:
    exe = sys.executable
    if exe.lower().endswith("python.exe"):
        cand = exe[:-10] + "pythonw.exe"
        if os.path.exists(cand):
            return cand
    return exe


def compute_tracker_snapshot(
    data_file: str = TRACKER_DATA_FILE,
    tracker_alive: bool = False,
    now_dt: datetime.datetime | None = None,
) -> dict:
    """study_data.json 및 .status 를 읽기 전용으로 조합해 현재 티어·순공 스냅샷 반환."""
    now_dt = now_dt or datetime.datetime.now()
    today_str = now_dt.strftime("%Y-%m-%d")

    data = _read_json_readonly(data_file)
    status = _read_json_readonly(data_file + ".status")

    rec_sec = int(data.get("records", {}).get(today_str, {}).get("seconds", 0))
    raw_season_sec = int(data.get("season_seconds", 0))
    is_running = bool(tracker_alive and status.get("is_running") and status.get("date") == today_str)

    if is_running:
        anchor_ts = float(status.get("anchor_epoch", now_dt.timestamp()))
        extra = max(0, int(now_dt.timestamp() - anchor_ts))
        today_sec = max(rec_sec, int(status.get("anchor_day_sec", rec_sec)) + extra)
        season_sec = max(raw_season_sec, int(status.get("anchor_season_sec", raw_season_sec)) + extra)
    else:
        today_sec = rec_sec
        season_sec = raw_season_sec

    raw_mins = max(0, season_sec // 60)
    rp = max(0, raw_mins + int(data.get("rp_bonus", 0)))

    season = int(data.get("season", 1))
    n_pop = st.server_population(season)
    s_eff = max(15.0, st.SERVER_DIST_SCALE * st.season_scale_factor(data.get("season_start_date"), now_dt))
    srv_rank = st.server_rank_for(rp, n_pop, s_eff, data.get("slot_rp_mods"))

    rk, cur_in, step_span, _ = st.get_rank_info(rp, server_rank=srv_rank)
    rank_label = st.format_server_rank(srv_rank, n_pop, rp=rp)
    goal_mins = max(1, int(rk.get("daily_goal_min", 60)))
    ab = data.get("active_battle")
    battle = status.get("battle") if isinstance(ab, dict) and ab.get("date") == today_str == status.get("date") else None

    return {
        "is_running": is_running,
        "tracker_alive": tracker_alive,
        "today_sec": today_sec,
        "rp": rp,
        "rk": rk,
        "cur_in": cur_in,
        "step_span": max(1, step_span),
        "srv_rank": srv_rank,
        "rank_label": rank_label,
        "goal_mins": goal_mins,
        "battle": battle,
    }
