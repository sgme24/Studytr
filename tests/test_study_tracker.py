"""헤드리스 회귀 테스트: py -m unittest discover -s tests  (실제 study_data.json은 건드리지 않음)"""
import datetime
import json
import os
import sys
import tempfile
import tkinter as tk
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import study_tracker as st

TODAY = datetime.date.today()
D = lambda n: (TODAY - datetime.timedelta(days=n)).strftime("%Y-%m-%d")
rec = lambda sec: {"seconds": sec}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        st.DATA_FILE = os.path.join(self.tmp, "d.json")
        self.errors = []
        st.messagebox.showerror = lambda *a, **k: self.errors.append(a)
        self.roots = []

    def tearDown(self):
        for r in self.roots:
            r.destroy()

    def boot(self, data=None, raw=None):
        if raw is not None or data is not None:
            with open(st.DATA_FILE, "w", encoding="utf-8") as f:
                f.write(raw if raw is not None else json.dumps(data))
        r = tk.Tk()
        self.roots.append(r)
        return st.StudyTrackerApp(r)


class TestSaveLoad(Base):
    def test_corrupt_file_is_preserved_not_overwritten(self):
        app = self.boot(raw='{"records": {"2026-01-01": {"seconds": 99')
        baks = [f for f in os.listdir(self.tmp) if ".broken-" in f]
        self.assertEqual(len(baks), 1)
        self.assertIn('"seconds": 99', open(os.path.join(self.tmp, baks[0]), encoding="utf-8").read())
        self.assertEqual(len(self.errors), 1)
        app.save_data()  # 새 데이터 저장이 백업을 건드리지 않음
        self.assertTrue(os.path.exists(os.path.join(self.tmp, baks[0])))

    def test_atomic_save_leaves_no_tmp_and_roundtrips(self):
        app = self.boot({"records": {D(0): rec(600)}})
        app.save_data()
        self.assertFalse(os.path.exists(st.DATA_FILE + ".tmp"))
        self.assertEqual(json.load(open(st.DATA_FILE, encoding="utf-8"))["records"][D(0)]["seconds"], 600)

    def test_legacy_dead_keys_dropped(self):
        app = self.boot({"coins": 5, "owned_items": [], "equipped_items": {}, "daily_goal_hours": 3,
                         "daily_notes": {D(0): {"text": "x"}}, "records": {D(0): {"seconds": 60, "memo": ""}}})
        for k in ("coins", "owned_items", "equipped_items", "daily_goal_hours", "daily_notes"):
            self.assertNotIn(k, app.data)
        self.assertNotIn("memo", app.data["records"][D(0)])
        self.assertEqual(app.data["streak_freezes"], 1)


class TestMissions(Base):
    def test_only_focus_mission_and_old_claims_dont_overcount(self):
        app = self.boot({"daily_quests": {D(0): ["check_in", "daily_goal"]}, "records": {D(0): rec(4 * 3600)}})
        self.assertEqual([m[0] for m in app.get_mission_status()], ["focus_1"])
        self.assertTrue(app.mission_btn.cget("text").startswith("🎯 미션 0/1"))
        app.set_focus_preset(25)
        app._tick_focus(1501)
        app.evaluate_progress(); app.evaluate_progress()
        self.assertEqual(app.data["quest_rp"], 15)
        app._reconcile_all_settlements()
        self.assertEqual(app.data["rp_bonus"], 15)  # 정산 재계산이 미션 RP를 지우지 않음


class TestSubjects(Base):
    def test_accumulate_and_never_negative(self):
        app = self.boot({"records": {D(0): rec(600)}})
        self.assertEqual(app.get_subject_breakdown(D(0), D(0)), {"일반": 600})
        app.set_subject("수학"); app.add_study_seconds(D(0), 300)
        app.set_subject("영어"); app.add_study_seconds(D(0), 200)
        app.add_study_seconds(D(0), -700)
        self.assertEqual(app.data["records"][D(0)]["subjects"], {"수학": 300, "영어": 100})
        app.add_study_seconds(D(0), -99999)
        self.assertEqual(sum(app.data["records"][D(0)]["subjects"].values()), 0)


class TestStreakFreeze(Base):
    def test_bridges_missed_yesterday_once(self):
        app = self.boot({"season_start_date": D(3), "records": {D(3): rec(3600), D(2): rec(3600), D(0): rec(3600)}})
        self.assertEqual(app.data["freeze_used_dates"], [D(1)])
        self.assertEqual(app.calculate_streak(), 3)
        self.assertFalse(app.use_streak_freeze_if_needed())

    def test_no_freeze_without_prior_streak(self):
        app = self.boot({"records": {D(0): rec(3600)}})
        self.assertEqual(app.data["freeze_used_dates"], [])


class TestExamBadge(unittest.TestCase):
    def test_countdown_during_and_after(self):
        d = datetime.date
        self.assertEqual(st.exam_badge(d(2026, 11, 24)), "📝 시험 D-21  |  ")
        self.assertEqual(st.exam_badge(d(2026, 12, 14)), "📝 시험 D-1  |  ")
        self.assertEqual(st.exam_badge(d(2026, 12, 17)), "📝 시험 기간  |  ")
        self.assertEqual(st.exam_badge(d(2026, 12, 18)), "")


class TestUI(Base):
    def test_dialogs_and_modes_build(self):
        app = self.boot({"records": {D(0): rec(900)}})
        app.open_stats_dialog(); app.open_missions_dialog(); app.open_tier_guide_dialog()
        app.toggle_mini_mode(); app.toggle_mini_mode()
        app.toggle_stopwatch(); app.toggle_stopwatch()
        app.refresh_all_ui()
        self.assertIn("오늘 목표", app.mini_status_lbl.cget("text"))


if __name__ == "__main__":
    unittest.main()
