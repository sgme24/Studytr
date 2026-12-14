"""헤드리스 회귀 테스트: py -m unittest discover -s tests  (실제 study_data.json은 건드리지 않음)"""
import datetime
import json
import os
import sys
import tempfile
import tkinter as tk
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import study_tracker as st

TODAY = datetime.date.today()
D = lambda n: (TODAY - datetime.timedelta(days=n)).strftime("%Y-%m-%d")
rec = lambda sec: {"seconds": sec}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        st.DATA_FILE = os.path.join(self.tmp, "d.json")
        st.SYNC_CONFIG_FILE = os.path.join(self.tmp, "c.json")  # 실제 Gist 설정을 절대 읽지 않음
        self.errors = []
        st.messagebox.showerror = lambda *a, **k: self.errors.append(a)
        self.roots = []
        self.real_window = st.season_window  # 실행 날짜에 따라 시즌이 넘어가지 않게 고정
        st.season_window = lambda d: ("test", datetime.date.min, datetime.date(9999, 1, 1))

    def tearDown(self):
        st.season_window = self.real_window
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
                         "daily_notes": {D(0): {"text": "x"}}, "subjects": ["일반"], "current_subject": "일반",
                         "records": {D(0): {"seconds": 60, "memo": "", "subjects": {"일반": 60}}}})
        for k in ("coins", "owned_items", "equipped_items", "daily_goal_hours", "daily_notes", "subjects", "current_subject"):
            self.assertNotIn(k, app.data)
        self.assertNotIn("memo", app.data["records"][D(0)])
        self.assertNotIn("subjects", app.data["records"][D(0)])
        self.assertEqual(app.data["streak_freezes"], 1)


class TestPastQuestRP(Base):
    def test_earned_quest_rp_survives_settlement_reconcile(self):
        app = self.boot({"quest_rp": 110, "rp_bonus": 110, "records": {D(0): rec(600)}})
        app._reconcile_all_settlements()
        self.assertEqual(app.data["rp_bonus"], 110)
        self.assertTrue(app.goal_btn.cget("text").startswith("🎯 주간"))


class TestResyncOneDay(Base):
    def test_resync_does_not_repenalize_other_days(self):
        absent = {"study_mins": 0, "goal_mins": 60, "delta_rp": -60}
        app = self.boot({"season_seconds": 7000 * 60, "rp_bonus": -60,
                         "settled_dates": {D(5): dict(absent), D(3): {"study_mins": 0, "goal_mins": 60, "delta_rp": 0}},
                         "records": {D(3): rec(0), D(0): rec(60)}})
        app.data["settled_dates"][D(5)] = dict(absent)
        app.add_study_seconds(D(3), 120 * 60)
        app._resync_settled_date(D(3))
        self.assertEqual(app.data["settled_dates"][D(5)]["delta_rp"], -60)


class TestStreakFreeze(Base):
    def test_bridges_missed_yesterday_once(self):
        app = self.boot({"season_start_date": D(3), "records": {D(3): rec(3600), D(2): rec(3600), D(0): rec(3600)}})
        self.assertEqual(app.data["freeze_used_dates"], [D(1)])
        self.assertEqual(app.calculate_streak(), 3)
        self.assertFalse(app.use_streak_freeze_if_needed())

    def test_no_freeze_without_prior_streak(self):
        app = self.boot({"records": {D(0): rec(3600)}})
        self.assertEqual(app.data["freeze_used_dates"], [])


class TestTierCutoffs(unittest.TestCase):
    def test_gm_500_legendary_pyramid(self):
        g = lambda rp, rank: st.get_rank_info(rp, server_rank=rank)[0]
        self.assertEqual(g(5000, 501)["tier_name"], "Master")
        self.assertEqual(g(5000, 500)["tier_name"], "Grandmaster")
        self.assertEqual(g(5399, 1)["tier_name"], "Grandmaster")  # RP 최소 조건 유지
        self.assertEqual(g(20000, 101)["tier_name"], "Grandmaster")
        for rank, star in ((100, 1), (51, 1), (50, 2), (26, 2), (25, 3), (11, 3), (10, 4), (4, 4), (3, 5), (1, 5)):
            self.assertEqual(g(20000, rank)["leg_lv"], star, rank)
        self.assertEqual(g(6000, 1)["leg_lv"], 1)  # 등수는 1위여도 RP가 모자라면 낮은 별


class TestExamProgress(unittest.TestCase):
    def test_countdown_fill_during_and_after(self):
        d = datetime.date
        self.assertEqual(st.exam_progress(d(2026, 11, 24)), ("📝 시험 D-21", 0.0))
        label, frac = st.exam_progress(d(2026, 12, 14))
        self.assertEqual(label, "📝 시험 D-1")
        self.assertAlmostEqual(frac, 20 / 21)
        self.assertEqual(st.exam_progress(d(2026, 12, 17))[1], 1.0)
        self.assertIsNone(st.exam_progress(d(2026, 12, 18)))


class TestBattleRivalOrder(Base):
    def test_live_rival_score_moves_its_rank(self):
        app = self.boot({"records": {D(0): rec(900)}})
        n_pop, s_eff = app._server_params()
        for slot, lists in ((3, app.get_top_entries), (app.get_my_server_rank()[0] + 3, app.get_leaderboard_entries)):
            top = lists()[0][0]["minutes"]
            app._get_active_battle_snapshot = lambda now_dt=None: {
                "slot_rank": slot, "rv_live_rp": top + 50, "rv_live_rank": 1, "rv_today_min": 1, "target_min": 2,
            }
            entries, my_rank = lists()
            self.assertEqual(entries[0]["slot_rank"], slot)
            self.assertEqual([e["rank_pos"] for e in entries], sorted(e["rank_pos"] for e in entries))
            self.assertEqual(my_rank, next((e["rank_pos"] for e in entries if e["is_me"]), my_rank))
            del app._get_active_battle_snapshot


    def test_nearby_ranks_match_top_100(self):
        app = self.boot({"records": {D(0): rec(900)}})
        n_pop, s_eff = app._server_params()
        app.data["rp_bonus"] = st.minutes_at_rank(12, n_pop, s_eff) + 1 - app.get_season_minutes()
        top = app.get_top_entries()[0][0]["minutes"]
        app._get_active_battle_snapshot = lambda now_dt=None: {
            "slot_rank": 3, "rv_live_rp": top + 50, "rv_live_rank": 1, "rv_today_min": 1, "target_min": 2,
        }
        ranks = {e["slot_rank"]: e["rank_pos"] for e in app.get_top_entries()[0]}
        nearby, _ = app.get_leaderboard_entries()
        self.assertEqual(ranks[3], 1)
        self.assertIn(3, [e["slot_rank"] for e in nearby])
        for e in nearby:
            self.assertEqual(e["rank_pos"], ranks[e["slot_rank"]])


class TestSaveRetry(unittest.TestCase):
    def test_retries_while_target_is_locked(self):
        calls = []

        def locked_twice(src, dst):
            calls.append(src)
            if len(calls) < 3:
                raise PermissionError(5, "denied")

        with mock.patch.object(st.os, "replace", locked_twice):
            st.replace_with_retry("a", "b")
        self.assertEqual(len(calls), 3)


class TestLegendaryPages(Base):
    def test_five_pages_of_twenty(self):
        app = self.boot({"records": {D(0): rec(900)}})
        app.set_leaderboard_filter("all")
        self.assertEqual(app.lb_top_page, 0)  # 100위 밖이면 1페이지부터
        for page in range(5):
            app.set_legendary_page(page)
            kids = app.lb_list_frame.winfo_children()
            self.assertEqual(len(kids), 1 + 20)  # 페이지 버튼 줄 + 20명


class TestBattleClaim(Base):
    def test_claim_pays_once_even_when_spammed(self):
        app = self.boot({"records": {D(0): rec(300 * 60)}, "active_battle": {
            "date": D(0), "slot_rank": 1, "rival_name": "R", "start_my_min": 0,
            "rival_target_min": 240, "wager_rp": 150, "win_rp": 300, "mult": 2.0}})
        bonus0 = app.data["rp_bonus"]
        results = [app.claim_active_battle_win() for _ in range(5)]
        self.assertEqual(results, [True, False, False, False, False])
        self.assertEqual(app.data["rp_bonus"] - bonus0, 300)
        self.assertIsNone(app.data["active_battle"])
        h = app.data["battle_history"][0]
        self.assertEqual((h["slot_rank"], h["rival_name"], h["won"]), (1, app._get_slot_name(1), True))


class TestUI(Base):
    def test_dialogs_and_modes_build(self):
        app = self.boot({"records": {D(0): rec(900)}})
        app.open_stats_dialog(); app.open_goals_dialog(); app.open_tier_guide_dialog()
        app.toggle_mini_mode(); app.toggle_mini_mode()
        app.toggle_stopwatch(); app.toggle_stopwatch()
        app.refresh_all_ui()
        self.assertIn("오늘 목표", app.mini_status_lbl.cget("text"))


if __name__ == "__main__":
    unittest.main()
