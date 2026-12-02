"""헤드리스 회귀 테스트: py -m unittest discover -s tests (실제 calendar_data.json 미사용)"""

import datetime
import json
import os
import sys
import tempfile
import tkinter as tk
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "calendar"))
import calendar_widget as cw


class _FakeGoogleClient:
    def __init__(self, connected: bool = False):
        self.is_connected = connected
        self.creds_file = ""
        self.fetched_ranges = []
        self.created = []
        self.updated = []
        self.deleted = []
        self.events_to_return = []

    def fetch_events_range(self, time_min_iso: str, time_max_iso: str) -> list[dict]:
        self.fetched_ranges.append((time_min_iso, time_max_iso))
        return list(self.events_to_return)

    def create_event(self, ev: dict, calendar_id: str = "primary") -> dict:
        out = {**ev, "id": "g_new_1", "calendar_id": calendar_id, "writable": True}
        self.created.append(out)
        self.events_to_return.append(out)
        return out

    def update_event(self, ev: dict) -> dict:
        self.updated.append(ev)
        return ev

    def delete_event(self, calendar_id: str, event_id: str) -> None:
        self.deleted.append((calendar_id, event_id))
        self.events_to_return = [e for e in self.events_to_return if e["id"] != event_id]

    def disconnect(self) -> None:
        self.is_connected = False


class TestPureConversions(unittest.TestCase):
    def test_all_day_roundtrip_exclusive_end(self):
        item = {
            "id": "ev1",
            "summary": "계절 담아두기",
            "start": {"date": "2026-11-18"},
            "end": {"date": "2026-11-19"},
            "colorId": "9",
        }
        norm = cw.google_event_to_norm(item, "primary", True)
        self.assertIsNotNone(norm)
        self.assertTrue(norm["all_day"])
        self.assertEqual(norm["start_date"], "2026-11-18")
        self.assertEqual(norm["end_date"], "2026-11-18")
        self.assertEqual(cw.format_pill_label(norm), "계절 담아두기")

        body = cw.norm_to_google_body(norm)
        self.assertEqual(body["start"], {"date": "2026-11-18"})
        self.assertEqual(body["end"], {"date": "2026-11-19"})
        self.assertEqual(body["colorId"], "9")

    def test_multi_day_all_day_roundtrip(self):
        item = {
            "id": "ev_multi",
            "summary": "시험 기간",
            "start": {"date": "2026-11-18"},
            "end": {"date": "2026-11-21"},
        }
        norm = cw.google_event_to_norm(item, "primary", True)
        self.assertEqual(norm["start_date"], "2026-11-18")
        self.assertEqual(norm["end_date"], "2026-11-20")
        body = cw.norm_to_google_body(norm)
        self.assertEqual(body["end"], {"date": "2026-11-21"})

    def test_timed_event_and_midnight_boundary(self):
        tz_offset = datetime.datetime.now().astimezone().strftime("%z")
        tz_iso = f"{tz_offset[:3]}:{tz_offset[3:]}"
        item = {
            "id": "ev_timed",
            "summary": "머신러닝 퀴즈",
            "start": {"dateTime": f"2026-11-27T09:00:00{tz_iso}"},
            "end": {"dateTime": f"2026-11-27T10:30:00{tz_iso}"},
        }
        norm = cw.google_event_to_norm(item, "primary", True)
        self.assertFalse(norm["all_day"])
        self.assertEqual(norm["start_date"], "2026-11-27")
        self.assertEqual(norm["end_date"], "2026-11-27")
        self.assertEqual(norm["start_time"], "09:00")
        self.assertEqual(cw.format_pill_label(norm), "9am 머신러닝 퀴즈")

        midnight_item = {
            "id": "ev_mid",
            "summary": "야간 공부",
            "start": {"dateTime": f"2026-11-25T21:00:00{tz_iso}"},
            "end": {"dateTime": f"2026-11-26T00:00:00{tz_iso}"},
        }
        mid_norm = cw.google_event_to_norm(midnight_item, "primary", True)
        self.assertEqual(mid_norm["start_date"], "2026-11-25")
        self.assertEqual(mid_norm["end_date"], "2026-11-25")
        self.assertEqual(mid_norm["end_time"], "23:59")

    def test_cancelled_event_ignored(self):
        self.assertIsNone(cw.google_event_to_norm({"id": "x", "status": "cancelled"}, "primary", True))

    def test_month_grid_and_week_lanes(self):
        grid = cw.build_month_grid(2026, 11)
        self.assertEqual(len(grid), 5)
        self.assertEqual(grid[0][0], datetime.date(2026, 11, 1))
        self.assertEqual(grid[-1][-1], datetime.date(2026, 12, 5))

        week = grid[2]  # 2026-11-15 .. 2026-11-21
        events = [
            {"id": "a", "title": "다일 일정", "start_date": "2026-11-17", "end_date": "2026-11-19", "all_day": True, "start_time": ""},
            {"id": "b", "title": "단일 일정", "start_date": "2026-11-18", "end_date": "2026-11-18", "all_day": True, "start_time": ""},
            {"id": "c", "title": "비겹침", "start_date": "2026-11-20", "end_date": "2026-11-20", "all_day": True, "start_time": ""},
        ]
        placed, by_date = cw.layout_week_events(week, events)
        lanes = {b["event"]["id"]: b["lane"] for b in placed}
        self.assertEqual(lanes["a"], 0)
        self.assertEqual(lanes["b"], 1)  # 겹치므로 다음 레인
        self.assertEqual(lanes["c"], 0)  # 겹치지 않으므로 레인 0 재사용
        self.assertEqual(len(by_date["2026-11-18"]), 2)


class TestCalendarAppHeadless(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self._orig_paths = (cw.DATA_FILE, cw.TOKEN_FILE, cw.DEFAULT_CREDS_FILE)
        cw.DATA_FILE = os.path.join(self.tmp, "calendar_data.json")
        cw.TOKEN_FILE = os.path.join(self.tmp, "calendar_token.json")
        cw.DEFAULT_CREDS_FILE = os.path.join(self.tmp, "google_credentials.json")
        self.roots = []

    def tearDown(self):
        for r in self.roots:
            try:
                r.destroy()
            except tk.TclError:
                pass
        cw.DATA_FILE, cw.TOKEN_FILE, cw.DEFAULT_CREDS_FILE = self._orig_paths

    def boot(self, client=None, raw: str | None = None):
        if raw is not None:
            with open(cw.DATA_FILE, "w", encoding="utf-8") as f:
                f.write(raw)
        r = tk.Tk()
        r.withdraw()
        self.roots.append(r)
        return cw.CalendarWidgetApp(r, client=client or _FakeGoogleClient(connected=False), headless=True)

    def test_corrupt_data_backed_up_and_recovered(self):
        app = self.boot(raw='{"local_events": [{"id": 1')
        baks = [f for f in os.listdir(self.tmp) if ".broken-" in f]
        self.assertEqual(len(baks), 1)
        self.assertIsNotNone(app.load_warning)
        app.save_data()
        self.assertTrue(os.path.exists(os.path.join(self.tmp, baks[0])))

    def test_local_crud_persists_atomically_and_renders(self):
        app = self.boot()
        app.view_year, app.view_month = 2026, 11
        app.save_event({
            "id": "",
            "calendar_id": "local",
            "writable": True,
            "title": "계절 수신",
            "start_date": "2026-11-25",
            "end_date": "2026-11-25",
            "all_day": True,
            "start_time": "",
            "end_time": "",
            "color": "#636BBE",
            "color_id": "9",
            "description": "테스트 메모",
        }, is_new=True)
        self.assertEqual(len(app.data["local_events"]), 1)
        saved_ev = app.data["local_events"][0]
        self.assertFalse(os.path.exists(cw.DATA_FILE + ".tmp"))
        with open(cw.DATA_FILE, "r", encoding="utf-8") as f:
            disk = json.load(f)
        self.assertEqual(disk["local_events"][0]["title"], "계절 수신")

        # 수정
        app.save_event({**saved_ev, "title": "계절 수정"}, is_new=False)
        self.assertEqual(app.data["local_events"][0]["title"], "계절 수정")

        # Agenda 토글 및 삭제
        app.selected_date = "2026-11-25"
        app.toggle_agenda()
        self.assertTrue(app.agenda_open)
        app.delete_event(app.data["local_events"][0])
        self.assertEqual(len(app.data["local_events"]), 0)

    def test_mock_google_sync_caches_events(self):
        client = _FakeGoogleClient(connected=True)
        client.events_to_return = [{
            "id": "g1",
            "calendar_id": "primary",
            "writable": True,
            "title": "9am 스탠드업",
            "start_date": "2026-11-25",
            "end_date": "2026-11-25",
            "all_day": False,
            "start_time": "09:00",
            "end_time": "09:30",
            "color": "#636BBE",
            "color_id": "9",
            "description": "",
        }]
        app = self.boot(client=client)
        app.view_year, app.view_month = 2026, 11
        app._on_sync_success("2026-11", client.events_to_return)
        vis = app.get_visible_events()
        self.assertEqual(len(vis), 1)
        self.assertEqual(vis[0]["id"], "g1")
        self.assertEqual(app.sync_state, "ok")

    def test_dialogs_build_cleanly(self):
        app = self.boot()
        app.open_event_dialog(None, "2026-11-25")
        app.open_search_dialog()
        app.open_settings_dialog()
        self.assertGreaterEqual(len(app.root.winfo_children()), 3)

    def test_invalid_grant_clears_expired_token(self):
        tok_path = os.path.join(self.tmp, "tok.json")
        with open(tok_path, "w", encoding="utf-8") as f:
            json.dump({
                "access_token": "old",
                "refresh_token": "revoked",
                "expires_at": 0,
                "client_id": "cid",
                "client_secret": "sec",
            }, f)
        client = cw.GoogleCalendarClient(tok_path, cw.DEFAULT_CREDS_FILE)
        self.assertTrue(client.is_connected)
        client._post_form = lambda *a, **k: (_ for _ in ()).throw(cw.GoogleAuthError("400: invalid_grant"))
        with self.assertRaises(cw.GoogleAuthError) as ctx:
            client._ensure_access_token()
        self.assertIn("만료", str(ctx.exception))
        self.assertFalse(client.is_connected)
        self.assertFalse(os.path.exists(tok_path))


if __name__ == "__main__":
    unittest.main()
