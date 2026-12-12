import datetime
import os
import unittest

import cloud_sync
from test_study_tracker import Base, D, rec, st


class TestSyncSafety(Base):
    def test_lowered_time_stays_lowered_and_propagates(self):
        phone = {"records": {D(1): 45000}}  # 옛 폰: edits 없음
        app = self.boot({"records": {D(1): rec(7200)}, "record_edits": {D(1): 1000}})
        app._apply_remote_sync(phone)
        self.assertEqual(app.get_day_seconds(D(1)), 7200)
        app._apply_remote_sync({"records": {D(1): 0}, "edits": {D(1): 2000}})
        self.assertEqual(app.get_day_seconds(D(1)), 0)
        payload = cloud_sync.build_sync_payload(app.data, {})
        self.assertEqual((payload["records"][D(1)], payload["edits"][D(1)]), (0, 2000))

    def test_daily_backup_keeps_previous_state(self):
        app = self.boot({"records": {D(0): rec(600)}})
        app.data["records"][D(0)]["seconds"] = 900
        app.save_data()
        app.save_data()
        folder = os.path.join(self.tmp, "backups")
        self.assertEqual(len(os.listdir(folder)), 1)
        self.assertIn("600", open(os.path.join(folder, os.listdir(folder)[0]), encoding="utf-8").read())

    def test_save_failure_is_visible(self):
        app = self.boot({"records": {}})
        st.DATA_FILE = os.path.join(self.tmp, "no", "such", "d.json")
        app.save_data()
        self.assertIn("저장 실패", app.root.title())

    def test_long_run_asks_and_keep_resets(self):
        app = self.boot({"records": {}})
        app.toggle_stopwatch()
        app.continuous_sec = st.LONG_RUN_SEC
        app.last_tick_time = datetime.datetime.now() - datetime.timedelta(seconds=2)
        app.update_timer_loop()
        self.assertIsNotNone(app.long_run_win)
        app.toggle_stopwatch()
        self.assertIsNone(app.long_run_win)

    def test_dday_edit_and_dialogs(self):
        app = self.boot({"records": {D(0): rec(3600)}})
        self.assertFalse(app.set_dday("x", "2027-04-22", "2027-04-20"))
        self.assertTrue(app.set_dday("중간고사", "2027-04-20", "2027-04-22"))
        self.assertEqual(app._build_cloud_summary()["dday"]["title"], "중간고사")
        app.open_goals_dialog()
        app.open_stats_dialog()


if __name__ == "__main__":
    unittest.main()
