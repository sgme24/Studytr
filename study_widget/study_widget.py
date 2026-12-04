"""Windows 11 Desktop Study Status Widget synced with Study Tracker."""

import ctypes
import datetime
import json
import os
import re
import subprocess
import sys
import time
import tkinter as tk

try:
    import win32con
    import win32gui
    HAS_WIN32 = True
except ImportError:
    win32con = None
    win32gui = None
    HAS_WIN32 = False

if sys.platform == "win32":
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("antigravity.studywidget.app.1")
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
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import study_tracker as st  # noqa: E402

CONFIG_FILE = os.path.join(BASE_DIR, "widget_config.json")
TRACKER_DATA_FILE = os.path.join(ROOT_DIR, "study_data.json")
TRACKER_SCRIPT = os.path.join(ROOT_DIR, "study_tracker.py")
ICON_FILE = os.path.join(ROOT_DIR, "study_tracker.ico")

FONT_NAME = "맑은 고딕"
BG_OUTER = "#0A0A0C"
BG_CARD = "#141417"
BG_BTN = "#26262B"
BG_BTN_HOVER = "#36363E"
BORDER_COL = "#2A2A30"
TEXT_MAIN = "#F4F4F5"
TEXT_SUB = "#A1A1AA"
TEXT_MUTED = "#71717A"
GREEN_RUN = "#4ADE80"


# ==============================================================================
# 설정 파일 영속성 & 읽기 전용 트래커 스냅샷 계산
# ==============================================================================
def _default_config() -> dict:
    return {
        "geometry": None,
        "opacity": 0.94,
        "pin_mode": "desktop",  # "desktop" | "topmost" | "normal"
        "locked": False,
    }


def _atomic_write_json(path: str, obj: dict) -> None:
    parent = os.path.dirname(os.path.abspath(path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def _load_config_safe(path: str) -> tuple[dict, str | None]:
    if not os.path.exists(path):
        return _default_config(), None
    try:
        with open(path, "r", encoding="utf-8") as f:
            raw = json.load(f)
        if not isinstance(raw, dict):
            raise ValueError("Config root must be dict")
        return {**_default_config(), **raw}, None
    except Exception as exc:
        bak = f"{path}.broken-{datetime.datetime.now().strftime('%Y%m%d-%H%M%S')}.bak"
        try:
            os.replace(path, bak)
        except OSError:
            pass
        return _default_config(), str(exc)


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
    anim_tick: int = 0,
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
    approx = int(n_pop * st.frac_above_minutes(rp, s_eff)) + 1
    lo, hi = max(1, approx - 25), min(n_pop - 1, approx + 25)
    srv_rank = hi + 1
    for s in range(lo, hi + 1):
        if rp >= st.minutes_at_rank(s, n_pop, s_eff):
            srv_rank = s
            break
    for sk, mod in (data.get("slot_rp_mods") or {}).items():
        if not str(sk).isdigit() or not mod:
            continue
        sr = int(sk)
        base_m = st.minutes_at_rank(sr, n_pop, s_eff)
        mod_m = max(0, base_m + int(mod))
        if base_m > rp >= mod_m:
            srv_rank -= 1
        elif base_m <= rp < mod_m:
            srv_rank += 1
    srv_rank = max(1, min(n_pop - 10, srv_rank))

    rk, cur_in, step_span, _ = st.get_rank_info(rp, anim_tick, server_rank=srv_rank)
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


# ==============================================================================
# 스터디 데스크탑 위젯 앱
# ==============================================================================
class StudyWidgetApp:
    def __init__(
        self,
        root: tk.Tk,
        data_file: str | None = None,
        config_file: str | None = None,
        alive_fn=None,
        headless: bool = False,
    ):
        self.root = root
        self.headless = headless
        self.data_file = data_file or TRACKER_DATA_FILE
        self.config_file = config_file or CONFIG_FILE
        self.alive_fn = alive_fn or is_tracker_running

        self.config, self.load_warning = _load_config_safe(self.config_file)
        try:
            native_scaling = float(self.root.tk.call("tk", "scaling"))
        except Exception:
            native_scaling = 1.3333333
        self.dpi_scale = max(1.0, native_scaling / 1.3333333)

        self.anim_tick = 0
        self._hwnd = 0
        self._startup_grace_until = time.time() + 5.0
        self._drag_origin = None
        self._last_emblem_key = None
        self._hint_until = 0.0
        self._hint_text = ""
        self._raise_event = None

        if sys.platform == "win32" and not self.headless:
            try:
                self._raise_event = ctypes.windll.kernel32.CreateEventW(
                    None, False, False, "AntigravityStudyWidgetRaiseEvent"
                )
            except Exception:
                self._raise_event = None

        self._setup_window()
        self._build_ui()
        self.refresh_ui()

        if not self.headless:
            self.root.after(150, self._init_win32_after_map)
            self.root.after(600, self._enforce_pin_loop)
            self.root.after(500, self._tick_loop)

        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    def S(self, px: float) -> int:
        return int(round(px * self.dpi_scale))

    def save_config(self) -> None:
        _atomic_write_json(self.config_file, self.config)

    def _setup_window(self) -> None:
        self.root.title("Study Status Widget")
        if os.path.exists(ICON_FILE):
            try:
                self.root.iconbitmap(ICON_FILE)
            except Exception:
                pass
        self.root.configure(bg=BORDER_COL)
        if not self.headless:
            self.root.overrideredirect(True)
            try:
                self.root.attributes("-alpha", float(self.config.get("opacity", 0.94)))
            except tk.TclError:
                pass

        scr_w = self.root.winfo_screenwidth()
        scr_h = self.root.winfo_screenheight()
        w, h = self.S(344), self.S(150)
        def_x = max(12, scr_w - w - self.S(24))
        def_y = self.S(492)
        cal_geom = _read_json_readonly(os.path.join(ROOT_DIR, "calendar", "calendar_data.json")).get("geometry")
        m = re.match(r"^(\d+)x(\d+)([+-]-?\d+)([+-]-?\d+)$", str(cal_geom or ""))
        if m:
            cw, ch = int(m.group(1)), int(m.group(2))
            cx = int(m.group(3).lstrip("+"))
            cy = int(m.group(4).lstrip("+"))
            if cy + ch + self.S(12) + h <= scr_h - self.S(40):
                def_x = max(12, min(scr_w - w - 8, cx + cw - w))
                def_y = max(12, cy + ch + self.S(12))
        geom = self.config.get("geometry") or f"{w}x{h}+{def_x}+{def_y}"
        self.root.geometry(geom)

    # --------------------------------------------------------------------------
    # Windows 11 바탕화면 Z-Order 고정 (calendar_widget 검증 로직 동일 적용)
    # --------------------------------------------------------------------------
    def _resolve_hwnd(self) -> int:
        if sys.platform != "win32" or self.headless:
            return 0
        try:
            wid = self.root.winfo_id()
            if HAS_WIN32:
                par = win32gui.GetParent(wid)
                return par if par else wid
            par = ctypes.windll.user32.GetParent(wid)
            return par if par else wid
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
            ex = win32gui.GetWindowLong(hwnd, win32con.GWL_EXSTYLE)
            ex = (ex | win32con.WS_EX_TOOLWINDOW) & ~win32con.WS_EX_APPWINDOW
            win32gui.SetWindowLong(hwnd, win32con.GWL_EXSTYLE, ex)
            win32gui.SetWindowPos(
                hwnd, 0, 0, 0, 0, 0,
                win32con.SWP_NOMOVE | win32con.SWP_NOSIZE | win32con.SWP_NOZORDER | win32con.SWP_FRAMECHANGED,
            )
        except Exception:
            pass
        self._apply_pin_mode()

    def _find_lowest_normal_window(self) -> int:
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
            if hwnd == self._hwnd or not win32gui.IsWindowVisible(hwnd) or win32gui.IsIconic(hwnd):
                return
            if win32gui.GetClassName(hwnd) in ignored_cls:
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

        mode = self.config.get("pin_mode", "desktop")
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
                    for mh in modal_hwnds:
                        win32gui.SetWindowPos(mh, win32con.HWND_TOPMOST, 0, 0, 0, 0, flags)
                    win32gui.SetWindowPos(self._hwnd, modal_hwnds[-1], 0, 0, 0, 0, flags)
                elif time.time() < self._startup_grace_until or is_own:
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
        self.outer = tk.Frame(self.root, bg=BG_OUTER)
        self.outer.pack(fill="both", expand=True, padx=1, pady=1)

        # 좌측 티어 엠블럼 영역
        self.emblem_cv = tk.Canvas(
            self.outer, width=self.S(98), height=self.S(146),
            bg=BG_CARD, highlightthickness=0, cursor="hand2",
        )
        self.emblem_cv.pack(side="left", fill="y")
        self.emblem_cv.bind("<Double-Button-1>", lambda e: self.on_open_tracker())

        # 우측 상태 & 컨트롤 영역
        self.right = tk.Frame(self.outer, bg=BG_OUTER)
        self.right.pack(side="left", fill="both", expand=True, padx=self.S(12), pady=self.S(10))

        # 1행: 티어명 + RP + 설정 아이콘 (드래그 핸들 겸용)
        self.top_row = tk.Frame(self.right, bg=BG_OUTER, cursor="fleur")
        self.top_row.pack(fill="x")

        self.tier_lbl = tk.Label(
            self.top_row, text="Rookie IV", font=(FONT_NAME, 11, "bold"),
            bg=BG_OUTER, fg=TEXT_MAIN, cursor="fleur",
        )
        self.tier_lbl.pack(side="left")

        self.rp_lbl = tk.Label(
            self.top_row, text="0 RP", font=("Consolas", 9),
            bg=BG_OUTER, fg=TEXT_SUB, cursor="fleur",
        )
        self.rp_lbl.pack(side="left", padx=(self.S(6), 0))

        self.cfg_btn = tk.Label(
            self.top_row, text="⚙", font=(FONT_NAME, 10),
            bg=BG_OUTER, fg=TEXT_SUB, cursor="hand2",
        )
        self.cfg_btn.pack(side="right")
        self.cfg_btn.bind("<Button-1>", lambda e: self.open_settings_dialog())
        self.cfg_btn.bind("<Enter>", lambda e: self.cfg_btn.config(fg=TEXT_MAIN))
        self.cfg_btn.bind("<Leave>", lambda e: self.cfg_btn.config(fg=TEXT_SUB))

        # 2행: 얇은 티어 LP 진행 바
        self.bar_bg = tk.Canvas(self.right, height=self.S(4), bg=BG_BTN, highlightthickness=0)
        self.bar_bg.pack(fill="x", pady=(self.S(4), self.S(6)))

        # 3행: 실시간 순공 타이머 + (별도 줄) 배틀/힌트 상태
        self.mid_row = tk.Frame(self.right, bg=BG_OUTER, cursor="fleur")
        self.mid_row.pack(fill="x", pady=(0, self.S(1)))

        self.timer_lbl = tk.Label(
            self.mid_row, text="00:00:00", font=("Consolas", 19, "bold"),
            bg=BG_OUTER, fg=TEXT_MAIN, cursor="fleur",
        )
        self.timer_lbl.pack(side="left")

        self.sub_lbl = tk.Label(
            self.right, text="", font=(FONT_NAME, 8, "bold"),
            bg=BG_OUTER, fg=TEXT_SUB, anchor="w", cursor="fleur",
        )
        self.sub_lbl.pack(fill="x", pady=(0, self.S(4)))

        # 4행: ▶ 시작 / ⏸ 정지 버튼 + 본체 열기 버튼
        self.btn_row = tk.Frame(self.right, bg=BG_OUTER)
        self.btn_row.pack(fill="x", side="bottom")

        self.toggle_btn = tk.Button(
            self.btn_row, text="▶ 시작", font=(FONT_NAME, 9, "bold"),
            bg=TEXT_MAIN, fg=BG_OUTER, activebackground="#D4D4D8", activeforeground=BG_OUTER,
            relief="flat", pady=self.S(4), cursor="hand2", command=self.on_toggle_timer,
        )
        self.toggle_btn.pack(side="left", fill="x", expand=True, padx=(0, self.S(6)))

        self.open_btn = tk.Button(
            self.btn_row, text="본체 열기", font=(FONT_NAME, 9, "bold"),
            bg=BG_BTN, fg=TEXT_MAIN, activebackground=BG_BTN_HOVER, activeforeground=TEXT_MAIN,
            relief="flat", padx=self.S(12), pady=self.S(4), cursor="hand2", command=self.on_open_tracker,
        )
        self.open_btn.pack(side="right")

        # 드래그 & 우클릭 바인딩
        for w in (self.emblem_cv, self.top_row, self.tier_lbl, self.rp_lbl, self.mid_row, self.timer_lbl, self.sub_lbl):
            w.bind("<ButtonPress-1>", self._start_drag)
            w.bind("<B1-Motion>", self._on_drag)
            w.bind("<ButtonRelease-1>", self._end_drag)
            w.bind("<Button-3>", self._on_right_click)
        self.outer.bind("<Button-3>", self._on_right_click)

    # --------------------------------------------------------------------------
    # 드래그 / 우클릭 메뉴
    # --------------------------------------------------------------------------
    def _start_drag(self, event) -> None:
        if self.config.get("locked"):
            return
        self._drag_origin = (event.x_root - self.root.winfo_x(), event.y_root - self.root.winfo_y())

    def _on_drag(self, event) -> None:
        if not self._drag_origin or self.config.get("locked"):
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
        w = max(self.S(300), self.root.winfo_width())
        h = max(self.S(135), self.root.winfo_height())
        self.config["geometry"] = f"{w}x{h}+{self.root.winfo_x()}+{self.root.winfo_y()}"
        self.save_config()

    def _on_right_click(self, event) -> None:
        menu = tk.Menu(self.root, tearoff=0, bg=BG_CARD, fg=TEXT_MAIN, activebackground="#3F3F46")
        menu.add_command(label="▶ 시작 / ⏸ 정지", command=self.on_toggle_timer)
        menu.add_command(label="Study Tracker 본체 열기", command=self.on_open_tracker)
        menu.add_separator()
        lock_txt = "위치 잠금 해제" if self.config.get("locked") else "위치 잠금"
        menu.add_command(label=lock_txt, command=self._toggle_lock)
        menu.add_command(label="위젯 설정", command=self.open_settings_dialog)
        menu.add_separator()
        menu.add_command(label="위젯 종료", command=self.on_close)
        menu.tk_popup(event.x_root, event.y_root)

    def _toggle_lock(self) -> None:
        self.config["locked"] = not self.config.get("locked", False)
        self.save_config()

    # --------------------------------------------------------------------------
    # 원격 제어 (시작/정지 & 본체 열기) — study_data.json 직접 쓰기 절대 없음
    # --------------------------------------------------------------------------
    def on_toggle_timer(self) -> None:
        alive = bool(self.alive_fn())
        if alive and sys.platform == "win32":
            k32 = ctypes.windll.kernel32
            evt = k32.OpenEventW(0x0002, False, "AntigravityStudyTrackerToggleEvent")
            if evt:
                k32.SetEvent(evt)
                k32.CloseHandle(evt)
                if not self.headless:
                    self.root.after(280, self.refresh_ui)
                return
            # 구버전 Study Tracker가 이미 켜져 있어 토글 이벤트가 없는 경우
            self._hint_text = "본체 재시작 시 원격 제어 활성"
            self._hint_until = time.time() + 4.0
            self.on_open_tracker()
            self.refresh_ui()
            return

        if os.path.exists(TRACKER_SCRIPT):
            subprocess.Popen(
                [_pythonw_executable(), TRACKER_SCRIPT, "--minimized", "--autostart"],
                cwd=ROOT_DIR,
            )
            if not self.headless:
                self.root.after(600, self.refresh_ui)

    def on_open_tracker(self) -> None:
        alive = bool(self.alive_fn())
        if alive and sys.platform == "win32":
            k32 = ctypes.windll.kernel32
            u32 = ctypes.windll.user32
            evt = k32.OpenEventW(0x0002, False, "AntigravityStudyTrackerRaiseEvent")
            if evt:
                k32.SetEvent(evt)
                k32.CloseHandle(evt)
            hwnd = u32.FindWindowW(None, "Study Tracker")
            if hwnd:
                try:
                    u32.ShowWindow(hwnd, 9)  # SW_RESTORE
                    u32.SetForegroundWindow(hwnd)
                except Exception:
                    pass
            return

        if os.path.exists(TRACKER_SCRIPT):
            subprocess.Popen([_pythonw_executable(), TRACKER_SCRIPT], cwd=ROOT_DIR)

    # --------------------------------------------------------------------------
    # UI 렌더링 & 주기적 갱신
    # --------------------------------------------------------------------------
    def _tick_loop(self) -> None:
        try:
            if not self.root.winfo_exists():
                return
        except tk.TclError:
            return
        self.refresh_ui()
        self.root.after(1000, self._tick_loop)

    def _draw_emblem_panel(self, rk: dict, rank_label: str) -> None:
        key = (rk["full_name"], rk["base_color"], rk["accent_color"], rank_label)
        if self._last_emblem_key == key:
            return
        self._last_emblem_key = key

        c = self.emblem_cv
        c.delete("all")
        w = self.S(98)
        h = max(self.S(146), c.winfo_height())
        cx, cy = w * 0.5, h * 0.43

        # 은은한 티어 비네트 배경
        for i in range(5, 0, -1):
            r = self.S(12 + i * 7)
            col = st._mix(BG_CARD, rk["dark_color"], (6 - i) / 6.0)
            c.create_oval(cx - r, cy - r, cx + r, cy + r, fill=col, outline="")

        st.StudyTrackerApp._draw_codm_rank_emblem(self, c, cx, cy, rk, 0.50 * self.dpi_scale)

        # 하단 서버 등수 배지
        plate_y = h - self.S(18)
        c.create_rectangle(
            self.S(10), plate_y - self.S(9), w - self.S(10), plate_y + self.S(9),
            fill=BG_OUTER, outline=st._mix(BORDER_COL, rk["accent_color"], 0.35), width=1,
        )
        c.create_text(
            cx, plate_y, text=rank_label,
            font=(FONT_NAME, 8, "bold"), fill=rk["accent_color"],
        )

    def refresh_ui(self) -> None:
        snap = compute_tracker_snapshot(
            data_file=self.data_file,
            tracker_alive=bool(self.alive_fn()),
            anim_tick=self.anim_tick,
        )
        rk = snap["rk"]
        acc = rk["accent_color"]
        running = snap["is_running"]

        border_col = st._mix(BORDER_COL, acc, 0.35 if running else 0.15)
        if getattr(self, "_last_border_col", None) != border_col:
            self._last_border_col = border_col
            self.root.configure(bg=border_col)
        self._draw_emblem_panel(rk, snap["rank_label"])

        self.tier_lbl.config(text=rk["full_name"], fg=acc)
        self.rp_lbl.config(text=f"{snap['rp']:,} RP")

        # LP 프로그레스 바
        self.bar_bg.delete("all")
        bw = max(self.S(180), self.bar_bg.winfo_width())
        bh = self.S(4)
        ratio = min(1.0, max(0.0, snap["cur_in"] / float(snap["step_span"])))
        if ratio > 0:
            self.bar_bg.create_rectangle(0, 0, int(bw * ratio), bh, fill=acc, outline="")

        self.timer_lbl.config(
            text=st.format_hms(snap["today_sec"]),
            fg=GREEN_RUN if running else TEXT_MAIN,
        )

        if time.time() < self._hint_until and self._hint_text:
            self.sub_lbl.config(text=self._hint_text, fg="#F59E0B")
        elif snap["battle"]:
            b, my_min = snap["battle"], snap["today_sec"] // 60
            gap = my_min - int(b.get("rv_min", 0))
            if my_min >= int(b.get("target_min", 10**9)):
                self.sub_lbl.config(text="⚔ 승리! 본체에서 수령", fg=GREEN_RUN)
            else:
                sign = "+" if gap >= 0 else "-"
                self.sub_lbl.config(text=f"⚔ {b.get('rival', '상대')} {sign}{st.format_mins_hm(abs(gap))}",
                                    fg=GREEN_RUN if gap >= 0 else "#F87171")
        else:
            self.sub_lbl.config(text="", fg=TEXT_SUB)

        if running:
            self.toggle_btn.config(
                text="⏸ 정지", bg="#27272A", fg=GREEN_RUN,
                activebackground="#3F3F46", activeforeground=GREEN_RUN,
            )
        else:
            self.toggle_btn.config(
                text="▶ 시작", bg=TEXT_MAIN, fg=BG_OUTER,
                activebackground="#D4D4D8", activeforeground=BG_OUTER,
            )

    # --------------------------------------------------------------------------
    # 설정 모달
    # --------------------------------------------------------------------------
    def open_settings_dialog(self) -> None:
        win = tk.Toplevel(self.root)
        win.title("스터디 위젯 설정")
        win.configure(bg=BG_CARD)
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
        w, h = self.S(330), self.S(260)
        rx = self.root.winfo_rootx() + max(0, (self.root.winfo_width() - w) // 2)
        ry = self.root.winfo_rooty() + max(0, (self.root.winfo_height() - h) // 2)
        win.geometry(f"{w}x{h}+{max(20, rx)}+{max(20, ry)}")
        if not self.headless:
            win.lift()

        frm = tk.Frame(win, bg=BG_CARD)
        frm.pack(fill="both", expand=True, padx=self.S(16), pady=self.S(14))

        tk.Label(frm, text="창 투명도", font=(FONT_NAME, 9, "bold"), bg=BG_CARD, fg=TEXT_MAIN).pack(anchor="w")
        op_var = tk.DoubleVar(value=float(self.config.get("opacity", 0.94)))

        def _on_op(val):
            v = float(val)
            self.config["opacity"] = v
            if not self.headless:
                try:
                    self.root.attributes("-alpha", v)
                except tk.TclError:
                    pass

        tk.Scale(
            frm, from_=0.35, to=1.0, resolution=0.02, orient="horizontal",
            variable=op_var, command=_on_op,
            bg=BG_CARD, fg=TEXT_MAIN, troughcolor=BG_OUTER, highlightthickness=0,
        ).pack(fill="x", pady=(0, self.S(10)))

        tk.Label(frm, text="창 배치 모드", font=(FONT_NAME, 9, "bold"), bg=BG_CARD, fg=TEXT_MAIN).pack(anchor="w")
        pin_var = tk.StringVar(value=self.config.get("pin_mode", "desktop"))
        pin_row = tk.Frame(frm, bg=BG_CARD)
        pin_row.pack(fill="x", pady=(self.S(2), self.S(8)))
        for val, label in [("desktop", "바탕화면 고정"), ("topmost", "항상 위"), ("normal", "일반 창")]:
            tk.Radiobutton(
                pin_row, text=label, value=val, variable=pin_var,
                font=(FONT_NAME, 8), bg=BG_CARD, fg=TEXT_MAIN, selectcolor=BG_OUTER,
                activebackground=BG_CARD, activeforeground=TEXT_MAIN,
                command=lambda: (self.config.__setitem__("pin_mode", pin_var.get()), self._apply_pin_mode()),
            ).pack(side="left", padx=(0, self.S(10)))

        lock_var = tk.BooleanVar(value=bool(self.config.get("locked", False)))
        tk.Checkbutton(
            frm, text="위치 잠금", variable=lock_var,
            font=(FONT_NAME, 9), bg=BG_CARD, fg=TEXT_MAIN, selectcolor=BG_OUTER,
            activebackground=BG_CARD, activeforeground=TEXT_MAIN,
            command=lambda: self.config.__setitem__("locked", bool(lock_var.get())),
        ).pack(anchor="w", pady=(0, self.S(10)))

        bot = tk.Frame(frm, bg=BG_CARD)
        bot.pack(fill="x", side="bottom")
        tk.Button(
            bot, text="위젯 종료", font=(FONT_NAME, 9),
            bg="#7F1D1D", fg="#FCA5A5", relief="flat", padx=self.S(12), pady=self.S(4),
            cursor="hand2", command=self.on_close,
        ).pack(side="left")
        tk.Button(
            bot, text="저장 후 닫기", font=(FONT_NAME, 9, "bold"),
            bg=BG_BTN, fg=TEXT_MAIN, relief="flat", padx=self.S(14), pady=self.S(4),
            cursor="hand2", command=lambda: (self.save_config(), win.destroy()),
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


def _acquire_single_instance():
    if sys.platform != "win32":
        return 1
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateMutexW.restype = ctypes.c_void_p
    u32 = ctypes.windll.user32
    existing_hwnd = u32.FindWindowW(None, "Study Status Widget")
    handle = k32.CreateMutexW(None, False, "AntigravityStudyWidgetMutex")
    err = ctypes.get_last_error()
    if err == 183 or existing_hwnd:
        evt = k32.OpenEventW(0x0002, False, "AntigravityStudyWidgetRaiseEvent")
        if evt:
            k32.SetEvent(evt)
            k32.CloseHandle(evt)
        if HAS_WIN32 and existing_hwnd:
            try:
                win32gui.SetWindowPos(
                    existing_hwnd, win32con.HWND_TOPMOST, 0, 0, 0, 0,
                    win32con.SWP_NOMOVE | win32con.SWP_NOSIZE | win32con.SWP_SHOWWINDOW,
                )
            except Exception:
                pass
        if handle:
            k32.CloseHandle(ctypes.c_void_p(handle))
        return None
    return handle


def main() -> None:
    mutex = _acquire_single_instance()
    if mutex is None:
        return
    try:
        root = tk.Tk()
        StudyWidgetApp(root)
        root.mainloop()
    finally:
        if sys.platform == "win32" and isinstance(mutex, int) and mutex:
            ctypes.windll.kernel32.CloseHandle(ctypes.c_void_p(mutex))


if __name__ == "__main__":
    main()
