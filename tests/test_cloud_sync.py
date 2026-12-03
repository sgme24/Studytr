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


if __name__ == "__main__":
    unittest.main()
