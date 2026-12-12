"""Windows 11 Desktop Calendar Widget with Google Calendar API v3 Sync."""

import base64
import calendar
import ctypes
import datetime
import hashlib
import html
import http.server
import json
import os
import secrets
import sys
import threading
import time
import tkinter as tk
import urllib.error
import urllib.parse
import urllib.request
import uuid
import webbrowser
from tkinter import filedialog, messagebox

try:
    import win32con
    import win32gui
    HAS_WIN32 = True
except ImportError:
    win32con = None
    win32gui = None
    HAS_WIN32 = False

# Windows AppUserModelID & High-DPI 설정
if sys.platform == "win32":
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("antigravity.calendarwidget.app.1")
    except Exception:
        pass
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(BASE_DIR)
_SW_DIR = os.path.join(ROOT_DIR, "study_widget")
for _d in (ROOT_DIR, _SW_DIR):
    if _d not in sys.path:
        sys.path.insert(0, _d)
try:
    import study_widget as sw
    import study_tracker as st
except Exception:
    sw = None
    st = None
DATA_FILE = os.path.join(BASE_DIR, "calendar_data.json")
TOKEN_FILE = os.path.join(BASE_DIR, "calendar_token.json")
DEFAULT_CREDS_FILE = os.path.join(BASE_DIR, "google_credentials.json")
_LOCAL_ICO = os.path.join(BASE_DIR, "calendar.ico")
ICON_FILE = _LOCAL_ICO if os.path.exists(_LOCAL_ICO) else os.path.join(os.path.dirname(BASE_DIR), "study_tracker.ico")

FONT_NAME = "맑은 고딕"
GOOGLE_SCOPE = "https://www.googleapis.com/auth/calendar"
GOOGLE_API_BASE = "https://www.googleapis.com/calendar/v3"

# 스크린샷 기반 다크 캘린더 팔레트
BG_OUTER = "#08080A"
BG_PANEL = "#141417"
BG_CELL = "#08080A"
BG_CELL_OTHER = "#18181B"
BG_BTN = "#26262A"
BG_BTN_HOVER = "#36363C"
GRID_LINE = "#2A2A2E"
GRID_BORDER = "#3A3A40"
TODAY_BORDER = "#E5E5E5"
SEL_BORDER = "#636BBE"
TEXT_MAIN = "#F4F4F5"
TEXT_SUB = "#A1A1AA"
TEXT_MUTED = "#71717A"
OTHER_COL = "#71717A"
SUN_COL = "#EF4444"
SAT_COL = "#3B82F6"
DEFAULT_PILL_COLOR = "#636BBE"

# Google Calendar colorId(1~11) 매핑 및 선택 팔레트
GOOGLE_EVENT_COLORS = {
    "1": "#7986CB",
    "2": "#33B679",
    "3": "#8E24AA",
    "4": "#E67C73",
    "5": "#D99B26",
    "6": "#F4511E",
    "7": "#039BE5",
    "8": "#616161",
    "9": "#636BBE",
    "10": "#0B8043",
    "11": "#D50000",
}

COLOR_SWATCHES = [
    ("#636BBE", "9", "인디고"),
    ("#039BE5", "7", "블루"),
    ("#33B679", "2", "그린"),
    ("#D99B26", "5", "앰버"),
    ("#E67C73", "4", "코랄"),
    ("#8E24AA", "3", "퍼플"),
]


# ==============================================================================
# 파일 영속성 & 순수 변환 유틸리티
# ==============================================================================
def _atomic_write_json(path: str, obj) -> None:
    parent = os.path.dirname(os.path.abspath(path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    tmp_path = path + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp_path, path)


def _load_json_safe(path: str, default_factory):
    """JSON 로드. 파일 손상 시 .broken-YYYYMMDD-HHMMSS.bak 으로 보존 후 기본값 반환."""
    if not os.path.exists(path):
        return default_factory(), None
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            raise ValueError("JSON root must be an object")
        return data, None
    except Exception as exc:
        ts = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        bak_path = f"{path}.broken-{ts}.bak"
        try:
            os.replace(path, bak_path)
        except OSError:
            pass
        return default_factory(), f"설정/데이터 파일 손상 감지 ({os.path.basename(bak_path)}로 백업됨): {exc}"


def _default_data() -> dict:
    return {
        "geometry": None,
        "opacity": 0.94,
        "pin_mode": "desktop",  # "desktop" | "topmost" | "normal"
        "locked": False,
        "creds_path": "",
        "local_events": [],
        "google_cache": {},     # {"YYYY-MM": [normalized_event, ...]}
    }


def _parse_rfc3339(dt_str: str) -> datetime.datetime:
    if dt_str.endswith("Z"):
        dt_str = dt_str[:-1] + "+00:00"
    dt = datetime.datetime.fromisoformat(dt_str)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=datetime.datetime.now().astimezone().tzinfo)
    return dt.astimezone()


def format_pill_label(ev: dict) -> str:
    """스크린샷 스타일('9am 머신러닝 퀴즈')로 일정 라벨 포맷팅."""
    title = (ev.get("title") or "(제목 없음)").strip()
    if ev.get("all_day") or not ev.get("start_time"):
        return title
    st = ev["start_time"].strip()
    try:
        h, m = map(int, st.split(":"))
    except ValueError:
        return f"{st} {title}"
    ampm = "am" if h < 12 else "pm"
    h12 = h % 12 or 12
    t_str = f"{h12}{ampm}" if m == 0 else f"{h12}:{m:02d}{ampm}"
    if title.lower().startswith(t_str.lower()):
        return title
    return f"{t_str} {title}"


def format_study_short(seconds: int, compact: bool = False) -> str:
    sec = max(0, int(seconds))
    if sec < 60:
        return ""
    h, m = sec // 3600, (sec % 3600) // 60
    if compact and h > 0:
        return f"{h}h"
    if h > 0 and m > 0:
        return f"{h}h{m:02d}m"
    if h > 0:
        return f"{h}h"
    return f"{m}m"


def google_event_to_norm(
    item: dict,
    calendar_id: str,
    writable: bool,
    cal_bg: str = DEFAULT_PILL_COLOR,
) -> dict | None:
    """Google Calendar API v3 Event 리소스를 내부 정규화 dict로 변환."""
    if not item or item.get("status") == "cancelled":
        return None
    start = item.get("start") or {}
    end = item.get("end") or {}

    if "date" in start:
        s_str = start["date"]
        s_d = datetime.date.fromisoformat(s_str)
        e_excl = datetime.date.fromisoformat(end.get("date") or s_str)
        # Google 종일 일정의 end.date는 exclusive 이므로 1일 빼서 inclusive 로 변환
        e_d = max(s_d, e_excl - datetime.timedelta(days=1))
        all_day = True
        start_time = ""
        end_time = ""
    elif "dateTime" in start:
        s_dt = _parse_rfc3339(start["dateTime"])
        e_dt = _parse_rfc3339(end["dateTime"]) if "dateTime" in end else s_dt
        s_d = s_dt.date()
        # 다음 날 00:00 정각에 끝나는 일정은 다음 날 셀로 넘치지 않게 전날 23:59로 처리
        if e_dt > s_dt and e_dt.date() > s_d and e_dt.hour == 0 and e_dt.minute == 0 and e_dt.second == 0:
            e_d = max(s_d, e_dt.date() - datetime.timedelta(days=1))
            end_time = "23:59"
        else:
            e_d = max(s_d, e_dt.date())
            end_time = e_dt.strftime("%H:%M")
        all_day = False
        start_time = s_dt.strftime("%H:%M")
    else:
        return None

    color_id = str(item.get("colorId") or "")
    color = GOOGLE_EVENT_COLORS.get(color_id, cal_bg or DEFAULT_PILL_COLOR)
    if not (isinstance(color, str) and color.startswith("#") and len(color) in (4, 7)):
        color = DEFAULT_PILL_COLOR

    return {
        "id": str(item.get("id") or uuid.uuid4().hex),
        "calendar_id": calendar_id,
        "writable": bool(writable),
        "title": (item.get("summary") or "(제목 없음)").strip(),
        "start_date": s_d.isoformat(),
        "end_date": e_d.isoformat(),
        "all_day": all_day,
        "start_time": start_time,
        "end_time": end_time,
        "color": color,
        "color_id": color_id,
        "description": (item.get("description") or "").strip(),
    }


def norm_to_google_body(ev: dict) -> dict:
    """내부 정규화 dict를 Google Calendar API v3 Event 요청 바디로 변환."""
    body: dict = {
        "summary": (ev.get("title") or "").strip() or "(제목 없음)",
        "description": ev.get("description") or "",
    }
    s_d = datetime.date.fromisoformat(ev["start_date"])
    e_d = max(s_d, datetime.date.fromisoformat(ev["end_date"]))

    if ev.get("all_day"):
        body["start"] = {"date": s_d.isoformat()}
        body["end"] = {"date": (e_d + datetime.timedelta(days=1)).isoformat()}
    else:
        tz = datetime.datetime.now().astimezone().tzinfo
        sh, sm = map(int, (ev.get("start_time") or "09:00").split(":"))
        eh, em = map(int, (ev.get("end_time") or "10:00").split(":"))
        s_dt = datetime.datetime(s_d.year, s_d.month, s_d.day, sh, sm, tzinfo=tz)
        e_dt = datetime.datetime(e_d.year, e_d.month, e_d.day, eh, em, tzinfo=tz)
        if e_dt <= s_dt:
            e_dt = s_dt + datetime.timedelta(hours=1)
        body["start"] = {"dateTime": s_dt.isoformat()}
        body["end"] = {"dateTime": e_dt.isoformat()}

    cid = str(ev.get("color_id") or "")
    if cid in GOOGLE_EVENT_COLORS:
        body["colorId"] = cid
    return body


def build_month_grid(year: int, month: int) -> list[list[datetime.date]]:
    """일요일 시작 7열 월간 그리드 반환 (5주 또는 6주)."""
    return calendar.Calendar(firstweekday=6).monthdatescalendar(year, month)


def layout_week_events(
    week_dates: list[datetime.date],
    events: list[dict],
) -> tuple[list[dict], dict[str, list[dict]]]:
    """한 주(7일)의 일정들을 겹치지 않는 가로 레인(lane)에 배치하고 날짜별 정렬 목록 반환."""
    w_start, w_end = week_dates[0], week_dates[-1]
    by_date: dict[str, list[dict]] = {d.isoformat(): [] for d in week_dates}
    overlapping = []

    for ev in events:
        try:
            s_d = datetime.date.fromisoformat(ev["start_date"])
            e_d = max(s_d, datetime.date.fromisoformat(ev["end_date"]))
        except (KeyError, ValueError, TypeError):
            continue
        if e_d < w_start or s_d > w_end:
            continue
        c_s = max(0, (s_d - w_start).days)
        c_e = min(6, (e_d - w_start).days)
        overlapping.append((ev, s_d, e_d, c_s, c_e))
        for col in range(c_s, c_e + 1):
            by_date[week_dates[col].isoformat()].append(ev)

    def _sort_key(item):
        ev, s_d, e_d, c_s, c_e = item
        return (
            c_s,
            0 if ev.get("all_day") else 1,
            ev.get("start_time") or "00:00",
            -(c_e - c_s),
            ev.get("title") or "",
        )

    overlapping.sort(key=_sort_key)
    for d_key in by_date:
        by_date[d_key].sort(
            key=lambda ev: (0 if ev.get("all_day") else 1, ev.get("start_time") or "00:00", ev.get("title") or "")
        )

    lane_busy: list[set[int]] = []
    placed: list[dict] = []
    for ev, s_d, e_d, c_s, c_e in overlapping:
        cols = set(range(c_s, c_e + 1))
        chosen_lane = None
        for idx, busy in enumerate(lane_busy):
            if not (busy & cols):
                busy |= cols
                chosen_lane = idx
                break
        if chosen_lane is None:
            chosen_lane = len(lane_busy)
            lane_busy.append(set(cols))
        placed.append({
            "event": ev,
            "c_start": c_s,
            "c_end": c_e,
            "lane": chosen_lane,
            "cont_left": s_d < w_start,
            "cont_right": e_d > w_end,
        })
    return placed, by_date


# ==============================================================================
# Google Calendar API v3 클라이언트 (표준 라이브러리 OAuth2 PKCE)
# ==============================================================================
class GoogleAuthError(RuntimeError):
    pass


class GoogleAPIError(RuntimeError):
    pass


class GoogleCalendarClient:
    """표준 라이브러리만으로 동작하는 Google Calendar OAuth2 PKCE & REST 클라이언트."""

    def __init__(self, token_file: str = TOKEN_FILE, creds_file: str = DEFAULT_CREDS_FILE):
        self.token_file = token_file
        self.creds_file = creds_file
        self._lock = threading.Lock()
        self._token_data: dict | None = None
        self._load_token()

    def _load_token(self) -> None:
        if os.path.exists(self.token_file):
            data, _ = _load_json_safe(self.token_file, dict)
            if data.get("refresh_token") or data.get("access_token"):
                self._token_data = data
                return
        self._token_data = None

    @property
    def is_connected(self) -> bool:
        return bool(self._token_data and (self._token_data.get("refresh_token") or self._token_data.get("access_token")))

    def disconnect(self) -> None:
        with self._lock:
            self._token_data = None
            if os.path.exists(self.token_file):
                try:
                    os.remove(self.token_file)
                except OSError:
                    pass

    @staticmethod
    def _read_client_config(creds_file: str) -> dict:
        if not creds_file or not os.path.exists(creds_file):
            raise GoogleAuthError("OAuth 클라이언트 JSON 파일을 찾을 수 없습니다.")
        with open(creds_file, "r", encoding="utf-8") as f:
            raw = json.load(f)
        cfg = raw.get("installed") or raw.get("web")
        if not isinstance(cfg, dict) or not cfg.get("client_id"):
            raise GoogleAuthError("올바른 Google OAuth Desktop JSON 형식이 아닙니다.")
        return {
            "client_id": cfg["client_id"],
            "client_secret": cfg.get("client_secret", ""),
            "auth_uri": cfg.get("auth_uri", "https://accounts.google.com/o/oauth2/v2/auth"),
            "token_uri": cfg.get("token_uri", "https://oauth2.googleapis.com/token"),
        }

    def authorize_interactive(self, creds_file: str | None = None, timeout_sec: int = 180) -> dict:
        target_creds = creds_file or self.creds_file
        cfg = self._read_client_config(target_creds)

        verifier = base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b"=").decode("ascii")
        challenge = base64.urlsafe_b64encode(
            hashlib.sha256(verifier.encode("ascii")).digest()
        ).rstrip(b"=").decode("ascii")
        state = secrets.token_urlsafe(16)

        result: dict = {"code": None, "error": None}
        done_evt = threading.Event()

        class _CallbackHandler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                parsed = urllib.parse.urlparse(self.path)
                params = urllib.parse.parse_qs(parsed.query)
                if params.get("state", [""])[0] != state:
                    result["error"] = "OAuth state 불일치"
                    msg = "인증 상태 검증에 실패했습니다. 다시 시도해 주세요."
                elif "error" in params:
                    result["error"] = params["error"][0]
                    msg = f"구글 로그인 취소 또는 오류: {html.escape(result['error'])}"
                elif "code" in params:
                    result["code"] = params["code"][0]
                    msg = "구글 캘린더 연동이 완료되었습니다. 이 창을 닫으셔도 됩니다."
                else:
                    msg = "잘못된 요청입니다."
                body = (
                    "<!doctype html><meta charset='utf-8'>"
                    "<body style='background:#08080A;color:#F4F4F5;font-family:sans-serif;"
                    "display:flex;align-items:center;justify-content:center;height:90vh'>"
                    f"<div style='padding:24px 32px;border:1px solid #2A2A2E;border-radius:12px;"
                    f"background:#141417;font-size:16px'>{msg}</div></body>"
                ).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                if result["code"] or result["error"]:
                    done_evt.set()

            def log_message(self, format, *args):
                return

        server = http.server.HTTPServer(("127.0.0.1", 0), _CallbackHandler)
        port = server.server_address[1]
        redirect_uri = f"http://127.0.0.1:{port}/callback"
        srv_thread = threading.Thread(target=self._serve_until_done, args=(server, done_evt, timeout_sec), daemon=True)
        srv_thread.start()

        auth_params = urllib.parse.urlencode({
            "client_id": cfg["client_id"],
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": GOOGLE_SCOPE,
            "access_type": "offline",
            "prompt": "consent",
            "code_challenge": challenge,
            "code_challenge_method": "S256",
            "state": state,
        })
        webbrowser.open(f"{cfg['auth_uri']}?{auth_params}")

        finished = done_evt.wait(timeout_sec)
        try:
            server.server_close()
        except OSError:
            pass
        if not finished or not result["code"]:
            raise GoogleAuthError(result["error"] or "인증 시간이 초과되었습니다.")

        token_payload = {
            "code": result["code"],
            "client_id": cfg["client_id"],
            "redirect_uri": redirect_uri,
            "grant_type": "authorization_code",
            "code_verifier": verifier,
        }
        if cfg["client_secret"]:
            token_payload["client_secret"] = cfg["client_secret"]

        tok = self._post_form(cfg["token_uri"], token_payload)
        tok["expires_at"] = time.time() + int(tok.get("expires_in", 3600))
        tok["client_id"] = cfg["client_id"]
        tok["client_secret"] = cfg["client_secret"]
        tok["token_uri"] = cfg["token_uri"]
        with self._lock:
            self._token_data = tok
            _atomic_write_json(self.token_file, tok)
        return tok

    @staticmethod
    def _serve_until_done(server: http.server.HTTPServer, done_evt: threading.Event, timeout_sec: int) -> None:
        server.timeout = 0.5
        deadline = time.time() + timeout_sec
        while not done_evt.is_set() and time.time() < deadline:
            try:
                server.handle_request()
            except OSError:
                break

    @staticmethod
    def _post_form(url: str, form: dict) -> dict:
        data = urllib.parse.urlencode(form).encode("utf-8")
        req = urllib.request.Request(url, data=data, method="POST")
        req.add_header("Content-Type", "application/x-www-form-urlencoded")
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise GoogleAuthError(f"토큰 요청 실패 ({exc.code}): {detail}") from exc
        except urllib.error.URLError as exc:
            raise GoogleAuthError(f"네트워크 오류: {exc.reason}") from exc

    def _ensure_access_token(self) -> str:
        with self._lock:
            if not self._token_data:
                raise GoogleAuthError("구글 계정이 연동되어 있지 않습니다.")
            tok = self._token_data
            if tok.get("access_token") and time.time() < float(tok.get("expires_at", 0)) - 60:
                return tok["access_token"]
            refresh = tok.get("refresh_token")
            if not refresh:
                raise GoogleAuthError("리프레시 토큰이 없습니다. 다시 로그인해 주세요.")

            client_id = tok.get("client_id")
            client_secret = tok.get("client_secret", "")
            token_uri = tok.get("token_uri", "https://oauth2.googleapis.com/token")
            if not client_id and os.path.exists(self.creds_file):
                cfg = self._read_client_config(self.creds_file)
                client_id = cfg["client_id"]
                client_secret = cfg["client_secret"]
                token_uri = cfg["token_uri"]
            if not client_id:
                raise GoogleAuthError("OAuth client_id 정보가 없습니다. 다시 로그인해 주세요.")

            payload = {
                "client_id": client_id,
                "refresh_token": refresh,
                "grant_type": "refresh_token",
            }
            if client_secret:
                payload["client_secret"] = client_secret
            try:
                refreshed = self._post_form(token_uri, payload)
            except GoogleAuthError as exc:
                if "invalid_grant" in str(exc):
                    self._token_data = None
                    if os.path.exists(self.token_file):
                        try:
                            os.remove(self.token_file)
                        except OSError:
                            pass
                    raise GoogleAuthError(
                        "구글 로그인 토큰이 만료되었습니다 (테스트 앱 7일 제한).\n"
                        "설정 창에서 [구글 계정 연동]을 눌러 다시 로그인해 주세요.\n"
                        "※ 매주 만료를 없애려면 Google Cloud 콘솔 → 대상(Audience) → [앱 게시]를 클릭하세요."
                    ) from exc
                raise
            tok["access_token"] = refreshed["access_token"]
            tok["expires_at"] = time.time() + int(refreshed.get("expires_in", 3600))
            _atomic_write_json(self.token_file, tok)
            return tok["access_token"]

    def _api_request(self, method: str, path: str, params: dict | None = None, body: dict | None = None):
        token = self._ensure_access_token()
        url = f"{GOOGLE_API_BASE}{path}"
        if params:
            url += "?" + urllib.parse.urlencode(params)
        raw_body = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(url, data=raw_body, method=method)
        req.add_header("Authorization", f"Bearer {token}")
        if raw_body is not None:
            req.add_header("Content-Type", "application/json; charset=utf-8")
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                if resp.status == 204:
                    return None
                txt = resp.read().decode("utf-8")
                return json.loads(txt) if txt else None
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise GoogleAPIError(f"Google API 오류 ({exc.code}): {detail[:240]}") from exc
        except urllib.error.URLError as exc:
            raise GoogleAPIError(f"네트워크 연결 실패: {exc.reason}") from exc

    def fetch_events_range(self, time_min_iso: str, time_max_iso: str) -> list[dict]:
        cal_list = self._api_request("GET", "/users/me/calendarList", params={"minAccessRole": "reader"}) or {}
        calendars = [
            c for c in cal_list.get("items", [])
            if c.get("selected", True) or c.get("primary")
        ]
        if not calendars:
            calendars = [{"id": "primary", "accessRole": "owner", "backgroundColor": DEFAULT_PILL_COLOR}]

        events: list[dict] = []
        for cal in calendars:
            cid = cal["id"]
            writable = cal.get("accessRole") in ("owner", "writer")
            cal_bg = cal.get("backgroundColor") or DEFAULT_PILL_COLOR
            quoted_cid = urllib.parse.quote(cid, safe="")
            page_token = None
            while True:
                q = {
                    "singleEvents": "true",
                    "orderBy": "startTime",
                    "maxResults": "2500",
                    "timeMin": time_min_iso,
                    "timeMax": time_max_iso,
                }
                if page_token:
                    q["pageToken"] = page_token
                res = self._api_request("GET", f"/calendars/{quoted_cid}/events", params=q) or {}
                for item in res.get("items", []):
                    norm = google_event_to_norm(item, cid, writable, cal_bg)
                    if norm is not None:
                        events.append(norm)
                page_token = res.get("nextPageToken")
                if not page_token:
                    break
        return events

    def create_event(self, ev: dict, calendar_id: str = "primary") -> dict:
        quoted = urllib.parse.quote(calendar_id, safe="")
        res = self._api_request("POST", f"/calendars/{quoted}/events", body=norm_to_google_body(ev))
        return google_event_to_norm(res, calendar_id, True, ev.get("color", DEFAULT_PILL_COLOR)) or ev

    def update_event(self, ev: dict) -> dict:
        cid = ev["calendar_id"]
        quoted_cid = urllib.parse.quote(cid, safe="")
        quoted_eid = urllib.parse.quote(ev["id"], safe="")
        res = self._api_request("PATCH", f"/calendars/{quoted_cid}/events/{quoted_eid}", body=norm_to_google_body(ev))
        return google_event_to_norm(res, cid, True, ev.get("color", DEFAULT_PILL_COLOR)) or ev

    def delete_event(self, calendar_id: str, event_id: str) -> None:
        quoted_cid = urllib.parse.quote(calendar_id, safe="")
        quoted_eid = urllib.parse.quote(event_id, safe="")
        self._api_request("DELETE", f"/calendars/{quoted_cid}/events/{quoted_eid}")


# ==============================================================================
# 데스크탑 캘린더 위젯 UI
# ==============================================================================
class CalendarWidgetApp:
    def __init__(
        self,
        root: tk.Tk,
        client: GoogleCalendarClient | None = None,
        headless: bool = False,
    ):
        self.root = root
        self.headless = headless
        self.data, self.load_warning = _load_json_safe(DATA_FILE, _default_data)
        self.data = {**_default_data(), **self.data}

        creds_file = self.data.get("creds_path") or DEFAULT_CREDS_FILE
        self.client = client if client is not None else GoogleCalendarClient(TOKEN_FILE, creds_file)

        try:
            native_scaling = float(self.root.tk.call("tk", "scaling"))
        except Exception:
            native_scaling = 1.3333333
        self.dpi_scale = max(1.0, native_scaling / 1.3333333)

        today = datetime.date.today()
        self.view_year = today.year
        self.view_month = today.month
        self.selected_date = today.isoformat()

        self.agenda_open = False
        self.sync_state = "idle"  # "idle" | "syncing" | "ok" | "error"
        self.sync_message = ""
        self._hwnd = 0
        self._startup_grace_until = time.time() + 5.0
        self._raise_event = None
        if sys.platform == "win32" and not self.headless:
            try:
                self._raise_event = ctypes.windll.kernel32.CreateEventW(
                    None, False, False, "AntigravityDesktopCalendarRaiseEvent"
                )
            except Exception:
                self._raise_event = None
        self._drag_origin = None
        self._resize_origin = None
        self._pill_hits: list[tuple[float, float, float, float, dict]] = []
        self._more_hits: list[tuple[float, float, float, float, str]] = []
        self._cell_hits: list[tuple[float, float, float, float, str]] = []
        self._grip_box: tuple[float, float, float, float] | None = None
        self._study_data_file = os.path.join(ROOT_DIR, "study_data.json") if not self.headless else os.path.join(os.path.dirname(DATA_FILE), "_test_study_data.json")
        self.anim_tick = 0
        self._study_last_emblem_key = None
        self._study_last_cal_min = None
        self._study_hint_text = ""
        self._study_hint_until = 0.0

        self._setup_window()
        self._build_ui()
        self.render_calendar()
        self._refresh_study_dock()

        if not self.headless:
            self.root.after(150, self._init_win32_after_map)
            self.root.after(600, self._enforce_pin_loop)
            self.root.after(500, self._study_tick_loop)
            if self.client.is_connected:
                self.root.after(300, self.sync_current_month)
            self.root.after(300_000, self._auto_sync_loop)

        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    def S(self, px: float) -> int:
        return int(round(px * self.dpi_scale))

    def _setup_window(self) -> None:
        self.root.title("Desktop Calendar")
        if os.path.exists(ICON_FILE):
            try:
                self.root.iconbitmap(ICON_FILE)
            except Exception:
                pass

        self.root.configure(bg=BG_OUTER)
        if not self.headless:
            self.root.overrideredirect(True)
            try:
                self.root.attributes("-alpha", float(self.data.get("opacity", 0.94)))
            except tk.TclError:
                pass

        scr_w = self.root.winfo_screenwidth()
        default_w, default_h = self.S(520), self.S(592)
        default_x = max(12, scr_w - default_w - self.S(24))
        default_y = self.S(18)
        geom = self.data.get("geometry")
        if geom and not self.data.get("study_dock_migrated") and sw is not None:
            try:
                wh, xy = geom.split("+", 1)
                gw, gh = (int(v) for v in wh.split("x", 1))
                geom = f"{gw}x{gh + self.S(132)}+{xy}"
                self.data["geometry"] = geom
                self.data["study_dock_migrated"] = True
            except Exception:
                pass
        elif not geom:
            self.data["study_dock_migrated"] = True
        self.root.geometry(geom or f"{default_w}x{default_h}+{default_x}+{default_y}")

    # --------------------------------------------------------------------------
    # Windows 11 데스크탑 고정 & 툴윈도우 Z-order 제어
    # --------------------------------------------------------------------------
    def _resolve_hwnd(self) -> int:
        if sys.platform != "win32" or self.headless:
            return 0
        try:
            wid = self.root.winfo_id()
            if HAS_WIN32:
                parent = win32gui.GetParent(wid)
                return parent if parent else wid
            parent = ctypes.windll.user32.GetParent(wid)
            return parent if parent else wid
        except Exception:
            return 0

    def _init_win32_after_map(self) -> None:
        if sys.platform != "win32" or self.headless or not HAS_WIN32:
            return
        hwnd = self._resolve_hwnd()
        if not hwnd:
            return
        self._hwnd = hwnd
        try:
            ex_style = win32gui.GetWindowLong(hwnd, win32con.GWL_EXSTYLE)
            ex_style = (ex_style | win32con.WS_EX_TOOLWINDOW) & ~win32con.WS_EX_APPWINDOW
            win32gui.SetWindowLong(hwnd, win32con.GWL_EXSTYLE, ex_style)
            win32gui.SetWindowPos(
                hwnd, 0, 0, 0, 0, 0,
                win32con.SWP_NOMOVE | win32con.SWP_NOSIZE | win32con.SWP_NOZORDER | win32con.SWP_FRAMECHANGED,
            )
        except Exception:
            pass
        self._apply_pin_mode()

    def _find_lowest_normal_window(self) -> int:
        """보이는 일반 앱 창 중 가장 아래(Z-order 최저) 창 핸들 반환. 없으면 0."""
        ignored_cls = {
            "Progman", "WorkerW", "SHELLDLL_DefView",
            "Shell_TrayWnd", "Shell_SecondaryTrayWnd",
            "Windows.UI.Core.CoreWindow", "ApplicationFrameWindow",
        }
        dwm = getattr(ctypes.windll, "dwmapi", None)
        cloaked = ctypes.c_int(0)
        lowest = 0

        def _enum(hwnd, _):
            nonlocal lowest
            if hwnd == self._hwnd or not win32gui.IsWindowVisible(hwnd):
                return
            if win32gui.IsIconic(hwnd):
                return
            cls = win32gui.GetClassName(hwnd)
            if cls in ignored_cls:
                return
            if win32gui.GetWindowText(hwnd) in ("Desktop Calendar", "Study Status Widget"):
                return
            ex = win32gui.GetWindowLong(hwnd, win32con.GWL_EXSTYLE)
            if ex & (win32con.WS_EX_TOPMOST | win32con.WS_EX_TOOLWINDOW | win32con.WS_EX_NOACTIVATE):
                return
            if dwm is not None:
                cloaked.value = 0
                if dwm.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(cloaked), 4) == 0 and cloaked.value:
                    return
            l, t, r, b = win32gui.GetWindowRect(hwnd)
            if (r - l) < 80 or (b - t) < 80:
                return
            lowest = hwnd

        try:
            win32gui.EnumWindows(_enum, None)
        except Exception:
            pass
        return lowest

    def _open_modal_hwnds(self) -> list[int]:
        hwnds = []
        for w in self.root.winfo_children():
            if isinstance(w, tk.Toplevel):
                try:
                    if w.winfo_exists():
                        wid = w.winfo_id()
                        par = win32gui.GetParent(wid) if HAS_WIN32 else 0
                        hwnds.append(par if par else wid)
                except Exception:
                    pass
        return hwnds

    def _apply_pin_mode(self) -> None:
        if sys.platform != "win32" or self.headless or not HAS_WIN32:
            return
        if not self._hwnd:
            self._hwnd = self._resolve_hwnd()
        if not self._hwnd:
            return
        if self._raise_event:
            try:
                if ctypes.windll.kernel32.WaitForSingleObject(self._raise_event, 0) == 0:
                    self._startup_grace_until = time.time() + 5.0
            except Exception:
                pass

        mode = self.data.get("pin_mode", "desktop")
        flags = win32con.SWP_NOMOVE | win32con.SWP_NOSIZE | win32con.SWP_NOACTIVATE
        modal_hwnds = self._open_modal_hwnds()
        try:
            if mode == "topmost":
                if modal_hwnds:
                    for mh in modal_hwnds:
                        win32gui.SetWindowPos(mh, win32con.HWND_TOPMOST, 0, 0, 0, 0, flags)
                    win32gui.SetWindowPos(self._hwnd, modal_hwnds[-1], 0, 0, 0, 0, flags)
                else:
                    win32gui.SetWindowPos(self._hwnd, win32con.HWND_TOPMOST, 0, 0, 0, 0, flags)
            elif mode == "desktop":
                fg = win32gui.GetForegroundWindow()
                is_own = bool(fg and (fg == self._hwnd or win32gui.GetWindow(fg, win32con.GW_OWNER) == self._hwnd))
                if modal_hwnds:
                    # 설정/일정 모달이 열려 있을 때는 모달이 항상 캘린더 위에 오도록 배치
                    for mh in modal_hwnds:
                        win32gui.SetWindowPos(mh, win32con.HWND_TOPMOST, 0, 0, 0, 0, flags)
                    win32gui.SetWindowPos(self._hwnd, modal_hwnds[-1], 0, 0, 0, 0, flags)
                elif time.time() < self._startup_grace_until or is_own:
                    # 실행 직후 5초간 & 위젯 조작 중에는 탐색기 위에도 확실히 보이도록 최상위 유지
                    ex = win32gui.GetWindowLong(self._hwnd, win32con.GWL_EXSTYLE)
                    if not (ex & win32con.WS_EX_TOPMOST):
                        win32gui.SetWindowPos(self._hwnd, win32con.HWND_TOPMOST, 0, 0, 0, 0, flags)
                else:
                    lowest = self._find_lowest_normal_window()
                    if lowest:
                        ex = win32gui.GetWindowLong(self._hwnd, win32con.GWL_EXSTYLE)
                        cur = win32gui.GetWindow(lowest, win32con.GW_HWNDNEXT)
                        while cur and cur != self._hwnd and win32gui.GetWindowText(cur) in ("Desktop Calendar", "Study Status Widget"):
                            cur = win32gui.GetWindow(cur, win32con.GW_HWNDNEXT)
                        if (ex & win32con.WS_EX_TOPMOST) or cur != self._hwnd:
                            win32gui.SetWindowPos(self._hwnd, win32con.HWND_NOTOPMOST, 0, 0, 0, 0, flags)
                            win32gui.SetWindowPos(self._hwnd, lowest, 0, 0, 0, 0, flags)
                    else:
                        # 모든 일반 창이 최소화된 상태(Win+D 등)
                        ex = win32gui.GetWindowLong(self._hwnd, win32con.GWL_EXSTYLE)
                        if not (ex & win32con.WS_EX_TOPMOST):
                            win32gui.SetWindowPos(self._hwnd, win32con.HWND_TOPMOST, 0, 0, 0, 0, flags)
            else:
                win32gui.SetWindowPos(self._hwnd, win32con.HWND_NOTOPMOST, 0, 0, 0, 0, flags)
        except Exception:
            pass

    def _enforce_pin_loop(self) -> None:
        try:
            if not self.root.winfo_exists():
                return
        except tk.TclError:
            return
        self._apply_pin_mode()
        self.root.after(600, self._enforce_pin_loop)

    # --------------------------------------------------------------------------
    # UI 구성
    # --------------------------------------------------------------------------
    def _build_ui(self) -> None:
        self.header = tk.Frame(self.root, bg=BG_OUTER, height=self.S(42))
        self.header.pack(fill="x", padx=self.S(10), pady=(self.S(8), self.S(4)))
        self.header.pack_propagate(False)

        self.month_lbl = tk.Label(
            self.header, text="", font=(FONT_NAME, 14, "bold"),
            bg=BG_OUTER, fg=TEXT_MAIN, cursor="fleur",
        )
        self.month_lbl.pack(side="left", padx=(self.S(4), self.S(10)))

        self.prev_btn = self._make_icon_btn(self.header, "∧", self.prev_month, size=11)
        self.prev_btn.pack(side="left", padx=self.S(2))
        self.next_btn = self._make_icon_btn(self.header, "∨", self.next_month, size=11)
        self.next_btn.pack(side="left", padx=self.S(2))

        self.today_btn = tk.Label(
            self.header, text="오늘", font=(FONT_NAME, 8, "bold"),
            bg=BG_OUTER, fg=TEXT_MAIN, padx=self.S(8), pady=self.S(2),
            highlightbackground="#52525B", highlightthickness=1, cursor="hand2",
        )
        self.today_btn.pack(side="left", padx=(self.S(8), 0))
        self.today_btn.bind("<Button-1>", lambda e: self.go_today())
        self.today_btn.bind("<Enter>", lambda e: self.today_btn.config(bg=BG_BTN))
        self.today_btn.bind("<Leave>", lambda e: self.today_btn.config(bg=BG_OUTER))

        # 탭: 일정 달력 / 공부시간 달력
        self.tab = "events"
        self.tab_btns = {}
        for key, text in (("events", "일정"), ("time", "시간")):
            b = tk.Label(self.header, text=text, font=(FONT_NAME, 8, "bold"), padx=self.S(8), pady=self.S(2), cursor="hand2")
            b.pack(side="left", padx=(self.S(8) if key == "events" else 0, 0))
            b.bind("<Button-1>", lambda e, k=key: self.set_tab(k))
            self.tab_btns[key] = b
        self._paint_tabs()

        # 우측 아이콘 그룹: + (흰 원형), », ⚙, 🔍, 동기화 상태점
        self.add_fab = tk.Canvas(
            self.header, width=self.S(24), height=self.S(24),
            bg=BG_OUTER, highlightthickness=0, cursor="hand2",
        )
        self.add_fab.pack(side="right", padx=(self.S(6), self.S(2)))
        r = self.S(24)
        self.add_fab.create_oval(1, 1, r - 2, r - 2, fill=TEXT_MAIN, outline="")
        self.add_fab.create_text(r // 2, r // 2 - 1, text="+", font=(FONT_NAME, 13, "bold"), fill=BG_OUTER)
        self.add_fab.bind("<Button-1>", lambda e: self.open_event_dialog(None, self.selected_date))

        self.agenda_btn = self._make_icon_btn(self.header, "»", self.toggle_agenda, size=12)
        self.agenda_btn.pack(side="right", padx=self.S(3))

        self.settings_btn = self._make_icon_btn(self.header, "⚙", self.open_settings_dialog, size=11)
        self.settings_btn.pack(side="right", padx=self.S(3))

        self.search_btn = self._make_icon_btn(self.header, "🔍", self.open_search_dialog, size=10)
        self.search_btn.pack(side="right", padx=self.S(3))

        self.sync_dot = tk.Label(
            self.header, text="●", font=(FONT_NAME, 9),
            bg=BG_OUTER, fg=TEXT_MUTED, cursor="hand2",
        )
        self.sync_dot.pack(side="right", padx=(self.S(4), self.S(4)))
        self.sync_dot.bind("<Button-1>", lambda e: self.sync_current_month(manual=True))
        self._refresh_sync_indicator()

        # 헤더 드래그 바인딩
        for w in (self.header, self.month_lbl):
            w.bind("<ButtonPress-1>", self._start_drag)
            w.bind("<B1-Motion>", self._on_drag)
            w.bind("<ButtonRelease-1>", self._end_drag)

        # 하단 통합 스터디 타이머 도킹 바 (단일 창이므로 Z-order 깜빡임 없음)
        self._build_study_dock()

        # 메인 본문 (캔버스 + 선택적 일일 일정 서랍)
        self.body = tk.Frame(self.root, bg=BG_OUTER)
        self.body.pack(fill="both", expand=True, padx=self.S(10), pady=(0, self.S(6)))

        self.canvas = tk.Canvas(self.body, bg=BG_OUTER, highlightthickness=0)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda e: self.render_calendar())
        self.canvas.bind("<ButtonPress-1>", self._on_canvas_press)
        self.canvas.bind("<B1-Motion>", self._on_canvas_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_canvas_release)
        self.canvas.bind("<Double-Button-1>", self._on_canvas_double_click)
        self.canvas.bind("<Button-3>", self._on_canvas_right_click)
        self.canvas.bind("<MouseWheel>", self._on_mouse_wheel)
        self.canvas.bind("<Motion>", self._on_canvas_motion)

        self.agenda_panel = tk.Frame(
            self.body, bg=BG_PANEL, width=self.S(185),
            highlightbackground=GRID_BORDER, highlightthickness=1,
        )

    def _paint_tabs(self) -> None:
        for key, b in self.tab_btns.items():
            on = key == self.tab
            b.config(bg=TEXT_MAIN if on else BG_BTN, fg=BG_OUTER if on else TEXT_SUB)

    def set_tab(self, tab: str) -> None:
        self.tab = tab
        self._paint_tabs()
        self.render_calendar()

    def _make_icon_btn(self, parent, text: str, cmd, size: int = 11) -> tk.Label:
        lbl = tk.Label(
            parent, text=text, font=(FONT_NAME, size),
            bg=BG_OUTER, fg=TEXT_SUB, padx=self.S(4), pady=self.S(1), cursor="hand2",
        )
        lbl.bind("<Button-1>", lambda e: cmd())
        lbl.bind("<Enter>", lambda e: lbl.config(fg=TEXT_MAIN))
        lbl.bind("<Leave>", lambda e: lbl.config(fg=TEXT_SUB))
        return lbl

    # --------------------------------------------------------------------------
    # 하단 통합 스터디 타이머 도킹 바
    # --------------------------------------------------------------------------
    def _build_study_dock(self) -> None:
        self.study_dock = tk.Frame(
            self.root, bg="#111113", height=self.S(124),
            highlightbackground=GRID_BORDER, highlightthickness=1,
        )
        self.study_dock.pack(side="bottom", fill="x", padx=self.S(10), pady=(0, self.S(10)))
        self.study_dock.pack_propagate(False)
        if sw is None or st is None:
            return

        self.sw_emblem_cv = tk.Canvas(
            self.study_dock, width=self.S(86), height=self.S(116),
            bg="#141416", highlightthickness=0, cursor="fleur",
        )
        self.sw_emblem_cv.pack(side="left", fill="y", padx=(self.S(4), self.S(8)), pady=self.S(4))

        right = tk.Frame(self.study_dock, bg="#111113")
        right.pack(side="left", fill="both", expand=True, padx=(0, self.S(10)), pady=self.S(8))

        top_r = tk.Frame(right, bg="#111113")
        top_r.pack(fill="x")
        self.sw_tier_lbl = tk.Label(top_r, text="Rookie IV", font=(FONT_NAME, 10, "bold"), bg="#111113", fg=TEXT_MAIN, cursor="fleur")
        self.sw_tier_lbl.pack(side="left")
        self.sw_rp_lbl = tk.Label(top_r, text="0 RP", font=("Consolas", 9), bg="#111113", fg=TEXT_SUB, cursor="fleur")
        self.sw_rp_lbl.pack(side="left", padx=(self.S(8), 0))

        self.sw_bar_bg = tk.Canvas(right, height=self.S(4), bg=BG_BTN, highlightthickness=0)
        self.sw_bar_bg.pack(fill="x", pady=(self.S(3), self.S(4)))

        mid_r = tk.Frame(right, bg="#111113")
        mid_r.pack(fill="x", pady=(0, self.S(6)))
        self.sw_timer_lbl = tk.Label(mid_r, text="00:00:00", font=("Consolas", 19, "bold"), bg="#111113", fg=TEXT_MAIN, cursor="fleur")
        self.sw_timer_lbl.pack(side="left")
        self.sw_sub_lbl = tk.Label(mid_r, text="", font=(FONT_NAME, 8, "bold"), bg="#111113", fg=TEXT_SUB, anchor="e", cursor="fleur")
        self.sw_sub_lbl.pack(side="right", pady=(self.S(4), 0))

        btn_r = tk.Frame(right, bg="#111113")
        btn_r.pack(fill="x", side="bottom")
        self.sw_toggle_btn = tk.Button(
            btn_r, text="▶ 시작", font=(FONT_NAME, 9, "bold"),
            bg=TEXT_MAIN, fg=BG_OUTER, activebackground="#D4D4D8", activeforeground=BG_OUTER,
            relief="flat", pady=self.S(3), cursor="hand2", command=self._on_study_toggle,
        )
        self.sw_toggle_btn.pack(side="left", fill="x", expand=True, padx=(0, self.S(6)))
        self.sw_open_btn = tk.Button(
            btn_r, text="본체 열기", font=(FONT_NAME, 9, "bold"),
            bg=BG_BTN, fg=TEXT_MAIN, activebackground=BG_BTN_HOVER, activeforeground=TEXT_MAIN,
            relief="flat", padx=self.S(12), pady=self.S(3), cursor="hand2", command=self._on_study_open,
        )
        self.sw_open_btn.pack(side="right")

        for w in (self.study_dock, self.sw_emblem_cv, top_r, self.sw_tier_lbl, self.sw_rp_lbl, mid_r, self.sw_timer_lbl, self.sw_sub_lbl):
            w.bind("<ButtonPress-1>", self._start_drag)
            w.bind("<B1-Motion>", self._on_drag)
            w.bind("<ButtonRelease-1>", self._end_drag)

    def _study_tick_loop(self) -> None:
        try:
            if not self.root.winfo_exists():
                return
        except tk.TclError:
            return
        self._refresh_study_dock()
        self.root.after(1000, self._study_tick_loop)

    def _refresh_study_dock(self) -> None:
        if sw is None or st is None or not hasattr(self, "sw_emblem_cv"):
            return
        snap = sw.compute_tracker_snapshot(
            data_file=self._study_data_file,
            tracker_alive=bool(sw.is_tracker_running()),
        )
        rk, acc, running = snap["rk"], snap["rk"]["accent_color"], snap["is_running"]
        key = (rk["full_name"], rk["base_color"], acc, snap["rank_label"])
        if self._study_last_emblem_key != key:
            self._study_last_emblem_key = key
            c = self.sw_emblem_cv
            c.delete("all")
            w, h = self.S(86), self.S(116)
            cx, cy = w * 0.5, h * 0.42
            for i in range(5, 0, -1):
                r = self.S(10 + i * 6)
                c.create_oval(cx - r, cy - r, cx + r, cy + r, fill=st._mix("#141416", rk["dark_color"], (6 - i) / 6.0), outline="")
            st.StudyTrackerApp._draw_codm_rank_emblem(self, c, cx, cy, rk, 0.44 * self.dpi_scale)
            py = h - self.S(14)
            c.create_rectangle(self.S(8), py - self.S(8), w - self.S(8), py + self.S(8), fill=BG_OUTER, outline=st._mix(GRID_BORDER, acc, 0.35), width=1)
            c.create_text(cx, py, text=snap["rank_label"], font=(FONT_NAME, 8, "bold"), fill=acc)

        self.sw_tier_lbl.config(text=rk["full_name"], fg=acc)
        self.sw_rp_lbl.config(text=f"{snap['rp']:,} RP")

        self.sw_bar_bg.delete("all")
        bw, bh = max(self.S(180), self.sw_bar_bg.winfo_width()), self.S(4)
        ratio = min(1.0, max(0.0, snap["cur_in"] / float(snap["step_span"])))
        if ratio > 0:
            self.sw_bar_bg.create_rectangle(0, 0, int(bw * ratio), bh, fill=acc, outline="")

        green_run = "#22C55E"
        self.sw_timer_lbl.config(text=st.format_hms(snap["today_sec"]), fg=green_run if running else TEXT_MAIN)
        if time.time() < self._study_hint_until and self._study_hint_text:
            self.sw_sub_lbl.config(text=self._study_hint_text, fg="#F59E0B")
        elif snap["battle"]:
            b, my_min = snap["battle"], snap["today_sec"] // 60
            gap = my_min - int(b.get("rv_min", 0))
            if my_min >= int(b.get("target_min", 10**9)):
                self.sw_sub_lbl.config(text="⚔ 승리! 본체에서 수령", fg=green_run)
            else:
                sign = "+" if gap >= 0 else "-"
                self.sw_sub_lbl.config(text=f"⚔ {b.get('rival', '상대')} {sign}{st.format_mins_hm(abs(gap))}", fg=green_run if gap >= 0 else "#F87171")
        else:
            self.sw_sub_lbl.config(text="", fg=TEXT_SUB)

        if running:
            self.sw_toggle_btn.config(text="⏸ 정지", bg="#27272A", fg=green_run, activebackground="#3F3F46", activeforeground=green_run)
        else:
            self.sw_toggle_btn.config(text="▶ 시작", bg=TEXT_MAIN, fg=BG_OUTER, activebackground="#D4D4D8", activeforeground=BG_OUTER)

        cur_min = snap["today_sec"] // 60
        if self._study_last_cal_min is not None and self._study_last_cal_min != cur_min:
            self.render_calendar()
            if self.agenda_open and self.selected_date == datetime.date.today().isoformat():
                self._refresh_agenda_panel()
        self._study_last_cal_min = cur_min

    def _read_study_records(self) -> dict[str, int]:
        """study_data.json에서 날짜별 순공 초를 읽기 전용으로 조회."""
        out: dict[str, int] = {}
        if not self._study_data_file or not os.path.exists(self._study_data_file):
            return out
        try:
            with open(self._study_data_file, "r", encoding="utf-8") as f:
                raw = json.load(f)
        except Exception:
            return out
        if not isinstance(raw, dict):
            return out
        recs = raw.get("records")
        if isinstance(recs, dict):
            for ds, val in recs.items():
                sec = val.get("seconds", 0) if isinstance(val, dict) else val
                try:
                    sec_i = int(sec)
                except (TypeError, ValueError):
                    continue
                if sec_i > 0:
                    out[str(ds)] = sec_i
        if sw is not None:
            try:
                today_str = datetime.date.today().isoformat()
                snap = sw.compute_tracker_snapshot(
                    data_file=self._study_data_file,
                    tracker_alive=bool(sw.is_tracker_running()) if not self.headless else False,
                )
                if snap.get("today_sec", 0) > out.get(today_str, 0):
                    out[today_str] = int(snap["today_sec"])
            except Exception:
                pass
        return out

    def _on_study_toggle(self) -> None:
        if sw is None:
            return
        if sw.is_tracker_running() and sys.platform == "win32":
            evt = ctypes.windll.kernel32.OpenEventW(0x0002, False, "AntigravityStudyTrackerToggleEvent")
            if evt:
                ctypes.windll.kernel32.SetEvent(evt)
                ctypes.windll.kernel32.CloseHandle(evt)
                self._study_hint_text = "전환 중..."
                self._study_hint_until = time.time() + 1.5
                self._refresh_study_dock()
                self.root.after(280, self._refresh_study_dock)
                return
        if os.path.exists(sw.TRACKER_SCRIPT):
            import subprocess
            subprocess.Popen([sw._pythonw_executable(), sw.TRACKER_SCRIPT, "--minimized", "--autostart"], cwd=sw.ROOT_DIR)
            self._study_hint_text = "본체 시작 중..."
            self._study_hint_until = time.time() + 2.5
            self._refresh_study_dock()
            self.root.after(600, self._refresh_study_dock)

    def _on_study_open(self) -> None:
        if sw is None:
            return
        if sw.is_tracker_running() and sys.platform == "win32":
            k32, u32 = ctypes.windll.kernel32, ctypes.windll.user32
            evt = k32.OpenEventW(0x0002, False, "AntigravityStudyTrackerRaiseEvent")
            if evt:
                k32.SetEvent(evt)
                k32.CloseHandle(evt)
            hwnd = u32.FindWindowW(None, "Study Tracker")
            if hwnd:
                try:
                    u32.ShowWindow(hwnd, 9)
                    u32.SetForegroundWindow(hwnd)
                except Exception:
                    pass
            return
        if os.path.exists(sw.TRACKER_SCRIPT):
            import subprocess
            subprocess.Popen([sw._pythonw_executable(), sw.TRACKER_SCRIPT], cwd=sw.ROOT_DIR)

    # --------------------------------------------------------------------------
    # 드래그 / 리사이즈 / 우클릭 메뉴
    # --------------------------------------------------------------------------
    def _start_drag(self, event) -> None:
        if self.data.get("locked"):
            return
        self._drag_origin = (event.x_root - self.root.winfo_x(), event.y_root - self.root.winfo_y())

    def _on_drag(self, event) -> None:
        if not self._drag_origin or self.data.get("locked"):
            return
        nx = event.x_root - self._drag_origin[0]
        ny = event.y_root - self._drag_origin[1]
        self.root.geometry(f"+{nx}+{ny}")

    def _end_drag(self, _event) -> None:
        if self._drag_origin:
            self._drag_origin = None
            self.save_geometry()

    def save_geometry(self) -> None:
        self.root.update_idletasks()
        w = max(self.S(360), self.root.winfo_width())
        h = max(self.S(300), self.root.winfo_height())
        x = self.root.winfo_x()
        y = self.root.winfo_y()
        self.data["geometry"] = f"{w}x{h}+{x}+{y}"
        self.save_data()

    def _on_canvas_press(self, event) -> None:
        if self._grip_box and not self.data.get("locked"):
            gx1, gy1, gx2, gy2 = self._grip_box
            if gx1 <= event.x <= gx2 and gy1 <= event.y <= gy2:
                self._resize_origin = (event.x_root, event.y_root, self.root.winfo_width(), self.root.winfo_height())
                return

        for x1, y1, x2, y2, ev in reversed(self._pill_hits):
            if x1 <= event.x <= x2 and y1 <= event.y <= y2:
                self.open_event_dialog(ev)
                return

        for x1, y1, x2, y2, d_str in reversed(self._more_hits):
            if x1 <= event.x <= x2 and y1 <= event.y <= y2:
                self.selected_date = d_str
                if not self.agenda_open:
                    self.toggle_agenda()
                else:
                    self.render_calendar()
                    self._refresh_agenda_panel()
                return

        for x1, y1, x2, y2, d_str in self._cell_hits:
            if x1 <= event.x <= x2 and y1 <= event.y <= y2:
                self.selected_date = d_str
                self.render_calendar()
                if self.agenda_open:
                    self._refresh_agenda_panel()
                return

    def _on_canvas_drag(self, event) -> None:
        if not self._resize_origin or self.data.get("locked"):
            return
        sx, sy, sw, sh = self._resize_origin
        nw = max(self.S(380), sw + (event.x_root - sx))
        nh = max(self.S(320), sh + (event.y_root - sy))
        self.root.geometry(f"{nw}x{nh}+{self.root.winfo_x()}+{self.root.winfo_y()}")

    def _on_canvas_release(self, _event) -> None:
        if self._resize_origin:
            self._resize_origin = None
            self.save_geometry()

    def _on_canvas_motion(self, event) -> None:
        if self._grip_box and not self.data.get("locked"):
            gx1, gy1, gx2, gy2 = self._grip_box
            if gx1 <= event.x <= gx2 and gy1 <= event.y <= gy2:
                self.canvas.config(cursor="size_nw_se")
                return
        for x1, y1, x2, y2, _ in self._pill_hits:
            if x1 <= event.x <= x2 and y1 <= event.y <= y2:
                self.canvas.config(cursor="hand2")
                return
        self.canvas.config(cursor="")

    def _on_canvas_double_click(self, event) -> None:
        if self.tab == "time":
            return  # 시간 탭에서는 일정 추가 안 함
        for x1, y1, x2, y2, _ in self._pill_hits:
            if x1 <= event.x <= x2 and y1 <= event.y <= y2:
                return
        for x1, y1, x2, y2, d_str in self._cell_hits:
            if x1 <= event.x <= x2 and y1 <= event.y <= y2:
                self.selected_date = d_str
                self.open_event_dialog(None, d_str)
                return

    def _on_canvas_right_click(self, event) -> None:
        clicked_date = self.selected_date
        for x1, y1, x2, y2, d_str in self._cell_hits:
            if x1 <= event.x <= x2 and y1 <= event.y <= y2:
                clicked_date = d_str
                break
        menu = tk.Menu(self.root, tearoff=0, bg=BG_PANEL, fg=TEXT_MAIN, activebackground=SEL_BORDER)
        menu.add_command(label=f"+ {clicked_date} 새 일정", command=lambda: self.open_event_dialog(None, clicked_date))
        menu.add_command(label="오늘로 이동", command=self.go_today)
        menu.add_command(label="구글 캘린더 동기화", command=lambda: self.sync_current_month(manual=True))
        menu.add_separator()
        lock_lbl = "위치/크기 잠금 해제" if self.data.get("locked") else "위치/크기 잠금"
        menu.add_command(label=lock_lbl, command=self._toggle_lock)
        menu.add_command(label="설정", command=self.open_settings_dialog)
        menu.add_separator()
        menu.add_command(label="위젯 종료", command=self.on_close)
        menu.tk_popup(event.x_root, event.y_root)

    def _on_mouse_wheel(self, event) -> None:
        if event.delta > 0:
            self.prev_month()
        else:
            self.next_month()

    def _toggle_lock(self) -> None:
        self.data["locked"] = not self.data.get("locked", False)
        self.save_data()
        self.render_calendar()

    # --------------------------------------------------------------------------
    # 월 이동 & 데이터 조합
    # --------------------------------------------------------------------------
    def prev_month(self) -> None:
        if self.view_month == 1:
            self.view_year -= 1
            self.view_month = 12
        else:
            self.view_month -= 1
        self.render_calendar()
        if self.client.is_connected:
            self.sync_current_month()

    def next_month(self) -> None:
        if self.view_month == 12:
            self.view_year += 1
            self.view_month = 1
        else:
            self.view_month += 1
        self.render_calendar()
        if self.client.is_connected:
            self.sync_current_month()

    def go_today(self) -> None:
        today = datetime.date.today()
        self.view_year = today.year
        self.view_month = today.month
        self.selected_date = today.isoformat()
        self.render_calendar()
        if self.agenda_open:
            self._refresh_agenda_panel()
        if self.client.is_connected:
            self.sync_current_month()

    def _month_key(self, year: int | None = None, month: int | None = None) -> str:
        return f"{year or self.view_year:04d}-{month or self.view_month:02d}"

    def get_visible_events(self) -> list[dict]:
        """로컬 일정 + 캐시된 Google 일정을 ID 기준으로 중복 제거하여 반환."""
        merged: dict[str, dict] = {}
        for ev in self.data.get("local_events", []):
            merged[f"local:{ev['id']}"] = ev
        g_cache = self.data.get("google_cache", {})
        for ev in g_cache.get(self._month_key(), []):
            merged[f"g:{ev.get('calendar_id','')}:{ev['id']}"] = ev
        return list(merged.values())

    def get_all_cached_events(self) -> list[dict]:
        merged: dict[str, dict] = {}
        for ev in self.data.get("local_events", []):
            merged[f"local:{ev['id']}"] = ev
        for items in self.data.get("google_cache", {}).values():
            for ev in items:
                merged[f"g:{ev.get('calendar_id','')}:{ev['id']}"] = ev
        return list(merged.values())

    def save_data(self) -> None:
        _atomic_write_json(DATA_FILE, self.data)

    # --------------------------------------------------------------------------
    # 월간 그리드 캔버스 렌더링
    # --------------------------------------------------------------------------
    @staticmethod
    def _draw_rounded_rect(canvas: tk.Canvas, x1: float, y1: float, x2: float, y2: float, r: float, **kwargs):
        r = max(0.0, min(r, (x2 - x1) / 2.0, (y2 - y1) / 2.0))
        pts = [
            x1 + r, y1, x1 + r, y1,
            x2 - r, y1, x2 - r, y1,
            x2, y1,
            x2, y1 + r, x2, y1 + r,
            x2, y2 - r, x2, y2 - r,
            x2, y2,
            x2 - r, y2, x2 - r, y2,
            x1 + r, y2, x1 + r, y2,
            x1, y2,
            x1, y2 - r, x1, y2 - r,
            x1, y1 + r, x1, y1 + r,
            x1, y1,
        ]
        return canvas.create_polygon(pts, smooth=True, **kwargs)

    @staticmethod
    def _truncate_text(text: str, max_px: float, approx_char_px: float) -> str:
        if max_px <= approx_char_px:
            return ""
        # 한글/영문 혼합 폭 보정
        est = 0.0
        out = []
        for ch in text:
            w = approx_char_px * (1.35 if ord(ch) > 127 else 0.78)
            if est + w > max_px:
                if out:
                    out[-1] = "…"
                break
            out.append(ch)
            est += w
        return "".join(out)

    def render_calendar(self) -> None:
        self.month_lbl.config(text=f"{self.view_year}년 {self.view_month}월")
        c = self.canvas
        c.delete("all")
        self._pill_hits.clear()
        self._more_hits.clear()
        self._cell_hits.clear()

        cw = max(c.winfo_width(), self.S(340))
        ch = max(c.winfo_height(), self.S(260))

        pad = 2
        x0, y0, x1, y1 = pad, pad, cw - pad, ch - pad
        dow_h = self.S(24)

        weeks = build_month_grid(self.view_year, self.view_month)
        nrows = len(weeks)
        col_w = (x1 - x0) / 7.0
        row_h = (y1 - (y0 + dow_h)) / nrows

        today_str = datetime.date.today().isoformat()
        time_tab = self.tab == "time"
        events = [] if time_tab else self.get_visible_events()
        study_records = self._read_study_records() if time_tab else {}
        if time_tab:
            prefix = f"{self.view_year}-{self.view_month:02d}-"
            total = sum(v for k, v in study_records.items() if k.startswith(prefix))
            self.month_lbl.config(text=f"{self.view_month}월 · {total // 3600}h {total % 3600 // 60:02d}m")

        # 외곽 둥근 테두리 배경
        self._draw_rounded_rect(c, x0, y0, x1, y1, self.S(8), fill=BG_CELL, outline=GRID_BORDER, width=1)

        # 요일 헤더
        dow_names = ["일", "월", "화", "수", "목", "금", "토"]
        for col, name in enumerate(dow_names):
            cx = x0 + (col + 0.5) * col_w
            cy = y0 + dow_h * 0.5
            fg = SUN_COL if col == 0 else (SAT_COL if col == 6 else TEXT_MAIN)
            c.create_text(cx, cy, text=name, font=(FONT_NAME, 8, "bold"), fill=fg)
        c.create_line(x0, y0 + dow_h, x1, y0 + dow_h, fill=GRID_LINE, width=1)

        date_hdr_h = self.S(24)
        pill_h = self.S(17)
        pill_gap = self.S(3)
        pill_step = pill_h + pill_gap
        max_lanes = max(1, int((row_h - date_hdr_h - self.S(6)) // pill_step))

        for r_idx, week in enumerate(weeks):
            ry0 = y0 + dow_h + r_idx * row_h
            ry1 = ry0 + row_h
            placed_bars, by_date = layout_week_events(week, events)

            for col, d_obj in enumerate(week):
                cx0 = x0 + col * col_w
                cx1 = cx0 + col_w
                d_str = d_obj.isoformat()
                in_month = (d_obj.month == self.view_month)

                # 다른 달 셀 살짝 밝은 톤
                if not in_month:
                    c.create_rectangle(cx0 + 1, ry0 + 1, cx1 - 1, ry1 - 1, fill=BG_CELL_OTHER, outline="")

                self._cell_hits.append((cx0, ry0, cx1, ry1, d_str))

                # 시간 탭: 공부량이 많을수록 진한 초록
                study_sec = study_records.get(d_str, 0)
                if in_month and study_sec >= 60:
                    heat = ("#0F2A1F", "#14432F", "#1B5E40", "#23825A")[min(3, study_sec // (3 * 3600))]
                    c.create_rectangle(cx0 + 1, ry0 + 1, cx1 - 1, ry1 - 1, fill=heat, outline="")

                # 그리드 선
                if col > 0:
                    c.create_line(cx0, y0, cx0, y1, fill=GRID_LINE, width=1)
                if r_idx > 0:
                    c.create_line(x0, ry0, x1, ry0, fill=GRID_LINE, width=1)

                # 오늘 / 선택된 날짜 강조
                if d_str == today_str:
                    c.create_rectangle(cx0 + 1, ry0 + 1, cx1 - 1, ry1 - 1, outline=TODAY_BORDER, width=1.5)
                elif d_str == self.selected_date:
                    c.create_rectangle(cx0 + 1, ry0 + 1, cx1 - 1, ry1 - 1, outline=SEL_BORDER, width=1)

                # 날짜 숫자
                study_txt = format_study_short(study_sec)
                num_x = cx0 + col_w * 0.5
                num_y = ry0 + self.S(12)
                if d_str == today_str:
                    rad = self.S(9)
                    c.create_oval(num_x - rad, num_y - rad, num_x + rad, num_y + rad, fill="#FFFFFF", outline="")
                    num_col = BG_OUTER
                    num_font = (FONT_NAME, 8, "bold")
                else:
                    if not in_month:
                        num_col = OTHER_COL
                    elif col == 0:
                        num_col = SUN_COL
                    elif col == 6:
                        num_col = SAT_COL
                    else:
                        num_col = TEXT_MAIN
                    num_font = (FONT_NAME, 8)
                c.create_text(num_x, num_y, text=str(d_obj.day), font=num_font, fill=num_col)
                if study_txt:
                    c.create_text(
                        cx0 + col_w * 0.5, (ry0 + ry1) * 0.5 + self.S(6), text=study_txt,
                        font=("Consolas", 10 if col_w >= self.S(60) else 8, "bold"),
                        fill="#ECFDF5" if in_month else "#2A6F56",
                        tags=("study_time", f"study_{d_str}"),
                    )

            # 일정 칩(pill) 및 연속 다일 바 그리기
            overflow_counts = {col: 0 for col in range(7)}
            for bar in placed_bars:
                lane = bar["lane"]
                if lane >= max_lanes:
                    for col in range(bar["c_start"], bar["c_end"] + 1):
                        overflow_counts[col] += 1
                    continue
                ev = bar["event"]
                px0 = x0 + bar["c_start"] * col_w + self.S(3)
                px1 = x0 + (bar["c_end"] + 1) * col_w - self.S(3)
                py0 = ry0 + date_hdr_h + lane * pill_step
                py1 = py0 + pill_h
                self._draw_rounded_rect(c, px0, py0, px1, py1, self.S(4), fill=ev.get("color", DEFAULT_PILL_COLOR), outline="")

                label = format_pill_label(ev)
                shown = self._truncate_text(label, (px1 - px0) - self.S(8), self.S(7.2))
                if shown:
                    c.create_text(
                        (px0 + px1) * 0.5, (py0 + py1) * 0.5,
                        text=shown, font=(FONT_NAME, 8), fill="#FFFFFF",
                    )
                self._pill_hits.append((px0, py0, px1, py1, ev))

            # 넘친 일정(+N) 표시
            for col, extra in overflow_counts.items():
                if extra <= 0:
                    continue
                d_str = week[col].isoformat()
                mx0 = x0 + col * col_w + self.S(4)
                mx1 = x0 + (col + 1) * col_w - self.S(4)
                my0 = ry1 - self.S(14)
                my1 = ry1 - self.S(2)
                c.create_text(
                    (mx0 + mx1) * 0.5, (my0 + my1) * 0.5,
                    text=f"+{extra}개", font=(FONT_NAME, 7, "bold"), fill=TEXT_SUB,
                )
                self._more_hits.append((mx0, my0, mx1, my1, d_str))

        # 외곽 테두리 재마감
        self._draw_rounded_rect(c, x0, y0, x1, y1, self.S(8), fill="", outline=GRID_BORDER, width=1)

        # 우측 하단 리사이즈 그립
        if not self.data.get("locked"):
            gx1, gy1 = x1 - self.S(2), y1 - self.S(2)
            self._grip_box = (gx1 - self.S(12), gy1 - self.S(12), gx1, gy1)
            c.create_line(gx1 - self.S(8), gy1 - 2, gx1 - 2, gy1 - self.S(8), fill=TEXT_MUTED, width=1)
            c.create_line(gx1 - self.S(4), gy1 - 2, gx1 - 2, gy1 - self.S(4), fill=TEXT_MUTED, width=1)
        else:
            self._grip_box = None

    # --------------------------------------------------------------------------
    # 일일 일정 서랍(Agenda)
    # --------------------------------------------------------------------------
    def toggle_agenda(self) -> None:
        self.agenda_open = not self.agenda_open
        if self.agenda_open:
            self.agenda_panel.pack(side="right", fill="y", padx=(self.S(8), 0))
            self.agenda_panel.pack_propagate(False)
            self.agenda_btn.config(text="«", fg=TEXT_MAIN)
            self._refresh_agenda_panel()
        else:
            self.agenda_panel.pack_forget()
            self.agenda_btn.config(text="»", fg=TEXT_SUB)
        self.root.after(20, self.render_calendar)

    def _refresh_agenda_panel(self) -> None:
        for w in self.agenda_panel.winfo_children():
            w.destroy()

        hdr = tk.Frame(self.agenda_panel, bg=BG_PANEL)
        hdr.pack(fill="x", padx=self.S(10), pady=(self.S(10), self.S(6)))
        tk.Label(
            hdr, text=self.selected_date, font=(FONT_NAME, 10, "bold"),
            bg=BG_PANEL, fg=TEXT_MAIN,
        ).pack(side="left")
        add_btn = tk.Label(
            hdr, text="+ 추가", font=(FONT_NAME, 8, "bold"),
            bg=SEL_BORDER, fg="#FFFFFF", padx=self.S(6), pady=self.S(2), cursor="hand2",
        )
        add_btn.pack(side="right")
        add_btn.bind("<Button-1>", lambda e: self.open_event_dialog(None, self.selected_date))

        study_sec = self._read_study_records().get(self.selected_date, 0)
        study_txt = f"순공 {format_study_short(study_sec)}" if study_sec >= 60 else "순공 0m"
        self.agenda_study_lbl = tk.Label(
            self.agenda_panel, text=study_txt, font=(FONT_NAME, 8, "bold"),
            bg=BG_PANEL, fg="#34D399" if study_sec >= 60 else TEXT_MUTED, anchor="w",
        )
        self.agenda_study_lbl.pack(fill="x", padx=self.S(10), pady=(0, self.S(6)))

        day_events = [
            ev for ev in self.get_visible_events()
            if ev["start_date"] <= self.selected_date <= ev["end_date"]
        ]
        day_events.sort(key=lambda e: (0 if e.get("all_day") else 1, e.get("start_time") or "00:00", e.get("title") or ""))

        if not day_events:
            tk.Label(
                self.agenda_panel, text="일정이 없습니다.\n+ 추가 버튼으로 등록하세요.",
                font=(FONT_NAME, 8), bg=BG_PANEL, fg=TEXT_MUTED, justify="left",
            ).pack(anchor="w", padx=self.S(10), pady=self.S(10))
            return

        for ev in day_events:
            card = tk.Frame(self.agenda_panel, bg=BG_BTN, cursor="hand2")
            card.pack(fill="x", padx=self.S(8), pady=self.S(3))
            bar = tk.Frame(card, bg=ev.get("color", DEFAULT_PILL_COLOR), width=self.S(4))
            bar.pack(side="left", fill="y")
            info = tk.Frame(card, bg=BG_BTN)
            info.pack(side="left", fill="both", expand=True, padx=self.S(6), pady=self.S(5))
            t_txt = "종일" if ev.get("all_day") else f"{ev.get('start_time','')} ~ {ev.get('end_time','')}"
            if ev.get("calendar_id") == "local":
                t_txt += " · 로컬"
            elif not ev.get("writable", True):
                t_txt += " · 읽기전용"
            tk.Label(info, text=ev["title"], font=(FONT_NAME, 9, "bold"), bg=BG_BTN, fg=TEXT_MAIN, anchor="w").pack(fill="x")
            tk.Label(info, text=t_txt, font=(FONT_NAME, 7), bg=BG_BTN, fg=TEXT_SUB, anchor="w").pack(fill="x")
            for w in (card, info):
                w.bind("<Button-1>", lambda e, target=ev: self.open_event_dialog(target))

    # --------------------------------------------------------------------------
    # Google Calendar 동기화 & 백그라운드 CRUD
    # --------------------------------------------------------------------------
    def _refresh_sync_indicator(self) -> None:
        if not hasattr(self, "sync_dot"):
            return
        if self.sync_state == "syncing":
            col = "#F59E0B"
        elif self.sync_state == "error":
            col = "#EF4444"
        elif self.client.is_connected:
            col = "#10B981"
        else:
            col = TEXT_MUTED
        self.sync_dot.config(fg=col)

    def _safe_ui(self, fn, *args) -> None:
        try:
            if self.root.winfo_exists():
                self.root.after(0, lambda: fn(*args))
        except tk.TclError:
            pass

    def _auto_sync_loop(self) -> None:
        try:
            if not self.root.winfo_exists():
                return
        except tk.TclError:
            return
        if self.client.is_connected:
            self.sync_current_month()
        self.root.after(300_000, self._auto_sync_loop)

    def sync_current_month(self, manual: bool = False) -> None:
        if not self.client.is_connected:
            if manual:
                self.open_settings_dialog()
            return
        if self.sync_state == "syncing":
            return

        y, m = self.view_year, self.view_month
        m_key = self._month_key(y, m)
        weeks = build_month_grid(y, m)
        tz = datetime.datetime.now().astimezone().tzinfo
        start_dt = datetime.datetime(weeks[0][0].year, weeks[0][0].month, weeks[0][0].day, 0, 0, tzinfo=tz)
        end_d = weeks[-1][-1] + datetime.timedelta(days=1)
        end_dt = datetime.datetime(end_d.year, end_d.month, end_d.day, 0, 0, tzinfo=tz)

        self.sync_state = "syncing"
        self.sync_message = "동기화 중..."
        self._refresh_sync_indicator()

        def _worker():
            try:
                events = self.client.fetch_events_range(start_dt.isoformat(), end_dt.isoformat())
                self._safe_ui(self._on_sync_success, m_key, events)
            except Exception as exc:
                self._safe_ui(self._on_sync_error, str(exc), manual)

        threading.Thread(target=_worker, daemon=True).start()

    def _on_sync_success(self, m_key: str, events: list[dict]) -> None:
        self.data.setdefault("google_cache", {})[m_key] = events
        self.save_data()
        self.sync_state = "ok"
        self.sync_message = f"동기화 완료 ({len(events)}건)"
        self._refresh_sync_indicator()
        if m_key == self._month_key():
            self.render_calendar()
            if self.agenda_open:
                self._refresh_agenda_panel()

    def _on_sync_error(self, msg: str, manual: bool) -> None:
        self.sync_state = "error"
        self.sync_message = msg
        self._refresh_sync_indicator()
        if manual:
            messagebox.showerror("Google Calendar 동기화 오류", msg, parent=self.root)
            if not self.client.is_connected:
                self.open_settings_dialog()

    # --------------------------------------------------------------------------
    # 일정 추가/수정/삭제 (로컬 + Google 연동)
    # --------------------------------------------------------------------------
    def save_event(self, ev: dict, is_new: bool) -> None:
        """일정을 저장. Google 연결 시 Google API에 반영하고 미연결 시 로컬 저장."""
        if is_new:
            if self.client.is_connected:
                self._run_google_write("create", ev)
            else:
                ev = {**ev, "id": uuid.uuid4().hex, "calendar_id": "local", "writable": True}
                self.data.setdefault("local_events", []).append(ev)
                self.save_data()
                self.render_calendar()
                if self.agenda_open:
                    self._refresh_agenda_panel()
            return

        if ev.get("calendar_id") == "local":
            local_list = self.data.setdefault("local_events", [])
            for idx, item in enumerate(local_list):
                if item["id"] == ev["id"]:
                    local_list[idx] = ev
                    break
            self.save_data()
            self.render_calendar()
            if self.agenda_open:
                self._refresh_agenda_panel()
        else:
            self._run_google_write("update", ev)

    def delete_event(self, ev: dict) -> None:
        if ev.get("calendar_id") == "local":
            self.data["local_events"] = [e for e in self.data.get("local_events", []) if e["id"] != ev["id"]]
            self.save_data()
            self.render_calendar()
            if self.agenda_open:
                self._refresh_agenda_panel()
        else:
            self._run_google_write("delete", ev)

    def _run_google_write(self, action: str, ev: dict) -> None:
        self.sync_state = "syncing"
        self._refresh_sync_indicator()

        def _worker():
            try:
                if action == "create":
                    self.client.create_event(ev, "primary")
                elif action == "update":
                    self.client.update_event(ev)
                elif action == "delete":
                    self.client.delete_event(ev["calendar_id"], ev["id"])
                self._safe_ui(self._after_google_write)
            except Exception as exc:
                self._safe_ui(self._on_sync_error, str(exc), True)

        threading.Thread(target=_worker, daemon=True).start()

    def _after_google_write(self) -> None:
        self.sync_state = "idle"
        self.sync_current_month()

    # --------------------------------------------------------------------------
    # 모달 다이얼로그: 일정 편집 / 검색 / 설정
    # --------------------------------------------------------------------------
    def _center_modal(self, win: tk.Toplevel, w: int, h: int) -> None:
        win.configure(bg=BG_PANEL)
        win.transient(self.root)
        win.grab_set()
        if not self.headless:
            try:
                win.attributes("-topmost", True)
            except tk.TclError:
                pass
        if os.path.exists(ICON_FILE):
            try:
                win.iconbitmap(ICON_FILE)
            except Exception:
                pass
        rx = self.root.winfo_rootx() + max(0, (self.root.winfo_width() - w) // 2)
        ry = self.root.winfo_rooty() + max(0, (self.root.winfo_height() - h) // 2)
        win.geometry(f"{w}x{h}+{max(20, rx)}+{max(20, ry)}")
        if not self.headless:
            win.lift()

    def open_event_dialog(self, ev: dict | None = None, default_date: str | None = None) -> None:
        is_new = ev is None
        writable = True if is_new else bool(ev.get("writable", True))
        d_def = default_date or self.selected_date

        win = tk.Toplevel(self.root)
        win.title("새 일정" if is_new else ("일정 수정" if writable else "일정 상세 (읽기 전용)"))
        self._center_modal(win, self.S(360), self.S(390))

        frm = tk.Frame(win, bg=BG_PANEL)
        frm.pack(fill="both", expand=True, padx=self.S(16), pady=self.S(14))

        tk.Label(frm, text="제목", font=(FONT_NAME, 9, "bold"), bg=BG_PANEL, fg=TEXT_SUB).pack(anchor="w")
        title_var = tk.StringVar(value="" if is_new else ev["title"])
        title_ent = tk.Entry(
            frm, textvariable=title_var, font=(FONT_NAME, 10),
            bg=BG_OUTER, fg=TEXT_MAIN, insertbackground=TEXT_MAIN, relief="flat",
        )
        title_ent.pack(fill="x", ipady=self.S(5), pady=(self.S(3), self.S(10)))
        if writable:
            title_ent.focus_set()

        all_day_var = tk.BooleanVar(value=True if is_new else bool(ev.get("all_day", True)))
        all_day_chk = tk.Checkbutton(
            frm, text="종일 일정", variable=all_day_var,
            font=(FONT_NAME, 9), bg=BG_PANEL, fg=TEXT_MAIN, selectcolor=BG_OUTER,
            activebackground=BG_PANEL, activeforeground=TEXT_MAIN,
        )
        all_day_chk.pack(anchor="w", pady=(0, self.S(8)))

        row_d = tk.Frame(frm, bg=BG_PANEL)
        row_d.pack(fill="x", pady=(0, self.S(8)))
        tk.Label(row_d, text="시작일", font=(FONT_NAME, 8), bg=BG_PANEL, fg=TEXT_SUB).grid(row=0, column=0, sticky="w")
        tk.Label(row_d, text="종료일", font=(FONT_NAME, 8), bg=BG_PANEL, fg=TEXT_SUB).grid(row=0, column=1, sticky="w", padx=(self.S(8), 0))
        s_date_var = tk.StringVar(value=d_def if is_new else ev["start_date"])
        e_date_var = tk.StringVar(value=d_def if is_new else ev["end_date"])
        tk.Entry(row_d, textvariable=s_date_var, font=("Consolas", 9), bg=BG_OUTER, fg=TEXT_MAIN, insertbackground=TEXT_MAIN, relief="flat", width=14).grid(row=1, column=0, ipady=self.S(4), sticky="we")
        tk.Entry(row_d, textvariable=e_date_var, font=("Consolas", 9), bg=BG_OUTER, fg=TEXT_MAIN, insertbackground=TEXT_MAIN, relief="flat", width=14).grid(row=1, column=1, ipady=self.S(4), padx=(self.S(8), 0), sticky="we")
        row_d.columnconfigure(0, weight=1)
        row_d.columnconfigure(1, weight=1)

        row_t = tk.Frame(frm, bg=BG_PANEL)
        row_t.pack(fill="x", pady=(0, self.S(10)))
        tk.Label(row_t, text="시작 시간 (HH:MM)", font=(FONT_NAME, 8), bg=BG_PANEL, fg=TEXT_SUB).grid(row=0, column=0, sticky="w")
        tk.Label(row_t, text="종료 시간 (HH:MM)", font=(FONT_NAME, 8), bg=BG_PANEL, fg=TEXT_SUB).grid(row=0, column=1, sticky="w", padx=(self.S(8), 0))
        s_time_var = tk.StringVar(value="09:00" if is_new else (ev.get("start_time") or "09:00"))
        e_time_var = tk.StringVar(value="10:00" if is_new else (ev.get("end_time") or "10:00"))
        s_t_ent = tk.Entry(row_t, textvariable=s_time_var, font=("Consolas", 9), bg=BG_OUTER, fg=TEXT_MAIN, insertbackground=TEXT_MAIN, relief="flat")
        e_t_ent = tk.Entry(row_t, textvariable=e_time_var, font=("Consolas", 9), bg=BG_OUTER, fg=TEXT_MAIN, insertbackground=TEXT_MAIN, relief="flat")
        s_t_ent.grid(row=1, column=0, ipady=self.S(4), sticky="we")
        e_t_ent.grid(row=1, column=1, ipady=self.S(4), padx=(self.S(8), 0), sticky="we")
        row_t.columnconfigure(0, weight=1)
        row_t.columnconfigure(1, weight=1)

        def _toggle_time_state(*_):
            st = "disabled" if all_day_var.get() or not writable else "normal"
            s_t_ent.config(state=st)
            e_t_ent.config(state=st)

        all_day_var.trace_add("write", _toggle_time_state)
        _toggle_time_state()

        # 색상 선택
        tk.Label(frm, text="색상", font=(FONT_NAME, 8), bg=BG_PANEL, fg=TEXT_SUB).pack(anchor="w")
        chosen_color = tk.StringVar(value=DEFAULT_PILL_COLOR if is_new else ev.get("color", DEFAULT_PILL_COLOR))
        chosen_cid = tk.StringVar(value="9" if is_new else ev.get("color_id", "9"))
        swatch_row = tk.Frame(frm, bg=BG_PANEL)
        swatch_row.pack(anchor="w", pady=(self.S(4), self.S(10)))
        swatch_btns = []

        def _select_color(hex_c: str, cid: str):
            chosen_color.set(hex_c)
            chosen_cid.set(cid)
            for b, h_val in swatch_btns:
                b.config(highlightthickness=2 if h_val == hex_c else 0, highlightbackground="#FFFFFF")

        for hex_c, cid, _name in COLOR_SWATCHES:
            b = tk.Label(swatch_row, bg=hex_c, width=3, height=1, cursor="hand2")
            b.pack(side="left", padx=(0, self.S(6)))
            if writable:
                b.bind("<Button-1>", lambda e, hx=hex_c, c_id=cid: _select_color(hx, c_id))
            swatch_btns.append((b, hex_c))
        _select_color(chosen_color.get(), chosen_cid.get())

        tk.Label(frm, text="메모", font=(FONT_NAME, 8), bg=BG_PANEL, fg=TEXT_SUB).pack(anchor="w")
        desc_txt = tk.Text(frm, height=3, font=(FONT_NAME, 9), bg=BG_OUTER, fg=TEXT_MAIN, insertbackground=TEXT_MAIN, relief="flat")
        desc_txt.pack(fill="x", pady=(self.S(3), self.S(10)))
        if not is_new and ev.get("description"):
            desc_txt.insert("1.0", ev["description"])
        if not writable:
            title_ent.config(state="disabled")
            all_day_chk.config(state="disabled")
            desc_txt.config(state="disabled")

        btn_row = tk.Frame(frm, bg=BG_PANEL)
        btn_row.pack(fill="x", side="bottom")

        def _on_save():
            title = title_var.get().strip()
            if not title:
                messagebox.showwarning("입력 확인", "일정 제목을 입력하세요.", parent=win)
                return
            try:
                sd = datetime.date.fromisoformat(s_date_var.get().strip())
                ed = datetime.date.fromisoformat(e_date_var.get().strip())
            except ValueError:
                messagebox.showwarning("날짜 형식 오류", "날짜를 YYYY-MM-DD 형식으로 입력하세요.", parent=win)
                return
            if ed < sd:
                messagebox.showwarning("날짜 오류", "종료일이 시작일보다 빠를 수 없습니다.", parent=win)
                return
            is_all = bool(all_day_var.get())
            st_s, et_s = "", ""
            if not is_all:
                try:
                    datetime.datetime.strptime(s_time_var.get().strip(), "%H:%M")
                    datetime.datetime.strptime(e_time_var.get().strip(), "%H:%M")
                except ValueError:
                    messagebox.showwarning("시간 형식 오류", "시간을 HH:MM (예: 09:30) 형식으로 입력하세요.", parent=win)
                    return
                st_s = s_time_var.get().strip()
                et_s = e_time_var.get().strip()

            payload = {
                "id": "" if is_new else ev["id"],
                "calendar_id": "local" if is_new else ev.get("calendar_id", "local"),
                "writable": True,
                "title": title,
                "start_date": sd.isoformat(),
                "end_date": ed.isoformat(),
                "all_day": is_all,
                "start_time": st_s,
                "end_time": et_s,
                "color": chosen_color.get(),
                "color_id": chosen_cid.get(),
                "description": desc_txt.get("1.0", "end").strip(),
            }
            win.destroy()
            self.save_event(payload, is_new=is_new)

        def _on_delete():
            if messagebox.askyesno("일정 삭제", f"'{ev['title']}' 일정을 삭제할까요?", parent=win):
                win.destroy()
                self.delete_event(ev)

        if writable:
            tk.Button(
                btn_row, text="저장", font=(FONT_NAME, 9, "bold"),
                bg=SEL_BORDER, fg="#FFFFFF", relief="flat", padx=self.S(14), pady=self.S(5),
                cursor="hand2", command=_on_save,
            ).pack(side="right")
        if not is_new and writable:
            tk.Button(
                btn_row, text="삭제", font=(FONT_NAME, 9),
                bg="#7F1D1D", fg="#FCA5A5", relief="flat", padx=self.S(12), pady=self.S(5),
                cursor="hand2", command=_on_delete,
            ).pack(side="left")
        tk.Button(
            btn_row, text="닫기" if not writable else "취소", font=(FONT_NAME, 9),
            bg=BG_BTN, fg=TEXT_SUB, relief="flat", padx=self.S(12), pady=self.S(5),
            cursor="hand2", command=win.destroy,
        ).pack(side="right", padx=(0, self.S(6)))

    def open_search_dialog(self) -> None:
        win = tk.Toplevel(self.root)
        win.title("일정 검색")
        self._center_modal(win, self.S(360), self.S(340))

        frm = tk.Frame(win, bg=BG_PANEL)
        frm.pack(fill="both", expand=True, padx=self.S(14), pady=self.S(12))

        q_var = tk.StringVar()
        ent = tk.Entry(frm, textvariable=q_var, font=(FONT_NAME, 10), bg=BG_OUTER, fg=TEXT_MAIN, insertbackground=TEXT_MAIN, relief="flat")
        ent.pack(fill="x", ipady=self.S(5), pady=(0, self.S(8)))
        ent.focus_set()

        lb = tk.Listbox(frm, bg=BG_OUTER, fg=TEXT_MAIN, selectbackground=SEL_BORDER, relief="flat", font=(FONT_NAME, 9))
        lb.pack(fill="both", expand=True)

        matches: list[dict] = []

        def _update(*_):
            kw = q_var.get().strip().lower()
            lb.delete(0, "end")
            matches.clear()
            all_ev = sorted(self.get_all_cached_events(), key=lambda e: (e["start_date"], e.get("start_time") or ""))
            for ev in all_ev:
                if not kw or kw in ev["title"].lower() or kw in (ev.get("description") or "").lower():
                    matches.append(ev)
                    lb.insert("end", f"{ev['start_date']}  {format_pill_label(ev)}")

        def _jump(_event=None):
            sel = lb.curselection()
            if not sel:
                return
            ev = matches[sel[0]]
            d = datetime.date.fromisoformat(ev["start_date"])
            self.view_year, self.view_month = d.year, d.month
            self.selected_date = ev["start_date"]
            win.destroy()
            self.render_calendar()
            self.open_event_dialog(ev)

        q_var.trace_add("write", _update)
        lb.bind("<Double-Button-1>", _jump)
        lb.bind("<Return>", _jump)
        _update()

    def open_settings_dialog(self) -> None:
        win = tk.Toplevel(self.root)
        win.title("캘린더 위젯 설정")
        self._center_modal(win, self.S(410), self.S(430))

        frm = tk.Frame(win, bg=BG_PANEL)
        frm.pack(fill="both", expand=True, padx=self.S(16), pady=self.S(14))

        # 1. Google Calendar 연동 섹션
        tk.Label(frm, text="Google 캘린더 연동", font=(FONT_NAME, 10, "bold"), bg=BG_PANEL, fg=TEXT_MAIN).pack(anchor="w")
        status_lbl = tk.Label(
            frm,
            text=("● 연동됨" if self.client.is_connected else "○ 미연동 (로컬 모드로 동작 중)")
            + (f" — {self.sync_message}" if self.sync_message else ""),
            font=(FONT_NAME, 8), bg=BG_PANEL,
            fg="#10B981" if self.client.is_connected else TEXT_SUB,
            wraplength=self.S(370), justify="left",
        )
        status_lbl.pack(anchor="w", pady=(self.S(4), self.S(6)))

        g_btns = tk.Frame(frm, bg=BG_PANEL)
        g_btns.pack(fill="x", pady=(0, self.S(6)))

        def _connect_google():
            creds = self.data.get("creds_path") or DEFAULT_CREDS_FILE
            if not os.path.exists(creds):
                chosen = filedialog.askopenfilename(
                    parent=win,
                    title="Google OAuth 클라이언트 JSON 선택",
                    filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
                )
                if not chosen:
                    return
                creds = chosen
                self.data["creds_path"] = creds
                self.client.creds_file = creds
                self.save_data()

            status_lbl.config(text="● 브라우저에서 Google 로그인 대기 중...", fg="#F59E0B")

            def _auth_worker():
                try:
                    self.client.authorize_interactive(creds)
                    self._safe_ui(_on_auth_ok)
                except Exception as exc:
                    self._safe_ui(_on_auth_fail, str(exc))

            def _on_auth_ok():
                if status_lbl.winfo_exists():
                    status_lbl.config(text="● 연동 완료! 일정을 불러오는 중...", fg="#10B981")
                self.sync_current_month(manual=True)

            def _on_auth_fail(err):
                if status_lbl.winfo_exists():
                    status_lbl.config(text=f"● 연동 실패: {err}", fg="#EF4444")

            threading.Thread(target=_auth_worker, daemon=True).start()

        def _disconnect_google():
            self.client.disconnect()
            self.data["google_cache"] = {}
            self.save_data()
            self.sync_state = "idle"
            self.sync_message = ""
            self._refresh_sync_indicator()
            self.render_calendar()
            status_lbl.config(text="○ 연동 해제됨 (로컬 모드)", fg=TEXT_SUB)

        tk.Button(
            g_btns, text="구글 계정 연동 (OAuth JSON)", font=(FONT_NAME, 8, "bold"),
            bg=SEL_BORDER, fg="#FFFFFF", relief="flat", padx=self.S(10), pady=self.S(5),
            cursor="hand2", command=_connect_google,
        ).pack(side="left")
        if self.client.is_connected:
            tk.Button(
                g_btns, text="지금 동기화", font=(FONT_NAME, 8),
                bg=BG_BTN, fg=TEXT_MAIN, relief="flat", padx=self.S(10), pady=self.S(5),
                cursor="hand2", command=lambda: self.sync_current_month(manual=True),
            ).pack(side="left", padx=(self.S(6), 0))
            tk.Button(
                g_btns, text="연동 해제", font=(FONT_NAME, 8),
                bg="#7F1D1D", fg="#FCA5A5", relief="flat", padx=self.S(10), pady=self.S(5),
                cursor="hand2", command=_disconnect_google,
            ).pack(side="left", padx=(self.S(6), 0))

        guide = (
            "안내: Google Cloud Console → API 및 서비스 → Calendar API 사용 설정 →\n"
            "사용자 인증 정보 → OAuth 클라이언트 ID(데스크톱 앱) JSON을 다운로드해\n"
            "'google_credentials.json'으로 저장하거나 위 버튼으로 선택하세요."
        )
        tk.Label(frm, text=guide, font=(FONT_NAME, 7), bg=BG_OUTER, fg=TEXT_MUTED, justify="left", padx=self.S(8), pady=self.S(6)).pack(fill="x", pady=(0, self.S(12)))

        # 2. 투명도 & 바탕화면 고정 모드
        tk.Label(frm, text="창 투명도", font=(FONT_NAME, 9, "bold"), bg=BG_PANEL, fg=TEXT_MAIN).pack(anchor="w")
        op_var = tk.DoubleVar(value=float(self.data.get("opacity", 0.94)))

        def _on_opacity(val):
            v = float(val)
            self.data["opacity"] = v
            if not self.headless:
                try:
                    self.root.attributes("-alpha", v)
                except tk.TclError:
                    pass

        tk.Scale(
            frm, from_=0.35, to=1.0, resolution=0.02, orient="horizontal",
            variable=op_var, command=_on_opacity,
            bg=BG_PANEL, fg=TEXT_MAIN, troughcolor=BG_OUTER, highlightthickness=0,
        ).pack(fill="x", pady=(0, self.S(10)))

        tk.Label(frm, text="창 배치 모드", font=(FONT_NAME, 9, "bold"), bg=BG_PANEL, fg=TEXT_MAIN).pack(anchor="w")
        pin_var = tk.StringVar(value=self.data.get("pin_mode", "desktop"))
        pin_row = tk.Frame(frm, bg=BG_PANEL)
        pin_row.pack(fill="x", pady=(self.S(2), self.S(8)))
        for val, label in [("desktop", "바탕화면 고정"), ("topmost", "항상 위"), ("normal", "일반 창")]:
            tk.Radiobutton(
                pin_row, text=label, value=val, variable=pin_var,
                font=(FONT_NAME, 8), bg=BG_PANEL, fg=TEXT_MAIN, selectcolor=BG_OUTER,
                activebackground=BG_PANEL, activeforeground=TEXT_MAIN,
                command=lambda: (self.data.__setitem__("pin_mode", pin_var.get()), self._apply_pin_mode()),
            ).pack(side="left", padx=(0, self.S(10)))

        lock_var = tk.BooleanVar(value=bool(self.data.get("locked", False)))
        tk.Checkbutton(
            frm, text="위치 및 크기 잠금", variable=lock_var,
            font=(FONT_NAME, 9), bg=BG_PANEL, fg=TEXT_MAIN, selectcolor=BG_OUTER,
            activebackground=BG_PANEL, activeforeground=TEXT_MAIN,
            command=lambda: (self.data.__setitem__("locked", bool(lock_var.get())), self.render_calendar()),
        ).pack(anchor="w", pady=(0, self.S(12)))

        bot = tk.Frame(frm, bg=BG_PANEL)
        bot.pack(fill="x", side="bottom")
        tk.Button(
            bot, text="위젯 종료", font=(FONT_NAME, 9),
            bg="#7F1D1D", fg="#FCA5A5", relief="flat", padx=self.S(12), pady=self.S(5),
            cursor="hand2", command=self.on_close,
        ).pack(side="left")
        tk.Button(
            bot, text="저장 후 닫기", font=(FONT_NAME, 9, "bold"),
            bg=BG_BTN, fg=TEXT_MAIN, relief="flat", padx=self.S(14), pady=self.S(5),
            cursor="hand2", command=lambda: (self.save_data(), win.destroy()),
        ).pack(side="right")

    def on_close(self) -> None:
        self.save_geometry()
        if getattr(self, "_raise_event", None):
            try:
                ctypes.windll.kernel32.CloseHandle(self._raise_event)
            except Exception:
                pass
            self._raise_event = None
        try:
            self.root.destroy()
        except tk.TclError:
            pass


def _acquire_single_instance() -> int | None:
    """중복 실행 방지 뮤텍스 획득. 이미 실행 중이면 기존 창을 5초간 최상위로 띄우고 None 반환."""
    if sys.platform != "win32":
        return 1
    k32 = ctypes.windll.kernel32
    handle = k32.CreateMutexW(None, False, "AntigravityDesktopCalendarWidgetMutex")
    if k32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
        evt = k32.OpenEventW(0x0002, False, "AntigravityDesktopCalendarRaiseEvent")
        if evt:
            k32.SetEvent(evt)
            k32.CloseHandle(evt)
        if HAS_WIN32:
            hwnd = win32gui.FindWindow(None, "Desktop Calendar")
            if hwnd:
                try:
                    win32gui.SetWindowPos(
                        hwnd, win32con.HWND_TOPMOST, 0, 0, 0, 0,
                        win32con.SWP_NOMOVE | win32con.SWP_NOSIZE | win32con.SWP_SHOWWINDOW,
                    )
                except Exception:
                    pass
        if handle:
            k32.CloseHandle(handle)
        return None
    return handle


def main() -> None:
    mutex = _acquire_single_instance()
    if mutex is None:
        return
    try:
        root = tk.Tk()
        CalendarWidgetApp(root)
        root.mainloop()
    finally:
        if sys.platform == "win32" and isinstance(mutex, int) and mutex:
            ctypes.windll.kernel32.CloseHandle(mutex)


if __name__ == "__main__":
    main()
