import ctypes
from ctypes import wintypes
import threading
import time
import random
import tkinter as tk
from tkinter import ttk, messagebox

# ==========================================
# Win32 API 상수 및 구조체 정의 (외부 라이브러리 불필요)
# ==========================================
user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

# Window Message 상수
WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_LBUTTONDOWN = 0x0201
WM_LBUTTONUP = 0x0202
WM_RBUTTONDOWN = 0x0204
WM_RBUTTONUP = 0x0205
WM_MOUSEMOVE = 0x0200
WM_ACTIVATE = 0x0006
WA_ACTIVE = 1

# ShowWindow 상수
SW_RESTORE = 9
SW_MINIMIZE = 6
SW_SHOWNOACTIVATE = 4

# SetWindowPos 상수
HWND_BOTTOM = 1
HWND_TOPMOST = -1
HWND_NOTOPMOST = -2
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOACTIVATE = 0x0010

# 투명도(Layered Window) 상수
GWL_EXSTYLE = -20
WS_EX_LAYERED = 0x00080000
LWA_ALPHA = 0x00000002

# 가상 키 코드
VK_SPACE = 0x20
VK_W = 0x57
VK_A = 0x41
VK_S = 0x53
VK_D = 0x44

# SendInput 구조체
INPUT_MOUSE = 0
INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_SCANCODE = 0x0008
MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010

ULONG_PTR = ctypes.c_ulonglong if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_ulong


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class _INPUTunion(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("union", _INPUTunion)]


class POINT(ctypes.Structure):
    _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG)]


class RECT(ctypes.Structure):
    _fields_ = [
        ("left", wintypes.LONG),
        ("top", wintypes.LONG),
        ("right", wintypes.LONG),
        ("bottom", wintypes.LONG),
    ]


# ==========================================
# Win32 헬퍼 함수
# ==========================================
def find_roblox_windows():
    """현재 실행 중인 로블록스 창(HWND, 제목) 목록을 반환합니다."""
    result = []

    WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def enum_proc(hwnd, lParam):
        if user32.IsWindowVisible(hwnd):
            length = user32.GetWindowTextLengthW(hwnd)
            if length > 0:
                buf = ctypes.create_unicode_buffer(length + 1)
                user32.GetWindowTextW(hwnd, buf, length + 1)
                title = buf.value
                if "roblox" in title.lower() and "잠수 방지" not in title.lower():
                    result.append((hwnd, title))
        return True

    user32.EnumWindows(WNDENUMPROC(enum_proc), 0)
    return result


def force_foreground(hwnd):
    """윈도우의 포그라운드 잠금을 우회하여 특정 창을 즉시 활성화합니다."""
    fg_hwnd = user32.GetForegroundWindow()
    if fg_hwnd == hwnd:
        return

    fg_thread = user32.GetWindowThreadProcessId(fg_hwnd, None)
    cur_thread = kernel32.GetCurrentThreadId()

    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, SW_RESTORE)
        time.sleep(0.05)

    attached = False
    if fg_thread != cur_thread and fg_thread != 0:
        attached = bool(user32.AttachThreadInput(fg_thread, cur_thread, True))

    user32.BringWindowToTop(hwnd)
    user32.SetForegroundWindow(hwnd)

    if attached:
        user32.AttachThreadInput(fg_thread, cur_thread, False)


def send_hardware_key(vk_code, hold_time=0.06):
    """DirectInput/로블록스가 인식할 수 있는 스캔코드 기반 키 입력을 전송합니다."""
    scan_code = user32.MapVirtualKeyW(vk_code, 0)

    inp_down = INPUT(type=INPUT_KEYBOARD)
    inp_down.union.ki = KEYBDINPUT(
        wVk=vk_code, wScan=scan_code, dwFlags=KEYEVENTF_SCANCODE, time=0, dwExtraInfo=0
    )
    user32.SendInput(1, ctypes.byref(inp_down), ctypes.sizeof(INPUT))

    time.sleep(hold_time)

    inp_up = INPUT(type=INPUT_KEYBOARD)
    inp_up.union.ki = KEYBDINPUT(
        wVk=vk_code,
        wScan=scan_code,
        dwFlags=KEYEVENTF_SCANCODE | KEYEVENTF_KEYUP,
        time=0,
        dwExtraInfo=0,
    )
    user32.SendInput(1, ctypes.byref(inp_up), ctypes.sizeof(INPUT))


def send_hardware_click_in_window(hwnd):
    """대상 창 내부 중앙 부근을 살짝 움직여 좌클릭합니다."""
    rect = RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(rect))
    cx = (rect.left + rect.right) // 2
    cy = (rect.top + rect.bottom) // 2

    user32.SetCursorPos(cx, cy)
    time.sleep(0.02)

    inp_move = INPUT(type=INPUT_MOUSE)
    inp_move.union.mi = MOUSEINPUT(
        dx=5, dy=5, mouseData=0, dwFlags=MOUSEEVENTF_MOVE, time=0, dwExtraInfo=0
    )
    user32.SendInput(1, ctypes.byref(inp_move), ctypes.sizeof(INPUT))
    time.sleep(0.02)

    inp_down = INPUT(type=INPUT_MOUSE)
    inp_down.union.mi = MOUSEINPUT(
        dx=0, dy=0, mouseData=0, dwFlags=MOUSEEVENTF_LEFTDOWN, time=0, dwExtraInfo=0
    )
    user32.SendInput(1, ctypes.byref(inp_down), ctypes.sizeof(INPUT))
    time.sleep(0.04)

    inp_up = INPUT(type=INPUT_MOUSE)
    inp_up.union.mi = MOUSEINPUT(
        dx=0, dy=0, mouseData=0, dwFlags=MOUSEEVENTF_LEFTUP, time=0, dwExtraInfo=0
    )
    user32.SendInput(1, ctypes.byref(inp_up), ctypes.sizeof(INPUT))


def send_background_postmessage(hwnd, use_jump=True, use_move=True, use_click=True):
    """창 활성화 없이 PostMessage로 키/클릭 신호를 보냅니다."""
    user32.PostMessageW(hwnd, WM_ACTIVATE, WA_ACTIVE, 0)

    def post_key(vk):
        scan_code = user32.MapVirtualKeyW(vk, 0)
        lparam_down = (scan_code << 16) | 1
        lparam_up = (scan_code << 16) | 0xC0000001
        user32.PostMessageW(hwnd, WM_KEYDOWN, vk, lparam_down)
        time.sleep(0.05)
        user32.PostMessageW(hwnd, WM_KEYUP, vk, lparam_up)

    if use_jump:
        post_key(VK_SPACE)
        time.sleep(0.03)

    if use_move:
        post_key(VK_W)
        time.sleep(0.03)
        post_key(VK_S)
        time.sleep(0.03)

    if use_click:
        rect = RECT()
        user32.GetClientRect(hwnd, ctypes.byref(rect))
        cx = max(100, (rect.right - rect.left) // 2)
        cy = max(100, (rect.bottom - rect.top) // 2)
        lparam_pos = (cy << 16) | (cx & 0xFFFF)
        user32.PostMessageW(hwnd, WM_MOUSEMOVE, 0, lparam_pos)
        user32.PostMessageW(hwnd, WM_LBUTTONDOWN, 1, lparam_pos)
        time.sleep(0.04)
        user32.PostMessageW(hwnd, WM_LBUTTONUP, 0, lparam_pos)


def set_window_opacity(hwnd, alpha_percent):
    """로블록스 창의 투명도를 조절합니다 (5% ~ 100%)."""
    alpha = int(max(5, min(100, alpha_percent)) * 255 / 100)
    ex_style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
    user32.SetWindowLongW(hwnd, GWL_EXSTYLE, ex_style | WS_EX_LAYERED)
    user32.SetLayeredWindowAttributes(hwnd, 0, alpha, LWA_ALPHA)


def send_window_to_back(hwnd):
    """창을 최소화하지 않고 다른 모든 작업 창 뒤로 숨깁니다."""
    user32.SetWindowPos(
        hwnd, HWND_BOTTOM, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE
    )


# ==========================================
# GUI 애플리케이션 클래스
# ==========================================
class RobloxAFKMacroApp:
    def __init__(self, root):
        self.root = root
        self.root.title("로블록스 잠수(AFK) 방지 스텔스 매크로")
        # 창 크기 조절 가능하도록 설정 (고해상도/DPI 배율에서도 절대 잘리지 않음)
        self.root.resizable(True, True)

        self.running = False
        self.target_hwnd = None
        self.next_run_time = 0

        self._configure_styles()
        self._build_ui()
        self.refresh_windows()
        self._register_hotkey_checker()

        # 위젯 크기에 맞춰 창 크기를 자동 계산하여 설정
        self.root.update_idletasks()
        req_w = max(560, self.root.winfo_reqwidth() + 24)
        req_h = self.root.winfo_reqheight() + 20
        self.root.geometry(f"{req_w}x{req_h}")
        self.root.minsize(req_w, req_h)

    def _configure_styles(self):
        style = ttk.Style()
        style.configure("TLabelframe.Label", font=("맑은 고딕", 10, "bold"))
        style.configure("TLabel", font=("맑은 고딕", 9))
        style.configure("TButton", font=("맑은 고딕", 9), padding=(6, 4))
        style.configure("TRadiobutton", font=("맑은 고딕", 9))
        style.configure("TCheckbutton", font=("맑은 고딕", 9))

    def _build_ui(self):
        main_frame = ttk.Frame(self.root, padding=14)
        main_frame.pack(fill="both", expand=True)

        # --------------------------------------------------
        # [상단] 시작 / 정지 및 즉시 테스트 버튼 (가장 잘 보이게 배치!)
        # --------------------------------------------------
        frm_top_ctrl = ttk.LabelFrame(
            main_frame, text="▶ 매크로 실행 제어 (단축키: F8)", padding=10
        )
        frm_top_ctrl.pack(fill="x", pady=(0, 10))

        btn_ctrl_row = ttk.Frame(frm_top_ctrl)
        btn_ctrl_row.pack(fill="x")

        self.btn_toggle = tk.Button(
            btn_ctrl_row,
            text="▶ 매크로 시작 (F8)",
            font=("맑은 고딕", 11, "bold"),
            bg="#198754",
            fg="white",
            activebackground="#157347",
            activeforeground="white",
            relief="flat",
            padx=14,
            pady=8,
            cursor="hand2",
            command=self.toggle_macro,
        )
        self.btn_toggle.pack(side="left", fill="x", expand=True, padx=(0, 6))

        self.btn_test = tk.Button(
            btn_ctrl_row,
            text="⚡ 지금 1회 즉시 테스트",
            font=("맑은 고딕", 10, "bold"),
            bg="#0d6efd",
            fg="white",
            activebackground="#0b5ed7",
            activeforeground="white",
            relief="flat",
            padx=12,
            pady=8,
            cursor="hand2",
            command=self.run_once_test,
        )
        self.btn_test.pack(side="right")

        self.lbl_status = ttk.Label(
            frm_top_ctrl,
            text="상태: 대기 중 (로블록스 창 선택 후 [매크로 시작]을 누르세요)",
            font=("맑은 고딕", 9, "bold"),
            foreground="#333333",
        )
        self.lbl_status.pack(anchor="w", pady=(8, 0))

        # --------------------------------------------------
        # 1. 대상 로블록스 창 선택
        # --------------------------------------------------
        frm_target = ttk.LabelFrame(
            main_frame, text="1. 대상 로블록스 창 선택", padding=10
        )
        frm_target.pack(fill="x", pady=(0, 10))
        frm_target.columnconfigure(0, weight=1)

        self.cmb_windows = ttk.Combobox(frm_target, state="readonly", font=("맑은 고딕", 9))
        self.cmb_windows.grid(row=0, column=0, sticky="ew", padx=(0, 8))

        btn_refresh = ttk.Button(
            frm_target, text="🔄 창 새로고침", command=self.refresh_windows
        )
        btn_refresh.grid(row=0, column=1, sticky="e")

        # --------------------------------------------------
        # 2. 로블록스 창 숨기기 (스텔스 모드)
        # --------------------------------------------------
        frm_stealth = ttk.LabelFrame(
            main_frame, text="2. 로블록스 화면 숨기기 (스텔스 기능)", padding=10
        )
        frm_stealth.pack(fill="x", pady=(0, 10))
        frm_stealth.columnconfigure(0, weight=1)
        frm_stealth.columnconfigure(1, weight=1)

        lbl_info = ttk.Label(
            frm_stealth,
            text="• PC 로블록스는 창을 아예 '최소화'하면 게임 엔진이 키/마우스 입력을 무시합니다.\n"
            "• 대신 [스텔스 숨김]을 누르면 창이 투명해지고 다른 창 맨 뒤로 숨겨져서\n"
            "  화면을 가리지 않고 유튜브 시청이나 다른 작업을 편하게 할 수 있습니다.",
            foreground="#00509e",
            justify="left",
        )
        lbl_info.grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 8))

        ttk.Button(
            frm_stealth,
            text="👻 스텔스 숨김 (투명화 + 맨 뒤로)",
            command=self.apply_stealth_mode,
        ).grid(row=1, column=0, sticky="ew", padx=(0, 4))

        ttk.Button(
            frm_stealth,
            text="👁 원래대로 복구 (화면 보이기)",
            command=self.restore_window_mode,
        ).grid(row=1, column=1, sticky="ew", padx=(4, 0))

        # 투명도 조절 슬라이더
        opacity_row = ttk.Frame(frm_stealth)
        opacity_row.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        opacity_row.columnconfigure(1, weight=1)

        ttk.Label(opacity_row, text="수동 투명도:").grid(row=0, column=0, sticky="w")
        self.opacity_var = tk.IntVar(value=100)
        scl_opacity = ttk.Scale(
            opacity_row,
            from_=5,
            to=100,
            orient="horizontal",
            variable=self.opacity_var,
            command=self.on_opacity_change,
        )
        scl_opacity.grid(row=0, column=1, sticky="ew", padx=8)
        self.lbl_opacity = ttk.Label(opacity_row, text="100% (불투명)", width=13)
        self.lbl_opacity.grid(row=0, column=2, sticky="e")

        # --------------------------------------------------
        # 3. 터치/입력 방식 및 주기 설정
        # --------------------------------------------------
        frm_config = ttk.LabelFrame(
            main_frame, text="3. 터치/입력 방식 및 실행 주기 설정", padding=10
        )
        frm_config.pack(fill="x", pady=(0, 10))

        self.mode_var = tk.StringVar(value="instant_return")
        ttk.Radiobutton(
            frm_config,
            text="[권장] 0.15초 순간 입력 후 원래 작업 창 & 마우스 위치 즉시 복귀 (100% 작동 보장)",
            variable=self.mode_var,
            value="instant_return",
        ).pack(anchor="w", pady=2)

        ttk.Radiobutton(
            frm_config,
            text="[비활성] 창 전환 없이 백그라운드 신호(PostMessage)만 전송 (창 전환 없음)",
            variable=self.mode_var,
            value="post_message",
        ).pack(anchor="w", pady=2)

        ttk.Separator(frm_config, orient="horizontal").pack(fill="x", pady=8)

        # 입력 동작 선택 (체크박스 잘림 방지)
        ttk.Label(
            frm_config,
            text="실행할 터치/키 입력 동작 (중복 선택 가능):",
            font=("맑은 고딕", 9, "bold"),
        ).pack(anchor="w", pady=(0, 4))

        act_row = ttk.Frame(frm_config)
        act_row.pack(fill="x", pady=(0, 6))

        self.act_jump = tk.BooleanVar(value=True)
        self.act_move = tk.BooleanVar(value=True)
        self.act_click = tk.BooleanVar(value=True)

        ttk.Checkbutton(
            act_row, text="스페이스바 (점프)", variable=self.act_jump
        ).pack(side="left", padx=(0, 12))
        ttk.Checkbutton(
            act_row, text="W/S 키 (앞뒤 움직임)", variable=self.act_move
        ).pack(side="left", padx=(0, 12))
        ttk.Checkbutton(
            act_row, text="마우스 좌클릭 (화면 중앙 터치)", variable=self.act_click
        ).pack(side="left")

        ttk.Separator(frm_config, orient="horizontal").pack(fill="x", pady=8)

        # 실행 주기 설정
        interval_row = ttk.Frame(frm_config)
        interval_row.pack(fill="x", pady=(0, 6))

        ttk.Label(
            interval_row, text="실행 주기(초):", font=("맑은 고딕", 9, "bold")
        ).pack(side="left")
        self.interval_var = tk.StringVar(value="180")
        ent_interval = ttk.Entry(
            interval_row,
            textvariable=self.interval_var,
            width=8,
            justify="center",
            font=("맑은 고딕", 9),
        )
        ent_interval.pack(side="left", padx=8)
        ttk.Label(
            interval_row,
            text="초마다 자동 입력 (20분 잠수 튕김 방지는 180초~600초 권장)",
            foreground="#555555",
        ).pack(side="left")

        # 빠른 주기 선택 버튼 (4열 균등 배치로 잘림 방지)
        preset_row = ttk.Frame(frm_config)
        preset_row.pack(fill="x", pady=(2, 6))
        for i in range(4):
            preset_row.columnconfigure(i, weight=1)

        presets = [
            ("테스트 (5초)", 5),
            ("1분 (60초)", 60),
            ("3분 (180초)", 180),
            ("10분 (600초)", 600),
        ]
        for idx, (label, sec) in enumerate(presets):
            ttk.Button(
                preset_row,
                text=label,
                command=lambda s=sec: self.interval_var.set(str(s)),
            ).grid(row=0, column=idx, sticky="ew", padx=2)

        # 실행 후 다시 숨기기 옵션
        self.hide_after_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            frm_config,
            text="입력 직후 로블록스 창을 다시 맨 뒤로 숨기고 원래 쓰던 창으로 복귀",
            variable=self.hide_after_var,
        ).pack(anchor="w", pady=(4, 0))

        # --------------------------------------------------
        # 4. 작동 로그창
        # --------------------------------------------------
        frm_log = ttk.LabelFrame(main_frame, text="4. 작동 기록 (로그)", padding=8)
        frm_log.pack(fill="both", expand=True)

        self.txt_log = tk.Text(
            frm_log,
            height=5,
            state="disabled",
            bg="#f8f9fa",
            font=("맑은 고딕", 9),
            relief="flat",
        )
        self.txt_log.pack(fill="both", expand=True)

    def log(self, msg):
        timestamp = time.strftime("%H:%M:%S")
        self.txt_log.configure(state="normal")
        self.txt_log.insert("end", f"[{timestamp}] {msg}\n")
        self.txt_log.see("end")
        self.txt_log.configure(state="disabled")

    def refresh_windows(self):
        windows = find_roblox_windows()
        self.window_list = windows
        if windows:
            items = [f"[{hwnd}] {title}" for hwnd, title in windows]
            self.cmb_windows["values"] = items
            self.cmb_windows.current(0)
            self.target_hwnd = windows[0][0]
            self.log(f"로블록스 창 연결됨: {items[0]}")
        else:
            self.cmb_windows["values"] = [
                "실행 중인 로블록스 창을 찾을 수 없습니다"
            ]
            self.cmb_windows.current(0)
            self.target_hwnd = None
            self.log(
                "로블록스 창이 감지되지 않았습니다. 게임 실행 후 [창 새로고침]을 눌러주세요."
            )

    def get_selected_hwnd(self):
        idx = self.cmb_windows.current()
        if hasattr(self, "window_list") and 0 <= idx < len(self.window_list):
            hwnd = self.window_list[idx][0]
            if user32.IsWindow(hwnd):
                return hwnd
        self.refresh_windows()
        if self.window_list:
            return self.window_list[0][0]
        return None

    def on_opacity_change(self, val):
        pct = int(float(val))
        self.lbl_opacity.configure(text=f"{pct}% 투명도")
        hwnd = self.get_selected_hwnd()
        if hwnd:
            set_window_opacity(hwnd, pct)

    def apply_stealth_mode(self):
        hwnd = self.get_selected_hwnd()
        if not hwnd:
            messagebox.showwarning("알림", "먼저 실행 중인 로블록스 창을 선택해주세요.")
            return

        if user32.IsIconic(hwnd):
            user32.ShowWindow(hwnd, SW_RESTORE)
            time.sleep(0.05)

        self.opacity_var.set(8)
        set_window_opacity(hwnd, 8)
        send_window_to_back(hwnd)
        self.lbl_opacity.configure(text="8% (스텔스)")
        self.log("스텔스 숨김 적용: 로블록스 창을 투명화하고 맨 뒤로 보냈습니다.")

    def restore_window_mode(self):
        hwnd = self.get_selected_hwnd()
        if not hwnd:
            return

        if user32.IsIconic(hwnd):
            user32.ShowWindow(hwnd, SW_RESTORE)

        self.opacity_var.set(100)
        set_window_opacity(hwnd, 100)
        self.lbl_opacity.configure(text="100% (불투명)")
        force_foreground(hwnd)
        self.log("로블록스 창을 원래대로(불투명/맨 앞으로) 복구했습니다.")

    def perform_afk_action(self, hwnd):
        """선택된 모드에 따라 로블록스에 잠수 방지 입력을 수행합니다."""
        mode = self.mode_var.get()
        use_jump = self.act_jump.get()
        use_move = self.act_move.get()
        use_click = self.act_click.get()

        if not (use_jump or use_move or use_click):
            self.root.after(
                0,
                lambda: self.log(
                    "경고: 선택된 입력 동작이 없습니다. 최소 1개 이상 체크해주세요."
                ),
            )
            return

        if mode == "post_message":
            send_background_postmessage(hwnd, use_jump, use_move, use_click)
            self.root.after(
                0,
                lambda: self.log(
                    "비활성(PostMessage) 신호 전송 완료 (점프/이동/클릭)"
                ),
            )
            return

        # [권장] 순간 포커스 전환 후 원래 창/마우스 위치 즉시 복귀
        prev_fg_hwnd = user32.GetForegroundWindow()
        prev_cursor = POINT()
        user32.GetCursorPos(ctypes.byref(prev_cursor))
        was_minimized = bool(user32.IsIconic(hwnd))

        # 1. 로블록스 창 순간 활성화
        force_foreground(hwnd)
        time.sleep(0.08)

        # 2. 설정된 동작 수행
        if use_jump:
            send_hardware_key(VK_SPACE, hold_time=0.05)
            time.sleep(0.03)

        if use_move:
            send_hardware_key(VK_W, hold_time=0.05)
            time.sleep(0.03)
            send_hardware_key(VK_S, hold_time=0.05)
            time.sleep(0.03)

        if use_click:
            send_hardware_click_in_window(hwnd)
            time.sleep(0.03)

        # 3. 원래 마우스 위치 복원
        user32.SetCursorPos(prev_cursor.x, prev_cursor.y)

        # 4. 로블록스 창 다시 뒤로 숨기기 및 원래 작업하던 창 복원
        if self.hide_after_var.get():
            if was_minimized:
                user32.ShowWindow(hwnd, SW_MINIMIZE)
            else:
                send_window_to_back(hwnd)

            if prev_fg_hwnd and prev_fg_hwnd != hwnd and user32.IsWindow(prev_fg_hwnd):
                force_foreground(prev_fg_hwnd)

        self.root.after(
            0,
            lambda: self.log(
                "잠수 방지 입력 완료 (원래 작업 창 및 마우스 위치 복원됨)"
            ),
        )

    def run_once_test(self):
        hwnd = self.get_selected_hwnd()
        if not hwnd:
            messagebox.showwarning("알림", "실행 중인 로블록스 창을 찾을 수 없습니다.")
            return
        threading.Thread(
            target=self.perform_afk_action, args=(hwnd,), daemon=True
        ).start()

    def toggle_macro(self):
        if self.running:
            self.running = False
            self.btn_toggle.configure(
                text="▶ 매크로 시작 (F8)",
                bg="#198754",
                activebackground="#157347",
            )
            self.lbl_status.configure(
                text="상태: 정지됨 (다시 시작하려면 [매크로 시작] 또는 F8 키를 누르세요)"
            )
            self.log("매크로가 중지되었습니다.")
        else:
            hwnd = self.get_selected_hwnd()
            if not hwnd:
                messagebox.showwarning(
                    "알림",
                    "실행 중인 로블록스 창을 찾을 수 없습니다.\n로블록스 실행 후 [창 새로고침]을 눌러주세요.",
                )
                return

            try:
                interval = float(self.interval_var.get())
                if interval < 1:
                    raise ValueError
            except ValueError:
                messagebox.showerror("오류", "실행 주기는 1초 이상의 숫자로 입력해주세요.")
                return

            self.running = True
            self.btn_toggle.configure(
                text="■ 매크로 정지 (F8)",
                bg="#dc3545",
                activebackground="#bb2d3b",
            )
            self.log(f"매크로 시작됨 (실행 주기: {int(interval)}초)")
            threading.Thread(target=self._macro_loop, daemon=True).start()

    def _macro_loop(self):
        hwnd = self.get_selected_hwnd()
        if hwnd:
            self.perform_afk_action(hwnd)

        while self.running:
            try:
                base_interval = float(self.interval_var.get())
            except ValueError:
                base_interval = 180.0

            jitter = random.uniform(-2.0, 2.0) if base_interval >= 10 else 0
            wait_sec = max(1.0, base_interval + jitter)
            self.next_run_time = time.time() + wait_sec

            while self.running and time.time() < self.next_run_time:
                remain = int(self.next_run_time - time.time())
                self.root.after(
                    0,
                    lambda r=remain: self.lbl_status.configure(
                        text=f"상태: 작동 중 — 다음 자동 터치/입력까지 {r}초 남음 (정지: F8)"
                    ),
                )
                time.sleep(0.5)

            if not self.running:
                break

            hwnd = self.get_selected_hwnd()
            if hwnd:
                self.perform_afk_action(hwnd)
            else:
                self.root.after(
                    0, lambda: self.log("경고: 로블록스 창이 닫혔거나 찾을 수 없습니다.")
                )

    def _register_hotkey_checker(self):
        """전역 F8 단축키 감지 (GetAsyncKeyState 활용)"""
        VK_F8 = 0x77
        self._f8_prev = False

        def check_key():
            state = user32.GetAsyncKeyState(VK_F8) & 0x8000
            if state and not self._f8_prev:
                self.toggle_macro()
            self._f8_prev = bool(state)
            self.root.after(100, check_key)

        self.root.after(100, check_key)


if __name__ == "__main__":
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass

    root = tk.Tk()
    app = RobloxAFKMacroApp(root)

    def on_closing():
        hwnd = app.get_selected_hwnd()
        if hwnd:
            try:
                set_window_opacity(hwnd, 100)
            except Exception:
                pass
        app.running = False
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_closing)
    root.mainloop()
