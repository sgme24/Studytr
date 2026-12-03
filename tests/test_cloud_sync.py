import json
import os
import tempfile
import tkinter as tk
import unittest

import cloud_sync
import study_tracker as st


class TestCloudSync(unittest.TestCase):
    def test_config_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = os.path.join(tmp, "cfg.json")
            self.assertEqual(cloud_sync.load_sync_config(p), {"github_token": "", "gist_id": ""})
            cloud_sync.save_sync_config(p, " ghp_abc ", " gist123 ")
            self.assertEqual(cloud_sync.load_sync_config(p), {"github_token": "ghp_abc", "gist_id": "gist123"})

    def test_build_payload_and_compute_diffs(self):
        local = {
            "2026-12-01": {"seconds": 3600},
            "2026-12-02": {"seconds": 1200},
            "2026-12-03": {"seconds": 0},
        }
        payload = cloud_sync.build_sync_payload({"records": local}, {"tier": "Master"})
        self.assertEqual(payload["records"], {"2026-12-01": 3600, "2026-12-02": 1200})
        self.assertEqual(payload["summary"]["tier"], "Master")

        remote = {
            "records": {
                "2026-12-01": 3600,
                "2026-12-02": 1000,
                "2026-12-03": 900,
                "2026-12-04": 450,
                "bad": "nan",
            }
        }
        self.assertEqual(
            cloud_sync.compute_record_diffs(local, remote),
            [("2026-12-03", 900), ("2026-12-04", 450)],
        )

    def test_sync_dialog_builds(self):
        with tempfile.TemporaryDirectory() as tmp:
            orig_data, orig_cfg = st.DATA_FILE, st.SYNC_CONFIG_FILE
            st.DATA_FILE = os.path.join(tmp, "d.json")
            st.SYNC_CONFIG_FILE = os.path.join(tmp, "c.json")
            try:
                root = tk.Tk()
                root.withdraw()
                app = st.StudyTrackerApp(root)
                app.open_cloud_sync_dialog()
                root.update_idletasks()
                app.on_close()
            finally:
                st.DATA_FILE, st.SYNC_CONFIG_FILE = orig_data, orig_cfg

    def test_apply_remote_sync_claims_battle_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            orig_data, orig_cfg = st.DATA_FILE, st.SYNC_CONFIG_FILE
            st.DATA_FILE = os.path.join(tmp, "d.json")
            st.SYNC_CONFIG_FILE = os.path.join(tmp, "c.json")
            try:
                root = tk.Tk()
                root.withdraw()
                app = st.StudyTrackerApp(root)
                d = app.current_date_str
                app.data["active_battle"] = {
                    "date": d, "slot_rank": 1, "rival_name": "R",
                    "start_my_min": 0, "rival_target_min": 100, "wager_rp": 150, "win_rp": 300,
                }
                remote = {
                    "records": {d: 7200},
                    "claimed_battles": [{"date": d, "slot_rank": 1, "rival_name": "R", "my_min": 120, "rival_min": 100, "wager_rp": 150, "delta_rp": 300, "won": True}],
                }
                n = app._apply_remote_sync(remote)
                self.assertEqual(n, 2)
                self.assertIsNone(app.data["active_battle"])
                self.assertEqual(app.data["rp_bonus"], 300)
                self.assertEqual(app._apply_remote_sync(remote), 0)
                app.on_close()
            finally:
                st.DATA_FILE, st.SYNC_CONFIG_FILE = orig_data, orig_cfg


if __name__ == "__main__":
    unittest.main()
