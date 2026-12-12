"""헤드리스 회귀 테스트: py -m unittest discover -s tests (실제 calendar_data.json 미사용)"""

import datetime
import json
import os
import re
import shutil
import subprocess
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

    def test_format_study_short(self):
        self.assertEqual(cw.format_study_short(0), "")
        self.assertEqual(cw.format_study_short(59), "")
        self.assertEqual(cw.format_study_short(2700), "45m")
        self.assertEqual(cw.format_study_short(7200), "2h")
        self.assertEqual(cw.format_study_short(9000), "2h30m")
        self.assertEqual(cw.format_study_short(9000, compact=True), "2h")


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

    def test_study_time_shown_in_month_cells_and_agenda_header(self):
        study_path = os.path.join(self.tmp, "_test_study_data.json")
        orig_payload = {
            "records": {
                "2026-11-25": {"seconds": 9000},
                "2026-11-26": {"seconds": 2700},
            }
        }
        with open(study_path, "w", encoding="utf-8") as f:
            json.dump(orig_payload, f)
        mtime_before = os.path.getmtime(study_path)

        app = self.boot()
        app.view_year, app.view_month = 2026, 11
        app.selected_date = "2026-11-25"
        app.render_calendar()
        self.assertFalse(app.canvas.find_withtag("study_time"))  # 일정 탭에는 시간 없음
        app.set_tab("time")
        self.assertFalse(app._pill_hits)  # 시간 탭에는 일정 없음

        ids_25 = app.canvas.find_withtag("study_2026-11-25")
        self.assertEqual(len(ids_25), 1)
        self.assertEqual(app.canvas.itemcget(ids_25[0], "text"), "2h30m")
        ids_26 = app.canvas.find_withtag("study_2026-11-26")
        self.assertEqual(len(ids_26), 1)
        self.assertEqual(app.canvas.itemcget(ids_26[0], "text"), "45m")

        app.toggle_agenda()
        self.assertEqual(app.agenda_study_lbl.cget("text"), "순공 2h30m")

        app.selected_date = "2026-11-20"
        app._refresh_agenda_panel()
        self.assertEqual(app.agenda_study_lbl.cget("text"), "순공 0m")

        # study_data.json must remain strictly untouched (read-only)
        self.assertEqual(os.path.getmtime(study_path), mtime_before)

    def test_pwa_sync_merge_and_ux_via_node(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node not installed")
        html_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "docs", "index.html"))
        with open(html_path, "r", encoding="utf-8") as f:
            html_src = f.read()
        m = re.search(r"<script>([\s\S]*?)</script>", html_src)
        self.assertIsNotNone(m)
        js_body = m.group(1)

        harness = r"""
const assert = require("assert");
const vm = require("vm");
const fs = require("fs");

const scriptSrc = fs.readFileSync(process.argv[2], "utf8");
const elements = {};
function makeEl(id) {
  const classes = new Set();
  return {
    id, textContent: "", innerHTML: "", value: "", style: {},
    className: "",
    classList: {
      add: (c) => classes.add(c),
      remove: (c) => classes.delete(c),
      contains: (c) => classes.has(c),
    },
    appendChild: () => {},
    onclick: null,
  };
}
const document = {
  hidden: false,
  listeners: {},
  getElementById: (id) => (elements[id] ||= makeEl(id)),
  createElement: (t) => makeEl(t),
  addEventListener: (ev, fn) => { (document.listeners[ev] ||= []).push(fn); },
};
const store = {};
const localStorage = {
  getItem: (k) => (k in store ? store[k] : null),
  setItem: (k, v) => { store[k] = String(v); },
};
let wlAcquire = 0, wlRelease = 0;
const navigator = {
  wakeLock: {
    request: async () => {
      wlAcquire++;
      return { addEventListener: () => {}, release: async () => { wlRelease++; } };
    },
  },
};
const fetchCalls = [];
let nextFetch = async () => ({ ok: false, status: 500 });
const sandbox = {
  console, Date, Math, Number, String, Boolean, Object, Array, Set, JSON, RegExp, Error, URLSearchParams,
  parseInt, setInterval: () => 0,
  location: { hash: "", pathname: "/", search: "" },
  history: { replaceState: () => {} },
  document, localStorage, navigator,
  fetch: async (url, opts) => { fetchCalls.push({ url, method: (opts && opts.method) || "GET", opts }); return nextFetch(url, opts); },
};
sandbox.globalThis = sandbox;
vm.createContext(sandbox);
vm.runInContext(scriptSrc, sandbox);

(async () => {
  // 1) Pure merge rule: newer edits wins even if lower; equal edits takes max
  const m1 = sandbox.mergeRecordsAndEdits(
    { "2026-12-10": 45703, "2026-12-11": 1000, "2026-12-12": 5000 },
    { "2026-12-12": 2000 },
    { "2026-12-10": 7200, "2026-12-11": 3600, "2026-12-12": 9000 },
    { "2026-12-10": 1500, "2026-12-12": 1000 },
    null
  );
  assert.strictEqual(m1.records["2026-12-10"], 7200);
  assert.strictEqual(m1.edits["2026-12-10"], 1500);
  assert.strictEqual(m1.records["2026-12-11"], 3600);
  assert.strictEqual(m1.records["2026-12-12"], 5000);
  assert.strictEqual(m1.edits["2026-12-12"], 2000);

  // 2) D-Day formatting
  assert.strictEqual(sandbox.formatDday({ title: "기말고사", start: "2026-12-15", end: "2026-12-17" }, "2026-12-12"), "📝 기말고사 D-3");
  assert.strictEqual(sandbox.formatDday({ title: "기말고사", start: "2026-12-15", end: "2026-12-17" }, "2026-12-16"), "📝 기말고사 · D-Day 화이팅!");
  assert.strictEqual(sandbox.formatDday({ title: "기말고사", start: "2026-12-15", end: "2026-12-17" }, "2026-12-18"), "");

  // 3) Failed pull must NEVER PATCH and must show error banner
  vm.runInContext('cfg = { token: "tok", gistId: "gid" };', sandbox);
  fetchCalls.length = 0;
  nextFetch = async () => ({ ok: false, status: 503 });
  await sandbox.syncWithGist();
  assert.strictEqual(fetchCalls.length, 1);
  assert.strictEqual(fetchCalls[0].method, "GET");
  assert.strictEqual(elements.syncErrBanner.classList.contains("show"), true);

  // 4) Manual edit sets edits[date]; push includes edits; summary.dday & daily_goal_mins render
  const today = vm.runInContext("todayStr()", sandbox);
  sandbox.openEditModal(today);
  elements.inHours.value = "1";
  elements.inMins.value = "30";
  fetchCalls.length = 0;
  nextFetch = async (url, opts) => {
    if (!opts || !opts.method) {
      return {
        ok: true,
        json: async () => ({
          files: {
            "study_sync.json": {
              content: JSON.stringify({
                records: { [today]: 10800 },
                edits: {},
                summary: { daily_goal_mins: 180, dday: { title: "기말", start: "2099-01-01", end: "2099-01-02" } },
              }),
            },
          },
        }),
      };
    }
    return { ok: true, json: async () => ({}) };
  };
  elements.saveEditBtn.onclick();
  await new Promise((r) => setTimeout(r, 20));
  assert.strictEqual(fetchCalls.length, 2);
  assert.strictEqual(fetchCalls[1].method, "PATCH");
  const pushed = JSON.parse(JSON.parse(fetchCalls[1].opts.body).files["study_sync.json"].content);
  assert.strictEqual(pushed.records[today], 5400);
  assert.ok(pushed.edits[today] > 0);
  assert.strictEqual(elements.syncErrBanner.classList.contains("show"), false);
  assert.ok(elements.goalLine.textContent.includes("남음"));
  assert.ok(elements.ddayLine.textContent.includes("기말"));

  // 5) Wake Lock on start/stop + timer does NOT create edits stamp on new date
  const beforeEdits = JSON.stringify(vm.runInContext("state.edits", sandbox));
  elements.toggleBtn.onclick();
  await new Promise((r) => setTimeout(r, 10));
  assert.strictEqual(wlAcquire, 1);
  // 6) 3h+ continuous run triggers modal on visibilitychange
  vm.runInContext("state.sessionStartedAt = Date.now() - (3 * 3600 * 1000 + 5000); state.startedAt = state.sessionStartedAt;", sandbox);
  document.hidden = false;
  (document.listeners.visibilitychange || []).forEach((fn) => fn());
  assert.strictEqual(elements.longRunModal.classList.contains("open"), true);
  elements.stopLongRunBtn.onclick();
  await new Promise((r) => setTimeout(r, 20));
  assert.strictEqual(elements.longRunModal.classList.contains("open"), false);
  assert.strictEqual(wlRelease, 1);
  assert.strictEqual(JSON.stringify(vm.runInContext("state.edits", sandbox)), beforeEdits);
})().catch((e) => { console.error(e); process.exit(1); });
"""
        js_file = os.path.join(self.tmp, "pwa_script.js")
        harness_file = os.path.join(self.tmp, "pwa_test.js")
        with open(js_file, "w", encoding="utf-8") as f:
            f.write(js_body)
        with open(harness_file, "w", encoding="utf-8") as f:
            f.write(harness)
        res = subprocess.run([node, harness_file, js_file], capture_output=True, text=True, timeout=15)
        self.assertEqual(res.returncode, 0, msg=f"stdout={res.stdout}\nstderr={res.stderr}")


if __name__ == "__main__":
    unittest.main()
