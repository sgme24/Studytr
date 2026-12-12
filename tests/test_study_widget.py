"""헤드리스 회귀 테스트: py -m unittest discover -s tests (실제 study_data.json 미사용)"""

import datetime
import json
import os
import sys
import tempfile
import tkinter as tk
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "study_widget"))

import study_tracker as st  # noqa: E402
import study_widget as sw  # noqa: E402


class TestStudyWidget(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.data_file = os.path.join(self.tmp, "study_data.json")
        self.cfg_file = os.path.join(self.tmp, "widget_config.json")
        self._orig_st_data = st.DATA_FILE
        st.DATA_FILE = self.data_file
        self.roots = []

    def tearDown(self):
        for r in self.roots:
            try:
                r.destroy()
            except tk.TclError:
                pass
        st.DATA_FILE = self._orig_st_data

    def _new_root(self) -> tk.Tk:
        r = tk.Tk()
        r.withdraw()
        self.roots.append(r)
        return r

    def test_snapshot_paused_and_live_running_interpolation(self):
        now = datetime.datetime(2026, 12, 3, 10, 0, 30)
        today = now.strftime("%Y-%m-%d")
        sample = {
            "season": 1,
            "season_start_date": "2026-11-01",
            "season_seconds": 3600 * 60,  # 3,600 mins -> 3,600 RP (Master)
            "rp_bonus": 0,
            "current_subject": "수학",
            "records": {today: {"seconds": 3600}},
        }
        with open(self.data_file, "w", encoding="utf-8") as f:
            json.dump(sample, f)
        with open(self.data_file + ".status", "w", encoding="utf-8") as f:
            json.dump({
                "is_running": True,
                "anchor_epoch": now.timestamp() - 25,
                "anchor_day_sec": 3600,
                "anchor_season_sec": 3600 * 60,
                "date": today,
                "subject": "전공",
            }, f)

        # 본체 미실행 시 .status의 is_running=True 여도 멈춘 상태로 간주
        snap_dead = sw.compute_tracker_snapshot(self.data_file, tracker_alive=False, now_dt=now)
        self.assertFalse(snap_dead["is_running"])
        self.assertEqual(snap_dead["today_sec"], 3600)
        self.assertEqual(snap_dead["rk"]["tier_name"], "Master")
        self.assertTrue(snap_dead["rank_label"].endswith("위"))

        # 본체 실행 중일 때는 경과 25초가 실시간 반영됨
        snap_live = sw.compute_tracker_snapshot(self.data_file, tracker_alive=True, now_dt=now)
        self.assertTrue(snap_live["is_running"])
        self.assertEqual(snap_live["today_sec"], 3625)

    def test_widget_renders_emblem_and_never_writes_study_data(self):
        r = self._new_root()
        app = sw.StudyWidgetApp(
            r, data_file=self.data_file, config_file=self.cfg_file,
            alive_fn=lambda: False, headless=True,
        )
        self.assertFalse(os.path.exists(self.data_file))
        self.assertGreater(len(app.emblem_cv.find_all()), 5)
        self.assertEqual(app.toggle_btn.cget("text"), "▶ 시작")
        app.open_settings_dialog()
        app.save_config()
        self.assertTrue(os.path.exists(self.cfg_file))
        self.assertFalse(os.path.exists(self.data_file))

    def test_corrupt_widget_config_backed_up(self):
        with open(self.cfg_file, "w", encoding="utf-8") as f:
            f.write('{"opacity": 0.8')
        r = self._new_root()
        app = sw.StudyWidgetApp(
            r, data_file=self.data_file, config_file=self.cfg_file,
            alive_fn=lambda: False, headless=True,
        )
        baks = [n for n in os.listdir(self.tmp) if ".broken-" in n]
        self.assertEqual(len(baks), 1)
        self.assertIsNotNone(app.load_warning)

    def test_battle_gap_shown_and_tracker_writes_it(self):
        today = datetime.date.today().strftime("%Y-%m-%d")
        with open(self.data_file, "w", encoding="utf-8") as f:
            json.dump({"records": {today: {"seconds": 90 * 60}},
                       "active_battle": {"date": today, "slot_rank": 1, "wager_rp": 60, "win_rp": 120}}, f)
        with open(self.data_file + ".status", "w", encoding="utf-8") as f:
            json.dump({"date": today, "battle": {"rival": "R", "rv_min": 120, "target_min": 300}}, f)
        app = sw.StudyWidgetApp(self._new_root(), data_file=self.data_file, config_file=self.cfg_file,
                                alive_fn=lambda: False, headless=True)
        self.assertEqual(app.sub_lbl.cget("text"), "⚔ R -30m")

        st.StudyTrackerApp(self._new_root())  # 본체가 실제 배틀 격차를 .status에 기록
        with open(self.data_file + ".status", encoding="utf-8") as f:
            self.assertIn("rv_min", json.load(f)["battle"])

    def test_tracker_toggle_updates_status_sidecar(self):
        real_window = st.season_window  # 실행 날짜에 따라 시즌이 넘어가지 않게 고정
        st.season_window = lambda d: ("test", datetime.date.min, datetime.date(9999, 1, 1))
        self.addCleanup(setattr, st, "season_window", real_window)
        r = self._new_root()
        tracker = st.StudyTrackerApp(r)
        st_path = self.data_file + ".status"
        self.assertTrue(os.path.exists(st_path))
        with open(st_path, "r", encoding="utf-8") as f:
            self.assertFalse(json.load(f)["is_running"])

        tracker.toggle_stopwatch()
        with open(st_path, "r", encoding="utf-8") as f:
            self.assertTrue(json.load(f)["is_running"])

        tracker.toggle_stopwatch()
        with open(st_path, "r", encoding="utf-8") as f:
            self.assertFalse(json.load(f)["is_running"])


if __name__ == "__main__":
    unittest.main()
