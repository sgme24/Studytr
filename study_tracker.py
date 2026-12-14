import ctypes
import datetime
import json
import math
import os
import re
import random
import shutil
import sys
import threading
import time
import tkinter as tk
from tkinter import ttk, messagebox

import cloud_sync

# Windows 작업표시줄 고유 앱 ID 설정
try:
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("antigravity.studytracker.app.1")
except Exception:
    pass

# High-DPI 화질 설정 (네이티브 해상도 & 폰트 선명도 유지)
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(BASE_DIR, "study_data.json")
SYNC_CONFIG_FILE = os.path.join(BASE_DIR, "cloud_sync_config.json")
ICON_FILE = os.path.join(BASE_DIR, "study_tracker.ico")

# ==============================================================================
# 미니멀 블랙 & 그레이 테마 팔레트
# ==============================================================================
BG_MAIN = "#0A0A0A"       # 메인 다크 블랙
BG_PANEL = "#141414"      # 패널 차콜 그레이
BG_BTN = "#262626"        # 기본 버튼 배경
BG_BTN_HOVER = "#363636"  # 버튼 호버
BORDER_COL = "#282828"    # 테두리
TEXT_MAIN = "#F5F5F5"     # 메인 텍스트
TEXT_SUB = "#A3A3A3"      # 보조 텍스트
TEXT_MUTED = "#6E6E6E"    # 흐린 텍스트
ACCENT_WHITE = "#E5E5E5"  # 강조 버튼 배경

# 집중 세션 · 일일 미션 · 업적
ACHIEVEMENTS = (
    ("first_hour", "누적 1시간"), ("streak_3", "3일 연속"), ("streak_7", "7일 연속"), ("streak_14", "14일 연속"),
    ("streak_30", "30일 연속"), ("day_6h", "하루 6시간"), ("day_10h", "하루 10시간"),
    ("battle_win_1", "라이벌전 첫 승"), ("tier_master", "Master 달성"),
)

# ==============================================================================
# 랭크 시스템 (순공시간 min(분) 직결 · 8주 한 시즌 기준: 6,000 min(100h) Legendary / 11,000 min(183.3h) Legendary ★5)
# ==============================================================================
ROMAN_LOL = ["IV", "III", "II", "I"]

RANK_TIERS_META = [
    {"tier_idx": 0, "name": "Rookie",      "step_min": 75,   "divisions": 4, "daily_goal_min": 30,  "base_color": "#52525B", "accent_color": "#A1A1AA", "dark_color": "#18181B"},  # 0 ~ 300 RP (0~5h) -> 일 30분
    {"tier_idx": 1, "name": "Veteran",     "step_min": 150,  "divisions": 4, "daily_goal_min": 60,  "base_color": "#71717A", "accent_color": "#E4E4E7", "dark_color": "#27272A"},  # 300 ~ 900 RP (5~15h) -> 일 60분
    {"tier_idx": 2, "name": "Elite",       "step_min": 225,  "divisions": 4, "daily_goal_min": 90,  "base_color": "#A16207", "accent_color": "#FDE047", "dark_color": "#291D0A"},  # 900 ~ 1,800 RP (15~30h) -> 일 90분
    {"tier_idx": 3, "name": "Pro",         "step_min": 300,  "divisions": 4, "daily_goal_min": 120, "base_color": "#0284C7", "accent_color": "#7DD3FC", "dark_color": "#0C2536"},  # 1,800 ~ 3,000 RP (30~50h) -> 일 120분
    {"tier_idx": 4, "name": "Master",      "step_min": 1200, "divisions": 1, "daily_goal_min": 150, "base_color": "#7E22CE", "accent_color": "#D8B4FE", "dark_color": "#240F36"},  # 3,000+ RP (50h+, 마스터 통합 LP 래더) -> 일 150분
    {"tier_idx": 5, "name": "Grandmaster", "step_min": 1200, "divisions": 1, "daily_goal_min": 180, "base_color": "#BE123C", "accent_color": "#FDA4AF", "dark_color": "#330A14"},  # 4,200+ RP (70h+) & 서버 TOP 500 -> 일 180분
    {"tier_idx": 6, "name": "Legendary",   "step_min": 900,  "divisions": 1, "daily_goal_min": 210, "base_color": "#D97706", "accent_color": "#FEF08A", "dark_color": "#3B1111"},  # 5,400+ RP (90h+) & 서버 TOP 100 -> 일 210분(3.5h)
]

# 전설 성급별 듀얼 컷오프: (성급, 최소 RP, 서버 등수 컷오프)
LEGENDARY_STAR_THRESHOLDS = [
    (1, 5400, 100),  # 피라미드: ★1 51~100위 / ★2 26~50 / ★3 11~25 / ★4 4~10 / ★5 1~3위
    (2, 6300,  50),
    (3, 7200,  25),
    (4, 8100,  10),
    (5, 9000,   3),
]
GM_RANK_CUT, LEGEND_RANK_CUT = 500, 100

ALL_RANKS = []
_accum_min = 0
for tm in RANK_TIERS_META:
    if tm.get("divisions", 4) == 4:
        for sub_idx, rom in enumerate(ROMAN_LOL):
            ALL_RANKS.append({
                "tier_idx": tm["tier_idx"], "tier_name": tm["name"], "daily_goal_min": tm["daily_goal_min"],
                "sub_idx": sub_idx + 1, "sub_roman": rom, "full_name": f"{tm['name']} {rom}",
                "min_m": _accum_min, "max_m": _accum_min + tm["step_min"],
                "base_color": tm["base_color"], "accent_color": tm["accent_color"], "dark_color": tm["dark_color"],
            })
            _accum_min += tm["step_min"]
    else:
        is_leg = (tm["name"] == "Legendary")
        max_m = 999999999 if is_leg else (_accum_min + tm["step_min"])
        ALL_RANKS.append({
            "tier_idx": tm["tier_idx"], "tier_name": tm["name"], "daily_goal_min": tm["daily_goal_min"],
            "sub_idx": 5 if is_leg else (4 if tm["tier_idx"] == 5 else 3),
            "sub_roman": "★" if is_leg else ("GM" if tm["tier_idx"] == 5 else "M"),
            "full_name": tm["name"], "min_m": _accum_min, "max_m": max_m,
            "base_color": tm["base_color"], "accent_color": tm["accent_color"], "dark_color": tm["dark_color"],
        })
        if not is_leg:
            _accum_min = max_m


def _hex_to_rgb(h: str):
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _rgb_to_hex(r: float, g: float, b: float) -> str:
    return f"#{max(0, min(255, int(round(r)))):02X}{max(0, min(255, int(round(g)))):02X}{max(0, min(255, int(round(b)))):02X}"


def _mix(c1: str, c2: str, t: float) -> str:
    """c1 → c2 선형 혼합 (t=0이면 c1)"""
    r1, g1, b1 = _hex_to_rgb(c1)
    r2, g2, b2 = _hex_to_rgb(c2)
    return _rgb_to_hex(r1 + (r2 - r1) * t, g1 + (g2 - g1) * t, b1 + (b2 - b1) * t)
def sample_gradient(palette: list, phase: float) -> str:
    """palette 내 색상들을 phase(0.0~1.0 주기)에 따라 부드럽게 선형 보간하여 반환"""
    n = len(palette)
    if n <= 1:
        return palette[0] if n == 1 else "#FFFFFF"
    pos = (phase % 1.0) * n
    idx1 = int(math.floor(pos)) % n
    frac = pos - math.floor(pos)
    r1, g1, b1 = _hex_to_rgb(palette[idx1])
    r2, g2, b2 = _hex_to_rgb(palette[(idx1 + 1) % n])
    return _rgb_to_hex(r1 + (r2 - r1) * frac, g1 + (g2 - g1) * frac, b1 + (b2 - b1) * frac)


# 성급별 그라데이션 팔레트 정의 (★0 기본 -> ★1~★4 진화 -> ★5 풀 무지개 프리즘)
LEGENDARY_STAR_PALETTES = {
    0: {"base": ["#D97706"], "accent": ["#FEF08A"], "dark": "#2E1605", "speed": 0.0},
    1: {"base": ["#F59E0B", "#EA580C", "#FB7185", "#F59E0B"], "accent": ["#FEF08A", "#FFEDD5", "#FECDD3", "#FEF08A"], "dark": "#331407", "speed": 0.008},
    2: {"base": ["#10B981", "#06B6D4", "#84CC16", "#0EA5E9"], "accent": ["#A7F3D0", "#CFFAFE", "#ECFCCB", "#BAE6FD"], "dark": "#042825", "speed": 0.011},
    3: {"base": ["#2563EB", "#6366F1", "#A855F7", "#EC4899", "#06B6D4"], "accent": ["#DBEAFE", "#E0E7FF", "#F3E8FF", "#FCE7F3", "#CFFAFE"], "dark": "#0F1035", "speed": 0.014},
    4: {"base": ["#EC4899", "#8B5CF6", "#06B6D4", "#10B981", "#F59E0B", "#F43F5E"], "accent": ["#FCE7F3", "#EDE9FE", "#CFFAFE", "#D1FAE5", "#FEF3C7", "#FFE4E6"], "dark": "#1D0B30", "speed": 0.018},
    5: {"base": ["#FF2A54", "#FF8800", "#FFE600", "#00F57A", "#00E5FF", "#3B66FF", "#D946EF"], "accent": ["#FFFFFF", "#FFF7D6", "#E6FFFA", "#EBF4FF", "#F8E8FF", "#FFE8EE", "#FFFFFF"], "dark": "#09090E", "speed": 0.025},
}


def get_legendary_gradient_bundle(leg_lv: int, anim_tick: int) -> dict:
    spec = LEGENDARY_STAR_PALETTES[min(5, max(0, int(leg_lv)))]
    phase, b_pal, a_pal = anim_tick * spec["speed"], spec["base"], spec["accent"]
    return {
        "col_main": sample_gradient(b_pal, phase),
        "col_top":  sample_gradient(b_pal, phase + 0.18),
        "col_mid":  sample_gradient(b_pal, phase + 0.36),
        "col_sub":  sample_gradient(b_pal, phase + 0.54),
        "col_core": sample_gradient(b_pal, phase + 0.72),
        "acc_main": sample_gradient(a_pal, phase),
        "acc_top":  sample_gradient(a_pal, phase + 0.25),
        "acc_sub":  sample_gradient(a_pal, phase + 0.50),
        "dark":     spec["dark"],
    }


def replace_with_retry(src: str, dst: str):
    """os.replace. 위젯/백신이 dst를 읽는 순간에는 Windows가 거부(WinError 5)하므로 잠깐 다시 시도."""
    for attempt in range(10):
        try:
            return os.replace(src, dst)
        except PermissionError:
            if attempt == 9:
                raise
            time.sleep(0.05)


def resort_by_minutes(entries: list):
    """배틀 라이벌의 점수는 실시간으로 오르므로 점수순으로 다시 세우고 등수를 그 순서대로 다시 매긴다."""
    ranks = sorted(e["rank_pos"] for e in entries)
    entries.sort(key=lambda e: (e["minutes"], e["is_me"]), reverse=True)
    for entry, rank in zip(entries, ranks):
        entry["rank_pos"] = rank


class ReusingCanvas(tk.Canvas):
    """delete("all") 후 다시 그릴 때 도형을 재사용한다.
    Tk 9.0은 지운 도형의 메모리를 다 돌려주지 않아, 30FPS로 새로 만들면 시간당 1GB씩 는다."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._pool, self._used = {}, {}

    def delete(self, *tags):
        if tags != ("all",):  # 일부 삭제는 풀이 깨지므로 지원하지 않는다
            raise ValueError("ReusingCanvas supports only delete('all')")
        self.itemconfigure("all", state="hidden")
        self._used = {}

    def _create(self, item_type, args, kw):
        # 옵션 이름까지 같은 도형끼리만 재사용해야 이전 옵션이 남지 않는다
        key = (item_type, tuple(sorted(kw)))
        pool = self._pool.setdefault(key, [])
        n = self._used.get(key, 0)
        self._used[key] = n + 1
        if n == len(pool):
            pool.append(super()._create(item_type, args, kw))
        else:
            self.coords(pool[n], *args)
            self.itemconfigure(pool[n], state="normal", **kw)
            self.tag_raise(pool[n])  # 그리는 순서 = 쌓이는 순서
        return pool[n]


def get_rank_info(total_mins: int, anim_tick: int = 0, server_rank: int = None):
    mins = max(0, int(total_mins))

    # 1) Rookie ~ Pro (0 ~ 2,999 RP): 4단계 디비전 (IV ~ I), 각 100 LP 정규화
    if mins < 3000:
        for r in ALL_RANKS:
            if r["tier_idx"] < 4 and r["min_m"] <= mins < r["max_m"]:
                step_span = max(1, r["max_m"] - r["min_m"])
                cur_in = mins - r["min_m"]
                return {
                    **r, "leg_lv": 0, "badge_text": r["full_name"].upper(),
                    "cur_lp": min(99, int((cur_in * 100) // step_span)), "req_lp": 100,
                }, cur_in, step_span, mins

    # 2) Master+ 통합 에이펙스 래더 (3,000+ RP = 0+ LP, 최소 RP + 실시간 서버 등수 듀얼 컷오프)
    apex_lp = mins - 3000
    if mins >= 5400 and (server_rank is None or server_rank <= LEGEND_RANK_CUT):
        leg_base = next(r for r in ALL_RANKS if r["tier_idx"] == 6)
        leg_lv = max(slv for slv, req_rp, req_rk in LEGENDARY_STAR_THRESHOLDS if mins >= req_rp and (server_rank is None or server_rank <= req_rk))
        if leg_lv < 5:
            cur_floor, next_ceil = LEGENDARY_STAR_THRESHOLDS[leg_lv - 1][1], LEGENDARY_STAR_THRESHOLDS[leg_lv][1]
            leg_step = max(1, next_ceil - cur_floor)
            cur_in_leg = min(leg_step, max(0, mins - cur_floor))
        else:
            leg_step, cur_in_leg = 1000, max(0, mins - 9000) % 1000 or 1000

        full_name = "Legendary" if leg_lv == 0 else f"Legendary ★{leg_lv}"
        grad = get_legendary_gradient_bundle(leg_lv, anim_tick)
        return {
            **leg_base, "leg_lv": leg_lv, "full_name": full_name, "badge_text": full_name.upper(),
            "base_color": grad["col_main"], "accent_color": grad["acc_main"], "dark_color": grad["dark"],
            "grad": grad, "cur_lp": apex_lp, "req_lp": leg_step,
        }, cur_in_leg, leg_step, mins

    can_gm = mins >= 4200 and (server_rank is None or server_rank <= GM_RANK_CUT)
    t_idx, floor_m, badge = (5, 4200, "GRANDMASTER") if can_gm else (4, 3000, "MASTER")
    base = next(r for r in ALL_RANKS if r["tier_idx"] == t_idx)
    cur_in = min(1200, max(0, mins - floor_m))
    return {**base, "leg_lv": 0, "badge_text": badge, "cur_lp": apex_lp, "req_lp": 1200}, cur_in, 1200, mins


# ==============================================================================
# 가상 서버 리더보드 시스템 (서버 전체 유저 분포 + 고정 랭크 유저 생성 & 이름 커스텀)
# ==============================================================================
RIVAL_HANDLE_POOL = [
    ("Newton",       "steady",   1.28),
    ("Einstein",     "sprinter", 1.22),
    ("Euler",        "steady",   1.16),
    ("Gauss",        "grinder",  1.12),
    ("Aristotle",    "night",    1.08),
    ("Plato",        "steady",   1.05),
    ("Socrates",     "morning",  1.02),
    ("Turing",       "grinder",  0.99),
    ("Feynman",      "steady",   0.96),
    ("Descartes",    "night",    0.93),
    ("Curie",        "sprinter", 0.90),
    ("Pascal",       "morning",  0.86),
    ("Galileo",      "steady",   0.82),
    ("Leibniz",      "grinder",  0.78),
    ("Riemann",      "night",    0.74),
    ("Kant",         "steady",   0.70),
    ("Nietzsche",    "morning",  0.65),
    ("Spinoza",      "sprinter", 0.60),
    ("Maxwell",      "steady",   0.54),
    ("Bohr",         "night",    0.48),
    ("Heisenberg",   "morning",  0.42),
    ("Schrodinger",  "steady",   0.35),
    ("Darwin",       "sprinter", 0.27),
    ("Copernicus",   "steady",   0.18),
    ("Kepler",       "steady",   1.04),
    ("Hawking",      "night",    0.95),
    ("Poincare",     "grinder",  1.10),
    ("Hilbert",      "morning",  0.88),
    ("Fermat",       "sprinter", 0.92),
    ("Lagrange",     "steady",   0.85),
    ("Laplace",      "night",    0.79),
    ("Fourier",      "morning",  0.73),
    ("Cauchy",       "steady",   0.68),
    ("Bernoulli",    "sprinter", 0.62),
    ("Gödel",        "grinder",  1.15),
    ("Russell",      "steady",   1.01),
    ("Wittgenstein", "morning",  0.83),
    ("Locke",        "night",    0.97),
    ("Hume",         "steady",   0.76),
    ("Rousseau",     "sprinter", 0.89),
    ("Hegel",        "morning",  0.64),
    ("Schopenhauer", "grinder",  1.07),
    ("Kierkegaard",  "steady",   0.81),
    ("Heidegger",    "night",    0.94),
]

# 서버 TOP 20 최상위 랭커 기본 이름 (CODM 프로 선수 로스터 - 사용자가 변경 가능)
TOP_HANDLE_POOL = [
    "OUG.Tectonic", "Wolves.Rise", "Wolves.Zai", "Wolves.Xuan", "OUG.Vague",
    "Q9.Ouling", "Elevate.Peejay", "Wolves.Nian", "OUG.Jezz", "Q9.Yzz",
    "Elevate.Viper", "Wolves.Ming", "OUG.Marsh", "Q9.Sun", "Elevate.Ken",
    "Wolves.An", "OUG.Solo", "Q9.XX", "Elevate.Kevs", "Q9.Tiny",
]

# 서버 8주(56일) 시즌 공부시간 분포 모델 (Weibull 분포):  P(시간 > m) = exp(-(m / scale)^k)
#  - 8주(56일) 완주 시점 기준 (인구 ~17만 명):
#    · 서버 1위 ≈ 14,600 RP / 3위(★5 컷) ≈ 13,450 / 10위(★4) ≈ 12,150 / 25위(★3) ≈ 11,150
#    · 50위(★2) ≈ 10,400 / 100위(Legendary 컷) ≈ 9,600 / 500위(Grandmaster 컷) ≈ 7,800
#    · 상위 %는 인구와 무관 (상위 10% ≈ Pro, 중앙값 ≈ Elite)
#  - 시즌 1일차부터 56일차(그리고 그 이후 수년간)까지 실제 경과 일수·시간에 비례하여 전 서버 AI 유저들의 누적 시간이 실시간 증가함!
SERVER_DIST_K = 1.15
SERVER_DIST_SCALE = 1680.0
SEASON_DAYS = 56


def server_population(season: int) -> int:
    return 10 * (15000 + (int(season) * 7919) % 6000)  # ~17만 명: 상위 %는 그대로, 등수 기반 티어(GM/Legendary)만 어려워짐


def default_server_user_name(slot_rank: int, season: int = 1) -> str:
    """서버 각 순위 슬롯(1위 ~ N위)의 고유 기본 닉네임 생성 (내가 올라가면 아래 순위 유저는 멀어지고 새 순위 유저가 등장)"""
    if 1 <= slot_rank <= len(TOP_HANDLE_POOL):
        return TOP_HANDLE_POOL[slot_rank - 1]
    h = (slot_rank * 2654435761 + int(season) * 9973) & 0xFFFFFFFF
    base_handle = RIVAL_HANDLE_POOL[h % len(RIVAL_HANDLE_POOL)][0].split("_")[0].split(".")[0]
    suffix = ((h >> 8) % 89) + 10
    return f"{base_handle}_{suffix:02d}"


def default_server_user_style(slot_rank: int) -> str:
    styles = ("steady", "grinder", "sprinter", "night", "morning")
    return styles[(slot_rank * 13 + 5) % len(styles)]


def intraday_progress_fraction(now_dt: datetime.datetime = None, style: str = "steady") -> float:
    """하루(00:00~24:00) 중 현재 시각까지 AI 유저가 오늘 목표 공부량의 몇 %를 달성했는지 반환 (단조 증가)"""
    now_dt = now_dt or datetime.datetime.now()
    mins_today = now_dt.hour * 60 + now_dt.minute + now_dt.second / 60.0
    h = mins_today / 60.0
    if style == "morning":
        # 아침형: 새벽 5시~오후 6시 집중
        if h < 5.0:
            return 0.02 * (h / 5.0)
        elif h < 14.0:
            return 0.02 + 0.68 * ((h - 5.0) / 9.0)
        else:
            return 0.70 + 0.30 * ((h - 14.0) / 10.0)
    elif style == "night":
        # 올빼미형: 심야(00~02시) 및 저녁(18~24시) 집중
        if h < 2.5:
            return 0.14 * (h / 2.5)
        elif h < 10.0:
            return 0.14 + 0.04 * ((h - 2.5) / 7.5)
        elif h < 18.0:
            return 0.18 + 0.32 * ((h - 10.0) / 8.0)
        else:
            return 0.50 + 0.50 * ((h - 18.0) / 6.0)
    else:
        # 일반/꾸준형: 00~06시 완만, 06~24시 본격 누적
        if h < 6.0:
            return 0.06 * (h / 6.0)
        else:
            return 0.06 + 0.94 * ((h - 6.0) / 18.0)


SEMESTER_DAYS = 16 * 7


def vacation_goal(mins: int) -> int:
    """방학 일일 기준: 학기의 2/3 (최소 30분)."""
    return max(30, mins * 2 // 3)


def semester_start(year: int, month: int) -> datetime.date:
    """개강일: 3/2 또는 9/1, 주말·삼일절 대체공휴일이면 다음날로."""
    # shortcut: 임시공휴일은 모름. 생기면 여기에 날짜 추가
    d = datetime.date(year, month, 2 if month == 3 else 1)
    samil = datetime.date(year, 3, 1)
    substitute = samil + datetime.timedelta(days=7 - samil.weekday()) if samil.weekday() >= 5 else None
    while d.weekday() >= 5 or d == substitute:
        d += datetime.timedelta(days=1)
    return d


def season_window(day: datetime.date):
    """day가 속한 시즌의 (이름, 시작일, 마지막일). 학기 16주, 방학은 다음 개강 전날까지."""
    for year, month in ((day.year, 9), (day.year, 3), (day.year - 1, 9)):
        start = semester_start(year, month)
        if day >= start:
            break
    end = start + datetime.timedelta(days=SEMESTER_DAYS - 1)
    if day <= end:
        return f"{year}-{1 if month == 3 else 2} 학기", start, end
    nxt = semester_start(year, 9) if month == 3 else semester_start(year + 1, 3)
    vacation = "여름방학" if month == 3 else "겨울방학"
    return f"{year} {vacation}", end + datetime.timedelta(days=1), nxt - datetime.timedelta(days=1)


def season_elapsed_days(start_date_str, now_dt: datetime.datetime = None) -> float:
    """시즌 시작일로부터 경과한 연속 일수(오늘 시간대 진행률 포함) 반환.
    - 1일차(당일 시작)에도 기본 0.45일치에서 시작해 자정 1.0일치까지 자연스럽게 증가
    - 8주(56일)가 지나도 멈추지 않고 계속 선형 증가하여 수년이 지나도 AI 유저들이 매일 공부함"""
    now_dt = now_dt or datetime.datetime.now()
    try:
        start_d = datetime.date.fromisoformat(str(start_date_str)[:10])
    except Exception:
        start_d = now_dt.date()
    cal_days = max(0, (now_dt.date() - start_d).days)
    intra = intraday_progress_fraction(now_dt, "steady")
    if cal_days == 0:
        return 0.45 + 0.55 * intra
    return float(cal_days) + intra


def season_scale_factor(start_date_str, now_dt: datetime.datetime = None) -> float:
    """8주(56일) 기준 현재 시즌 진행 배율 (상한 없음: 56일 이후에도 계속 증가)"""
    elapsed = season_elapsed_days(start_date_str, now_dt)
    return elapsed / float(SEASON_DAYS)


def frac_above_minutes(m: float, s_eff: float) -> float:
    return math.exp(-((max(0.0, m) / s_eff) ** SERVER_DIST_K))


def minutes_at_rank(rank: int, n_pop: int, s_eff: float) -> int:
    p = min(1.0, max(1e-9, rank / n_pop))
    return int(s_eff * ((-math.log(p)) ** (1.0 / SERVER_DIST_K)))


EXACT_RANK_CUTOFF = 100  # 서버 100위 이내부터는 정확한 등수로 표기


def format_server_rank(rank: int, n_pop: int, rp: int = None) -> str:
    if rank <= EXACT_RANK_CUTOFF or (rp is not None and rp >= 3000):
        return f"{rank:,}위"
    p = rank / n_pop * 100.0
    if p < 10:
        return f"상위 {max(0.1, p):.1f}%"
    return f"상위 {int(round(p))}%"


def is_rival_studying_now(rival: dict, now_dt: datetime.datetime = None) -> bool:
    """현재 시각 및 라이벌 성향/시드에 따라 현재 '공부 중' 상태인지 판정 (5분 단위로 자연스럽게 변동)"""
    if now_dt is None:
        now_dt = datetime.datetime.now()
    slot = (now_dt.hour * 12) + (now_dt.minute // 5)
    seed_val = sum(ord(c) * (idx + 3) for idx, c in enumerate(rival.get("name", "R")))
    h = now_dt.hour
    style = rival.get("style", "steady")

    # 시간대별 기본 공부 확률
    if 1 <= h < 6:
        prob = 0.28 if style == "night" else 0.06
    elif 6 <= h < 9:
        prob = 0.62 if style == "morning" else 0.28
    elif 9 <= h < 18:
        prob = 0.58 if style in ("steady", "grinder") else 0.45
    elif 18 <= h < 24:
        prob = 0.68 if style in ("night", "grinder", "sprinter") else 0.50
    else:
        prob = 0.35 if style == "night" else 0.15

    roll = ((seed_val * 37 + slot * 17) % 100) / 100.0
    return roll < prob



def format_hms(seconds: int) -> str:
    seconds = max(0, int(seconds))
    return f"{seconds // 3600:02d}:{(seconds % 3600) // 60:02d}:{seconds % 60:02d}"


def format_hm_short(seconds: int) -> str:
    seconds = max(0, int(seconds))
    if seconds == 0:
        return ""
    h, m = seconds // 3600, (seconds % 3600) // 60
    return f"{h}h {m:02d}m" if h > 0 else (f"{m}m" if m > 0 else f"{seconds}s")


def format_mins_kor(mins: int) -> str:
    h, rem = max(0, int(mins)) // 60, max(0, int(mins)) % 60
    return f"{h}시간 {rem}분" if (h and rem) else (f"{h}시간" if h else f"{rem}분")


# 목표 창에서 바꾸기 전의 기본 D-Day (prep → start까지 막대가 참)
DEFAULT_DDAY = {"title": "시험", "prep": "2026-11-24", "start": "2026-12-15", "end": "2026-12-17"}
LONG_RUN_SEC = 3 * 3600      # 이만큼 연속으로 재면 확인 창
LONG_RUN_GRACE_MS = 600_000  # 응답이 없으면 10분 뒤 자동 정지
BACKUP_KEEP = 14


def exam_progress(today: datetime.date = None, dday: dict = None):
    """(라벨, 경과율 0~1). 끝났으면 None."""
    today = today or datetime.date.today()
    d = dday or DEFAULT_DDAY
    prep, start, end = (datetime.date.fromisoformat(d[k]) for k in ("prep", "start", "end"))
    if today > end:
        return None
    if today >= start:
        return f"📝 {d['title']} 기간 · 화이팅!", 1.0
    passed = (today - prep).days / max(1, (start - prep).days)
    return f"📝 {d['title']} D-{(start - today).days}", min(1.0, max(0.0, passed))


def format_mins_hm(mins: int) -> str:
    h, rem = max(0, int(mins)) // 60, max(0, int(mins)) % 60
    return f"{h}h {rem}m" if (h and rem) else (f"{h}h" if h else f"{rem}m")


class StudyTrackerApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Study Tracker")

        if os.path.exists(ICON_FILE):
            try:
                self.root.iconbitmap(ICON_FILE)
            except Exception:
                pass

        try:
            native_tk_scaling = float(self.root.tk.call("tk", "scaling"))
        except Exception:
            native_tk_scaling = 1.3333333
        self.dpi_scale = max(1.0, native_tk_scaling / 1.3333333)

        win_w = self.S(940)
        win_h = self.S(600)
        scr_w = self.root.winfo_screenwidth()
        scr_h = self.root.winfo_screenheight()
        pos_x = max(20, (scr_w - win_w) // 2)
        pos_y = max(20, (scr_h - win_h) // 2 - self.S(20))
        self.normal_geometry = f"{win_w}x{win_h}+{pos_x}+{pos_y}"
        self.root.geometry(self.normal_geometry)
        self.root.minsize(self.S(840), self.S(520))
        self.root.configure(bg=BG_MAIN)

        self.data = self.load_data()
        if self.data.get("character_name") in ("순공이", "SHADOW", "OPERATOR"):
            self.data["character_name"] = "USER"
            self.save_data()

        self.is_running = False
        self.last_tick_time = None
        self.current_date_str = datetime.date.today().strftime("%Y-%m-%d")
        self.unsaved_sec_accum = 0.0
        self.continuous_sec = 0.0
        self.long_run_win = None
        self._warnings = {}

        today = datetime.date.today()
        self.cal_year = today.year
        self.cal_month = today.month
        self.selected_date_str = self.current_date_str

        self.is_mini_mode = False
        self.lb_filter_mode = "nearby"  # "nearby" (내 점수 근처) | "all" (전체 유저)

        self.anim_tick = 0
        self.particles = []
        self.shockwaves = []
        self.floating_texts = []
        self.celebration_particles = []
        self._raise_event = None
        self._toggle_event = None
        if sys.platform == "win32":
            try:
                self._raise_event = ctypes.windll.kernel32.CreateEventW(
                    None, False, False, "AntigravityStudyTrackerRaiseEvent"
                )
                self._toggle_event = ctypes.windll.kernel32.CreateEventW(
                    None, False, False, "AntigravityStudyTrackerToggleEvent"
                )
            except Exception:
                self._raise_event = None
                self._toggle_event = None

        self.setup_styles()
        self.build_ui()
        self.check_and_run_midnight_settlements(notify=True)
        self.refresh_all_ui()
        self._write_live_status()

        self.update_timer_loop()
        self.update_animation_loop()
        self.root.after(400, lambda: self.sync_cloud_async())

        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    def S(self, px: float) -> int:
        return int(round(px * self.dpi_scale))

    def _center_window(self, win: tk.Toplevel, min_w: int = 0, min_h: int = 0):
        win.update_idletasks()
        rw = max(self.S(min_w), win.winfo_reqwidth())
        rh = max(self.S(min_h), win.winfo_reqheight())
        rx = self.root.winfo_rootx() + (self.root.winfo_width() - rw) // 2
        ry = self.root.winfo_rooty() + (self.root.winfo_height() - rh) // 2
        win.geometry(f"{rw}x{rh}+{max(20, rx)}+{max(20, ry)}")

    def _make_scrollable_list(self, parent: tk.Widget, pad_outer: bool = True):
        """(scroll_canvas, inner_frame) 튜플을 생성·바인딩하여 반환"""
        outer = tk.Frame(parent, bg=BG_PANEL)
        if pad_outer:
            outer.pack(fill="both", expand=True, padx=self.S(16), pady=(0, self.S(14)))
        else:
            outer.pack(fill="both", expand=True)
        canvas = tk.Canvas(outer, bg=BG_PANEL, highlightthickness=0)
        sb = tk.Scrollbar(outer, orient="vertical", command=canvas.yview, bg=BG_PANEL, troughcolor=BG_MAIN, width=self.S(10))
        inner = tk.Frame(canvas, bg=BG_PANEL)
        inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        win_id = canvas.create_window((0, 0), window=inner, anchor="nw")
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(win_id, width=e.width))
        canvas.configure(yscrollcommand=sb.set)
        canvas.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y", padx=(self.S(4), 0))
        return canvas, inner

    # ==========================================================================
    # 데이터 관리
    # ==========================================================================
    def load_data(self) -> dict:
        today_str = datetime.date.today().strftime("%Y-%m-%d")
        default_data = {
            "character_name": "USER",
            "season": 1,
            "season_start_date": today_str,
            "season_history": [],
            "season_seconds": 0,
            "total_exp": 0,
            "rp_bonus": 0,
            "daily_goal_mins": 180,
            "active_battle": None,
            "battle_history": [],
            "slot_rp_mods": {},
            "rp_system_initialized": True,
            "settled_dates": {},
            "records": {},
            "quest_rp": 0,
            "weekly_goal_hours": 35,
            "unlocked_achievements": [],
            "streak_freezes": 1,
            "freeze_used_dates": [],
            "freeze_awarded_weeks": [],
        }
        if os.path.exists(DATA_FILE):
            try:
                with open(DATA_FILE, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                try:
                    shutil.copy2(DATA_FILE, DATA_FILE + ".bak")
                except Exception:
                    pass
                for k, v in default_data.items():
                    loaded.setdefault(k, v)
                for k in ("coins", "owned_items", "equipped_items", "daily_goal_hours", "daily_notes", "subjects", "current_subject"):  # 제거된 기능 잔재
                    loaded.pop(k, None)
                for v in loaded["records"].values():
                    v.pop("memo", None)
                    v.pop("subjects", None)
                if not loaded.get("season_seconds"):
                    total_rec_sec = sum(int(v.get("seconds", 0)) for v in loaded.get("records", {}).values())
                    if total_rec_sec > 0 and loaded.get("season", 1) == 1:
                        loaded["season_seconds"] = total_rec_sec
                if not loaded.get("season_start_date"):
                    active_dates = sorted(k for k, v in loaded.get("records", {}).items() if int(v.get("seconds", 0)) > 0)
                    loaded["season_start_date"] = active_dates[0] if active_dates else today_str
                hist = loaded.get("season_history", [])
                for i, h_item in enumerate(hist, start=1):
                    h_item["season"] = i
                loaded["season"] = len(hist) + 1
                loaded["total_exp"] = max(0, int(loaded.get("season_seconds", 0)) // 60 + int(loaded.get("rp_bonus", 0)))
                rk_tmp, _, _, _ = get_rank_info(loaded["total_exp"])
                loaded["daily_goal_mins"] = int(rk_tmp.get("daily_goal_min", 60))
                return loaded
            except Exception as e:
                # 깨진 파일을 빈 데이터로 덮어쓰지 않도록 옆으로 옮겨 보존 (옮기지 못하면 실행 중단)
                bak = DATA_FILE + datetime.datetime.now().strftime(".broken-%Y%m%d-%H%M%S.bak")
                os.replace(DATA_FILE, bak)
                messagebox.showerror("기록 파일 오류", f"study_data.json을 읽지 못해 새로 시작합니다.\n원본은 보존됨:\n{bak}\n\n({e})")
        return default_data

    # ==========================================================================
    # 가상 서버 경쟁 시뮬레이션
    # ==========================================================================
    def _server_params(self, now_dt: datetime.datetime = None):
        season = int(self.data.get("season", 1))
        n_pop = server_population(season)
        scale_ratio = season_scale_factor(self.data.get("season_start_date"), now_dt)
        s_eff = max(15.0, SERVER_DIST_SCALE * scale_ratio)
        return n_pop, s_eff

    def get_season_day_info(self, now_dt: datetime.datetime = None):
        """(현재 시즌 N일차(정수, 1부터 시작), 현재 주차(1~), 연속 경과일수(float)) 반환"""
        now_dt = now_dt or datetime.datetime.now()
        try:
            start_d = datetime.date.fromisoformat(str(self.data.get("season_start_date", ""))[:10])
        except Exception:
            start_d = now_dt.date()
        day_num = max(1, (now_dt.date() - start_d).days + 1)
        week_num = (day_num - 1) // 7 + 1
        elapsed = season_elapsed_days(self.data.get("season_start_date"), now_dt)
        return day_num, week_num, elapsed

    def get_my_server_rank(self, my_mins: int = None):
        """(내 서버 순위, 서버 인구, 상위 퍼센트) 반환 — slot_rp_mods 변동까지 반영하여 산출"""
        if my_mins is None:
            my_mins = self.get_season_minutes()
        n_pop, s_eff = self._server_params()
        approx = int(n_pop * frac_above_minutes(my_mins, s_eff)) + 1
        lo = max(1, approx - 25)
        hi = min(n_pop - 1, approx + 25)
        rank = hi + 1
        for s in range(lo, hi + 1):
            if my_mins >= minutes_at_rank(s, n_pop, s_eff):
                rank = s
                break
        for sk, mod in self.data.get("slot_rp_mods", {}).items():
            if not str(sk).isdigit() or not mod:
                continue
            sr = int(sk)
            base_m = minutes_at_rank(sr, n_pop, s_eff)
            mod_m = max(0, base_m + int(mod))
            if base_m > my_mins >= mod_m:
                rank -= 1
            elif base_m <= my_mins < mod_m:
                rank += 1
        rank = max(1, min(n_pop - 10, rank))
        return rank, n_pop, rank / n_pop * 100.0

    def _adjust_slot_rp(self, slot_rank: int, delta_rp: int):
        """1:1 배틀 결과에 따라 해당 라이벌 슬롯의 RP 가감 기록"""
        mods = self.data.setdefault("slot_rp_mods", {})
        key = str(int(slot_rank))
        mods[key] = int(mods.get(key, 0)) + int(delta_rp)

    def _slot_minutes(self, slot_rank: int, n_pop: int, s_eff: float) -> int:
        """서버 내 slot_rank번째 유저의 시즌 누적 RP 반환 (slot_rp_mods 반영)"""
        slot_rank = max(1, min(n_pop - 1, int(slot_rank)))
        base = minutes_at_rank(slot_rank, n_pop, s_eff)
        mod = int(self.data.get("slot_rp_mods", {}).get(str(slot_rank), 0))
        return max(0, base + mod)

    def _get_slot_name(self, slot_rank: int) -> str:
        custom_map = self.data.setdefault("custom_rank_names", {})
        key = str(slot_rank)
        if key in custom_map and custom_map[key]:
            return custom_map[key]
        top_names = self.data.get("top_names", [])
        if 1 <= slot_rank <= len(top_names) and top_names[slot_rank - 1]:
            return top_names[slot_rank - 1]
        return default_server_user_name(slot_rank, int(self.data.get("season", 1)))

    def _set_slot_name(self, slot_rank: int, new_name: str):
        custom_map = self.data.setdefault("custom_rank_names", {})
        custom_map[str(slot_rank)] = new_name
        top_names = self.data.setdefault("top_names", list(TOP_HANDLE_POOL))
        if 1 <= slot_rank <= len(top_names):
            top_names[slot_rank - 1] = new_name

    def ensure_rivals_initialized(self, force_reset: bool = False):
        top_names = self.data.get("top_names")
        if not isinstance(top_names, list) or len(top_names) != 20:
            self.data["top_names"] = list(TOP_HANDLE_POOL)
        self.data.setdefault("custom_rank_names", {})
        if force_reset:
            self.save_data()

    def _slot_daily_stats(self, slot_rank: int, mins: int = None, now_dt: datetime.datetime = None):
        """(현재 시각까지 오늘 공부한 분 today_min, 오늘 자정 기준 최종 목표 분 full_target_min, 성향 style) 반환"""
        now_dt = now_dt or datetime.datetime.now()
        name = self._get_slot_name(slot_rank)
        style = default_server_user_style(slot_rank)
        n_pop, s_eff = self._server_params(now_dt)
        if mins is None:
            mins = self._slot_minutes(slot_rank, n_pop, s_eff)
        seed = sum(ord(c) * (i + 7) for i, c in enumerate(name)) + slot_rank * 19 + now_dt.timetuple().tm_yday * 13

        m56 = minutes_at_rank(slot_rank, n_pop, SERVER_DIST_SCALE)
        daily_avg = max(15.0, m56 / float(SEASON_DAYS))
        day_cond = 0.88 + ((seed % 25) / 100.0)
        full_target_min = max(15, int(round(daily_avg * day_cond)))

        intra_frac = intraday_progress_fraction(now_dt, style)
        elapsed_today_mins = now_dt.hour * 60 + now_dt.minute
        today_min = min(int(mins), elapsed_today_mins, int(round(full_target_min * intra_frac)))
        return max(0, today_min), full_target_min, style

    def _get_active_battle_snapshot(self, now_dt: datetime.datetime = None):
        """현재 진행 중인 1:1 라이벌 배틀의 모든 실시간 지표(목표, 내 순공, 각성 라이벌 실시간 순공/RP, 승리 가능 여부)를 단일 기준으로 반환"""
        ab = self.data.get("active_battle")
        if not isinstance(ab, dict) or ab.get("date") != self.current_date_str:
            return None

        now_dt = now_dt or datetime.datetime.now()
        n_pop, s_eff = self._server_params(now_dt)
        slot_rank = int(ab.get("slot_rank", 100))
        rv_name = self._get_slot_name(slot_rank)
        rv_base_mins = self._slot_minutes(slot_rank, n_pop, s_eff)
        rv_base_today_min, rv_base_target_min, style = self._slot_daily_stats(slot_rank, rv_base_mins, now_dt)

        wager = int(ab.get("wager_rp", 60))
        win_rp = int(ab.get("win_rp", wager))
        start_my_min = int(ab.get("start_my_min", 0))
        my_today_min = self.get_day_seconds(self.current_date_str) // 60
        my_added_min = max(0, my_today_min - start_my_min)

        target_min = rv_base_target_min
        if ab.get("rival_target_min") != target_min:
            ab["rival_target_min"] = target_min

        # 각성한 라이벌의 실시간 추격 공부 시간 & 실시간 누적 RP 계산
        # - 배틀이 시작되면 라이벌도 각성하여 target_min을 향해 실시간으로 맹추격함!
        # - 단, 물리 법칙(자정 이후 흐른 시간: elapsed_today_mins)을 절대 초과할 수 없음!
        elapsed_today_mins = now_dt.hour * 60 + now_dt.minute
        intra_frac = intraday_progress_fraction(now_dt, style)
        start_rv_awakened = min(elapsed_today_mins, max(rv_base_today_min, int(round(start_my_min * 0.90))))
        # 시간에 따른 라이벌의 진행률 (배틀 각성으로 평소보다 15% 정도 더 빠른 페이스)
        rv_time_paced = int(round(target_min * intra_frac * 1.15))
        # 유저가 공부할 때마다 바짝 뒤쫓아오는 추격 페이스
        rv_chase_paced = start_rv_awakened + int(round(my_added_min * 0.82))
        rv_unbounded = max(rv_base_today_min, rv_time_paced, rv_chase_paced)
        # 물리적 한계(오늘 지난 분)와 목표치 직전(target_min - 2)을 초과하지 않도록 엄격히 클램프
        rv_today_min = max(0, min(elapsed_today_mins, max(0, target_min - 2), rv_unbounded))
        extra_awakened_rp = max(0, rv_today_min - rv_base_today_min)
        rv_live_rp = rv_base_mins + extra_awakened_rp
        rv_live_rank, _, _ = self.get_my_server_rank(rv_live_rp)

        can_win = my_today_min >= target_min
        return {
            "ab": ab,
            "slot_rank": slot_rank,
            "rv_name": rv_name,
            "rv_base_mins": rv_base_mins,
            "rv_live_rp": rv_live_rp,
            "rv_live_rank": rv_live_rank,
            "rv_base_today_min": rv_base_today_min,
            "rv_base_target_min": rv_base_target_min,
            "rv_today_min": rv_today_min,
            "rv_studying": True,  # 데스매치 중에는 라이벌이 각성 열공 상태 유지
            "target_min": target_min,
            "start_my_min": start_my_min,
            "my_today_min": my_today_min,
            "my_added_min": my_added_min,
            "req_extra": 0,
            "wager": wager,
            "win_rp": win_rp,
            "can_win": can_win,
        }

    def _make_slot_entry(self, slot_rank: int, disp_rank: int, mins: int, now_dt: datetime.datetime):
        name = self._get_slot_name(slot_rank)
        today_min, full_target_min, style = self._slot_daily_stats(slot_rank, mins, now_dt)
        studying = is_rival_studying_now({"name": name, "style": style}, now_dt)

        snap = self._get_active_battle_snapshot(now_dt)
        if snap and snap["slot_rank"] == int(slot_rank):
            today_min = snap["rv_today_min"]
            full_target_min = snap["target_min"]
            mins = max(int(mins), snap["rv_live_rp"])
            studying = True

        return {
            "name": name,
            "is_me": False,
            "slot_rank": slot_rank,
            "minutes": int(mins),
            "today_min": today_min,
            "daily_target_min": full_target_min,
            "studying": studying,
            "rank_pos": disp_rank,
        }

    def _me_entry(self, rank: int):
        return {
            "name": (self.data.get("character_name") or "나").strip() or "나",
            "is_me": True,
            "slot_rank": None,
            "minutes": self.get_season_minutes(),
            "raw_study_mins": self.get_raw_study_minutes(),
            "today_min": self.get_day_seconds(self.current_date_str) // 60,
            "studying": bool(self.is_running),
            "rank_pos": rank,
        }

    def get_top_entries(self):
        """Legendary 창: 서버 TOP 100 (내가 100위 이내면 내 등수 자리에 표시, slot_rp_mods 변동 반영)"""
        self.ensure_rivals_initialized()
        n_pop, s_eff = self._server_params()
        my_mins = self.get_season_minutes()
        my_rank, _, _ = self.get_my_server_rank(my_mins)
        now_dt = datetime.datetime.now()

        cand_slots = set(range(1, min(n_pop, LEGEND_RANK_CUT + 6)))
        for sk in self.data.get("slot_rp_mods", {}).keys():
            if str(sk).isdigit() and 1 <= int(sk) < n_pop:
                cand_slots.add(int(sk))

        rivals_sorted = sorted(
            ((self._slot_minutes(s, n_pop, s_eff), s) for s in cand_slots),
            key=lambda x: (x[0], -x[1]),
            reverse=True,
        )

        entries = []
        r_idx = 0
        for r in range(1, LEGEND_RANK_CUT + 1):
            if r == my_rank:
                entries.append(self._me_entry(r))
                continue
            m, slot = rivals_sorted[r_idx]
            r_idx += 1
            entries.append(self._make_slot_entry(slot, r, m, now_dt))
        resort_by_minutes(entries)
        return entries, next((e["rank_pos"] for e in entries if e["is_me"]), my_rank)

    def get_leaderboard_entries(self):
        """내 현재 서버 등수(my_rank) 기준 앞 10명 + 나 + 뒤 10명 (총 21명) 반환
        - 내가 시간을 올려 등수가 올라가면 이전 등수 근처에 있던 유저들은 그대로 아래 등수에 남아서 시야 밖으로 사라지고,
          새로 도달한 등수 구간의 유저들이 앞뒤 10명으로 표시됨!"""
        self.ensure_rivals_initialized()
        n_pop, s_eff = self._server_params()
        my_mins = self.get_season_minutes()
        my_rank, _, _ = self.get_my_server_rank(my_mins)
        now_dt = datetime.datetime.now()

        if my_rank <= LEGEND_RANK_CUT - 10:
            # TOP 100 창과 같은 목록에서 잘라야 두 창의 등수가 항상 같다
            top, my_rank = self.get_top_entries()
            entries = top[max(0, my_rank - 11):my_rank + 10]
        else:
            top, entries = [], []
            # 1) 내 앞 10명 (등수: my_rank - 10 ~ my_rank - 1)
            start_r = max(1, my_rank - 10)
            for r in range(start_r, my_rank):
                slot = r
                m = max(self._slot_minutes(slot, n_pop, s_eff), my_mins + (my_rank - r))
                entries.append(self._make_slot_entry(slot, r, m, now_dt))

            # 2) 나 (등수: my_rank)
            entries.append(self._me_entry(my_rank))

            # 3) 내 뒤 10명 (등수: my_rank + 1 ~ my_rank + 10, 슬롯: my_rank ~ my_rank + 9)
            end_r = min(n_pop, my_rank + 10)
            for r in range(my_rank + 1, end_r + 1):
                slot = r - 1
                m = min(self._slot_minutes(slot, n_pop, s_eff), max(0, my_mins - (r - my_rank)))
                entries.append(self._make_slot_entry(slot, r, m, now_dt))

            resort_by_minutes(entries)
            my_rank = next(e["rank_pos"] for e in entries if e["is_me"])

        # 4) 현재 1:1 배틀 중인 라이벌이 ±10 범위 밖에 있더라도 리더보드 리스트 내에 항상 함께 표시!
        snap = self._get_active_battle_snapshot(now_dt)
        if snap:
            b_slot = snap["slot_rank"]
            if not any(not e["is_me"] and e.get("slot_rank") == b_slot for e in entries):
                b_entry = next((e for e in top if e.get("slot_rank") == b_slot), None) or \
                    self._make_slot_entry(b_slot, snap["rv_live_rank"], snap["rv_live_rp"], now_dt)
                b_entry["pinned_battle_rival"] = True
                entries.append(b_entry)
                entries.sort(key=lambda x: (x["minutes"], 1 if x["is_me"] else 0), reverse=True)

        return entries, my_rank

    def open_rename_dialog(self, is_me: bool, slot_rank=None):
        """내 이름 또는 특정 서버 등수 슬롯(주변 유저 / Legendary 랭커)의 이름을 변경하는 모달 다이얼로그"""
        if is_me:
            cur_name = (self.data.get("character_name") or "나").strip()
            title_txt = "내 이름 변경"
            desc_txt = "리더보드 및 프로필에 표시할 내 이름을 입력하세요."
        else:
            if slot_rank is None:
                return
            cur_name = self._get_slot_name(int(slot_rank))
            title_txt = "유저 이름 변경"
            desc_txt = "이 자리의 유저(친구/라이벌) 이름을 입력하세요."

        win = tk.Toplevel(self.root)
        win.title(title_txt)
        win.configure(bg=BG_PANEL, padx=self.S(24), pady=self.S(16))
        win.resizable(True, True)
        win.minsize(self.S(320), self.S(170))
        win.transient(self.root)
        win.grab_set()

        tk.Label(
            win,
            text=title_txt,
            font=("맑은 고딕", 11, "bold"),
            bg=BG_PANEL,
            fg=TEXT_MAIN,
        ).pack(pady=(0, self.S(6)))

        tk.Label(
            win,
            text=desc_txt,
            font=("맑은 고딕", 9),
            bg=BG_PANEL,
            fg=TEXT_SUB,
        ).pack(pady=(0, self.S(10)))

        name_var = tk.StringVar(value=cur_name)
        ent = tk.Entry(
            win,
            textvariable=name_var,
            font=("맑은 고딕", 11, "bold"),
            justify="center",
            bg=BG_MAIN,
            fg=TEXT_MAIN,
            insertbackground=TEXT_MAIN,
            relief="flat",
            highlightthickness=1,
            highlightbackground=BORDER_COL,
        )
        ent.pack(fill="x", ipady=self.S(5))
        ent.focus_set()
        ent.select_range(0, tk.END)

        def apply_name(event=None):
            new_n = name_var.get().strip()
            if not new_n:
                messagebox.showwarning("입력 확인", "이름을 1자 이상 입력해주세요.", parent=win)
                return
            if len(new_n) > 16:
                new_n = new_n[:16]

            if is_me:
                self.data["character_name"] = new_n
            else:
                self._set_slot_name(int(slot_rank), new_n)

            self.save_data()
            self.refresh_all_ui()
            self.sync_cloud_async()
            win.destroy()

        ent.bind("<Return>", apply_name)

        btn_f = tk.Frame(win, bg=BG_PANEL)
        btn_f.pack(pady=(self.S(14), 0))

        tk.Button(
            btn_f,
            text="저장",
            font=("맑은 고딕", 9, "bold"),
            bg=ACCENT_WHITE,
            fg="#0A0A0A",
            relief="flat",
            padx=self.S(18),
            pady=self.S(4),
            cursor="hand2",
            command=apply_name,
        ).pack(side="left", padx=self.S(4))

        tk.Button(
            btn_f,
            text="취소",
            font=("맑은 고딕", 9),
            bg=BG_BTN,
            fg=TEXT_SUB,
            relief="flat",
            padx=self.S(14),
            pady=self.S(4),
            cursor="hand2",
            command=win.destroy,
        ).pack(side="left", padx=self.S(4))

        self._center_window(win, 340, 180)

    def _write_live_status(self):
        try:
            today_str = datetime.date.today().strftime("%Y-%m-%d")
            st_path = DATA_FILE + ".status"
            tmp = st_path + ".tmp"
            payload = {
                "is_running": bool(self.is_running),
                "anchor_epoch": time.time(),
                "anchor_day_sec": self.get_day_seconds(today_str),
                "anchor_season_sec": int(self.data.get("season_seconds", 0)),
                "date": today_str,
            }
            bs = self._get_active_battle_snapshot()
            if bs:  # 위젯이 배틀 격차를 보여줄 수 있게 라이벌 현재 순공을 함께 기록
                payload["battle"] = {"rival": bs["rv_name"], "rv_min": bs["rv_today_min"], "target_min": bs["target_min"]}
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False)
            replace_with_retry(tmp, st_path)
        except Exception:
            pass

    def save_data(self):
        try:
            tmp = DATA_FILE + ".tmp"  # 임시 파일에 다 쓴 뒤 교체 → 저장 중 꺼져도 원본은 온전
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.data, f, ensure_ascii=False, indent=2)
                f.flush()
                os.fsync(f.fileno())
            self._backup_daily()
            replace_with_retry(tmp, DATA_FILE)
            self._set_warning("save", None)
        except Exception as e:
            print("Save error:", e)
            if "save" not in self._warnings:  # pythonw라 print는 안 보인다
                self.root.after(0, lambda m=str(e): messagebox.showerror("저장 실패", f"기록을 저장하지 못했습니다. 프로그램을 끄지 말고 확인해주세요.\n\n{m}"))
            self._set_warning("save", "저장 실패")
        self._write_live_status()

    def _backup_daily(self):
        """그날 첫 저장 직전의 파일을 backups/에 남긴다. 백업 실패가 저장을 막지는 않는다."""
        try:
            folder = os.path.join(os.path.dirname(DATA_FILE), "backups")
            dst = os.path.join(folder, f"study_data-{datetime.date.today():%Y%m%d}.json")
            if os.path.exists(dst) or not os.path.exists(DATA_FILE):
                return
            os.makedirs(folder, exist_ok=True)
            shutil.copy2(DATA_FILE, dst)
            old = sorted(f for f in os.listdir(folder) if re.fullmatch(r"study_data-\d{8}\.json", f))
            for name in old[:-BACKUP_KEEP]:
                os.remove(os.path.join(folder, name))
        except OSError as e:
            print("Backup error:", e)

    def _set_warning(self, key: str, msg: str):
        """창 제목에 저장/동기화 실패를 남긴다. msg=None이면 해제."""
        if msg:
            self._warnings[key] = msg
        else:
            self._warnings.pop(key, None)
        self.root.title(" · ".join([f"⚠ {w}" for w in self._warnings.values()] + ["Study Tracker"]))

    def get_day_record(self, date_str: str) -> dict:
        if date_str not in self.data["records"]:
            self.data["records"][date_str] = {"seconds": 0}
        return self.data["records"][date_str]

    def get_day_seconds(self, date_str: str) -> int:
        rec = self.data["records"].get(date_str, {})
        return int(rec.get("seconds", 0))

    def get_total_study_seconds(self) -> int:
        return sum(int(v.get("seconds", 0)) for v in self.data["records"].values())

    def get_raw_study_minutes(self) -> int:
        return max(0, int(self.data.get("season_seconds", 0)) // 60)

    def get_rp_bonus(self) -> int:
        return int(self.data.get("rp_bonus", 0))

    def get_season_minutes(self) -> int:
        """시즌 총 랭크포인트(RP) = 순수 공부 분(1분=1RP) + 자정 정산/라이벌 매치 누적 보너스·페널티(rp_bonus)"""
        return max(0, self.get_raw_study_minutes() + self.get_rp_bonus())

    def get_my_rank_info(self, mins: int = None, anim_tick: int = 0):
        """내 현재 RP와 실시간 서버 등수(server_rank)를 함께 반영한 정확한 티어 정보 반환"""
        if mins is None:
            mins = self.get_season_minutes()
        srv_rank, _, _ = self.get_my_server_rank(mins)
        return get_rank_info(mins, anim_tick, server_rank=srv_rank)

    def is_vacation(self) -> bool:
        """현재 시즌이 방학인지. 지난 시즌 정산 중에는 그 시즌 기준으로 판단한다."""
        try:
            start = datetime.date.fromisoformat(str(self.data.get("season_start_date", ""))[:10])
        except ValueError:
            start = datetime.date.today()
        return "방학" in season_window(start)[0]

    def get_daily_goal_mins(self, rp: int = None) -> int:
        """내 현재 티어에 따라 부여되는 일일 권장/의무 공부시간(분)
        · Rookie: 30분 / Veteran: 60분 / Elite: 90분 / Pro: 120분
        · Master: 150분 (2.5h) / Grandmaster: 180분 (3h) / Legendary: 210분 (3.5h)
        """
        if rp is None:
            rp = self.get_season_minutes()
        rk, _, _, _ = self.get_my_rank_info(rp)
        goal = int(rk.get("daily_goal_min", 60))
        if self.is_vacation():
            goal = vacation_goal(goal)
        self.data["daily_goal_mins"] = goal
        return goal

    def _battle_net_rp(self) -> int:
        return sum(int(b.get("delta_rp", 0)) for b in self.data.get("battle_history", []) if isinstance(b, dict))

    def _record_battle_result(self, date_str: str, slot_rank: int, rival_name: str, my_min: int, rival_min: int, wager: int, delta_rp: int, won: bool):
        entry = {  # 형 변환을 먼저 끝내서, 잘못된 값이면 RP를 건드리기 전에 실패
            "date": date_str, "rival_name": rival_name, "slot_rank": int(slot_rank),
            "my_min": int(my_min), "rival_min": int(rival_min),
            "wager_rp": int(wager), "delta_rp": int(delta_rp), "won": bool(won),
        }
        self.data["active_battle"] = None
        self.data["rp_bonus"] = int(self.data.get("rp_bonus", 0)) + entry["delta_rp"]
        self._adjust_slot_rp(entry["slot_rank"], -entry["delta_rp"])
        self.data.setdefault("battle_history", []).insert(0, entry)
        self.data["total_exp"] = self.get_season_minutes()

    def calc_daily_settlement_rp(self, day_mins: int, goal_mins: int = None, cur_rp: int = None, floor_room: int = None) -> int:
        """4단계 스마트 일일 정산 & 순공 원금 보장(Raw Study Floor) 시스템"""
        if cur_rp is None:
            cur_rp = self.get_season_minutes()
        if goal_mins is None:
            goal_mins = self.get_daily_goal_mins(cur_rp)
        day_mins, goal_mins = max(0, int(day_mins)), max(30, int(goal_mins))
        half_goal = max(15, goal_mins // 2)

        if day_mins >= goal_mins:
            return min(200, 50 + int((day_mins - goal_mins) * 0.5))
        if day_mins >= half_goal:
            return 15 + int(round(((day_mins - half_goal) / float(max(1, goal_mins - half_goal))) * 20))
        if day_mins >= 15 or cur_rp < 900:
            return 0
        ease = 2 if self.is_vacation() else 1  # 방학 결석 감점은 절반
        if cur_rp < 3000:
            if floor_room is None:
                floor_room = max(0, cur_rp - self.get_raw_study_minutes())
            return -min(30 // ease, max(0, int(floor_room)))

        pen = 100 if cur_rp >= 5400 else (80 if cur_rp >= 4200 else 60)
        return -min(pen // ease, max(0, cur_rp - 3000))

    def _reconcile_all_settlements(self):
        """저장된 모든 일일 정산 내역을 4단계 스마트 정산 & 순공 원금 보장 기준으로 재동기화"""
        settled = self.data.setdefault("settled_dates", {})
        running_rp = self.get_raw_study_minutes() + self._battle_net_rp()
        settled_sum = 0
        for ds in sorted(settled.keys()):
            info = settled[ds]
            if not isinstance(info, dict) or info.get("note") == "초기 면제":
                continue
            actual_m = self.get_day_seconds(ds) // 60
            goal_m = min(210, max(30, int(info.get("goal_mins", 90))))
            if running_rp < 3000 and goal_m > 120:
                goal_m = 90 if running_rp < 1800 else 120
            d_rp = self.calc_daily_settlement_rp(actual_m, goal_m, running_rp, floor_room=max(0, settled_sum))
            settled_sum += d_rp
            running_rp += d_rp
            settled[ds] = {"study_mins": actual_m, "goal_mins": goal_m, "delta_rp": d_rp}

        self.data["rp_bonus"] = self._battle_net_rp() + settled_sum + int(self.data.get("quest_rp", 0))
        self.data["total_exp"] = self.get_season_minutes()

    def _resync_settled_date(self, date_str: str) -> int:
        """지정 날짜 1일치 정산만 재계산(과거 타 날짜의 감점을 현재 티어 기준으로 소급 깎지 않음)."""
        settled = self.data.get("settled_dates", {})
        entry = settled.get(date_str)
        if not isinstance(entry, dict) or entry.get("note") == "초기 면제":
            return 0
        actual_m = self.get_day_seconds(date_str) // 60
        goal_m = min(210, max(30, int(entry.get("goal_mins", self.get_daily_goal_mins()))))
        old_d = int(entry.get("delta_rp", 0))
        base_rp = self.get_season_minutes() - old_d
        new_d = self.calc_daily_settlement_rp(actual_m, goal_m, base_rp)
        diff = new_d - old_d
        settled[date_str] = {"study_mins": actual_m, "goal_mins": goal_m, "delta_rp": new_d}
        if diff:
            self.data["rp_bonus"] = int(self.data.get("rp_bonus", 0)) + diff
            self.data["total_exp"] = self.get_season_minutes()
        return diff

    def check_and_run_midnight_settlements(self, notify: bool = True):
        """자정(00:00)이 지난 미정산 날짜들의 일일 기준 달성 여부 및 1:1 라이벌 배틀 결과를 자동 정산"""
        today_d = datetime.date.today()
        today_str = today_d.strftime("%Y-%m-%d")
        settled = self.data.setdefault("settled_dates", {})
        self.use_streak_freeze_if_needed()

        reconciled_now = False
        if not self.data.get("settled_v2_reconciled"):
            self._reconcile_all_settlements()
            self.data["settled_v2_reconciled"] = True
            reconciled_now = True

        goal_mins = self.get_daily_goal_mins()
        try:
            start_d = datetime.date.fromisoformat(str(self.data.get("season_start_date", today_str))[:10])
        except Exception:
            start_d = today_d

        # 지난 시즌은 그 시즌 마지막 날까지만 정산하고 새 시즌으로 넘어간다
        _, win_start, win_end = season_window(start_d)
        season_over = season_window(today_d)[1] > win_start
        settle_until = win_end + datetime.timedelta(days=1) if season_over else today_d

        total_delta_rp, settled_days_cnt, cur_d = 0, 0, start_d
        while cur_d < settle_until:
            ds = cur_d.strftime("%Y-%m-%d")
            if ds not in settled:
                m_done = self.get_day_seconds(ds) // 60
                d_rp = self.calc_daily_settlement_rp(m_done, goal_mins)
                self.data["rp_bonus"] = int(self.data.get("rp_bonus", 0)) + d_rp
                settled[ds] = {"study_mins": m_done, "goal_mins": goal_mins, "delta_rp": d_rp}
                total_delta_rp += d_rp
                settled_days_cnt += 1
            elif settled[ds].get("note") != "초기 면제" and int(settled[ds].get("study_mins", 0)) != (self.get_day_seconds(ds) // 60):
                diff = self._resync_settled_date(ds)
                if diff != 0:
                    total_delta_rp += diff
                    settled_days_cnt += 1
            cur_d += datetime.timedelta(days=1)

        battle_msg = None
        ab = self.data.get("active_battle")
        if isinstance(ab, dict) and ab.get("date") and ab.get("date") < today_str:
            b_date = ab["date"]
            my_day_m = self.get_day_seconds(b_date) // 60
            rv_target_m = int(ab.get("rival_target_min", 120))
            wager = int(ab.get("wager_rp", 50))
            win_rp = int(ab.get("win_rp", wager))
            rv_name = ab.get("rival_name", "라이벌")
            rv_slot = int(ab.get("slot_rank", 100))
            won = my_day_m >= rv_target_m
            self._record_battle_result(b_date, rv_slot, rv_name, my_day_m, rv_target_m, wager, win_rp if won else -wager, won)
            battle_msg = f"라이벌전 승리! vs {rv_name} (나 +{win_rp} / 상대 -{win_rp} RP)" if won else f"라이벌전 패배.. vs {rv_name} (-{wager} RP)"

        if reconciled_now or settled_days_cnt > 0 or battle_msg:
            self.data["total_exp"] = self.get_season_minutes()
            self.save_data()
            if notify and hasattr(self, "char_canvas") and (settled_days_cnt > 0 or battle_msg):
                if battle_msg:
                    self.trigger_celebration(battle_msg)
                elif total_delta_rp > 0:
                    self.trigger_celebration(f"자정 정산 완료: +{total_delta_rp} RP 획득!")
                elif total_delta_rp < 0:
                    self.spawn_floating_text(f"자정 결석 감점: {total_delta_rp} RP", "#F87171")

        if season_over:
            name, new_start, _ = season_window(today_d)
            self._start_new_season(new_start.isoformat(), win_end.isoformat(), season_window(start_d)[0])
            self.save_data()
            if notify and hasattr(self, "char_canvas"):
                self.trigger_celebration(f"{name} 시즌 START")
            self.check_and_run_midnight_settlements(notify=notify)

    def _start_new_season(self, new_start: str, ended_at: str, ended_name: str):
        """현재 시즌을 보관하고 점수·정산·배틀을 초기화한다. 달력 기록은 그대로 둔다."""
        rk, _, _, total_mins = self.get_my_rank_info()
        hist = self.data.setdefault("season_history", [])
        hist.append({
            "season": len(hist) + 1,
            "name": ended_name,
            "final_rank": rk["full_name"],
            "final_min": total_mins,
            "final_seconds": int(self.data.get("season_seconds", total_mins * 60)),
            "started_at": self.data.get("season_start_date") or new_start,
            "ended_at": ended_at,
        })
        for idx, item in enumerate(hist, start=1):
            item["season"] = idx
        self.data.update(season=len(hist) + 1, season_start_date=new_start, season_seconds=0, total_exp=0,
                         rp_bonus=0, quest_rp=0, active_battle=None, battle_history=[], settled_dates={})
        # 새 시즌 시작에 맞춰 경쟁 라이벌 풀도 초기 랭크 기준으로 재구성
        self.ensure_rivals_initialized(force_reset=True)

    def settle_today_immediately(self, parent_win=None):
        """오늘 공부를 마쳤을 때 자정까지 기다리지 않고 오늘치 일일 RP 정산을 즉시 확정 (하루 1회)"""
        today_str = self.current_date_str
        settled = self.data.setdefault("settled_dates", {})
        if today_str in settled:
            messagebox.showinfo(
                "정산 완료 안내",
                f"오늘({today_str}) 일일 정산은 이미 완료되었습니다.\n"
                f"정산 결과: {settled[today_str].get('delta_rp', 0):+d} RP",
                parent=parent_win or self.root,
            )
            return

        today_mins = self.get_day_seconds(today_str) // 60
        goal_mins = self.get_daily_goal_mins()
        cur_rk, _, _, _ = self.get_my_rank_info()
        d_rp = self.calc_daily_settlement_rp(today_mins, goal_mins)
        sign_str = f"+{d_rp} RP 보너스 획득" if d_rp > 0 else ("0 RP (출석 방어 / 감점 면제)" if d_rp == 0 else f"{d_rp} RP 결석 감점")

        if not messagebox.askyesno(
            "오늘 일일 정산 확정",
            f"오늘 현재 순공시간: {today_mins}분 ({cur_rk['full_name']} 권장 목표: {goal_mins}분)\n"
            f"예상 정산 결과: {sign_str}\n\n"
            f"오늘의 일일 RP 정산을 지금 바로 확정하시겠습니까?\n"
            f"(확정 후에도 오늘 스톱워치 공부는 계속할 수 있으며 추가 공부 시 자동 재정산됩니다)",
            parent=parent_win or self.root,
        ):
            return

        old_rk, _, _, _ = self.get_my_rank_info()
        self.data["rp_bonus"] = int(self.data.get("rp_bonus", 0)) + d_rp
        settled[today_str] = {"study_mins": today_mins, "goal_mins": goal_mins, "delta_rp": d_rp}
        self.data["total_exp"] = self.get_season_minutes()
        new_rk, _, _, _ = self.get_my_rank_info()
        self.save_data()
        self.refresh_all_ui()

        if d_rp > 0:
            self.trigger_celebration(f"일일 정산 보너스! +{d_rp} RP!")
        elif d_rp == 0:
            self.spawn_floating_text("일일 출석 방어 완료 (0 RP)", "#38BDF8")
        else:
            self.spawn_floating_text(f"결석 감점: {d_rp} RP", "#F87171")
            if new_rk["full_name"] != old_rk["full_name"]:
                self.spawn_floating_text(f"RANK DOWN: {new_rk['full_name']}", "#EF4444")

    def open_settlement_and_battle_hub(self):
        """일일 자정 정산 기준(4단계 스마트 정산), 오늘 예상 정산 내역, 최근 정산/배틀 기록을 확인하는 모달"""
        win = tk.Toplevel(self.root)
        win.title("일일 자정 RP 정산 & 라이벌 매치 센터")
        win.configure(bg=BG_PANEL, padx=self.S(24), pady=self.S(18))
        win.resizable(True, True)
        win.minsize(self.S(540), self.S(450))
        win.transient(self.root)
        win.grab_set()

        today_mins = self.get_day_seconds(self.current_date_str) // 60
        my_mins = self.get_season_minutes()
        rk, _, _, _ = self.get_my_rank_info(my_mins)
        goal_mins = self.get_daily_goal_mins(my_mins)
        half_goal = max(15, goal_mins // 2)
        est_rp = self.calc_daily_settlement_rp(today_mins, goal_mins, my_mins)
        settled_today = self.data.get("settled_dates", {}).get(self.current_date_str)

        tk.Label(win, text="⚡ 일일 자정 RP 정산 & 라이벌 전적", font=("맑은 고딕", 12, "bold"), bg=BG_PANEL, fg=TEXT_MAIN).pack(anchor="w", pady=(0, self.S(8)))

        status_box = tk.Frame(
            win, bg=BG_MAIN, padx=self.S(14), pady=self.S(12), highlightthickness=1,
            highlightbackground="#10B981" if est_rp > 0 else ("#38BDF8" if est_rp == 0 else "#F87171"),
        )
        status_box.pack(fill="x", pady=(0, self.S(10)))

        goal_desc, goal_short = format_mins_kor(goal_mins), format_mins_hm(goal_mins)
        tk.Label(
            status_box,
            text=f"오늘 순공 : {today_mins}분 ({today_mins // 60}h {today_mins % 60:02d}m)   /   {rk['full_name']} 일일 목표 : {goal_mins}분 ({goal_desc})",
            font=("맑은 고딕", 10, "bold"), bg=BG_MAIN, fg=TEXT_MAIN,
        ).pack(anchor="w")

        if settled_today:
            s_rp = int(settled_today.get("delta_rp", 0))
            st_txt, st_col = f"✔ 오늘 정산 확정 완료 : {s_rp:+d} RP 반영됨 (추가 공부 시 자동 재정산)", ("#10B981" if s_rp >= 0 else "#F87171")
        elif today_mins >= goal_mins:
            st_txt, st_col = f"▲ 일일 목표 100% 완수! 오늘 자정 예상 정산 : +{est_rp} RP 보너스 (초과 시 최대 +200 RP)", "#10B981"
        elif today_mins >= half_goal:
            st_txt, st_col = f"▲ 부분 달성 보너스 구간! 현재 예상 +{est_rp} RP (100% 완수 +50 RP까지 +{goal_mins - today_mins}분)", "#34D399"
        elif today_mins >= 15:
            st_txt, st_col = f"🛡 출석 방어 성공 (0 RP · 감점 없음) — +{half_goal - today_mins}분 더 공부하면 부분 보너스(+15~35 RP)!", "#38BDF8"
        elif est_rp == 0:
            st_txt, st_col = f"🛡 순공 원금 보장 / 입문자 보호 적용 중 (0 RP · 감점 없음) — +{half_goal - today_mins}분 공부 시 보너스 지급!", "#38BDF8"
        else:
            st_txt, st_col = f"▼ 미출석 상태 ({est_rp} RP 감점 예정) — 최소 +{max(1, 15 - today_mins)}분(총 15분)만 공부해도 감점 완전 면제!", "#F87171"

        tk.Label(status_box, text=st_txt, font=("맑은 고딕", 9, "bold"), bg=BG_MAIN, fg=st_col).pack(anchor="w", pady=(self.S(4), 0))

        tier_goal_box = tk.Frame(win, bg=BG_MAIN, padx=self.S(12), pady=self.S(8), highlightthickness=1, highlightbackground=BORDER_COL)
        tier_goal_box.pack(fill="x", pady=(0, self.S(12)))

        header_row = tk.Frame(tier_goal_box, bg=BG_MAIN)
        header_row.pack(fill="x", pady=(0, self.S(6)))

        tk.Label(header_row, text="🏆 티어별 일일 목표 (50% 이상 부분보너스 · 15분 출석방어)", font=("맑은 고딕", 9, "bold"), bg=BG_MAIN, fg="#FDE047").pack(side="left")
        tk.Button(
            header_row, text="상세 티어표 보기 ➜", font=("맑은 고딕", 8, "bold"),
            bg="#1E1B4B", fg="#A5B4FC", activebackground="#312E81", activeforeground="#FFFFFF",
            relief="flat", padx=self.S(6), pady=self.S(1), cursor="hand2", command=self.open_tier_guide_dialog,
        ).pack(side="left", padx=(self.S(8), 0))
        tk.Label(header_row, text=f"내 현재 티어 : {rk['full_name']} ({goal_short} 목표)", font=("맑은 고딕", 9, "bold"), bg=BG_MAIN, fg=rk["accent_color"]).pack(side="right")

        t_row = tk.Frame(tier_goal_box, bg=BG_MAIN)
        t_row.pack(fill="x")

        for tm in RANK_TIERS_META:
            is_cur = (tm["tier_idx"] == rk["tier_idx"])
            t_col, card_bg = tm["accent_color"], ("#23171A" if is_cur else "#18181B")
            card_f = tk.Frame(t_row, bg=card_bg, highlightthickness=1, highlightbackground=t_col if is_cur else BORDER_COL, padx=self.S(2), pady=self.S(4))
            card_f.pack(side="left", fill="both", expand=True, padx=self.S(1))
            tk.Label(card_f, text=f"★ {tm['name']}" if is_cur else tm["name"], font=("맑은 고딕", 8, "bold"), bg=card_bg, fg=t_col if is_cur else TEXT_SUB).pack()
            g_m = vacation_goal(tm["daily_goal_min"]) if self.is_vacation() else tm["daily_goal_min"]
            tk.Label(card_f, text=f"{format_mins_hm(g_m)} ({g_m}m)", font=("Consolas", 8, "bold" if is_cur else "normal"), bg=card_bg, fg="#FFFFFF" if is_cur else TEXT_MUTED).pack()

        tk.Label(
            tier_goal_box,
            text="※ 순공 원금 보장: 마스터 미만에서는 결석 감점이 발생해도 내 총 RP가 순수 공부시간(1분=1RP) 밑으로 절대 깎이지 않습니다.",
            font=("맑은 고딕", 8), bg=BG_MAIN, fg=TEXT_MUTED, anchor="w",
        ).pack(fill="x", pady=(self.S(4), 0))

        tk.Label(win, text="최근 일일 정산 & 1:1 라이벌 배틀 기록", font=("맑은 고딕", 9, "bold"), bg=BG_PANEL, fg=TEXT_SUB).pack(anchor="w", pady=(0, self.S(4)))

        log_box = tk.Text(
            win, height=8, font=("Consolas", 9), bg=BG_MAIN, fg=TEXT_MAIN, relief="flat",
            padx=self.S(10), pady=self.S(8), highlightthickness=1, highlightbackground=BORDER_COL,
        )
        log_box.pack(fill="both", expand=True, pady=(0, self.S(12)))

        lines = [
            f"[내 현재 랭크포인트 구성] 총 {self.get_season_minutes():,} RP = 순공 {self.get_raw_study_minutes():,}m + 정산/배틀 {self.get_rp_bonus():+d} RP",
            "-" * 58,
        ]
        for bh in self.data.get("battle_history", [])[:8]:
            res_str = "승리(WIN)" if bh.get("won") else "패배(LOSE)"
            lines.append(f"[⚔ 배틀 {bh.get('date')}] vs {bh.get('rival_name')} ({bh.get('my_min')}m vs {bh.get('rival_min')}m) -> {res_str} ({bh.get('delta_rp', 0):+d} RP)")

        settled_map = self.data.get("settled_dates", {})
        for ds in sorted(settled_map.keys(), reverse=True)[:8]:
            info = settled_map[ds]
            if info.get("note") != "초기 면제":
                lines.append(f"[🌙 정산 {ds}] 순공 {info.get('study_mins', 0)}m / 기준 {info.get('goal_mins', 180)}m -> {int(info.get('delta_rp', 0)):+d} RP")

        if len(lines) <= 2:
            lines.append("아직 기록된 자정 정산 또는 라이벌 배틀 전적이 없습니다.")
            lines.append("리더보드에서 원하는 라이벌의 [⚔ 배틀] 버튼을 눌러 RP 대결을 시작해보세요!")

        log_box.insert("1.0", "\n".join(lines))
        log_box.configure(state="disabled")

        btn_row = tk.Frame(win, bg=BG_PANEL)
        btn_row.pack(fill="x")
        if not settled_today:
            tk.Button(
                btn_row, text="오늘 일일 정산 지금 확정하기", font=("맑은 고딕", 9, "bold"),
                bg=ACCENT_WHITE, fg="#0A0A0A", relief="flat", padx=self.S(14), pady=self.S(5),
                cursor="hand2", command=lambda: (self.settle_today_immediately(parent_win=win), win.destroy()),
            ).pack(side="left", padx=(0, self.S(6)))
        tk.Button(btn_row, text="닫기", font=("맑은 고딕", 9), bg=BG_BTN, fg=TEXT_SUB, relief="flat", padx=self.S(16), pady=self.S(5), cursor="hand2", command=win.destroy).pack(side="right")

        self._center_window(win, 500, 430)

    def open_tier_guide_dialog(self):
        """시즌 티어 전체 로드맵, 각 티어별 RP 구간 및 세부 단계(IV~I / LP / ★), 일일 목표 시간, 스마트 정산 규칙을 한눈에 보는 종합 안내창"""
        win = tk.Toplevel(self.root)
        win.title("시즌 랭크 티어 종합 안내 & RP 도감")
        win.configure(bg=BG_PANEL, padx=self.S(20), pady=self.S(16))
        win.resizable(True, True)
        win.minsize(self.S(680), self.S(560))
        win.transient(self.root)
        win.grab_set()

        my_mins = self.get_season_minutes()
        my_srv_rank, _, _ = self.get_my_server_rank(my_mins)
        rk, _, _, _ = get_rank_info(my_mins, self.anim_tick, server_rank=my_srv_rank)
        cur_t_idx = rk["tier_idx"]
        cur_leg_lv = rk.get("leg_lv", 0)

        top_header = tk.Frame(win, bg=BG_PANEL)
        top_header.pack(fill="x", pady=(0, self.S(8)))
        tk.Label(top_header, text="🏆 시즌 1 랭크 티어 로드맵 & RP 도감", font=("맑은 고딕", 13, "bold"), bg=BG_PANEL, fg=TEXT_MAIN).pack(anchor="w")
        tk.Label(top_header, text="성장 구간(0~100 LP) · 마스터+ 통합 LP & 실시간 등수 이중 컷오프 · 4단계 스마트 정산(순공 원금 보장) 안내", font=("맑은 고딕", 9), bg=BG_PANEL, fg=TEXT_SUB).pack(anchor="w", pady=(self.S(2), 0))

        summary_box = tk.Frame(win, bg=BG_MAIN, padx=self.S(14), pady=self.S(10), highlightthickness=1, highlightbackground=rk["accent_color"])
        summary_box.pack(fill="x", pady=(0, self.S(10)))

        sum_row = tk.Frame(summary_box, bg=BG_MAIN)
        sum_row.pack(fill="x")

        emb_w, emb_h = self.S(52), self.S(44)
        emb_canvas = tk.Canvas(sum_row, width=emb_w, height=emb_h, bg="#0C0C0C", highlightthickness=1, highlightbackground=rk["accent_color"])
        emb_canvas.pack(side="left", padx=(0, self.S(12)))
        self._draw_codm_rank_emblem(emb_canvas, emb_w * 0.5, emb_h * 0.48, rk, self.dpi_scale * 0.28)

        sum_txt_box = tk.Frame(sum_row, bg=BG_MAIN)
        sum_txt_box.pack(side="left", fill="both", expand=True)

        my_goal_m = self.get_daily_goal_mins(my_mins)
        g_str = format_mins_kor(my_goal_m)
        cur_lp = rk.get("cur_lp", 0)

        if cur_t_idx < 4:
            need_sub = max(0, rk["max_m"] - my_mins)
            next_major_meta = next((tm for tm in RANK_TIERS_META if tm["tier_idx"] == cur_t_idx + 1), None)
            rem_lp = max(1, 100 - cur_lp)
            if next_major_meta:
                next_major_rp = next((r["min_m"] for r in ALL_RANKS if r["tier_idx"] == cur_t_idx + 1), 3000)
                prog_txt = f"다음 승급까지 +{need_sub} RP (현재 {cur_lp}/100 LP, 잔여 {rem_lp} LP)  ·  다음 대티어({next_major_meta['name']})까지 +{max(0, next_major_rp - my_mins)} RP"
            else:
                prog_txt = f"다음 승급까지 +{need_sub} RP (현재 {cur_lp}/100 LP)"
        elif cur_t_idx == 4:
            prog_txt = f"마스터 통합 래더 {cur_lp:,} LP (서버 {my_srv_rank}위)  ·  그랜드마스터 승격 조건: +{max(0, 4200 - my_mins)} RP & 서버 TOP 500 이내"
        elif cur_t_idx == 5:
            prog_txt = f"그랜드마스터 래더 {cur_lp:,} LP (서버 {my_srv_rank}위)  ·  전설(챌린저) 승격 조건: +{max(0, 5400 - my_mins)} RP & 서버 TOP 100 이내"
        else:
            next_idx = min(5, cur_leg_lv + 1)
            _, next_star_rp, next_rank_cut = LEGENDARY_STAR_THRESHOLDS[next_idx - 1]
            prog_txt = f"👑 전설 챌린저 {cur_lp:,} LP (서버 {my_srv_rank}위)  ·  다음 성급(★{next_idx}) 조건: +{max(0, next_star_rp - my_mins)} RP & 서버 TOP {next_rank_cut} 이내"

        my_rk_disp = f"{rk['full_name']} ({cur_lp} LP / {my_mins:,} RP)" if cur_t_idx < 4 else f"{rk['full_name']} · {cur_lp:,} LP ({my_mins:,} RP · 서버 {my_srv_rank}위)"
        tk.Label(sum_txt_box, text=f"내 현재 티어 : {my_rk_disp}   |   일일 목표 : {my_goal_m}분 ({g_str})", font=("맑은 고딕", 10, "bold"), bg=BG_MAIN, fg=rk["accent_color"]).pack(anchor="w")
        tk.Label(sum_txt_box, text=prog_txt, font=("맑은 고딕", 9), bg=BG_MAIN, fg=TEXT_SUB).pack(anchor="w", pady=(self.S(2), 0))

        crumb_frame = tk.Frame(summary_box, bg="#111113", padx=self.S(6), pady=self.S(4), highlightthickness=1, highlightbackground=BORDER_COL)
        crumb_frame.pack(fill="x", pady=(self.S(8), 0))
        crumb_items = [("루키", 0), ("베테랑", 1), ("엘리트", 2), ("프로", 3), ("마스터", 4), ("그랜드마스터", 5), ("전설", 6)]
        for idx, (c_name, t_idx) in enumerate(crumb_items):
            is_me = (t_idx == cur_t_idx)
            fg_c = "#FDE047" if is_me else ("#E4E4E7" if abs(t_idx - cur_t_idx) <= 1 else TEXT_MUTED)
            tk.Label(crumb_frame, text=f"★ {c_name} (내 위치)" if is_me else c_name, font=("맑은 고딕", 8, "bold" if is_me else "normal"), bg="#27272A" if is_me else "#111113", fg=fg_c, padx=self.S(4), pady=self.S(1)).pack(side="left")
            if idx < len(crumb_items) - 1:
                tk.Label(crumb_frame, text="➜", font=("맑은 고딕", 7), bg="#111113", fg=TEXT_MUTED).pack(side="left", padx=self.S(2))

        scroll_canvas, content_frame = self._make_scrollable_list(win, pad_outer=False)
        win.bind("<MouseWheel>", lambda e: scroll_canvas.yview_scroll(int(-1 * (e.delta / 120)), "units") if scroll_canvas.winfo_exists() else None)

        TIER_INFO = [
            {"tier_idx": 0, "kr_name": "루키", "desc": "습관 형성 입문 단계 (IV ➜ I · 결석 감점 완전 면제)", "min_rp": 0, "max_rp": 300, "h_str": "0h ~ 5h", "daily_str": "30분"},
            {"tier_idx": 1, "kr_name": "베테랑", "desc": "기초 학습 페이스 안착 단계 (IV ➜ I · 결석 감점 면제)", "min_rp": 300, "max_rp": 900, "h_str": "5h ~ 15h", "daily_str": "60분 (1시간)"},
            {"tier_idx": 2, "kr_name": "엘리트", "desc": "중위권 도약 단계 (IV ➜ I · 순공 원금 보장 적용)", "min_rp": 900, "max_rp": 1800, "h_str": "15h ~ 30h", "daily_str": "90분 (1.5시간)"},
            {"tier_idx": 3, "kr_name": "프로", "desc": "상위권 진입 직전 본격 몰입 단계 (IV ➜ I · 순공 원금 보장)", "min_rp": 1800, "max_rp": 3000, "h_str": "30h ~ 50h", "daily_str": "120분 (2시간)"},
            {"tier_idx": 4, "kr_name": "마스터", "desc": "마스터+ 통합 LP 래더 시작 (3,000 RP = 0 LP부터 무제한 누적)", "min_rp": 3000, "max_rp": 4200, "h_str": "50h ~ 70h+", "daily_str": "150분 (2.5시간)"},
            {"tier_idx": 5, "kr_name": "그랜드마스터", "desc": "최소 4,200 RP (1,200+ LP) & 실시간 서버 상위 500위 이내", "min_rp": 4200, "max_rp": 5400, "h_str": "70h ~ 90h+", "daily_str": "180분 (3시간)"},
        ]

        for t_info in TIER_INFO:
            t_idx = t_info["tier_idx"]
            tm = RANK_TIERS_META[t_idx]
            is_cur = (t_idx == cur_t_idx)
            c_bg = "#1A1816" if is_cur else BG_MAIN

            card = tk.Frame(content_frame, bg=c_bg, padx=self.S(12), pady=self.S(9), highlightthickness=1, highlightbackground=tm["accent_color"] if is_cur else BORDER_COL)
            card.pack(fill="x", pady=self.S(4))

            c_w, c_h = self.S(54), self.S(48)
            t_canvas = tk.Canvas(card, width=c_w, height=c_h, bg="#0C0C0C", highlightthickness=1, highlightbackground=tm["base_color"] if is_cur else BORDER_COL)
            t_canvas.pack(side="left", padx=(0, self.S(12)))

            rep_rk = rk if is_cur else get_rank_info(t_info["min_rp"] + (tm["step_min"] * 2 if t_idx < 4 else 0), self.anim_tick, server_rank=None)[0]
            self._draw_codm_rank_emblem(t_canvas, c_w * 0.5, c_h * 0.48, rep_rk, self.dpi_scale * 0.28)

            c_right = tk.Frame(card, bg=c_bg)
            c_right.pack(side="left", fill="both", expand=True)

            r1 = tk.Frame(c_right, bg=c_bg)
            r1.pack(fill="x")
            tk.Label(r1, text=f"{tm['name']} ({t_info['kr_name']})", font=("맑은 고딕", 10, "bold"), bg=c_bg, fg=tm["accent_color"]).pack(side="left")
            if is_cur:
                tk.Label(r1, text="📍 내 현재 티어", font=("맑은 고딕", 8, "bold"), bg="#FDE047", fg="#0A0A0A", padx=self.S(5), pady=self.S(1)).pack(side="left", padx=self.S(6))
            tk.Label(r1, text=f"🎯 일일 목표: {t_info['daily_str']}", font=("맑은 고딕", 9, "bold"), bg=c_bg, fg="#FDE047").pack(side="right")

            r2 = tk.Frame(c_right, bg=c_bg)
            r2.pack(fill="x", pady=(self.S(2), self.S(4)))
            tk.Label(r2, text=f"구간: {t_info['min_rp']:,} ~ {t_info['max_rp']:,} RP ({t_info['h_str']})  ·  {t_info['desc']}", font=("맑은 고딕", 8), bg=c_bg, fg=TEXT_SUB).pack(side="left")

            r3 = tk.Frame(c_right, bg=c_bg)
            r3.pack(fill="x")
            if t_idx < 4:
                step, base_m = tm["step_min"], t_info["min_rp"]
                for s_i, s_rom in enumerate(ROMAN_LOL):
                    s_min, s_max = base_m + step * s_i, base_m + step * (s_i + 1)
                    is_sub_cur = is_cur and (rk.get("sub_roman") == s_rom)
                    sub_bg = "#3F2C0B" if is_sub_cur else "#1E1E22"
                    pill = tk.Frame(r3, bg=sub_bg, padx=self.S(5), pady=self.S(2), highlightthickness=1, highlightbackground=tm["accent_color"] if is_sub_cur else BORDER_COL)
                    pill.pack(side="left", padx=self.S(2))
                    p_txt = f"★ {s_rom} ({cur_lp}/100 LP)" if is_sub_cur else f"{s_rom} ({s_min}~{s_max} RP)"
                    tk.Label(pill, text=p_txt, font=("Consolas", 7, "bold" if is_sub_cur else "normal"), bg=sub_bg, fg="#FDE047" if is_sub_cur else TEXT_MAIN).pack()
            else:
                if t_idx == 4:
                    p_txt = f"★ 마스터 통합 래더 ({cur_lp:,} LP · 서버 {my_srv_rank}위)" if is_cur else "3,000+ RP (0+ LP · 등수 제한 없음, 그마/전설 컷 미달 시 마스터 유지)"
                else:
                    p_txt = f"★ 그랜드마스터 래더 ({cur_lp:,} LP · 서버 {my_srv_rank}위)" if is_cur else "4,200+ RP (1,200+ LP) & 실시간 서버 TOP 500 동시 충족 시 승격"
                p_bg = "#3F2C0B" if is_cur else "#1E1E22"
                pill = tk.Frame(r3, bg=p_bg, padx=self.S(6), pady=self.S(2), highlightthickness=1, highlightbackground=tm["accent_color"] if is_cur else BORDER_COL)
                pill.pack(side="left")
                tk.Label(pill, text=p_txt, font=("맑은 고딕", 8, "bold" if is_cur else "normal"), bg=p_bg, fg="#FDE047" if is_cur else TEXT_MAIN).pack()

        sec_header = tk.Frame(content_frame, bg="#1C140E", padx=self.S(12), pady=self.S(8), highlightthickness=1, highlightbackground="#D97706")
        sec_header.pack(fill="x", pady=(self.S(14), self.S(4)))
        tk.Label(sec_header, text="👑 전설 챌린저 명예의 전당 (Legendary ★1 ~ ★5)", font=("맑은 고딕", 10, "bold"), bg="#1C140E", fg="#FDE047").pack(side="left")
        tk.Label(sec_header, text="최소 5,400 RP (2,400+ LP) + 실시간 서버 TOP 100 (별 5단계 피라미드) · 일일 목표 210분 (3.5h)", font=("맑은 고딕", 8), bg="#1C140E", fg=TEXT_SUB).pack(side="right")

        LEGENDARY_STARS_INFO = [
            {"star_lv": 1, "req_rp": 5400,  "name": "전설 ★1 (솔라 오렌지)",   "rp_str": "5,400 ~ 6,300 RP (2,400+ LP)", "h_str": "순공 90h 돌파",     "rank_req": "서버 51~100위",     "effect_desc": "선셋 오렌지 듀오톤 + 수직 라이트 빔 광선 기둥 + 4익 서브 윙 해금", "color": "#F59E0B", "accent": "#FFEDD5"},
            {"star_lv": 2, "req_rp": 6300,  "name": "전설 ★2 (오로라 시안)",   "rp_str": "6,300 ~ 7,200 RP (3,300+ LP)", "h_str": "순공 105h 돌파",    "rank_req": "서버 26~50위",     "effect_desc": "에메랄드 & 아쿠아 시안 트라이톤 + 4각 성운 스파크 & 충격파 링 해금", "color": "#10B981", "accent": "#CFFAFE"},
            {"star_lv": 3, "req_rp": 7200,  "name": "전설 ★3 (코스믹 네온)",   "rp_str": "7,200 ~ 8,100 RP (4,200+ LP)", "h_str": "순공 120h 돌파",    "rank_req": "서버 11~25위",     "effect_desc": "사파이어 & 인디고 & 푸시아 네온 + 라이트닝 스파크 아크 체인 방전",   "color": "#6366F1", "accent": "#F3E8FF"},
            {"star_lv": 4, "req_rp": 8100,  "name": "전설 ★4 (아스트랄 프리즘)", "rp_str": "8,100 ~ 9,000 RP (5,100+ LP)", "h_str": "순공 135h 돌파",   "rank_req": "서버 4~10위",      "effect_desc": "핑크-바이올렛-시안-골드 5색 고채도 프리즘 + 4방향 아스트랄 블레이드", "color": "#EC4899", "accent": "#FEF3C7"},
            {"star_lv": 5, "req_rp": 9000,  "name": "전설 ★5 (풀 무지개 패왕)", "rp_str": "9,000+ RP (6,000+ LP)",        "h_str": "순공 150h+ 돌파",   "rank_req": "👑 서버 1~3위", "effect_desc": "Red-Violet 전대역 풀 무지개 홀로그램 + 8각 스타 다이아몬드 코어",  "color": "#00E5FF", "accent": "#FFFFFF"},
        ]

        for s_info in LEGENDARY_STARS_INFO:
            slv = s_info["star_lv"]
            is_star_me = (cur_t_idx == 6 and ((slv == cur_leg_lv) or (slv == 5 and cur_leg_lv >= 5)))
            s_bg = "#1A1816" if is_star_me else BG_MAIN

            s_card = tk.Frame(content_frame, bg=s_bg, padx=self.S(12), pady=self.S(8), highlightthickness=1, highlightbackground=s_info["color"] if is_star_me else BORDER_COL)
            s_card.pack(fill="x", pady=self.S(3))

            s_cw, s_ch = self.S(54), self.S(48)
            s_canvas = tk.Canvas(s_card, width=s_cw, height=s_ch, bg="#0C0C0C", highlightthickness=1, highlightbackground=s_info["color"] if is_star_me else BORDER_COL)
            s_canvas.pack(side="left", padx=(0, self.S(12)))

            rep_star_rk, _, _, _ = get_rank_info(s_info["req_rp"], self.anim_tick, server_rank=None)
            self._draw_codm_rank_emblem(s_canvas, s_cw * 0.5, s_ch * 0.48, rep_star_rk, self.dpi_scale * 0.28)

            s_right = tk.Frame(s_card, bg=s_bg)
            s_right.pack(side="left", fill="both", expand=True)

            sr1 = tk.Frame(s_right, bg=s_bg)
            sr1.pack(fill="x")
            tk.Label(sr1, text=s_info["name"], font=("맑은 고딕", 10, "bold"), bg=s_bg, fg=s_info["accent"]).pack(side="left")
            if is_star_me:
                tk.Label(sr1, text="📍 내 현재 티어", font=("맑은 고딕", 8, "bold"), bg="#FDE047", fg="#0A0A0A", padx=self.S(5), pady=self.S(1)).pack(side="left", padx=self.S(6))
            tk.Label(sr1, text=s_info["rank_req"], font=("맑은 고딕", 9, "bold"), bg=s_bg, fg="#FDE047" if slv == 5 else s_info["color"]).pack(side="right")

            sr2 = tk.Frame(s_right, bg=s_bg)
            sr2.pack(fill="x", pady=(self.S(1), self.S(3)))
            tk.Label(sr2, text=f"승격 조건: {s_info['rp_str']} ({s_info['h_str']}) & {s_info['rank_req']} 동시 충족", font=("맑은 고딕", 8), bg=s_bg, fg=TEXT_SUB).pack(side="left")

            sr3 = tk.Frame(s_right, bg=s_bg)
            sr3.pack(fill="x")
            tk.Label(sr3, text=f"✨ {s_info['effect_desc']}", font=("맑은 고딕", 8), bg=s_bg, fg=s_info["accent"]).pack(side="left")

        bottom_frame = tk.Frame(win, bg=BG_PANEL)
        bottom_frame.pack(fill="x", pady=(self.S(10), 0))
        rule_box = tk.Frame(bottom_frame, bg=BG_MAIN, padx=self.S(12), pady=self.S(8), highlightthickness=1, highlightbackground=BORDER_COL)
        rule_box.pack(fill="x", pady=(0, self.S(8)))
        tk.Label(rule_box, text="📌 4단계 정산 & 원금 보장 :  ① 목표 100% 완수 +50~+200 RP   ② 50% 이상 부분달성 +15~+35 RP   ③ 15분 출석 시 감점 0   ④ 마스터 미만 순공 원금 100% 보장", font=("맑은 고딕", 8), bg=BG_MAIN, fg=TEXT_SUB).pack(anchor="w")
        tk.Button(bottom_frame, text="확인 완료", font=("맑은 고딕", 9, "bold"), bg=ACCENT_WHITE, fg="#0A0A0A", activebackground="#CCCCCC", activeforeground="#0A0A0A", relief="flat", padx=self.S(20), pady=self.S(5), cursor="hand2", command=win.destroy).pack(side="right")

        self._center_window(win, 680, 560)

    def open_rival_battle_dialog(self, slot_rank: int = None):
        """리더보드에서 선택한 라이벌과 RP를 걸고 오늘의 순공시간으로 1:1 승부를 벌이는 모달 (1일 1회 제한)"""
        ab = self.data.get("active_battle")

        # 이미 진행 중인 배틀이 있을 때 해당 배틀 현황/결판 모달 표시
        if isinstance(ab, dict) and ab.get("date") == self.current_date_str:
            self._open_active_battle_status_modal(ab)
            return

        # 하루 1회 배틀 완료 여부 체크 (무한 꽁점수 파밍 원천 차단)
        b_hist = self.data.get("battle_history", [])
        today_done = next((bh for bh in b_hist if bh.get("date") == self.current_date_str), None)
        if today_done:
            res_txt = "승리" if today_done.get("won") else "패배/항복"
            messagebox.showinfo(
                "일일 배틀 횟수 제한 (1일 1매치)",
                f"오늘({self.current_date_str})의 1:1 라이벌 매치는 이미 종료되었습니다!\n"
                f"· 대결 상대: {today_done.get('rival_name')}\n"
                f"· 결과: {res_txt} ({int(today_done.get('delta_rp', 0)):+d} RP)\n\n"
                f"라이벌 배틀은 하루에 딱 1번만 진검승부로 진행할 수 있습니다. 내일 다시 도전하세요!",
                parent=self.root,
            )
            return

        if slot_rank is None:
            messagebox.showinfo(
                "라이벌 선택 안내",
                "리더보드 리스트에서 대결하고 싶은 라이벌(친구 또는 프로 선수) 우측의 [⚔ 배틀] 버튼을 클릭해주세요!",
                parent=self.root,
            )
            return

        slot_rank = int(slot_rank)
        now_dt = datetime.datetime.now()
        n_pop, s_eff = self._server_params(now_dt)
        rv_name = self._get_slot_name(slot_rank)
        rv_mins = self._slot_minutes(slot_rank, n_pop, s_eff)
        rv_today_min, rv_base_target_min, _ = self._slot_daily_stats(slot_rank, rv_mins, now_dt)
        rv_rk, _, _, _ = get_rank_info(rv_mins, self.anim_tick, server_rank=slot_rank)

        my_mins = self.get_season_minutes()
        my_today_min = self.get_day_seconds(self.current_date_str) // 60

        # 언더독 배당: 상대가 나보다 RP가 높을수록 상승 (2,000 RP 차이에서 최대 2.0배)
        mult = 1.0 + min(1.0, max(0, rv_mins - my_mins) / 2000)

        win = tk.Toplevel(self.root)
        win.title(f"⚔ 1:1 라이벌 RP 데스매치 — vs {rv_name}")
        win.configure(bg=BG_PANEL, padx=self.S(24), pady=self.S(18))
        win.resizable(True, True)
        win.minsize(self.S(460), self.S(390))
        win.transient(self.root)
        win.grab_set()

        tk.Label(
            win,
            text=f"⚔  나  vs  {rv_name}  (1일 1회 진검승부)",
            font=("맑은 고딕", 12, "bold"),
            bg=BG_PANEL,
            fg="#FDE047",
        ).pack(anchor="w", pady=(0, self.S(6)))

        tk.Label(
            win,
            text="· 하루에 단 1번만 도전할 수 있으며, 오늘 내 순공시간이 상대의 일일 목표를 돌파하면 승리합니다!\n"
                 "· 베팅 RP가 클수록 승리 시 얻는 보상과 패배 시 차감되는 리스크가 함께 커집니다.",
            font=("맑은 고딕", 9),
            bg=BG_PANEL,
            fg=TEXT_SUB,
            justify="left",
            anchor="w",
        ).pack(fill="x", pady=(0, self.S(10)))

        vs_box = tk.Frame(
            win,
            bg=BG_MAIN,
            padx=self.S(14),
            pady=self.S(12),
            highlightthickness=1,
            highlightbackground=BORDER_COL,
        )
        vs_box.pack(fill="x", pady=(0, self.S(12)))

        tk.Label(
            vs_box,
            text=f"상대 라이벌 : {rv_name} ({rv_rk['full_name']} · {rv_mins:,} RP)",
            font=("맑은 고딕", 10, "bold"),
            bg=BG_MAIN,
            fg=rv_rk["accent_color"],
        ).pack(anchor="w")

        tk.Label(
            vs_box,
            text=f"· 상대 평소 일일 페이스 : 약 {rv_base_target_min}분 ({rv_base_target_min // 60}h {rv_base_target_min % 60:02d}m)  |  현재 {rv_today_min}분 진행 중",
            font=("맑은 고딕", 9, "bold"),
            bg=BG_MAIN,
            fg="#F87171",
        ).pack(anchor="w", pady=(self.S(3), 0))

        tk.Label(
            vs_box,
            text=f"· 내 오늘 현재 순공 : {my_today_min}분 ({my_today_min // 60}h {my_today_min % 60:02d}m)  |  언더독 배당 : x{mult:.2f}배",
            font=("맑은 고딕", 9, "bold"),
            bg=BG_MAIN,
            fg="#38BDF8",
        ).pack(anchor="w", pady=(self.S(3), 0))

        # 베팅 RP 선택
        tk.Label(
            win,
            text="걸고 싸울 판돈(베팅 RP) 선택 :",
            font=("맑은 고딕", 9, "bold"),
            bg=BG_PANEL,
            fg=TEXT_MAIN,
        ).pack(anchor="w", pady=(0, self.S(4)))

        wager_var = tk.IntVar(value=60)
        w_frame = tk.Frame(win, bg=BG_PANEL)
        w_frame.pack(fill="x", pady=(0, self.S(12)))

        wager_specs = [
            (30, "30 RP (단기 스퍼트)"),
            (60, "60 RP (자존심 매치)"),
            (100, "100 RP (데스매치)"),
            (150, "150 RP (올인 혈투)"),
        ]
        need_more = max(0, rv_base_target_min - my_today_min)
        goal_hint = "이미 목표 돌파!" if need_more == 0 else f"앞으로 +{need_more}분"
        for w_val, w_label in wager_specs:
            win_amt = int(round(w_val * mult))
            tk.Radiobutton(
                w_frame,
                text=f"{w_label} : 승리 목표 {rv_base_target_min}분 ({goal_hint})  →  승: 나 +{win_amt}/상대 -{win_amt} · 패 -{w_val} RP",
                variable=wager_var,
                value=w_val,
                font=("맑은 고딕", 9, "bold" if w_val == 60 else "normal"),
                bg=BG_PANEL,
                fg=TEXT_MAIN,
                selectcolor=BG_MAIN,
                activebackground=BG_PANEL,
                activeforeground=TEXT_MAIN,
            ).pack(anchor="w", pady=self.S(1))

        def confirm_battle():
            wager = int(wager_var.get())
            win_rp = int(round(wager * mult))
            eff_target = rv_base_target_min
            self.data["active_battle"] = {
                "date": self.current_date_str,
                "slot_rank": slot_rank,
                "rival_name": rv_name,
                "start_my_min": my_today_min,
                "rival_target_min": eff_target,
                "wager_rp": wager,
                "win_rp": win_rp,
                "mult": mult,
            }
            self.save_data()
            self.refresh_all_ui()
            self.sync_cloud_async()
            self.trigger_celebration(f"⚔ VS {rv_name} 배틀 시작! (목표 {eff_target}m)")
            win.destroy()

        btn_f = tk.Frame(win, bg=BG_PANEL)
        btn_f.pack(pady=(self.S(6), 0))

        tk.Button(
            btn_f,
            text="⚔ 라이벌 매치 시작!",
            font=("맑은 고딕", 10, "bold"),
            bg="#FDE047",
            fg="#0A0A0A",
            relief="flat",
            padx=self.S(18),
            pady=self.S(5),
            cursor="hand2",
            command=confirm_battle,
        ).pack(side="left", padx=self.S(4))

        tk.Button(
            btn_f,
            text="취소",
            font=("맑은 고딕", 9),
            bg=BG_BTN,
            fg=TEXT_SUB,
            relief="flat",
            padx=self.S(14),
            pady=self.S(5),
            cursor="hand2",
            command=win.destroy,
        ).pack(side="left", padx=self.S(4))

        self._center_window(win, 520, 400)

    def _bind_vs_bars(self, bar_c: tk.Canvas, snap: dict, compact: bool = False):
        def _draw(_e=None):
            bar_c.delete("all")
            w = max(180 if compact else 200, bar_c.winfo_width())
            h = max(20 if compact else 30, bar_c.winfo_height())
            denom = max(1, snap["target_min"])
            my_r = min(1.0, snap["my_today_min"] / float(denom))
            rv_r = min(1.0, snap["rv_today_min"] / float(denom))
            px = self.S(6 if compact else 8)
            bar_c.create_rectangle(0, 0, int(w * my_r), h // 2 - 1, fill="#10B981" if snap["can_win"] else "#38BDF8", width=0)
            bar_c.create_text(
                px, h // 4,
                text=f"나 {snap['my_today_min']}m/{snap['target_min']}m ({int(my_r * 100)}%)",
                fill="#FFFFFF", font=("Consolas", 8, "bold"), anchor="w"
            )
            bar_c.create_rectangle(0, h // 2 + 1, int(w * rv_r), h, fill="#E11D48", width=0)
            rv_tail = f"  [승 +{snap['win_rp']} / 패 -{snap['wager']} RP]" if compact else ""
            bar_c.create_text(
                px, (h * 3) // 4,
                text=f"{snap['rv_name']} {snap['rv_today_min']}m/{snap['target_min']}m ({int(rv_r * 100)}%){rv_tail}",
                fill="#FFFFFF", font=("Consolas", 8, "bold"), anchor="w"
            )
        bar_c.bind("<Configure>", _draw)

    def claim_active_battle_win(self, parent_win=None):
        """현재 진행 중인 1:1 배틀에서 승리 목표 시간을 달성했을 때 즉시 승리를 확정하고 보상 RP를 수령"""
        snap = self._get_active_battle_snapshot()
        if not snap or not snap["can_win"]:
            return False
        win_rp, rv_name = snap["win_rp"], snap["rv_name"]
        self._record_battle_result(
            self.current_date_str, snap["slot_rank"], rv_name,
            snap["my_today_min"], snap["rv_today_min"], snap["wager"], win_rp, True
        )
        self.save_data()
        self.refresh_all_ui()
        self.trigger_celebration(f"🏆 vs {rv_name} 격파! 나 +{win_rp} / 상대 -{win_rp} RP!")
        if parent_win is not None:
            try:
                parent_win.destroy()
            except Exception:
                pass
        return True

    def _open_active_battle_status_modal(self, ab: dict):
        """현재 진행 중인 1:1 라이벌 배틀의 실시간 현황 확인 및 목표 달성 승리 확정 / 항복 모달"""
        snap = self._get_active_battle_snapshot()
        if not snap:
            return
        slot_rank, rv_name = snap["slot_rank"], snap["rv_name"]
        rv_today_min, rv_target_min = snap["rv_today_min"], snap["target_min"]
        rv_live_rp, rv_base_target = snap["rv_live_rp"], snap["rv_base_target_min"]
        my_today_min, added_since_start = snap["my_today_min"], snap["my_added_min"]
        wager, win_rp, can_instant_win = snap["wager"], snap["win_rp"], snap["can_win"]
        my_mins = self.get_season_minutes()

        win = tk.Toplevel(self.root)
        win.title(f"🔥 진행 중인 1:1 라이벌 배틀 — vs {rv_name}")
        win.configure(bg=BG_PANEL, padx=self.S(24), pady=self.S(18))
        win.resizable(True, True)
        win.minsize(self.S(500), self.S(390))
        win.transient(self.root)
        win.grab_set()

        tk.Label(
            win, text=f"🔥 1:1 라이벌 데스매치 실시간 중계 : 나 vs {rv_name}",
            font=("맑은 고딕", 12, "bold"), bg=BG_PANEL, fg="#FDE047"
        ).pack(anchor="w", pady=(0, self.S(8)))

        box = tk.Frame(
            win, bg=BG_MAIN, padx=self.S(14), pady=self.S(12),
            highlightthickness=2, highlightbackground="#10B981" if can_instant_win else "#FDE047"
        )
        box.pack(fill="x", pady=(0, self.S(12)))

        tk.Label(
            box, text=f"▶ 나 ({self.data.get('character_name', '나')}) : 오늘 {my_today_min}분 (배틀 시작 후 +{added_since_start}분)  ·  총 {my_mins:,} RP",
            font=("맑은 고딕", 10, "bold"), bg=BG_MAIN, fg="#38BDF8"
        ).pack(anchor="w")

        lead_diff = my_today_min - rv_today_min
        lead_str = f"내가 +{lead_diff}분 리드 중" if lead_diff >= 0 else f"상대가 +{abs(lead_diff)}분 앞서는 중"
        tk.Label(
            box, text=f"▶ 라이벌 ({rv_name}) : 오늘 {rv_today_min}분 (🔥 배틀 열공중 · 목표 {rv_target_min}m)  ·  총 {rv_live_rp:,} RP",
            font=("맑은 고딕", 9, "bold"), bg=BG_MAIN, fg="#F87171"
        ).pack(anchor="w", pady=(self.S(3), 0))

        tk.Label(
            box, text=f"▶ 승리 조건 : 오늘 {rv_target_min}분 돌파 ({lead_str})  |  승리 시 +{win_rp} RP / 패배 시 -{wager} RP",
            font=("맑은 고딕", 9, "bold"), bg=BG_MAIN, fg="#FDE047"
        ).pack(anchor="w", pady=(self.S(4), self.S(8)))

        bar_c = tk.Canvas(box, height=self.S(38), bg="#0C0C0E", highlightthickness=1, highlightbackground=BORDER_COL)
        bar_c.pack(fill="x")
        self._bind_vs_bars(bar_c, snap, compact=False)

        if can_instant_win:
            status_txt = (
                f"🏆 승리 목표({rv_target_min}분)를 완벽히 돌파했습니다! (내 기록 {my_today_min}분 vs {rv_name} {rv_today_min}분)\n"
                f"아래 [🏆 승리 확정 및 +{win_rp} RP 즉시 수령] 버튼을 눌러 보상을 받으세요!"
            )
            status_col = "#10B981"
        else:
            status_txt = (
                f"승리 목표({rv_target_min}분) 돌파까지 앞으로 +{rv_target_min - my_today_min}분 남았습니다! ({rv_name}도 현재 {rv_today_min}분으로 맹추격 중!)\n"
                f"자정까지 목표({rv_target_min}분)를 달성하면 승리하며, 미달 시 -{wager} RP가 차감됩니다."
            )
            status_col = "#38BDF8" if my_today_min >= rv_today_min else "#F87171"

        tk.Label(
            win, text=status_txt, font=("맑은 고딕", 9, "bold"),
            bg=BG_PANEL, fg=status_col, justify="left", anchor="w"
        ).pack(fill="x", pady=(0, self.S(14)))

        def forfeit_battle():
            pen = max(10, wager // 2)
            if not messagebox.askyesno(
                "배틀 항복 확인",
                f"정말 {rv_name}와의 대결을 포기하시겠습니까?\n항복 시 위약금으로 -{pen} RP(베팅액의 50%)가 즉시 차감됩니다.",
                parent=win,
            ):
                return
            self._record_battle_result(
                self.current_date_str, slot_rank, rv_name,
                my_today_min, rv_today_min, wager, -pen, False
            )
            self.save_data()
            self.refresh_all_ui()
            self.sync_cloud_async()
            self.spawn_floating_text(f"배틀 항복: -{pen} RP", "#F87171")
            win.destroy()

        btn_f = tk.Frame(win, bg=BG_PANEL)
        btn_f.pack(fill="x")
        if can_instant_win:
            tk.Button(
                btn_f, text=f"🏆 목표 격파! 지금 승리 확정 (+{win_rp} RP)", font=("맑은 고딕", 9, "bold"),
                bg="#10B981", fg="#0A0A0A", relief="flat", padx=self.S(14), pady=self.S(5), cursor="hand2",
                command=lambda: self.claim_active_battle_win(parent_win=win),
            ).pack(side="left", padx=(0, self.S(6)))
        tk.Button(
            btn_f, text=f"🏳 항복 (-{max(10, wager // 2)} RP)", font=("맑은 고딕", 9),
            bg=BG_BTN, fg="#F87171", relief="flat", padx=self.S(12), pady=self.S(5), cursor="hand2",
            command=forfeit_battle,
        ).pack(side="left")
        tk.Button(
            btn_f, text="닫기", font=("맑은 고딕", 9), bg=BG_BTN, fg=TEXT_SUB,
            relief="flat", padx=self.S(16), pady=self.S(5), cursor="hand2", command=win.destroy
        ).pack(side="right")

        self._center_window(win, 460, 320)

    def calculate_streak(self) -> int:
        d = datetime.date.today()
        if self.get_day_seconds(d.strftime("%Y-%m-%d")) < 60:
            d = d - datetime.timedelta(days=1)
        return self._streak_ending(d)

    def _streak_ending(self, d: datetime.date) -> int:
        """d에서 과거로 이어지는 연속 공부일 수. 보호권 사용일은 끊지 않고 건너뛴다(+1 없음)."""
        frozen = self.data.get("freeze_used_dates", [])
        streak = 0
        while True:
            ds = d.strftime("%Y-%m-%d")
            if self.get_day_seconds(ds) >= 60:
                streak += 1
            elif ds not in frozen:
                return streak
            d = d - datetime.timedelta(days=1)

    def use_streak_freeze_if_needed(self) -> bool:
        """어제(오늘은 절대 아님)를 빠뜨렸고 그 전에 스트릭이 있었다면 보호권 1개 자동 사용"""
        y = datetime.date.today() - datetime.timedelta(days=1)
        ys = y.strftime("%Y-%m-%d")
        used = self.data.setdefault("freeze_used_dates", [])
        if (self.get_day_seconds(ys) >= 60 or ys in used or int(self.data.get("streak_freezes", 0)) <= 0
                or self._streak_ending(y - datetime.timedelta(days=1)) == 0):
            return False
        self.data["streak_freezes"] = int(self.data["streak_freezes"]) - 1
        used.append(ys)
        self.save_data()
        self.trigger_celebration("❄️ 연속 출석 보호권 1개 사용으로 스트릭 유지!")
        return True

    # ==========================================================================
    # UI 구성
    # ==========================================================================
    def setup_styles(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TNotebook", background=BG_MAIN, borderwidth=0)
        style.configure(
            "TNotebook.Tab",
            background=BG_PANEL,
            foreground=TEXT_MUTED,
            padding=[self.S(18), self.S(7)],
            font=("맑은 고딕", 10, "bold"),
            borderwidth=0,
        )
        style.map(
            "TNotebook.Tab",
            background=[("selected", BG_BTN)],
            foreground=[("selected", TEXT_MAIN)],
        )

    def build_ui(self):
        self.full_container = tk.Frame(self.root, bg=BG_MAIN)
        self.full_container.pack(fill="both", expand=True)

        # 상단 바
        self.header_frame = tk.Frame(
            self.full_container,
            bg=BG_PANEL,
            height=self.S(46),
            highlightthickness=1,
            highlightbackground=BORDER_COL,
        )
        self.header_frame.pack(fill="x", side="top")
        self.header_frame.pack_propagate(False)

        self.mini_btn = tk.Button(
            self.header_frame,
            text="미니 위젯",
            font=("맑은 고딕", 10, "bold"),
            bg=BG_BTN,
            fg=TEXT_MAIN,
            activebackground=BG_BTN_HOVER,
            activeforeground="#FFFFFF",
            relief="flat",
            padx=self.S(14),
            pady=self.S(4),
            cursor="hand2",
            command=self.toggle_mini_mode,
        )
        self.mini_btn.pack(side="right", padx=self.S(14), pady=self.S(6))
        self._small_btn(self.header_frame, "📊 통계", self.open_stats_dialog, fg=TEXT_MAIN, padx=12).pack(side="right", pady=self.S(6))
        self.sync_btn = self._small_btn(self.header_frame, "☁ 동기화", self.open_cloud_sync_dialog, fg=TEXT_SUB, padx=10)
        self.sync_btn.pack(side="right", padx=(0, self.S(6)), pady=self.S(6))

        self.header_stats_lbl = tk.Label(
            self.header_frame,
            text="연속 0일  |  시즌 00:00:00  |  총 누적 00:00:00",
            font=("맑은 고딕", 10, "bold"),
            bg=BG_PANEL,
            fg=TEXT_SUB,
        )
        self.header_stats_lbl.pack(side="left", padx=self.S(16))

        # 메인 좌우 분할
        self.main_paned = tk.Frame(self.full_container, bg=BG_MAIN)
        self.main_paned.pack(fill="both", expand=True, padx=self.S(14), pady=self.S(12))

        # 좌측 패널
        self.left_panel = tk.Frame(
            self.main_paned,
            bg=BG_PANEL,
            width=self.S(345),
            highlightthickness=1,
            highlightbackground=BORDER_COL,
        )
        self.left_panel.pack(side="left", fill="both", expand=False, padx=(0, self.S(12)))
        self.left_panel.pack_propagate(False)
        self.build_left_panel()

        # 우측 패널
        self.right_panel = tk.Frame(self.main_paned, bg=BG_MAIN)
        self.right_panel.pack(side="left", fill="both", expand=True)
        self.build_right_panel()

        # 미니 위젯 전용 컨테이너
        self.mini_container = tk.Frame(
            self.root,
            bg=BG_MAIN,
            highlightthickness=1,
            highlightbackground=BORDER_COL,
        )
        self.build_mini_widget_ui()

    def build_mini_widget_ui(self):
        self.mini_timer_lbl = tk.Label(
            self.mini_container,
            text="00:00:00",
            font=("Consolas", 26, "bold"),
            bg=BG_MAIN,
            fg=TEXT_MAIN,
        )
        self.mini_timer_lbl.pack(pady=(self.S(6), 0))

        self.mini_status_lbl = tk.Label(self.mini_container, text="", font=("맑은 고딕", 8), bg=BG_MAIN, fg=TEXT_SUB)
        self.mini_status_lbl.pack()
        mini_bar = tk.Frame(self.mini_container, bg=BG_BTN, height=self.S(5))
        mini_bar.pack(fill="x", padx=self.S(12), pady=(self.S(2), 0))
        self.mini_bar_fill = tk.Frame(mini_bar, bg="#4ADE80")

        m_btn_row = tk.Frame(self.mini_container, bg=BG_MAIN)
        m_btn_row.pack(fill="x", padx=self.S(12), pady=(0, self.S(10)))

        restore_btn = tk.Button(
            m_btn_row,
            text="복귀",
            font=("맑은 고딕", 9, "bold"),
            bg=BG_BTN,
            fg=TEXT_SUB,
            activebackground=BG_BTN_HOVER,
            activeforeground=TEXT_MAIN,
            relief="flat",
            padx=self.S(12),
            pady=self.S(4),
            cursor="hand2",
            command=self.toggle_mini_mode,
        )
        restore_btn.pack(side="right")

        self.mini_start_btn = tk.Button(
            m_btn_row,
            text="▶ 시작",
            font=("맑은 고딕", 9, "bold"),
            bg=ACCENT_WHITE,
            fg="#0A0A0A",
            activebackground="#CCCCCC",
            activeforeground="#0A0A0A",
            relief="flat",
            pady=self.S(4),
            cursor="hand2",
            command=self.toggle_stopwatch,
        )
        self.mini_start_btn.pack(side="left", fill="x", expand=True, padx=(0, self.S(6)))

    def build_left_panel(self):
        # 1) 상단 타이머 & 버튼
        top_box = tk.Frame(self.left_panel, bg=BG_PANEL)
        top_box.pack(fill="x", padx=self.S(16), pady=(self.S(14), self.S(6)))

        self.timer_lbl = tk.Label(
            top_box,
            text="00:00:00",
            font=("Consolas", 34, "bold"),
            bg=BG_PANEL,
            fg=TEXT_MAIN,
        )
        self.timer_lbl.pack(pady=(0, self.S(8)))

        btn_frame = tk.Frame(top_box, bg=BG_PANEL)
        btn_frame.pack(fill="x")

        self.manual_btn = tk.Button(
            btn_frame,
            text="시간 수정",
            font=("맑은 고딕", 10),
            bg=BG_BTN,
            fg=TEXT_SUB,
            activebackground=BG_BTN_HOVER,
            activeforeground=TEXT_MAIN,
            relief="flat",
            pady=self.S(6),
            padx=self.S(14),
            cursor="hand2",
            command=self.open_manual_time_dialog,
        )
        self.manual_btn.pack(side="right", padx=(self.S(6), 0))

        self.start_btn = tk.Button(
            btn_frame,
            text="▶ 시작",
            font=("맑은 고딕", 10, "bold"),
            bg=ACCENT_WHITE,
            fg="#0A0A0A",
            activebackground="#CCCCCC",
            activeforeground="#0A0A0A",
            relief="flat",
            pady=self.S(6),
            cursor="hand2",
            command=self.toggle_stopwatch,
        )
        self.start_btn.pack(side="left", fill="x", expand=True)
        self.build_motivation_widgets(top_box)

        # 2) 하단 랭크 & 진행 게이지 (먼저 side="bottom"으로 배치하여 절대 바닥에 잘리지 않게 보장!)
        char_info_frame = tk.Frame(self.left_panel, bg=BG_PANEL)
        char_info_frame.pack(side="bottom", fill="x", padx=self.S(16), pady=(self.S(4), self.S(14)))

        # 2-1) 내 이름 + [이름 변경] / [시즌 초기화] 버튼 행
        profile_row = tk.Frame(char_info_frame, bg=BG_PANEL)
        profile_row.pack(fill="x", pady=(0, self.S(3)))

        reset_btn = tk.Button(
            profile_row,
            text="시즌 초기화",
            font=("맑은 고딕", 8),
            bg=BG_BTN,
            fg=TEXT_SUB,
            activebackground=BG_BTN_HOVER,
            activeforeground=TEXT_MAIN,
            relief="flat",
            padx=self.S(7),
            pady=self.S(2),
            cursor="hand2",
            command=self.open_season_reset_dialog,
        )
        reset_btn.pack(side="right")

        tier_guide_btn = tk.Button(
            profile_row,
            text="티어표",
            font=("맑은 고딕", 8, "bold"),
            bg="#1E1B4B",
            fg="#A5B4FC",
            activebackground="#312E81",
            activeforeground="#FFFFFF",
            relief="flat",
            padx=self.S(7),
            pady=self.S(2),
            cursor="hand2",
            command=self.open_tier_guide_dialog,
        )
        tier_guide_btn.pack(side="right", padx=(0, self.S(4)))

        self.my_profile_name_lbl = tk.Label(
            profile_row,
            text="USER",
            font=("맑은 고딕", 10, "bold"),
            bg=BG_PANEL,
            fg=TEXT_MAIN,
            anchor="w",
            cursor="hand2",
        )
        self.my_profile_name_lbl.pack(side="left", fill="x", expand=True)
        self.my_profile_name_lbl.bind("<Button-1>", lambda e: self.open_rename_dialog(is_me=True))

        # 2-2) 시즌 티어 + 서버 순위/상위 % 전용 행 (버튼과 겹치지 않아 절대 잘리지 않음)
        rank_row = tk.Frame(char_info_frame, bg=BG_PANEL)
        rank_row.pack(fill="x", pady=(0, self.S(5)))

        self.char_rank_badge_lbl = tk.Label(
            rank_row,
            text="상위 50%",
            font=("맑은 고딕", 9, "bold"),
            bg=BG_PANEL,
            fg=TEXT_SUB,
            anchor="e",
        )
        self.char_rank_badge_lbl.pack(side="right")

        self.char_name_lbl = tk.Label(
            rank_row,
            text="Season 1 · Rookie I",
            font=("Consolas", 10, "bold"),
            bg=BG_PANEL,
            fg=TEXT_MAIN,
            anchor="w",
            cursor="hand2",
        )
        self.char_name_lbl.pack(side="left", fill="x", expand=True)
        self.char_name_lbl.bind("<Button-1>", lambda e: self.open_tier_guide_dialog())

        self.exp_bar_canvas = tk.Canvas(
            char_info_frame,
            height=self.S(24),
            bg=BG_MAIN,
            highlightthickness=1,
            highlightbackground=BORDER_COL,
            cursor="hand2",
        )
        self.exp_bar_canvas.pack(fill="x")
        self.exp_bar_canvas.bind("<Button-1>", lambda e: self.open_tier_guide_dialog())

        # 3) 중앙 랭크 휘장 캔버스 (남은 중앙 공간을 꽉 채움)
        canvas_container = tk.Frame(
            self.left_panel,
            bg="#0C0C0C",
            bd=0,
            highlightthickness=1,
            highlightbackground=BORDER_COL,
        )
        canvas_container.pack(fill="both", expand=True, padx=self.S(16), pady=self.S(8))
        self.canvas_container = canvas_container

        self.char_canvas = ReusingCanvas(
            canvas_container,
            bg="#0C0C0C",
            highlightthickness=0,
            cursor="hand2",
        )
        self.char_canvas.pack(fill="both", expand=True)
        self.char_canvas.bind("<Button-1>", lambda e: self.open_tier_guide_dialog())

    # ==========================================================================
    # 집중 세션 · 일일 미션 · 한 줄 다짐 · 업적
    # ==========================================================================
    def _small_btn(self, parent, text, cmd, **kw):
        return tk.Button(parent, text=text, font=("맑은 고딕", 9), bg=kw.pop("bg", BG_BTN), fg=kw.pop("fg", TEXT_SUB),
                         activebackground=BG_BTN_HOVER, activeforeground=TEXT_MAIN, relief="flat",
                         padx=self.S(kw.pop("padx", 8)), pady=self.S(2), cursor="hand2", command=cmd, **kw)

    def build_motivation_widgets(self, parent):
        self.exam_box = tk.Frame(parent, bg=BG_PANEL)
        self.exam_box.pack(fill="x", pady=(self.S(8), 0))
        self.exam_lbl = tk.Label(self.exam_box, text="", font=("맑은 고딕", 9, "bold"), bg=BG_PANEL, fg=TEXT_MAIN, anchor="w")
        self.exam_lbl.pack(fill="x")
        exam_track = tk.Frame(self.exam_box, bg=BG_BTN, height=self.S(8))
        exam_track.pack(fill="x", pady=(self.S(3), 0))
        self.exam_fill = tk.Frame(exam_track, bg="#F87171")

        self.goal_btn = self._small_btn(parent, "", self.open_goals_dialog, fg=TEXT_MAIN)
        self.goal_btn.pack(fill="x", pady=(self.S(8), 0))

    def refresh_motivation_ui(self, streak: int = None):
        # 미니 위젯 HUD: 오늘 목표 진행
        frac = self.get_day_seconds(self.current_date_str) / 60 / max(1, self.get_daily_goal_mins())
        streak = self.calculate_streak() if streak is None else streak
        self.mini_status_lbl.configure(text=f"오늘 목표 {int(frac * 100)}% · 🔥 {streak}일 연속")
        self.mini_bar_fill.place(x=0, y=0, relheight=1, relwidth=min(1.0, frac))

        ex = exam_progress(datetime.date.fromisoformat(self.current_date_str), self.get_dday())
        if ex:
            self.exam_box.pack(fill="x", pady=(self.S(8), 0), before=self.goal_btn)
            self.exam_lbl.configure(text=ex[0])
            self.exam_fill.place(x=0, y=0, relheight=1, relwidth=ex[1])
        else:
            self.exam_box.pack_forget()

        wk_h = self.get_week_seconds() / 3600
        have = len(self.data["unlocked_achievements"])
        self.goal_btn.configure(text=f"🎯 주간 {wk_h:.0f}h/{self.data['weekly_goal_hours']}h · 🏅 업적 {have}/{len(ACHIEVEMENTS)}")

    def _week_days(self, week_offset: int = 0) -> list:
        today = datetime.date.fromisoformat(self.current_date_str)
        mon = today - datetime.timedelta(days=today.weekday() - 7 * week_offset)
        return [(mon + datetime.timedelta(days=i)).strftime("%Y-%m-%d") for i in range(7)]

    def get_week_seconds(self, week_offset: int = 0) -> int:
        return sum(self.get_day_seconds(ds) for ds in self._week_days(week_offset))

    def get_weekly_review(self) -> dict:
        days = self._week_days()
        this_s, last_s = self.get_week_seconds(), self.get_week_seconds(-1)
        d = this_s - last_s
        best = max(days, key=self.get_day_seconds)
        bh = [b for b in self.data.get("battle_history", []) if isinstance(b, dict) and days[0] <= str(b.get("date", "")) <= days[6]]
        wins = sum(1 for b in bh if b.get("won"))
        return {
            "this_sec": this_s, "last_sec": last_s,
            "delta_str": f"{'+' if d >= 0 else '-'}{format_mins_hm(abs(d) // 60)} {'▲' if d >= 0 else '▼'}",
            "best_day": best if self.get_day_seconds(best) > 0 else None,
            "wins": wins, "losses": len(bh) - wins,
            "freezes": int(self.data.get("streak_freezes", 0)),
        }

    def open_stats_dialog(self):
        win = tk.Toplevel(self.root)
        win.title("통계 & 주간 회고")
        win.configure(bg=BG_PANEL, padx=self.S(18), pady=self.S(14))

        rv = self.get_weekly_review()
        best = f"{rv['best_day'][5:]} ({format_mins_hm(self.get_day_seconds(rv['best_day']) // 60)})" if rv["best_day"] else "-"
        card = tk.Frame(win, bg=BG_MAIN, highlightthickness=1, highlightbackground=BORDER_COL, padx=self.S(12), pady=self.S(8))
        card.pack(fill="x", pady=(0, self.S(10)))
        tk.Label(card, text="이번 주 vs 지난 주", font=("맑은 고딕", 10, "bold"), bg=BG_MAIN, fg=TEXT_MAIN, anchor="w").pack(fill="x")
        for line in (
            f"이번 주 {format_mins_hm(rv['this_sec'] // 60)} · 지난 주 {format_mins_hm(rv['last_sec'] // 60)} · {rv['delta_str']}",
            f"최고의 날 {best} · 라이벌전 {rv['wins']}승 {rv['losses']}패 · ❄️ 보호권 {rv['freezes']}/2",
        ):
            tk.Label(card, text=line, font=("맑은 고딕", 9), bg=BG_MAIN, fg=TEXT_SUB, anchor="w").pack(fill="x")
        self._draw_week_chart(win)

        d = self.current_date_str
        wk = self._week_days()
        periods = (("오늘", d, d), ("이번 주", wk[0], wk[6]), ("이번 달", d[:8] + "01", d[:8] + "31"),
                   ("시즌", str(self.data.get("season_start_date") or "")[:10], "9999"))
        grid = tk.Frame(win, bg=BG_PANEL)
        grid.pack(fill="both", expand=True)
        for i, (title, start, end) in enumerate(periods):
            total = sum(int(r.get("seconds", 0)) for ds, r in self.data["records"].items() if start <= ds <= end)
            tk.Label(grid, text=f"{title} · {format_mins_hm(total // 60)}", font=("맑은 고딕", 10, "bold"), bg=BG_PANEL, fg=TEXT_MAIN,
                     anchor="w").grid(row=i // 2, column=i % 2, sticky="w", padx=self.S(8), pady=self.S(6))
        self._center_window(win, 520, 0)

    def _draw_week_chart(self, parent):
        """요일별 이번 주(밝게)·지난 주(어둡게) 막대와 일일 목표선."""
        w, h, top, base = self.S(480), self.S(150), self.S(16), self.S(132)
        c = tk.Canvas(parent, width=w, height=h, bg=BG_MAIN, highlightthickness=0)
        c.pack(pady=(0, self.S(10)))
        this_m = [self.get_day_seconds(ds) // 60 for ds in self._week_days()]
        last_m = [self.get_day_seconds(ds) // 60 for ds in self._week_days(-1)]
        goal = self.get_daily_goal_mins()
        peak = max(this_m + last_m + [goal, 1])
        y = lambda m: base - (base - top) * m / peak
        step, bw = w / 7, self.S(18)
        for i, name in enumerate("월화수목금토일"):
            x = step * i + step / 2
            c.create_rectangle(x - bw, y(last_m[i]), x, base, fill="#3F3F46", width=0)
            c.create_rectangle(x, y(this_m[i]), x + bw, base, fill="#4ADE80" if this_m[i] >= goal else "#E5E5E5", width=0)
            if this_m[i]:
                c.create_text(x + bw / 2, y(this_m[i]) - self.S(7), text=f"{this_m[i] / 60:.1f}h", fill=TEXT_SUB, font=("Consolas", 8))
            c.create_text(x, base + self.S(9), text=name, fill=TEXT_SUB, font=("맑은 고딕", 8))
        c.create_line(0, y(goal), w, y(goal), fill="#F87171", dash=(4, 3))

    def evaluate_progress(self, streak: int = None):
        """주간 보호권 지급 + 업적 해금. 변경이 있으면 저장."""
        changed = False
        d = self.current_date_str

        # 주간 목표 달성 → 보호권 +1 (최대 2개, ISO 주당 1회)
        iso = datetime.date.fromisoformat(d).isocalendar()
        wk_key = f"{iso[0]}-W{iso[1]:02d}"
        if wk_key not in self.data["freeze_awarded_weeks"] and self.get_week_seconds() >= int(self.data["weekly_goal_hours"]) * 3600:
            self.data["freeze_awarded_weeks"].append(wk_key)
            self.data["streak_freezes"] = min(2, int(self.data.get("streak_freezes", 0)) + 1)
            self.trigger_celebration("주간 목표 달성! ❄️ 보호권 +1")
            changed = True

        have = self.data["unlocked_achievements"]
        if len(have) < len(ACHIEVEMENTS):
            streak = self.calculate_streak() if streak is None else streak
            recs = self.data["records"].values()
            best_day = max((int(v.get("seconds", 0)) for v in recs), default=0)
            met = {
                "first_hour": self.get_total_study_seconds() >= 3600,
                "streak_3": streak >= 3, "streak_7": streak >= 7, "streak_14": streak >= 14, "streak_30": streak >= 30,
                "day_6h": best_day >= 6 * 3600, "day_10h": best_day >= 10 * 3600,
                "battle_win_1": any(isinstance(b, dict) and b.get("won") for b in self.data.get("battle_history", [])),
                "tier_master": "tier_master" in have or self.get_my_rank_info()[0]["tier_idx"] >= 4,
            }
            for aid, title in ACHIEVEMENTS:
                if met[aid] and aid not in have:
                    have.append(aid)
                    self.trigger_celebration(f"업적 달성: {title}")
                    changed = True
        if changed:
            self.save_data()

    def get_dday(self) -> dict:
        d = self.data.get("dday")
        try:
            exam_progress(dday=d or DEFAULT_DDAY)
            return d or DEFAULT_DDAY
        except (KeyError, TypeError, ValueError):
            return DEFAULT_DDAY

    def set_dday(self, title: str, start: str, end: str) -> bool:
        try:
            s, e = (datetime.date.fromisoformat(x.strip()) for x in (start, end))
        except ValueError:
            return False
        if e < s:
            return False
        self.data["dday"] = {"title": title.strip() or "시험", "prep": self.current_date_str,
                             "start": s.isoformat(), "end": e.isoformat()}
        self.save_data()
        self.refresh_motivation_ui()
        self.sync_cloud_async()
        return True

    def set_weekly_goal(self, hours) -> bool:
        try:
            h = int(hours)
        except (TypeError, ValueError):
            return False
        if not 1 <= h <= 168:
            return False
        self.data["weekly_goal_hours"] = h
        self.save_data()
        self.refresh_motivation_ui()
        return True

    def open_goals_dialog(self):
        win = tk.Toplevel(self.root)
        win.title("주간 목표 & 업적")
        win.configure(bg=BG_PANEL)
        body = tk.Frame(win, bg=BG_PANEL)
        body.pack(fill="both", expand=True, padx=self.S(18), pady=self.S(14))

        def bar(parent, frac):
            c = tk.Canvas(parent, height=self.S(8), width=self.S(280), bg=BG_MAIN, highlightthickness=0)
            c.pack(fill="x", pady=(self.S(2), self.S(6)))
            c.update_idletasks()
            c.create_rectangle(0, 0, int(c.winfo_reqwidth() * frac), self.S(8), fill="#4ADE80", width=0)

        def lbl(text, fg=TEXT_MAIN, bold=False):
            tk.Label(body, text=text, font=("맑은 고딕", 10, "bold" if bold else "normal"), bg=BG_PANEL, fg=fg, anchor="w").pack(fill="x")

        wk_h, goal = self.get_week_seconds() / 3600, self.data["weekly_goal_hours"]
        lbl(f"이번 주 (월~일)  {wk_h:.1f}h / {goal}h", bold=True)
        bar(body, min(1.0, wk_h / goal))
        goal_row = tk.Frame(body, bg=BG_PANEL)
        goal_row.pack(fill="x", pady=(0, self.S(10)))
        ent = tk.Entry(goal_row, width=5, bg=BG_BTN, fg=TEXT_MAIN, insertbackground=TEXT_MAIN, relief="flat")
        ent.insert(0, str(goal))
        ent.pack(side="left")
        tk.Label(goal_row, text="시간 목표", bg=BG_PANEL, fg=TEXT_SUB).pack(side="left", padx=self.S(6))

        def apply_goal():
            if self.set_weekly_goal(ent.get()):
                win.destroy()
                self.open_goals_dialog()
            else:
                messagebox.showwarning("주간 목표", "1~168 사이 정수를 입력하세요.", parent=win)

        self._small_btn(goal_row, "저장", apply_goal).pack(side="left")

        lbl("📝 D-Day (이름 · 시작일 · 종료일, YYYY-MM-DD)", bold=True)
        dd_row = tk.Frame(body, bg=BG_PANEL)
        dd_row.pack(fill="x", pady=(self.S(2), self.S(10)))
        dd_ents = []
        for key, width in (("title", 8), ("start", 11), ("end", 11)):
            e = tk.Entry(dd_row, width=width, bg=BG_BTN, fg=TEXT_MAIN, insertbackground=TEXT_MAIN, relief="flat")
            e.insert(0, self.get_dday()[key])
            e.pack(side="left", padx=(0, self.S(4)))
            dd_ents.append(e)

        def apply_dday():
            if self.set_dday(*(e.get() for e in dd_ents)):
                win.destroy()
            else:
                messagebox.showwarning("D-Day", "날짜는 2027-04-20 형식이고, 종료일이 시작일 이후여야 해요.", parent=win)

        self._small_btn(dd_row, "저장", apply_dday).pack(side="left")

        have = self.data["unlocked_achievements"]
        lbl(f"🏅 업적 {len([a for a, _ in ACHIEVEMENTS if a in have])}/{len(ACHIEVEMENTS)}", bold=True)
        for aid, title in ACHIEVEMENTS:
            lbl(f"{'🏅' if aid in have else '🔒'} {title}", TEXT_MAIN if aid in have else TEXT_MUTED)
        self._center_window(win, 340, 0)

    def build_right_panel(self):
        self.notebook = ttk.Notebook(self.right_panel)
        self.notebook.pack(fill="both", expand=True)

        self.tab_calendar = tk.Frame(
            self.notebook,
            bg=BG_PANEL,
            highlightthickness=1,
            highlightbackground=BORDER_COL,
        )
        self.notebook.add(self.tab_calendar, text=" Calendar ")

        self.tab_leaderboard = tk.Frame(
            self.notebook,
            bg=BG_PANEL,
            highlightthickness=1,
            highlightbackground=BORDER_COL,
        )
        self.notebook.add(self.tab_leaderboard, text=" Leaderboard ")

        self.tab_history = tk.Frame(
            self.notebook,
            bg=BG_PANEL,
            highlightthickness=1,
            highlightbackground=BORDER_COL,
        )
        self.notebook.add(self.tab_history, text=" History ")

        self.build_calendar_tab()
        self.build_leaderboard_tab()
        self.build_history_tab()

    def build_calendar_tab(self):
        nav_frame = tk.Frame(self.tab_calendar, bg=BG_PANEL)
        nav_frame.pack(fill="x", padx=self.S(16), pady=(self.S(14), self.S(8)))

        self.month_summary_lbl = tk.Label(
            nav_frame,
            text="",
            font=("맑은 고딕", 10, "bold"),
            bg=BG_PANEL,
            fg=TEXT_SUB,
        )
        self.month_summary_lbl.pack(side="right")

        tk.Button(
            nav_frame,
            text="◀",
            font=("Consolas", 10, "bold"),
            bg=BG_BTN,
            fg=TEXT_MAIN,
            relief="flat",
            padx=self.S(10),
            pady=self.S(2),
            cursor="hand2",
            command=self.prev_month,
        ).pack(side="left")

        self.month_title_lbl = tk.Label(
            nav_frame,
            text="2026. 10",
            font=("Consolas", 15, "bold"),
            bg=BG_PANEL,
            fg=TEXT_MAIN,
            padx=self.S(12),
        )
        self.month_title_lbl.pack(side="left")

        tk.Button(
            nav_frame,
            text="▶",
            font=("Consolas", 10, "bold"),
            bg=BG_BTN,
            fg=TEXT_MAIN,
            relief="flat",
            padx=self.S(10),
            pady=self.S(2),
            cursor="hand2",
            command=self.next_month,
        ).pack(side="left")

        tk.Button(
            nav_frame,
            text="오늘",
            font=("맑은 고딕", 9, "bold"),
            bg=BG_BTN,
            fg=TEXT_SUB,
            relief="flat",
            padx=self.S(10),
            pady=self.S(3),
            cursor="hand2",
            command=self.go_today_month,
        ).pack(side="left", padx=self.S(8))

        # 하단 선택 날짜 정보 (side="bottom"으로 먼저 고정)
        detail_frame = tk.Frame(
            self.tab_calendar,
            bg=BG_MAIN,
            highlightthickness=1,
            highlightbackground=BORDER_COL,
        )
        detail_frame.pack(side="bottom", fill="x", padx=self.S(16), pady=(self.S(6), self.S(14)))

        row_inner = tk.Frame(detail_frame, bg=BG_MAIN)
        row_inner.pack(fill="x", padx=self.S(14), pady=self.S(8))

        tk.Button(
            row_inner,
            text="선택 날짜 시간 수정",
            font=("맑은 고딕", 9, "bold"),
            bg=BG_BTN,
            fg=TEXT_MAIN,
            activebackground=BG_BTN_HOVER,
            activeforeground="#FFFFFF",
            relief="flat",
            padx=self.S(12),
            pady=self.S(4),
            cursor="hand2",
            command=self.edit_selected_date_time,
        ).pack(side="right")

        self.selected_date_lbl = tk.Label(
            row_inner,
            text="2026-10-22  ·  순공 00:00:00",
            font=("맑은 고딕", 10, "bold"),
            bg=BG_MAIN,
            fg=TEXT_MAIN,
        )
        self.selected_date_lbl.pack(side="left")

        # 달력 그리드
        self.cal_grid_frame = tk.Frame(self.tab_calendar, bg=BG_PANEL)
        self.cal_grid_frame.pack(fill="both", expand=True, padx=self.S(16), pady=self.S(4))

        days_kor = ["일", "월", "화", "수", "목", "금", "토"]
        for c, d_name in enumerate(days_kor):
            fg_col = "#A3A3A3" if c in (0, 6) else "#6E6E6E"
            lbl = tk.Label(
                self.cal_grid_frame,
                text=d_name,
                font=("맑은 고딕", 10, "bold"),
                bg=BG_PANEL,
                fg=fg_col,
                pady=self.S(4),
            )
            lbl.grid(row=0, column=c, sticky="nsew", padx=1)
            self.cal_grid_frame.columnconfigure(c, weight=1, uniform="cal_col")

        self.cal_cells = []
        for r in range(1, 7):
            self.cal_grid_frame.rowconfigure(r, weight=1, uniform="cal_row")
            row_cells = []
            for c in range(7):
                cell_frame = tk.Frame(
                    self.cal_grid_frame,
                    bg=BG_MAIN,
                    highlightthickness=1,
                    highlightbackground=BORDER_COL,
                    cursor="hand2",
                )
                cell_frame.grid(row=r, column=c, sticky="nsew", padx=2, pady=2)
                cell_frame.pack_propagate(False)

                day_lbl = tk.Label(
                    cell_frame,
                    text="",
                    font=("Consolas", 10, "bold"),
                    bg=BG_MAIN,
                    fg=TEXT_SUB,
                    anchor="w",
                )
                day_lbl.pack(fill="x", padx=self.S(6), pady=(self.S(4), 0))

                time_lbl = tk.Label(
                    cell_frame,
                    text="",
                    font=("Consolas", 11, "bold"),
                    bg=BG_MAIN,
                    fg=TEXT_MAIN,
                )
                time_lbl.pack(expand=True)

                cell_info = {
                    "frame": cell_frame,
                    "day_lbl": day_lbl,
                    "time_lbl": time_lbl,
                    "date_str": None,
                }

                for w in (cell_frame, day_lbl, time_lbl):
                    w.bind("<Button-1>", lambda e, ci=cell_info: self.on_calendar_cell_click(ci))

                row_cells.append(cell_info)
            self.cal_cells.append(row_cells)

    def build_leaderboard_tab(self):
        # 상단 경쟁 요약 배너 (3단 레이아웃으로 버튼/텍스트 겹침 원천 방지)
        lb_header = tk.Frame(
            self.tab_leaderboard,
            bg=BG_MAIN,
            highlightthickness=1,
            highlightbackground=BORDER_COL,
        )
        lb_header.pack(fill="x", padx=self.S(16), pady=(self.S(14), self.S(8)))

        # 1단: 내 시즌/순위 요약 (좌) + 현재 공부 중인 인원 (우)
        row1 = tk.Frame(lb_header, bg=BG_MAIN)
        row1.pack(fill="x", padx=self.S(12), pady=(self.S(8), self.S(4)))

        self.lb_active_count_lbl = tk.Label(
            row1,
            text="● 현재 0명 공부 중",
            font=("맑은 고딕", 9, "bold"),
            bg=BG_MAIN,
            fg="#10B981",
        )
        self.lb_active_count_lbl.pack(side="right")

        self.lb_my_rank_lbl = tk.Label(
            row1,
            text="내 순위 #1 / 25명",
            font=("Consolas", 10, "bold"),
            bg=BG_MAIN,
            fg=TEXT_MAIN,
            anchor="w",
        )
        self.lb_my_rank_lbl.pack(side="left", fill="x", expand=True)

        # 2단: 보기 필터 버튼 (좌) + 일일정산·전적 버튼 (우)
        row2 = tk.Frame(lb_header, bg=BG_MAIN)
        row2.pack(fill="x", padx=self.S(12), pady=(0, self.S(4)))

        self.lb_nearby_btn = tk.Button(
            row2,
            text="내 근처(±10)",
            font=("맑은 고딕", 9, "bold"),
            bg=ACCENT_WHITE,
            fg="#0A0A0A",
            activebackground="#CCCCCC",
            activeforeground="#0A0A0A",
            relief="flat",
            padx=self.S(10),
            pady=self.S(2),
            cursor="hand2",
            command=lambda: self.set_leaderboard_filter("nearby"),
        )
        self.lb_nearby_btn.pack(side="left")

        self.lb_all_btn = tk.Button(
            row2,
            text="👑 TOP 100",
            font=("맑은 고딕", 9, "bold"),
            bg=BG_BTN,
            fg=TEXT_SUB,
            activebackground=BG_BTN_HOVER,
            activeforeground="#FFFFFF",
            relief="flat",
            padx=self.S(10),
            pady=self.S(2),
            cursor="hand2",
            command=lambda: self.set_leaderboard_filter("all"),
        )
        self.lb_all_btn.pack(side="left", padx=(self.S(4), 0))

        self.lb_settle_btn = tk.Button(
            row2,
            text="⚡ 일일정산/전적",
            font=("맑은 고딕", 9, "bold"),
            bg="#27272A",
            fg="#FDE047",
            activebackground=BG_BTN_HOVER,
            activeforeground="#FFFFFF",
            relief="flat",
            padx=self.S(9),
            pady=self.S(2),
            cursor="hand2",
            command=self.open_settlement_and_battle_hub,
        )
        self.lb_settle_btn.pack(side="right", padx=(self.S(4), 0))

        # 3단: 앞/뒤 경쟁자 격차 요약 (좌) + 실시간 배틀/정산 상태 배너 (우)
        row3 = tk.Frame(lb_header, bg=BG_MAIN)
        row3.pack(fill="x", padx=self.S(12), pady=(0, self.S(7)))

        self.lb_battle_status_btn = tk.Button(
            row3,
            text="🌙 자정 정산 대기 중",
            font=("맑은 고딕", 8, "bold"),
            bg="#1C1917",
            fg="#FDE047",
            activebackground=BG_BTN_HOVER,
            activeforeground="#FFFFFF",
            relief="flat",
            padx=self.S(8),
            pady=self.S(2),
            cursor="hand2",
            command=self._on_battle_banner_click,
        )
        self.lb_battle_status_btn.pack(side="right", padx=(self.S(6), 0))

        self.lb_gap_info_lbl = tk.Label(
            row3,
            text="",
            font=("맑은 고딕", 8, "bold"),
            bg=BG_MAIN,
            fg=TEXT_SUB,
            anchor="w",
        )
        self.lb_gap_info_lbl.pack(side="left", fill="x", expand=True)

        # 리더보드 스크롤 리스트
        self.lb_canvas, self.lb_list_frame = self._make_scrollable_list(self.tab_leaderboard)

    def _on_battle_banner_click(self):
        ab = self.data.get("active_battle")
        if isinstance(ab, dict) and ab.get("date") == self.current_date_str:
            self._open_active_battle_status_modal(ab)
        else:
            self.open_settlement_and_battle_hub()

    def set_leaderboard_filter(self, mode: str):
        self.lb_filter_mode = mode
        my_rank = self.get_my_server_rank()[0]
        self.lb_top_page = (my_rank - 1) // 20 if my_rank <= LEGEND_RANK_CUT else 0  # 내가 있는 페이지부터
        self.lb_canvas.yview_moveto(0.0)
        self.refresh_leaderboard_ui()

    def set_legendary_page(self, page: int):
        self.lb_top_page = page
        self.lb_canvas.yview_moveto(0.0)
        self.refresh_leaderboard_ui()

    def build_history_tab(self):
        hist_header = tk.Frame(
            self.tab_history, bg=BG_MAIN, highlightthickness=1, highlightbackground=BORDER_COL
        )
        hist_header.pack(fill="x", padx=self.S(16), pady=(self.S(14), self.S(8)))

        self.clear_hist_btn = tk.Button(
            hist_header, text="전체 기록 삭제", font=("맑은 고딕", 9), bg=BG_BTN, fg=TEXT_SUB,
            activebackground=BG_BTN_HOVER, activeforeground=TEXT_MAIN, relief="flat",
            padx=self.S(10), pady=self.S(3), cursor="hand2", command=self.clear_all_season_history
        )
        self.clear_hist_btn.pack(side="right", padx=(0, self.S(10)), pady=self.S(6))

        self.history_summary_lbl = tk.Label(
            hist_header, text="", font=("맑은 고딕", 10, "bold"), bg=BG_MAIN, fg=TEXT_SUB,
            pady=self.S(10), padx=self.S(10)
        )
        self.history_summary_lbl.pack(side="right")

        tk.Label(
            hist_header, text="시즌 히스토리", font=("맑은 고딕", 11, "bold"),
            bg=BG_MAIN, fg=TEXT_MAIN, pady=self.S(10), padx=self.S(14)
        ).pack(side="left")

        self.history_canvas, self.history_list_frame = self._make_scrollable_list(self.tab_history)

        def _on_mousewheel(event):
            tab_idx = self.notebook.index(self.notebook.select())
            if tab_idx == 1:
                self.lb_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
            elif tab_idx == 2:
                self.history_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

        self.history_canvas.bind_all("<MouseWheel>", _on_mousewheel)

    def delete_season_record(self, hist_index: int):
        hist = self.data.get("season_history", [])
        if not (0 <= hist_index < len(hist)):
            return
        target = hist[hist_index]
        s_num = target.get("season", hist_index + 1)
        if not messagebox.askyesno(
            "시즌 기록 삭제",
            f"Season {s_num} 기록({target.get('final_rank', '')})을 삭제하시겠습니까?\n\n"
            f"삭제 시 이후 시즌 번호가 자동으로 당겨지며,\n"
            f"현재 시즌이 Season {len(hist)}로 조정됩니다.",
        ):
            return

        hist.pop(hist_index)
        for idx, item in enumerate(hist, start=1):
            item["season"] = idx
        self.data["season"] = len(hist) + 1
        self.save_data()
        self.refresh_all_ui()

    def clear_all_season_history(self):
        hist = self.data.get("season_history", [])
        if not hist:
            messagebox.showinfo("안내", "삭제할 이전 시즌 기록이 없습니다.")
            return
        if not messagebox.askyesno(
            "전체 기록 삭제",
            f"저장된 이전 시즌 기록 {len(hist)}개를 모두 삭제하시겠습니까?\n"
            f"삭제 후 현재 진행 중인 시즌은 Season 1로 조정됩니다.",
        ):
            return

        self.data["season_history"] = []
        self.data["season"] = 1
        self.save_data()
        self.refresh_all_ui()

    # ==========================================================================
    # 스톱워치 & 정산 로직
    # ==========================================================================
    def toggle_stopwatch(self):
        if not self.is_running:
            self.is_running = True
            self.continuous_sec = 0.0
            self.last_tick_time = datetime.datetime.now()
            self.start_btn.configure(text="⏸ 정지", bg="#3F3F46", fg="#FFFFFF", activebackground="#52525B")
            self.mini_start_btn.configure(text="⏸ 정지", bg="#3F3F46", fg="#FFFFFF", activebackground="#52525B")
            self._write_live_status()
        else:
            self.is_running = False
            self.last_tick_time = None
            self._close_long_run()
            self.start_btn.configure(text="▶ 시작", bg=ACCENT_WHITE, fg="#0A0A0A", activebackground="#CCCCCC")
            self.mini_start_btn.configure(text="▶ 시작", bg=ACCENT_WHITE, fg="#0A0A0A", activebackground="#CCCCCC")
            self.save_data()
            self.refresh_all_ui()
            self.sync_cloud_async()

    def _ask_long_run(self):
        win = self.long_run_win = tk.Toplevel(self.root)
        win.title("아직 공부 중인가요?")
        win.configure(bg=BG_PANEL, padx=self.S(22), pady=self.S(16))
        win.attributes("-topmost", True)
        tk.Label(win, text=f"{LONG_RUN_SEC // 3600}시간 연속으로 재고 있어요.\n10분 안에 답이 없으면 정지합니다.",
                 font=("맑은 고딕", 10), bg=BG_PANEL, fg=TEXT_MAIN).pack(pady=(0, self.S(10)))

        def keep():
            self.continuous_sec = 0.0
            self._close_long_run()

        row = tk.Frame(win, bg=BG_PANEL)
        row.pack()
        self._small_btn(row, "계속 공부 중", keep, bg=ACCENT_WHITE, fg="#0A0A0A", padx=12).pack(side="left", padx=self.S(4))
        self._small_btn(row, "정지", self.toggle_stopwatch, padx=12).pack(side="left", padx=self.S(4))
        win.protocol("WM_DELETE_WINDOW", keep)
        win.after(LONG_RUN_GRACE_MS, lambda: self.is_running and self.toggle_stopwatch())
        self._center_window(win, 300, 0)

    def _close_long_run(self):
        if self.long_run_win is not None:
            self.long_run_win.destroy()  # 창에 걸린 after도 함께 취소된다
            self.long_run_win = None

    def update_timer_loop(self):
        if sys.platform == "win32":
            if self._raise_event:
                try:
                    if ctypes.windll.kernel32.WaitForSingleObject(self._raise_event, 0) == 0:
                        self.root.deiconify()
                        self.root.lift()
                        self.root.focus_force()
                except Exception:
                    pass
            if self._toggle_event:
                try:
                    if ctypes.windll.kernel32.WaitForSingleObject(self._toggle_event, 0) == 0:
                        self.toggle_stopwatch()
                except Exception:
                    pass

        now = datetime.datetime.now()
        today_str = now.strftime("%Y-%m-%d")

        if today_str != self.current_date_str:
            self.current_date_str = today_str
            self.selected_date_str = today_str
            self.ensure_rivals_initialized()
            self.check_and_run_midnight_settlements(notify=True)
            self.refresh_all_ui()

        # 스톱워치가 멈춰 있을 때도 매 분(minute)마다 AI 라이벌들의 실시간 공부 누적 및 등수 변화를 자동 반영
        cur_min_stamp = now.hour * 60 + now.minute
        if getattr(self, "_last_lb_refresh_min", None) != cur_min_stamp:
            self._last_lb_refresh_min = cur_min_stamp
            self.refresh_timer_and_character_labels()
            self.refresh_leaderboard_ui()
            self._write_live_status()

        if self.is_running and self.last_tick_time is not None:
            delta = (now - self.last_tick_time).total_seconds()
            self.last_tick_time = now

            if 0 < delta < 60:
                self.unsaved_sec_accum += delta
                self.continuous_sec += delta
                if self.continuous_sec >= LONG_RUN_SEC and self.long_run_win is None:
                    self._ask_long_run()
                whole_sec = int(self.unsaved_sec_accum)
                if whole_sec >= 1:
                    self.unsaved_sec_accum -= whole_sec
                    self.add_study_seconds(self.current_date_str, whole_sec, is_live=True)

                    if int(self.get_day_seconds(self.current_date_str)) % 10 == 0:
                        self.save_data()

        self.root.after(250, self.update_timer_loop)

    def add_study_seconds(self, date_str: str, sec_to_add: int, is_live: bool = False):
        rec = self.get_day_record(date_str)
        old_sec = int(rec.get("seconds", 0))
        new_sec = max(0, old_sec + sec_to_add)
        actual_diff = new_sec - old_sec
        rec["seconds"] = new_sec

        if actual_diff != 0:
            self.ensure_rivals_initialized()
            old_mins = self.get_season_minutes()
            old_rank, _, _, _ = self.get_my_rank_info(old_mins)
            old_srv_rank, n_pop, _ = self.get_my_server_rank(old_mins)

            # 시즌 누적 초(season_seconds) 및 분(total_exp) 1:1 정직 반영 (1분 공부 = 1 min)
            if date_str >= str(self.data.get("season_start_date") or "")[:10]:  # 지난 시즌 날짜는 제외
                self.data["season_seconds"] = max(0, int(self.data.get("season_seconds", 0)) + actual_diff)
            self.data["total_exp"] = self.get_season_minutes()
            new_mins = self.get_season_minutes()

            new_rank, _, _, _ = self.get_my_rank_info(new_mins)
            new_srv_rank, _, _ = self.get_my_server_rank(new_mins)

            if actual_diff > 0 and new_rank["full_name"] != old_rank["full_name"]:
                self.trigger_celebration(f"RANK UP: {new_rank['full_name']}")
            elif actual_diff > 0 and new_srv_rank < old_srv_rank:
                overtaken_name = self._get_slot_name(new_srv_rank)
                rank_disp = format_server_rank(new_srv_rank, n_pop, new_mins)
                self.trigger_celebration(f"OVERTAKE: {overtaken_name} 추월! ({rank_disp})")

        self.refresh_timer_and_character_labels()
        if not is_live or (new_sec % 60 == 0):
            self.refresh_calendar_ui()
            self.refresh_leaderboard_ui()

    def open_manual_time_dialog(self):
        self.edit_date_time_modal(self.current_date_str)

    def edit_selected_date_time(self):
        self.edit_date_time_modal(self.selected_date_str)

    def edit_date_time_modal(self, target_date: str):
        cur_sec = self.get_day_seconds(target_date)
        cur_h = cur_sec // 3600
        cur_m = (cur_sec % 3600) // 60

        win = tk.Toplevel(self.root)
        win.title(f"{target_date} 시간 수정")
        win.configure(bg=BG_PANEL, padx=self.S(24), pady=self.S(16))
        win.resizable(True, True)
        win.minsize(self.S(310), self.S(175))
        win.transient(self.root)
        win.grab_set()

        tk.Label(
            win,
            text=f"{target_date} 순공시간 설정",
            font=("맑은 고딕", 11, "bold"),
            bg=BG_PANEL,
            fg=TEXT_MAIN,
        ).pack(pady=(0, self.S(10)))

        inp_frame = tk.Frame(win, bg=BG_PANEL)
        inp_frame.pack(pady=self.S(6))

        h_var = tk.StringVar(value=str(cur_h))
        m_var = tk.StringVar(value=str(cur_m))

        tk.Entry(inp_frame, textvariable=h_var, width=4, font=("Consolas", 14, "bold"), justify="center", bg=BG_MAIN, fg=TEXT_MAIN, insertbackground=TEXT_MAIN).pack(side="left", padx=self.S(4))
        tk.Label(inp_frame, text="시간", font=("맑은 고딕", 10), bg=BG_PANEL, fg=TEXT_SUB).pack(side="left", padx=(0, self.S(10)))

        tk.Entry(inp_frame, textvariable=m_var, width=4, font=("Consolas", 14, "bold"), justify="center", bg=BG_MAIN, fg=TEXT_MAIN, insertbackground=TEXT_MAIN).pack(side="left", padx=self.S(4))
        tk.Label(inp_frame, text="분", font=("맑은 고딕", 10), bg=BG_PANEL, fg=TEXT_SUB).pack(side="left")

        def apply_change():
            try:
                nh = max(0, int(h_var.get().strip() or "0"))
                nm = max(0, int(m_var.get().strip() or "0"))
                new_total = min(86400, nh * 3600 + nm * 60)
            except ValueError:
                messagebox.showerror("오류", "숫자만 입력해주세요.", parent=win)
                return

            diff = new_total - cur_sec
            self.add_study_seconds(target_date, diff, is_live=False)
            self._resync_settled_date(target_date)
            self.data.setdefault("record_edits", {})[target_date] = int(time.time() * 1000)
            self.data["total_exp"] = self.get_season_minutes()
            self.save_data()
            self.refresh_all_ui()
            self.sync_cloud_async()
            win.destroy()

        btn_f = tk.Frame(win, bg=BG_PANEL)
        btn_f.pack(pady=(self.S(14), 0))

        tk.Button(btn_f, text="적용", font=("맑은 고딕", 10, "bold"), bg=ACCENT_WHITE, fg="#0A0A0A", relief="flat", padx=self.S(18), pady=self.S(4), cursor="hand2", command=apply_change).pack(side="left", padx=self.S(4))
        tk.Button(btn_f, text="취소", font=("맑은 고딕", 10), bg=BG_BTN, fg=TEXT_SUB, relief="flat", padx=self.S(14), pady=self.S(4), cursor="hand2", command=win.destroy).pack(side="left", padx=self.S(4))

        self._center_window(win, 320, 185)

    # ==========================================================================
    # 미니 위젯 모드 & 상점 / 시즌 초기화
    # ==========================================================================
    def toggle_mini_mode(self):
        if not self.is_mini_mode:
            self.normal_geometry = self.root.geometry()
            self.is_mini_mode = True
            self.full_container.pack_forget()
            self.mini_container.pack(fill="both", expand=True)
            mw, mh = self.S(240), max(self.S(132), self.mini_container.winfo_reqheight())  # 고DPI에서 버튼 잘림 방지
            self.root.minsize(mw, mh)
            self.root.geometry(f"{mw}x{mh}")
            self.root.attributes("-topmost", True)
        else:
            self.is_mini_mode = False
            self.root.attributes("-topmost", False)
            self.mini_container.pack_forget()
            self.full_container.pack(fill="both", expand=True)
            self.root.minsize(self.S(840), self.S(520))
            self.root.geometry(self.normal_geometry)

    def open_season_reset_dialog(self):
        cur_season = int(self.data.get("season", 1))
        rk, _, _, total_mins = self.get_my_rank_info()

        win = tk.Toplevel(self.root)
        win.title("시즌 초기화")
        win.configure(bg=BG_PANEL, padx=self.S(24), pady=self.S(16))
        win.resizable(True, True)
        win.minsize(self.S(350), self.S(220))
        win.transient(self.root)
        win.grab_set()

        tk.Label(
            win,
            text=f"Season {cur_season} 종료 및 초기화",
            font=("맑은 고딕", 11, "bold"),
            bg=BG_PANEL,
            fg=TEXT_MAIN,
        ).pack(pady=(0, self.S(8)))

        tk.Label(
            win,
            text=f"현재 랭크: {rk['full_name']} ({total_mins:,} min)\n초기화 방식을 선택하세요.",
            font=("맑은 고딕", 9),
            bg=BG_PANEL,
            fg=TEXT_SUB,
            justify="center",
        ).pack(pady=(0, self.S(10)))

        mode_var = tk.StringVar(value="rank_only")

        opt_frame = tk.Frame(win, bg=BG_PANEL)
        opt_frame.pack(padx=self.S(24), anchor="w")

        tk.Radiobutton(
            opt_frame,
            text="시즌 랭크(min)만 초기화 (달력 기록 유지)",
            variable=mode_var,
            value="rank_only",
            font=("맑은 고딕", 9),
            bg=BG_PANEL,
            fg=TEXT_MAIN,
            selectcolor=BG_MAIN,
            activebackground=BG_PANEL,
            activeforeground=TEXT_MAIN,
        ).pack(anchor="w", pady=self.S(2))

        tk.Radiobutton(
            opt_frame,
            text="전체 초기화 (시즌 랭크 + 달력 기록 모두 초기화)",
            variable=mode_var,
            value="full",
            font=("맑은 고딕", 9),
            bg=BG_PANEL,
            fg=TEXT_SUB,
            selectcolor=BG_MAIN,
            activebackground=BG_PANEL,
            activeforeground=TEXT_MAIN,
        ).pack(anchor="w", pady=self.S(2))

        def confirm_reset():
            if self.is_running:
                self.toggle_stopwatch()

            today_str = datetime.date.today().strftime("%Y-%m-%d")
            self._start_new_season(today_str, today_str, season_window(datetime.date.today())[0])
            new_season_num = self.data["season"]

            if mode_var.get() == "full":
                now_ms = int(time.time() * 1000)  # 지운 날짜가 동기화로 되살아나지 않게
                self.data.setdefault("record_edits", {}).update({ds: now_ms for ds in self.data["records"]})
                self.data["records"] = {}

            self.save_data()
            self.refresh_all_ui()
            self.sync_cloud_async()
            self.trigger_celebration(f"SEASON {new_season_num} START")
            win.destroy()

        btn_f = tk.Frame(win, bg=BG_PANEL)
        btn_f.pack(pady=self.S(16))

        tk.Button(
            btn_f,
            text="초기화 실행",
            font=("맑은 고딕", 9, "bold"),
            bg=ACCENT_WHITE,
            fg="#0A0A0A",
            relief="flat",
            padx=self.S(16),
            pady=self.S(4),
            cursor="hand2",
            command=confirm_reset,
        ).pack(side="left", padx=self.S(4))

        tk.Button(
            btn_f,
            text="취소",
            font=("맑은 고딕", 9),
            bg=BG_BTN,
            fg=TEXT_SUB,
            relief="flat",
            padx=self.S(14),
            pady=self.S(4),
            cursor="hand2",
            command=win.destroy,
        ).pack(side="left", padx=self.S(4))

        self._center_window(win, 360, 230)

    # ==========================================================================
    # UI 갱신
    # ==========================================================================
    def refresh_all_ui(self):
        self.refresh_timer_and_character_labels()
        self.refresh_calendar_ui()
        self.refresh_leaderboard_ui()
        self.refresh_history_tab_ui()

    def refresh_timer_and_character_labels(self):
        today_sec = self.get_day_seconds(self.current_date_str)
        total_sec = self.get_total_study_seconds()
        season_sec = max(0, int(self.data.get("season_seconds", 0)))
        streak = self.calculate_streak()
        self.evaluate_progress(streak)
        self.refresh_motivation_ui(streak)
        rk, cur_min_in_step, req_min_in_step, total_mins = self.get_my_rank_info(self.get_season_minutes(), self.anim_tick)
        my_srv_rank, n_pop, _ = self.get_my_server_rank(total_mins)
        rank_badge = format_server_rank(my_srv_rank, n_pop, total_mins)

        self.header_stats_lbl.configure(
            text=f"연속 {streak}일  |  시즌 {format_hms(season_sec)}  |  서버 {rank_badge}  |  총 누적 {format_hms(total_sec)}"
        )

        hms_str = format_hms(today_sec)
        fg_col = "#FFFFFF" if self.is_running else TEXT_MAIN
        self.timer_lbl.configure(text=hms_str, fg=fg_col)
        self.mini_timer_lbl.configure(text=hms_str, fg=fg_col)
        self.canvas_container.configure(highlightbackground=rk["base_color"] if self.is_running else BORDER_COL)

        cur_season = int(self.data.get("season", 1))
        my_name = (self.data.get("character_name") or "나").strip() or "나"

        self.my_profile_name_lbl.configure(text=my_name, fg=TEXT_MAIN)
        cur_lp = rk.get("cur_lp", 0)
        if rk["tier_name"] == "Legendary":
            title_rk = rk['full_name']
        elif rk["tier_idx"] >= 4:
            title_rk = f"{rk['full_name']} · {cur_lp:,} LP"
        else:
            title_rk = f"{rk['full_name']} ({cur_lp} LP)"

        self.char_name_lbl.configure(
            text=f"{season_window(datetime.date.fromisoformat(self.current_date_str))[0]} · {title_rk}",
            fg=rk["accent_color"],
        )
        self.char_rank_badge_lbl.configure(
            text=f"서버 {rank_badge}",
            fg=rk["accent_color"] if (my_srv_rank <= EXACT_RANK_CUTOFF or total_mins >= 3000) else TEXT_SUB,
        )

        self.exp_bar_canvas.update_idletasks()
        bw = max(self.S(180), self.exp_bar_canvas.winfo_width())
        bh = max(self.S(22), self.exp_bar_canvas.winfo_height())
        self.exp_bar_canvas.delete("all")
        rp_b = self.get_rp_bonus()
        rp_b_str = f" ({rp_b:+d})" if rp_b != 0 else ""
        if rk["tier_name"] == "Legendary":
            next_star = rk.get("leg_lv", 0) + 1
            bar_txt = f"★{next_star} {cur_min_in_step:,}/{req_min_in_step:,} · 총 {total_mins:,} RP{rp_b_str}"
            fill_w = int((cur_min_in_step / max(1, req_min_in_step)) * bw)
        elif rk["tier_idx"] >= 4:
            bar_txt = f"{cur_lp:,} LP · 총 {total_mins:,} RP{rp_b_str}"
            fill_w = int((cur_min_in_step / max(1, req_min_in_step)) * bw)
        else:
            bar_txt = f"{cur_lp}/100 LP · 총 {total_mins:,} RP{rp_b_str}"
            fill_w = int((cur_lp / 100.0) * bw)

        self.exp_bar_canvas.create_rectangle(0, 0, fill_w, bh, fill=rk["base_color"], width=0, tags="bar_fill")
        self.exp_bar_canvas.create_text(
            bw // 2,
            bh // 2,
            text=bar_txt,
            fill="#FFFFFF",
            font=("Consolas", 9, "bold"),
        )

    def refresh_calendar_ui(self):
        self.month_title_lbl.configure(text=f"{self.cal_year}. {self.cal_month:02d}")

        first_day = datetime.date(self.cal_year, self.cal_month, 1)
        start_col = (first_day.weekday() + 1) % 7

        if self.cal_month == 12:
            next_m = datetime.date(self.cal_year + 1, 1, 1)
        else:
            next_m = datetime.date(self.cal_year, self.cal_month + 1, 1)
        days_in_month = (next_m - first_day).days

        month_total_sec = 0
        study_days_count = 0

        day_num = 1
        for r in range(6):
            for c in range(7):
                cell = self.cal_cells[r][c]
                idx = r * 7 + c
                if idx < start_col or day_num > days_in_month:
                    cell["date_str"] = None
                    cell["day_lbl"].configure(text="")
                    cell["time_lbl"].configure(text="")
                    self._set_cell_bg(cell, "#0A0A0A", "#161616")
                else:
                    d_str = f"{self.cal_year:04d}-{self.cal_month:02d}-{day_num:02d}"
                    cell["date_str"] = d_str
                    sec = self.get_day_seconds(d_str)

                    if sec >= 60:
                        month_total_sec += sec
                        study_days_count += 1

                    bg_col, border_col = self._get_heatmap_style(sec)
                    if d_str == self.selected_date_str:
                        border_col = "#E5E5E5"
                    elif d_str == self.current_date_str:
                        border_col = "#737373"

                    self._set_cell_bg(cell, bg_col, border_col, is_selected=(d_str == self.selected_date_str))

                    day_fg = "#FFFFFF" if d_str == self.current_date_str else "#A3A3A3"
                    today_mark = " •" if d_str == self.current_date_str else ""
                    cell["day_lbl"].configure(text=f"{day_num}{today_mark}", fg=day_fg)
                    cell["time_lbl"].configure(
                        text=format_hm_short(sec),
                        fg="#FFFFFF" if sec > 0 else "#262626",
                    )
                    day_num += 1

        mh = month_total_sec // 3600
        mm = (month_total_sec % 3600) // 60
        self.month_summary_lbl.configure(
            text=f"월 총합 {mh}h {mm:02d}m  ·  기록 {study_days_count}일"
        )

        sel_sec = self.get_day_seconds(self.selected_date_str)
        self.selected_date_lbl.configure(
            text=f"{self.selected_date_str}  ·  순공 {format_hms(sel_sec)}"
        )

    def _get_heatmap_style(self, sec: int):
        if sec <= 0:
            return "#0E0E0E", "#222222"
        elif sec < 3600:
            return "#1A1A1A", "#333333"
        elif sec < 10800:
            return "#262626", "#474747"
        elif sec < 21600:
            return "#333333", "#666666"
        elif sec < 32400:
            return "#424242", "#888888"
        else:
            return "#52525B", "#D4D4D8"

    def _set_cell_bg(self, cell: dict, bg_col: str, border_col: str, is_selected: bool = False):
        cell["frame"].configure(
            bg=bg_col,
            highlightbackground=border_col,
            highlightthickness=2 if is_selected else 1,
        )
        cell["day_lbl"].configure(bg=bg_col)
        cell["time_lbl"].configure(bg=bg_col)

    def on_calendar_cell_click(self, cell_info: dict):
        if not cell_info["date_str"]:
            return
        self.selected_date_str = cell_info["date_str"]
        self.refresh_calendar_ui()

    def prev_month(self):
        if self.cal_month == 1:
            self.cal_year -= 1
            self.cal_month = 12
        else:
            self.cal_month -= 1
        self.refresh_calendar_ui()

    def next_month(self):
        if self.cal_month == 12:
            self.cal_year += 1
            self.cal_month = 1
        else:
            self.cal_month += 1
        self.refresh_calendar_ui()

    def go_today_month(self):
        today = datetime.date.today()
        self.cal_year = today.year
        self.cal_month = today.month
        self.selected_date_str = today.strftime("%Y-%m-%d")
        self.refresh_calendar_ui()

    def refresh_leaderboard_ui(self):
        nearby_entries, my_srv_rank = self.get_leaderboard_entries()
        n_pop, s_eff = self._server_params()
        my_mins = self.get_season_minutes()
        my_rk, _, _, _ = get_rank_info(my_mins, self.anim_tick, server_rank=my_srv_rank)
        rank_badge = format_server_rank(my_srv_rank, n_pop, my_mins)
        day_num, week_num, _ = self.get_season_day_info()

        # 보기 모드 버튼 하이라이트 갱신 (내 점수 근처 vs Legendary TOP 100)
        if self.lb_filter_mode == "nearby":
            self.lb_nearby_btn.configure(bg=ACCENT_WHITE, fg="#0A0A0A")
            self.lb_all_btn.configure(bg=BG_BTN, fg=TEXT_SUB)
            visible_entries = nearby_entries
        else:
            self.lb_nearby_btn.configure(bg=BG_BTN, fg=TEXT_SUB)
            self.lb_all_btn.configure(bg=ACCENT_WHITE, fg="#0A0A0A")
            top_entries, _ = self.get_top_entries()
            page = getattr(self, "lb_top_page", 0)
            visible_entries = top_entries[page * 20:(page + 1) * 20]

        active_cnt = sum(1 for e in visible_entries if e["studying"])
        raw_s_mins = self.get_raw_study_minutes()
        self.lb_my_rank_lbl.configure(
            text=f"{day_num}일차 · {rank_badge} · {my_rk['full_name']} · {my_mins:,} RP ({raw_s_mins // 60}h {raw_s_mins % 60:02d}m)",
            fg=my_rk["accent_color"],
        )
        self.lb_active_count_lbl.configure(
            text=f"● {active_cnt}명 공부 중",
            fg="#10B981" if active_cnt > 0 else TEXT_MUTED,
        )

        # 우측 하단 배틀/자정 정산 실시간 배너 버튼 업데이트
        snap = self._get_active_battle_snapshot()
        today_m = self.get_day_seconds(self.current_date_str) // 60
        goal_m = self.get_daily_goal_mins()
        if snap:
            rv_name = snap["rv_name"]
            rv_today_m = snap["rv_today_min"]
            eff_target_m = snap["target_min"]
            win_rp = snap["win_rp"]
            if snap["can_win"]:
                b_txt = f"🏆 {rv_name} 돌파! [+{win_rp} RP]"
                b_fg = "#10B981"
            else:
                b_txt = f"🔥 {rv_name} {rv_today_m}/{eff_target_m}m (나 {today_m}m)"
                b_fg = "#FDE047" if today_m >= rv_today_m else "#F87171"
            self.lb_battle_status_btn.configure(text=b_txt, fg=b_fg, bg="#271A1C")
        else:
            settled_today = self.data.get("settled_dates", {}).get(self.current_date_str)
            if settled_today:
                s_rp = int(settled_today.get("delta_rp", 0))
                self.lb_battle_status_btn.configure(
                    text=f"✔ 오늘 정산 ({s_rp:+d} RP) · [전적]",
                    fg="#10B981" if s_rp >= 0 else "#F87171",
                    bg=BG_BTN,
                )
            else:
                est_rp = self.calc_daily_settlement_rp(today_m, goal_m)
                self.lb_battle_status_btn.configure(
                    text=f"🌙 자정정산: {today_m}/{goal_m}m ({est_rp:+d} RP)",
                    fg="#10B981" if est_rp >= 0 else "#F87171",
                    bg="#1C1917",
                )

        # 내 바로 앞/뒤 경쟁자와의 격차 안내 및 목표 컷 안내
        my_idx = next((i for i, e in enumerate(nearby_entries) if e["is_me"]), 0)
        gap_parts = []
        if self.lb_filter_mode == "all":
            top1_e = top_entries[0] if top_entries else None
            last_e = top_entries[-1] if top_entries else None
            if top1_e:
                gap_parts.append(f"1위({top1_e['name']}) {top1_e['minutes']:,} RP")
            if my_srv_rank > LEGEND_RANK_CUT and last_e:
                gap_parts.append(f"TOP 100 진입 +{max(1, last_e['minutes'] - my_mins + 1):,} RP")
            else:
                gap_parts.append(f"★ 현재 서버 TOP {my_srv_rank}위!")
        else:
            if my_idx > 0:
                upper = nearby_entries[my_idx - 1]
                diff_up = max(1, upper["minutes"] - my_mins + 1)
                gap_parts.append(f"▲ {upper['name']} +{diff_up:,}")
            else:
                gap_parts.append("★ 서버 1위!")

            if my_idx + 1 < len(nearby_entries):
                lower = nearby_entries[my_idx + 1]
                diff_dn = max(0, my_mins - lower["minutes"])
                gap_parts.append(f"▼ {lower['name']} -{diff_dn:,}")

            for cut, label in ((GM_RANK_CUT, "GM컷"), (LEGEND_RANK_CUT, "Legendary컷")):
                if my_srv_rank > cut:
                    gap_parts.append(f"{label} {self._slot_minutes(cut, n_pop, s_eff):,} RP")
                    break

        self.lb_gap_info_lbl.configure(text=" · ".join(gap_parts))
        for child in self.lb_list_frame.winfo_children():
            child.destroy()

        # 현재 진행 중인 1:1 라이벌 배틀이 있다면 리더보드 최상단에 실시간 라이벌 VS 중계 보드를 고정 표시!
        if snap:
            self._build_active_battle_pinned_card(self.lb_list_frame, snap)

        if self.lb_filter_mode == "all":  # Legendary 100명 = 20명씩 5페이지 (★ 구간과 무관한 단순 분할)
            pager = tk.Frame(self.lb_list_frame, bg=BG_MAIN)
            pager.pack(fill="x", pady=(0, self.S(4)))
            for i in range(LEGEND_RANK_CUT // 20):
                on = i == page
                self._small_btn(pager, f"{i * 20 + 1}~{i * 20 + 20}위", lambda i=i: self.set_legendary_page(i),
                                bg=ACCENT_WHITE if on else BG_BTN, fg="#0A0A0A" if on else TEXT_SUB).pack(side="left", expand=True, fill="x", padx=self.S(2))

        for item in visible_entries:
            self._build_leaderboard_row(self.lb_list_frame, item, my_mins, n_pop)

    def _build_active_battle_pinned_card(self, parent: tk.Frame, snap: dict):
        """리더보드 상단에 고정되는 실시간 1:1 라이벌 매치 중계 현황판 (라이벌이 멀리 있어도 항상 실시간 비교 가능)"""
        can_win = snap["can_win"]
        rv_name = snap["rv_name"]
        rv_today_m = snap["rv_today_min"]
        my_today_m = snap["my_today_min"]
        my_added_m = snap["my_added_min"]
        target_m = snap["target_min"]
        win_rp = snap["win_rp"]
        wager = snap["wager"]
        rv_live_rp = snap["rv_live_rp"]

        card = tk.Frame(
            parent,
            bg="#1F1518",
            padx=self.S(12),
            pady=self.S(8),
            highlightthickness=2,
            highlightbackground="#10B981" if can_win else "#FDE047",
        )
        card.pack(fill="x", pady=(0, self.S(6)))

        top_r = tk.Frame(card, bg="#1F1518")
        top_r.pack(fill="x")

        title_col = "#10B981" if can_win else "#FDE047"
        title_txt = (
            f"🏆 1:1 목표 돌파! 나 vs {rv_name}"
            if can_win
            else f"🔥 1:1 배틀 : 나 vs {rv_name}"
        )
        tk.Label(
            top_r,
            text=title_txt,
            font=("맑은 고딕", 9, "bold"),
            bg="#1F1518",
            fg=title_col,
        ).pack(side="left")

        tk.Button(
            top_r,
            text="상세/항복",
            font=("맑은 고딕", 8, "bold"),
            bg=BG_BTN,
            fg=TEXT_SUB,
            activebackground=BG_BTN_HOVER,
            activeforeground="#FFFFFF",
            relief="flat",
            padx=self.S(7),
            pady=self.S(1),
            cursor="hand2",
            command=lambda: self._open_active_battle_status_modal(snap["ab"]),
        ).pack(side="right", padx=(self.S(4), 0))

        if can_win:
            tk.Button(
                top_r,
                text=f"🏆 +{win_rp} RP 즉시 수령!",
                font=("맑은 고딕", 8, "bold"),
                bg="#10B981",
                fg="#0A0A0A",
                activebackground="#34D399",
                activeforeground="#0A0A0A",
                relief="flat",
                padx=self.S(9),
                pady=self.S(1),
                cursor="hand2",
                command=lambda: self.claim_active_battle_win(),
            ).pack(side="right")

        mid_r = tk.Frame(card, bg="#1F1518")
        mid_r.pack(fill="x", pady=(self.S(3), self.S(4)))

        lead_diff = my_today_m - rv_today_m
        lead_badge = f"내가 +{lead_diff}m 리드" if lead_diff >= 0 else f"상대가 +{abs(lead_diff)}m 리드"
        tk.Label(
            mid_r,
            text=f"나 {my_today_m}m vs {rv_name} {rv_today_m}m ({rv_live_rp:,} RP) · 목표 {target_m}m ({lead_badge})",
            font=("Consolas", 9, "bold"),
            bg="#1F1518",
            fg=TEXT_MAIN,
            anchor="w",
        ).pack(side="left")

        # 실시간 나 vs 라이벌 2단 비교 프로그레스 바
        bar_c = tk.Canvas(card, height=self.S(26), bg="#0C0C0E", highlightthickness=1, highlightbackground=BORDER_COL)
        bar_c.pack(fill="x")
        self._bind_vs_bars(bar_c, snap, compact=True)

    def _build_leaderboard_row(self, parent: tk.Frame, item: dict, my_mins: int, n_pop: int):
        pos = item["rank_pos"]
        is_me = item["is_me"]
        s_rank = item.get("slot_rank")
        r_mins = item["minutes"]
        rk, _, _, _ = get_rank_info(r_mins, self.anim_tick, server_rank=pos)

        ab = self.data.get("active_battle")
        is_battle_target = (
            not is_me
            and isinstance(ab, dict)
            and ab.get("date") == self.current_date_str
            and int(ab.get("slot_rank", -1)) == int(s_rank or -2)
        )

        # 순위별 포인트 컬러 및 내 카드 / 라이벌 배틀 타겟 강조
        if is_me:
            card_bg = "#1A1A1E"
            border_col = rk["base_color"]
            border_w = 2
        elif is_battle_target:
            card_bg = "#23171A"
            border_col = "#FDE047"
            border_w = 2
        else:
            card_bg = BG_MAIN
            border_col = BORDER_COL
            border_w = 1

        if pos == 1:
            pos_fg = "#FDE047"
        elif pos == 2:
            pos_fg = "#E4E4E7"
        elif pos == 3:
            pos_fg = "#FDBA74"
        elif is_me:
            pos_fg = rk["accent_color"]
        elif pos <= 20:
            pos_fg = "#F87171"
        else:
            pos_fg = TEXT_SUB

        card = tk.Frame(
            parent,
            bg=card_bg,
            padx=self.S(10),
            pady=self.S(7),
            highlightthickness=border_w,
            highlightbackground=border_col,
        )
        card.pack(fill="x", pady=self.S(3))

        # 1) 좌측 순위 표기 (pack_propagate(False)를 쓰지 않아 창 크기/DPI와 무관하게 절대 잘리지 않음)
        if self.lb_filter_mode == "all" or pos <= EXACT_RANK_CUTOFF or r_mins >= 3000:
            pos_txt = f"{pos:,}등"
            sub_pos_txt = "내 위치" if is_me else f"{max(0.01, pos / n_pop * 100):.2f}%"
        else:
            pos_txt = format_server_rank(pos, n_pop).replace("상위 ", "")
            my_srv_rank, _, _ = self.get_my_server_rank(my_mins)
            rel_step = my_srv_rank - pos
            if is_me:
                sub_pos_txt = "내 위치"
            elif rel_step > 0:
                sub_pos_txt = f"앞 ▲{rel_step}"
            else:
                sub_pos_txt = f"뒤 ▼{abs(rel_step)}"

        pos_box = tk.Frame(card, bg=card_bg)
        pos_box.pack(side="left", padx=(0, self.S(8)))

        tk.Label(
            pos_box,
            text=pos_txt,
            font=("맑은 고딕", 10, "bold") if "%" in pos_txt else ("맑은 고딕", 11, "bold"),
            width=6,
            bg=card_bg,
            fg=pos_fg,
            anchor="w",
        ).pack(anchor="w")

        tk.Label(
            pos_box,
            text=sub_pos_txt,
            font=("맑은 고딕", 8),
            width=7,
            bg=card_bg,
            fg=rk["accent_color"] if is_me else TEXT_MUTED,
            anchor="w",
        ).pack(anchor="w", pady=(self.S(1), 0))

        # 2) 미니 티어 휘장
        emb_w = self.S(58)
        emb_h = self.S(48)
        emb_canvas = tk.Canvas(
            card,
            width=emb_w,
            height=emb_h,
            bg="#0C0C0C",
            highlightthickness=1,
            highlightbackground=rk["base_color"] if is_me else BORDER_COL,
        )
        emb_canvas.pack(side="left", padx=(0, self.S(10)))
        self._draw_codm_rank_emblem(
            emb_canvas,
            emb_w * 0.5,
            emb_h * 0.48,
            rk,
            self.dpi_scale * 0.30,
        )

        # 3) 우측 누적 RP & 순공시간 / 나와의 격차
        # - 내 카드(is_me)일 때는 정산/배틀 보너스 RP가 섞여 있으므로 반드시 순수 공부 시간(raw_study_mins)으로 시간 표기!
        right_box = tk.Frame(card, bg=card_bg)
        right_box.pack(side="right", padx=(self.S(6), 0))

        if is_me:
            raw_m = int(item.get("raw_study_mins", self.get_raw_study_minutes()))
            sh, sm = raw_m // 60, raw_m % 60
        else:
            sh, sm = r_mins // 60, r_mins % 60
        rp_lbl_txt = f"{r_mins:,} RP ({sh}h {sm:02d}m)"

        tk.Label(
            right_box,
            text=rp_lbl_txt,
            font=("Consolas", 10, "bold"),
            bg=card_bg,
            fg="#FFFFFF" if is_me else TEXT_MAIN,
            anchor="e",
        ).pack(anchor="e")

        if is_me:
            rp_b = self.get_rp_bonus()
            gap_txt = f"오늘 +{item['today_min']:,}m · {rp_b:+d} RP"
            gap_col = rk["accent_color"]
        else:
            diff = r_mins - my_mins
            if diff > 0:
                gap_txt = f"+{diff:,} RP 앞섬"
                gap_col = "#F87171"
            elif diff < 0:
                gap_txt = f"{diff:,} RP 뒤처짐"
                gap_col = "#38BDF8"
            else:
                gap_txt = "동점 (내가 우위)"
                gap_col = TEXT_SUB

        tk.Label(
            right_box,
            text=gap_txt,
            font=("맑은 고딕", 8, "bold"),
            bg=card_bg,
            fg=gap_col,
            anchor="e",
        ).pack(anchor="e", pady=(self.S(2), 0))

        # 4) 중앙 이름(클릭/버튼으로 이름 변경 가능) + [⚔ 배틀] 버튼 + 실시간 상태 배지 + 티어명
        mid_box = tk.Frame(card, bg=card_bg)
        mid_box.pack(side="left", fill="both", expand=True)

        name_row = tk.Frame(mid_box, bg=card_bg)
        name_row.pack(fill="x")

        if item["studying"]:
            dot_txt = "🔥 " if is_battle_target else "● "
            dot_col = "#FDE047" if is_battle_target else "#10B981"
        else:
            dot_txt, dot_col = "· ", TEXT_MUTED
        tk.Label(name_row, text=dot_txt, font=("맑은 고딕", 9, "bold"), bg=card_bg, fg=dot_col).pack(side="left")

        disp_name = f"{item['name']} (나)" if is_me else item["name"]
        name_lbl = tk.Label(
            name_row,
            text=disp_name,
            font=("맑은 고딕", 10, "bold"),
            bg=card_bg,
            fg="#FFFFFF" if is_me else ("#FDE047" if is_battle_target else TEXT_MAIN),
            cursor="hand2",
        )
        name_lbl.pack(side="left")
        name_lbl.bind(
            "<Button-1>",
            lambda e, me=is_me, sr=s_rank: self.open_rename_dialog(is_me=me, slot_rank=sr),
        )

        if not is_me and s_rank is not None:
            battle_btn = tk.Button(
                name_row,
                text="🔥 대결" if is_battle_target else "⚔ 배틀",
                font=("맑은 고딕", 7, "bold"),
                bg="#FDE047" if is_battle_target else "#3B1D24",
                fg="#0A0A0A" if is_battle_target else "#FDA4AF",
                activebackground="#F59E0B",
                activeforeground="#0A0A0A",
                relief="flat",
                padx=self.S(5),
                pady=0,
                cursor="hand2",
                command=lambda sr=s_rank: self.open_rival_battle_dialog(slot_rank=sr),
            )
            battle_btn.pack(side="left", padx=(self.S(5), 0))

        if is_battle_target and isinstance(ab, dict):
            eff_t = max(int(ab.get("rival_target_min", 0)), int(item.get("daily_target_min", 0)))
            target_hint = f" (목표{eff_t}m)"
        else:
            target_hint = ""

        tk.Label(
            mid_box,
            text=f"{rk['full_name']} · {item['today_min']:,}m{target_hint}",
            font=("Consolas", 9, "bold"),
            bg=card_bg,
            fg=rk["accent_color"],
            anchor="w",
        ).pack(fill="x", pady=(self.S(2), 0))

    def refresh_history_tab_ui(self):
        hist = self.data.get("season_history", [])
        for idx, item in enumerate(hist, start=1):
            item["season"] = idx
        cur_season = len(hist) + 1
        self.data["season"] = cur_season

        self.history_summary_lbl.configure(
            text=f"현재 Season {cur_season} ({season_window(datetime.date.fromisoformat(self.current_date_str))[0]})   |   완료 시즌: {len(hist)}개"
        )

        for child in self.history_list_frame.winfo_children():
            child.destroy()

        # 1) 현재 진행 중인 시즌 카드 (상단 고정 표시)
        cur_rp = self.get_season_minutes()
        cur_raw_mins = self.get_raw_study_minutes()
        cur_rk, _, _, _ = self.get_my_rank_info(cur_rp)
        today_str = datetime.date.today().strftime("%Y-%m-%d")
        cur_start = self.data.get("season_start_date") or today_str
        self._build_season_card(
            parent=self.history_list_frame,
            season_num=cur_season,
            rk=cur_rk,
            study_mins=cur_raw_mins,
            total_rp=cur_rp,
            period_str=f"{cur_start} ~ {today_str} (진행 중)",
            is_current=True,
            hist_idx=None,
        )

        # 2) 이전 완료 시즌 기록 (최신 시즌부터 역순으로 표시)
        if not hist:
            empty_lbl = tk.Label(
                self.history_list_frame,
                text="아직 종료된 이전 시즌 기록이 없습니다.\n좌측 하단 [시즌 초기화] 시 이곳에 시즌 기록과 티어 휘장이 보관됩니다.",
                font=("맑은 고딕", 9),
                bg=BG_PANEL,
                fg=TEXT_MUTED,
                justify="center",
                pady=self.S(36),
            )
            empty_lbl.pack(fill="x")
        else:
            for idx in range(len(hist) - 1, -1, -1):
                h_item = hist[idx]
                s_num = int(h_item.get("season", idx + 1))
                # 과거 데이터 호환 (final_min 또는 final_rp)
                h_rp = int(h_item.get("final_min", h_item.get("final_rp", 0)))
                h_raw_mins = int(h_item.get("final_seconds", h_rp * 60)) // 60
                h_rk, _, _, _ = get_rank_info(h_rp)
                ended = h_item.get("ended_at", "-")
                started = h_item.get("started_at", ended)
                period_str = f"{started} ~ {ended}"
                self._build_season_card(
                    parent=self.history_list_frame,
                    season_num=s_num,
                    rk=h_rk,
                    study_mins=h_raw_mins,
                    total_rp=h_rp,
                    period_str=period_str,
                    is_current=False,
                    hist_idx=idx,
                )

    def _build_season_card(
        self,
        parent: tk.Frame,
        season_num: int,
        rk: dict,
        study_mins: int,
        total_rp: int,
        period_str: str,
        is_current: bool,
        hist_idx,
    ):
        card = tk.Frame(
            parent,
            bg=BG_MAIN,
            padx=self.S(14),
            pady=self.S(10),
            highlightthickness=2 if is_current else 1,
            highlightbackground=rk["base_color"] if is_current else BORDER_COL,
        )
        card.pack(fill="x", pady=self.S(4))

        # 좌측 미니 티어 휘장 캔버스
        emb_w = self.S(96)
        emb_h = self.S(78)
        emb_canvas = tk.Canvas(
            card,
            width=emb_w,
            height=emb_h,
            bg="#0C0C0C",
            highlightthickness=1,
            highlightbackground=BORDER_COL,
        )
        emb_canvas.pack(side="left", padx=(0, self.S(14)))
        self._draw_codm_rank_emblem(
            emb_canvas,
            emb_w * 0.5,
            emb_h * 0.48,
            rk,
            self.dpi_scale * 0.48,
        )

        # 우측 삭제 버튼 또는 진행중 배지
        if is_current:
            tk.Label(
                card,
                text="진행 중",
                font=("맑은 고딕", 9, "bold"),
                bg=rk["base_color"],
                fg="#FFFFFF",
                padx=self.S(10),
                pady=self.S(4),
            ).pack(side="right", padx=(self.S(8), 0))
        else:
            tk.Button(
                card,
                text="삭제",
                font=("맑은 고딕", 9, "bold"),
                bg=BG_BTN,
                fg=TEXT_SUB,
                activebackground="#EF4444",
                activeforeground="#FFFFFF",
                relief="flat",
                padx=self.S(12),
                pady=self.S(4),
                cursor="hand2",
                command=lambda i=hist_idx: self.delete_season_record(i),
            ).pack(side="right", padx=(self.S(8), 0))

        # 중앙 시즌 상세 정보 (시즌 번호+티어 / 시즌 순공시간 & 랭크점수 / 시즌 기간)
        info_box = tk.Frame(card, bg=BG_MAIN)
        info_box.pack(side="left", fill="both", expand=True)

        title_row = tk.Frame(info_box, bg=BG_MAIN)
        title_row.pack(fill="x", pady=(0, self.S(2)))

        tk.Label(
            title_row,
            text=f"Season {season_num}",
            font=("Consolas", 11, "bold"),
            bg=BG_MAIN,
            fg=TEXT_MAIN,
        ).pack(side="left")

        tk.Label(
            title_row,
            text=f"  ·  {rk['full_name']}",
            font=("Consolas", 11, "bold"),
            bg=BG_MAIN,
            fg=rk["accent_color"],
        ).pack(side="left")

        sh = study_mins // 60
        sm = study_mins % 60
        tk.Label(
            info_box,
            text=f"시즌 순공 시간 : {sh}시간 {sm:02d}분 ({study_mins:,}m)  ·  총 랭크점수 : {total_rp:,} RP",
            font=("맑은 고딕", 9, "bold"),
            bg=BG_MAIN,
            fg=TEXT_MAIN,
            anchor="w",
        ).pack(fill="x", pady=self.S(1))

        tk.Label(
            info_box,
            text=f"시즌 기간 : {period_str}",
            font=("Consolas", 9),
            bg=BG_MAIN,
            fg=TEXT_SUB,
            anchor="w",
        ).pack(fill="x")

    # ==========================================================================
    # 리메이크된 고퀄리티 이펙트 & 휘장 렌더링 엔진 (30 FPS)
    # ==========================================================================
    def spawn_floating_text(self, text: str, color: str = "#E5E5E5"):
        self.floating_texts.append({
            "text": text,
            "x_offset": random.uniform(-15, 15),
            "y": 0.0,
            "alpha": 28,
            "color": color,
        })

    def trigger_celebration(self, message: str):
        self.spawn_floating_text(message, "#FFFFFF")
        cols = ["#FFFFFF", "#FDE047", "#38BDF8", "#A855F7", "#FB7185"]
        for _ in range(30):
            angle = random.uniform(0, math.pi * 2)
            speed = random.uniform(2.5, 7.5) * self.dpi_scale
            self.celebration_particles.append({
                "dx": math.cos(angle) * speed,
                "dy": math.sin(angle) * speed - 1.2 * self.dpi_scale,
                "x": 0.0,
                "y": 0.0,
                "size": random.uniform(2.5, 5.5) * self.dpi_scale,
                "color": random.choice(cols),
                "life": random.randint(18, 34),
            })

    def update_animation_loop(self):
        self.anim_tick += 1
        if not self.is_mini_mode:
            self.draw_character_scene()
            # 성급 레전더리(★1 이상)일 때 하단 티어명 & 진행바 색상도 실시간 그라데이션 연동
            if self.anim_tick % 2 == 0:
                rk_now, _, _, _ = self.get_my_rank_info(self.get_season_minutes(), self.anim_tick)
                if rk_now["tier_idx"] == 6 and rk_now.get("leg_lv", 0) >= 1:
                    self.char_name_lbl.configure(fg=rk_now["base_color"])
                    self.exp_bar_canvas.itemconfigure("bar_fill", fill=rk_now["base_color"])
        self.root.after(33, self.update_animation_loop)

    def draw_character_scene(self):
        c = self.char_canvas
        w = c.winfo_width()
        h = c.winfo_height()
        if w < 50 or h < 50:
            return

        c.delete("all")
        sc = self.dpi_scale

        rk, _, _, _ = self.get_my_rank_info(self.get_season_minutes(), self.anim_tick)
        t_idx = rk["tier_idx"]
        leg_lv = int(rk.get("leg_lv", 0))

        cx = w * 0.5
        cy = h * 0.48

        # 배경: 티어 색으로 은은하게 물든 비네트 (가운데 밝고 가장자리는 거의 검정)
        edge = _mix("#0C0C0C", rk["dark_color"], 0.35)
        core = _mix(rk["dark_color"], rk["base_color"], 0.22)
        c.configure(bg=edge)
        rad = math.hypot(w, h) * 0.5
        for i in range(18):
            r = rad * (1 - i * 0.048)
            c.create_oval(cx - r * 1.2, cy - r, cx + r * 1.2, cy + r, fill=_mix(edge, core, (i / 17) ** 1.4), outline="")
        # 저티어(Rookie/Veteran)는 움직임도 차분하고 절제되게
        bob_amp = (1.5 if t_idx <= 1 else 3.0) if self.is_running else (0.6 if t_idx <= 1 else 1.5)
        bob = math.sin(self.anim_tick * (0.12 if self.is_running else 0.05)) * bob_amp * sc
        cy_b = cy + bob

        # ======================================================================
        # 티어 & 성급 상승에 따른 단계별 자동 이펙트 해금 시스템
        # - Rookie(0) / Veteran(1): 이펙트 없이 담백하고 차분한 기본 휘장
        # - Elite(2): 하단 홀로그램 베이스 해금
        # - Pro(3): 외곽 이중 역회전 아크 링 해금
        # - Master(4): 배경 크로스 라인 + 소나 웨이브 동심원 파동 해금
        # - Grandmaster(5): 좌우 플로팅 사이드 윙 가드 + X자 궤도 위성 포인트 해금
        # - Legendary(6, 0성): 회전 이중 육각 배리어 필드 해금
        # - Legendary ★1: 수직 라이트 빔 필러 해금
        # - Legendary ★2: 배경 4각 성운 스파크 & 충격파 링 해금
        # - Legendary ★3+: 휘장 주변 라이트닝 스파크 아크 해금
        # ======================================================================

        # [Legendary ★1 이상] 수직 라이트 빔 (휘장 중심을 관통하는 수직 광선 기둥)
        if t_idx == 6 and leg_lv >= 1:
            beam_w = (12 + math.sin(self.anim_tick * 0.1) * 3.5) * sc
            core_w = (4 + math.sin(self.anim_tick * 0.1) * 1.5) * sc
            c.create_rectangle(
                cx - beam_w, 4,
                cx + beam_w, h - 4,
                fill=rk["dark_color"], outline=rk["base_color"], width=1
            )
            c.create_rectangle(
                cx - core_w, 4,
                cx + core_w, h - 4,
                fill=rk["base_color"], outline=""
            )
            c.create_line(cx, 4, cx, h - 4, fill=rk["accent_color"], width=int(1.5 * sc))

        # [Master(4) 이상] 소나 웨이브 (중심에서 퍼져나가는 동심원 파동)
        if t_idx >= 4:
            for w_idx in range(3):
                prog = ((self.anim_tick * 1.6 + w_idx * 38) % 114) / 114.0
                r_wave = (28 + prog * 92) * sc
                col_w = rk["accent_color"] if prog < 0.45 else rk["base_color"]
                c.create_oval(
                    cx - r_wave, cy_b - r_wave,
                    cx + r_wave, cy_b + r_wave,
                    outline=col_w,
                    width=int(1.8 * sc) if prog < 0.35 else 1,
                )

        # [Legendary(6) 이상] 육각 배리어 (회전하는 이중 육각형 기하학 필드)
        if t_idx >= 6:
            hex_r1 = (78 + math.sin(self.anim_tick * 0.08) * 3) * sc
            hex_r2 = (90 - math.sin(self.anim_tick * 0.08) * 3) * sc
            ang1 = self.anim_tick * 0.018
            ang2 = -self.anim_tick * 0.014
            pts1, pts2 = [], []
            for i in range(6):
                a1 = ang1 + i * (math.pi / 3)
                a2 = ang2 + i * (math.pi / 3)
                pts1.extend([cx + math.cos(a1) * hex_r1, cy_b + math.sin(a1) * hex_r1])
                pts2.extend([cx + math.cos(a2) * hex_r2, cy_b + math.sin(a2) * hex_r2])
            c.create_polygon(*pts2, fill="", outline=rk["base_color"], width=1)
            c.create_polygon(*pts1, fill="", outline=rk["accent_color"], width=int(1.5 * sc))
            for i in range(0, 12, 2):
                vx, vy = pts1[i], pts1[i + 1]
                c.create_oval(vx - 2.5 * sc, vy - 2.5 * sc, vx + 2.5 * sc, vy + 2.5 * sc, fill=rk["accent_color"], outline="")

        # [Legendary ★2 이상] 배경 성운 스파크 & 충격파 링
        if t_idx == 6 and leg_lv >= 2:
            if self.anim_tick % 24 == 0:
                self.shockwaves.append({"r": 32.0 * sc, "max_r": 115.0 * sc, "col": rk["base_color"]})

            alive_sw = []
            for sw in self.shockwaves:
                sw["r"] += 2.8 * sc
                if sw["r"] < sw["max_r"]:
                    sr = sw["r"]
                    c.create_oval(
                        cx - sr, cy_b - sr,
                        cx + sr, cy_b + sr,
                        outline=sw["col"],
                        width=1,
                    )
                    alive_sw.append(sw)
            self.shockwaves = alive_sw

            # 주변에 반짝이는 4각 별 스파크
            for i in range(8):
                ang = (self.anim_tick * 0.02) + i * (math.pi / 4)
                dist = (84 + math.sin(self.anim_tick * 0.08 + i * 2) * 14) * sc
                sx = cx + math.cos(ang) * dist
                sy = cy_b + math.sin(ang) * dist
                tw = (math.sin(self.anim_tick * 0.15 + i * 1.7) + 1.0) * 0.5
                if tw > 0.25:
                    r_s = 5.8 * sc * tw
                    c.create_polygon(
                        sx, sy - r_s,
                        sx + r_s * 0.28, sy - r_s * 0.28,
                        sx + r_s, sy,
                        sx + r_s * 0.28, sy + r_s * 0.28,
                        sx, sy + r_s,
                        sx - r_s * 0.28, sy + r_s * 0.28,
                        sx - r_s, sy,
                        sx - r_s * 0.28, sy - r_s * 0.28,
                        fill=rk["accent_color"], outline=""
                    )

        # [Elite(2) 이상] 하단 베이스 (하단 회전 홀로그램 페데스탈)
        if t_idx >= 2:
            base_y = cy + 68 * sc
            holo_col = rk["accent_color"]
            sub_col = rk["base_color"]

            c.create_oval(cx - 86 * sc, base_y - 13 * sc, cx + 86 * sc, base_y + 13 * sc, fill="#08080A", outline=holo_col, width=int(1.5 * sc))
            c.create_oval(cx - 62 * sc, base_y - 9 * sc, cx + 62 * sc, base_y + 9 * sc, outline=sub_col, width=1)

            pts_a = []
            for i in range(4):
                ang_a = (self.anim_tick * 0.03) + i * (math.pi / 2)
                pts_a.extend([cx + math.cos(ang_a) * 76 * sc, base_y + math.sin(ang_a) * 11 * sc])
            c.create_polygon(*pts_a, fill="", outline=sub_col, width=1)

        # [Pro(3) 이상] 외곽 링 (이중 역회전 서클 아크)
        if t_idx >= 3:
            ring_r = 68 * sc
            ring_r2 = 76 * sc
            rot_deg = (self.anim_tick * 2.5) % 360
            rot_deg_rev = (-self.anim_tick * 1.8) % 360

            for i in range(4):
                start_a = (rot_deg + i * 90) % 360
                c.create_arc(
                    cx - ring_r, cy_b - ring_r,
                    cx + ring_r, cy_b + ring_r,
                    start=start_a, extent=48,
                    style="arc", outline=rk["accent_color"], width=int(2 * sc)
                )

            for i in range(4):
                start_b = (rot_deg_rev + i * 90) % 360
                c.create_arc(
                    cx - ring_r2, cy_b - ring_r2,
                    cx + ring_r2, cy_b + ring_r2,
                    start=start_b, extent=32,
                    style="arc", outline=rk["base_color"], width=1
                )

        # [Master(4) 이상] 배경 크로스 라인 (대각선 4방향 샤프 라인)
        if t_idx >= 4:
            pulse_l = 66 * sc
            for sign in (-1, 1):
                c.create_polygon(
                    cx, cy_b,
                    cx + sign * (pulse_l - 14 * sc), cy_b - (pulse_l - 3 * sc),
                    cx + sign * pulse_l, cy_b - pulse_l,
                    cx + sign * (pulse_l - 3 * sc), cy_b - (pulse_l - 14 * sc),
                    fill=rk["base_color"], outline=rk["accent_color"], width=1
                )
                c.create_polygon(
                    cx, cy_b,
                    cx - sign * (pulse_l - 12 * sc), cy_b + (pulse_l - 3 * sc),
                    cx - sign * pulse_l, cy_b + pulse_l,
                    cx - sign * (pulse_l - 3 * sc), cy_b + (pulse_l - 12 * sc),
                    fill=rk["dark_color"], outline=rk["accent_color"], width=1
                )

        # [Grandmaster(5) 이상] 사이드 윙 가드 (좌우 외곽 플로팅 가드 블레이드)
        if t_idx >= 5:
            guard_shift = math.sin(self.anim_tick * 0.09) * 4.5 * sc
            for side in (-1, 1):
                gx1 = cx + side * 88 * sc
                gy1 = cy_b - 22 * sc - guard_shift
                c.create_polygon(
                    gx1, gy1 - 18 * sc,
                    gx1 + side * 14 * sc, gy1 - 4 * sc,
                    gx1 + side * 6 * sc, gy1 + 18 * sc,
                    gx1 - side * 4 * sc, gy1 + 6 * sc,
                    fill=rk["dark_color"], outline=rk["accent_color"], width=int(1.5 * sc)
                )
                gx2 = cx + side * 82 * sc
                gy2 = cy_b + 20 * sc + guard_shift
                c.create_polygon(
                    gx2, gy2 - 12 * sc,
                    gx2 + side * 12 * sc, gy2 + 2 * sc,
                    gx2 + side * 3 * sc, gy2 + 18 * sc,
                    gx2 - side * 4 * sc, gy2 + 4 * sc,
                    fill=rk["base_color"], outline=rk["accent_color"], width=1
                )

        # 티어 비례 기본 파티클 (저티어는 슴슴하게 거의 없고, 고티어로 갈수록 풍부해짐)
        base_p_by_tier = [0, 1, 3, 5, 8, 12, 16][min(6, t_idx)]
        target_p = (base_p_by_tier + 2) if self.is_running else (base_p_by_tier // 2)
        while len(self.particles) < target_p:
            self.particles.append({
                "x": cx + random.uniform(-60, 60) * sc,
                "y": cy + random.uniform(5, 60) * sc,
                "vy": random.uniform(0.8, 2.2) * sc * (1.2 if self.is_running else 0.6),
                "vx": random.uniform(-0.3, 0.3) * sc,
                "size": random.uniform(1.5, 3.2) * sc,
                "life": random.randint(20, 45),
                "max_life": 45,
                "color": random.choice([rk["base_color"], rk["accent_color"]]),
            })

        alive_p = []
        for p in self.particles:
            p["x"] += p["vx"]
            p["y"] -= p["vy"]
            p["life"] -= 1
            if p["life"] > 0 and len(alive_p) < target_p:
                sz = p["size"] * (p["life"] / p["max_life"])
                px, py = p["x"], p["y"]
                c.create_polygon(
                    px, py - sz * 1.3,
                    px + sz, py,
                    px, py + sz * 1.3,
                    px - sz, py,
                    fill=p["color"], outline=""
                )
                alive_p.append(p)
        self.particles = alive_p

        # CODM 랭크 휘장 본체 그리기
        self._draw_codm_rank_emblem(c, cx, cy_b, rk, sc)

        # 휘장 아래 서버 등수 (200위 이내 또는 Master(3000+ RP)부터는 #등수, 그 밖은 상위 %)
        srv_rank, n_pop_now, _ = self.get_my_server_rank()
        my_mins_now = self.get_season_minutes()
        rank_txt = f"#{srv_rank:,}" if (srv_rank <= 200 or my_mins_now >= 3000) else format_server_rank(srv_rank, n_pop_now).replace("상위 ", "")
        t_id = c.create_text(cx, cy_b + 64 * sc, text=rank_txt, fill=rk["accent_color"], font=("맑은 고딕", 11, "bold"))
        x0, y0, x1, y1 = c.bbox(t_id)
        plate = c.create_rectangle(x0 - 10 * sc, y0 - 1 * sc, x1 + 10 * sc, y1 + 1 * sc,
                                   fill=_mix(rk["dark_color"], "#000000", 0.5), outline=rk["accent_color"], width=1)
        c.tag_lower(plate, t_id)

        # [Legendary ★3 이상] 라이트닝 아크 (휘장 주변에 튀는 스파크 체인)
        if t_idx == 6 and leg_lv >= 3:
            rng = random.Random(self.anim_tick // 2)
            for _ in range(3 if leg_lv < 5 else 4):
                a_start = rng.uniform(0, math.pi * 2)
                r_arc = rng.uniform(46, 74) * sc
                pts_arc = []
                for step_i in range(5):
                    ang_s = a_start + step_i * 0.22
                    rad_s = r_arc + rng.uniform(-7, 7) * sc
                    pts_arc.extend([cx + math.cos(ang_s) * rad_s, cy_b + math.sin(ang_s) * rad_s])
                c.create_line(*pts_arc, fill=rk["accent_color"], width=int(1.6 * sc))

        # [Grandmaster(5) 이상] 궤도 포인트 (X자 교차 듀얼 궤도 위성)
        if t_idx >= 5:
            orbits = [
                (76 * sc, 22 * sc, 0.32, 0.07, rk["accent_color"]),
                (76 * sc, 22 * sc, -0.32, -0.06, rk["base_color"]),
            ]
            for rx, ry, tilt, speed, o_col in orbits:
                cos_t = math.cos(tilt)
                sin_t = math.sin(tilt)
                for tail_i in range(6, -1, -1):
                    ang = (self.anim_tick - tail_i * 1.5) * speed
                    ox_raw = math.cos(ang) * rx
                    oy_raw = math.sin(ang) * ry
                    ox = cx + (ox_raw * cos_t - oy_raw * sin_t)
                    oy = cy_b + (ox_raw * sin_t + oy_raw * cos_t)
                    r_sz = (4.5 - tail_i * 0.55) * sc
                    if tail_i == 0:
                        c.create_oval(ox - r_sz, oy - r_sz, ox + r_sz, oy + r_sz, fill="#FFFFFF", outline=o_col, width=1)
                    else:
                        c.create_oval(ox - r_sz, oy - r_sz, ox + r_sz, oy + r_sz, fill=o_col, outline="")

        # 승급/정산 파티클
        new_cel = []
        for cp in self.celebration_particles:
            cp["x"] += cp["dx"]
            cp["y"] += cp["dy"]
            cp["dy"] += 0.22 * sc
            cp["life"] -= 1
            if cp["life"] > 0:
                px = cx + cp["x"]
                py = cy + cp["y"]
                sz = cp["size"]
                c.create_polygon(px, py - sz, px + sz, py, px, py + sz, px - sz, py, fill=cp["color"], outline="")
                new_cel.append(cp)
        self.celebration_particles = new_cel

        # 플로팅 텍스트
        new_ft = []
        for ft in self.floating_texts:
            ft["y"] -= 1.2 * sc
            ft["alpha"] -= 1
            if ft["alpha"] > 0:
                c.create_text(
                    cx + ft["x_offset"] * sc,
                    cy - 68 * sc + ft["y"],
                    text=ft["text"],
                    fill=ft["color"],
                    font=("Consolas", 10, "bold"),
                )
                new_ft.append(ft)
        self.floating_texts = new_ft

    def _draw_codm_rank_emblem(self, c: tk.Canvas, cx: float, cy: float, rk: dict, sc: float):
        t_idx = rk["tier_idx"]
        col = rk["base_color"]
        acc = rk["accent_color"]
        dark = rk["dark_color"]
        sub_idx = rk["sub_idx"]
        f_ratio = sc / max(0.1, self.dpi_scale)
        is_mini_emblem = f_ratio < 0.7

        bg = c.cget("bg")
        k = (0.72, 0.85)[t_idx] if t_idx < 2 else 1.0  # 저티어일수록 작고 담백하게
        full = not is_mini_emblem
        lw = lambda w: max(1, int(w * sc))
        half_edge = ((-48, 0), (-41, 21), (-35, 38), (-6, 36), (20, 27), (48, 0))  # 방패 오른쪽 윤곽 (y, 반폭)

        def half_w(y):
            for (y0, w0), (y1, w1) in zip(half_edge, half_edge[1:]):
                if y <= y1:
                    return w0 + (w1 - w0) * (y - y0) / (y1 - y0)
            return 0.0

        def shield(kk, **kw):
            pts = []
            for y, w in half_edge:
                pts += [cx + w * kk * sc, cy + y * kk * sc]
            for y, w in reversed(half_edge[1:-1]):
                pts += [cx - w * kk * sc, cy + y * kk * sc]
            c.create_polygon(*pts, **kw)

        def shield_face(kk, top, bot, bands):
            """세로 그라데이션 띠 + 중앙 능선(좌 밝음 / 우 어두움)으로 금속 양감 표현"""
            for i in range(bands):
                y0, y1 = -48 + 96 * i / bands, -48 + 96 * (i + 1) / bands
                w0, w1 = half_w(y0) * kk * sc, half_w(y1) * kk * sc
                py0, py1 = cy + y0 * kk * sc, cy + y1 * kk * sc + 0.6
                shade = _mix(top, bot, i / max(1, bands - 1))
                c.create_polygon(cx - w0, py0, cx, py0, cx, py1, cx - w1, py1, fill=shade, outline="")
                c.create_polygon(cx, py0, cx + w0, py0, cx + w1, py1, cx, py1, fill=_mix(shade, "#000000", 0.24), outline="")

        def feathers(n, span, base_y, tip_y, inner, outer, edge, flap_px):
            """좌우 대칭 깃털 n장: 아래(짧음) → 위(길고 밝음) 순으로 겹쳐 그림"""
            for j in range(n):
                t = j / max(1, n - 1)
                reach = (span * (0.55 + 0.45 * t) - 22) * sc
                by = base_y[0] + (base_y[1] - base_y[0]) * t
                ty = tip_y[0] + (tip_y[1] - tip_y[0]) * t
                tip_py = cy + ty * sc + flap_px * t
                fill = _mix(inner, outer, t)
                for s in (-1, 1):
                    bx = cx + s * 22 * sc
                    c.create_polygon(
                        bx, cy + (by - 7) * sc,
                        bx + s * reach * 0.6, cy + ((by + ty) / 2 - 9) * sc + flap_px * t * 0.5,
                        bx + s * reach, tip_py,
                        bx + s * reach * 0.7, tip_py + 9 * sc,
                        bx, cy + (by + 6) * sc,
                        fill=fill, outline=edge, width=max(1, int(1.3 * sc))
                    )
                    if full:
                        c.create_line(bx, cy + by * sc, bx + s * reach * 0.86, tip_py + 2 * sc, fill=_mix(edge, fill, 0.55), width=1)

        def gem(gx, gy, r, fill, edge):
            """2면 컷 다이아몬드 (좌 밝음 / 우 어두움)"""
            c.create_polygon(gx, gy - r, gx + r * 0.75, gy, gx, gy + r, gx - r * 0.75, gy, fill=fill, outline=edge, width=1)
            c.create_polygon(gx, gy - r, gx + r * 0.75, gy, gx, gy + r, fill=_mix(fill, "#000000", 0.3), outline="")

        # 후광: 배경색과 섞은 동심원으로 은은한 글로우 (Elite 이상, 큰 휘장만 / 메인 칸은 티어 배경이 대신함)
        if full and t_idx >= 2 and c is not getattr(self, "char_canvas", None):
            for g_r, g_t in ((84, 0.025), (77, 0.045), (70, 0.065), (63, 0.085), (56, 0.105), (49, 0.125)):
                c.create_oval(cx - g_r * sc, cy - g_r * sc, cx + g_r * sc, cy + g_r * sc, fill=_mix(bg, col, g_t), outline="")
        # ----------------------------------------------------------------------
        # Elite(2) ~ Legendary(6) : 티어 및 전설 성급(★1 ~ ★5+) 고유 외형 & 실시간 그라데이션
        # ----------------------------------------------------------------------
        leg_lv = int(rk.get("leg_lv", 0))
        grad = rk.get("grad") or {
            "col_main": col,
            "col_top": col,
            "col_mid": dark,
            "col_sub": dark,
            "col_core": acc,
            "acc_main": acc,
            "acc_top": acc,
            "acc_sub": col,
            "dark": dark,
        }

        # 전설 ★5+ : 초월 무지개 이중 기하학 헤일로 (8각 프리즘 스타 프레임)
        if t_idx == 6 and leg_lv >= 5:
            r_oct = 74 * sc
            for idx_o, rot_offset in enumerate((0.0, math.pi / 4)):
                pts_sq = []
                for i in range(4):
                    ang_o = (self.anim_tick * 0.02) + rot_offset + i * (math.pi / 2)
                    pts_sq.extend([cx + math.cos(ang_o) * r_oct, cy + math.sin(ang_o) * r_oct])
                o_col = grad["col_top"] if idx_o == 0 else grad["col_sub"]
                c.create_polygon(*pts_sq, fill="", outline=o_col, width=max(1, int(1.8 * sc)))

        # 전설 ★4 이상 : 4방향 플로팅 아스트랄 블레이드 (상하좌우 대각 수호 칼날)
        if t_idx == 6 and leg_lv >= 4:
            blade_dist = (64 + math.sin(self.anim_tick * 0.1) * 3) * sc
            blade_cols = [grad["col_main"], grad["col_top"], grad["col_mid"], grad["col_sub"]]
            for b_i, b_ang in enumerate((math.pi * 0.25, math.pi * 0.75, math.pi * 1.25, math.pi * 1.75)):
                bx = cx + math.cos(b_ang) * blade_dist
                by = cy + math.sin(b_ang) * blade_dist
                perp = b_ang + math.pi / 2
                c.create_polygon(
                    bx + math.cos(b_ang) * 15 * sc, by + math.sin(b_ang) * 15 * sc,
                    bx + math.cos(perp) * 5.5 * sc, by + math.sin(perp) * 5.5 * sc,
                    bx - math.cos(b_ang) * 8 * sc, by - math.sin(b_ang) * 8 * sc,
                    bx - math.cos(perp) * 5.5 * sc, by - math.sin(perp) * 5.5 * sc,
                    fill=blade_cols[b_i], outline=grad["acc_main"], width=max(1, int(1.5 * sc))
                )

        # 전설 ★2 이상: 후면 회전 태양 후광(Solar Halo - 그라데이션 아크)
        if t_idx == 6 and leg_lv >= 2:
            halo_r = 62 * sc
            rot_h = (self.anim_tick * 2.2) % 360
            halo_cols = [grad["col_main"], grad["col_top"], grad["col_sub"]]
            for i in range(6):
                c.create_arc(
                    cx - halo_r, cy - halo_r,
                    cx + halo_r, cy + halo_r,
                    start=(rot_h + i * 60) % 360, extent=36,
                    style="arc", outline=halo_cols[i % 3], width=max(1, int(2.2 * sc))
                )

        # 날개: 겹겹이 펼쳐지는 깃털 블레이드 (전설은 상부 세라핌 / 하부 서브 날개 추가)
        is_star_leg = t_idx == 6 and leg_lv >= 1
        if t_idx == 6 and leg_lv >= 3:
            flap_top = math.sin(self.anim_tick * 0.12 - 0.5) * 2.5 * sc
            feathers(3, 88 + min(2, leg_lv - 3) * 5, (-12, -20), (-30, -52),
                     _mix(grad["col_top"], "#000000", 0.45), grad["col_top"], grad["acc_top"], flap_top)
        if is_star_leg:
            flap_sub = math.sin(self.anim_tick * 0.1 + 0.6) * 2.0 * sc
            feathers(3, 76, (6, 20), (2, 40), _mix(grad["col_sub"], "#000000", 0.45), grad["col_sub"], grad["acc_sub"], flap_sub)
        if t_idx >= 2:
            wing_col = grad["col_mid"] if is_star_leg else col
            feathers(min(5, t_idx + 1), 62 + (t_idx - 2) * 7 + min(3, leg_lv) * 4, (14, -10), (16, -30),
                     _mix(wing_col, dark, 0.7), _mix(wing_col, "#FFFFFF", 0.12), acc, math.sin(self.anim_tick * 0.1) * 2.0 * sc)

        # 방패 본체: 다크 림 → 금속 그라데이션 페이스(중앙 능선) → 인셋 각인 → 스페큘러 하이라이트
        shield(k, fill=_mix(dark, "#000000", 0.35), outline=acc, width=lw(2))
        shield_face(k * 0.86, _mix(col, acc, 0.55), _mix(col, dark, 0.55), 10 if full else 5)
        shield(k * 0.86, fill="", outline=_mix(acc, "#FFFFFF", 0.25), width=1)
        if is_star_leg:
            shield_face(k * 0.62, _mix(grad["col_top"], "#FFFFFF", 0.3), grad["col_sub"], 8 if full else 4)
            shield(k * 0.62, fill="", outline=grad["acc_top"], width=1)
        elif full:
            shield(k * 0.66, fill="", outline=_mix(col, "#000000", 0.45), width=lw(1.2))
        if full:
            hk = k * 0.93 * sc
            c.create_line(cx - 38 * hk, cy - 35 * hk, cx - 21 * hk, cy - 41 * hk, cx - 4 * hk, cy - 47 * hk,
                          fill=_mix(acc, "#FFFFFF", 0.7), width=lw(1.3))
        # 티어별 상단 크레스트: Pro = 젬 / Master = 3첨 티아라 / Grandmaster = 트윈 혼 + 젬
        if t_idx == 4:
            c.create_polygon(
                cx - 18 * sc, cy - 42 * sc, cx - 14 * sc, cy - 56 * sc, cx - 7 * sc, cy - 46 * sc,
                cx, cy - 64 * sc,
                cx + 7 * sc, cy - 46 * sc, cx + 14 * sc, cy - 56 * sc, cx + 18 * sc, cy - 42 * sc,
                fill=_mix(col, "#FFFFFF", 0.22), outline=acc, width=lw(1.6)
            )
            c.create_polygon(cx, cy - 64 * sc, cx + 7 * sc, cy - 46 * sc, cx + 14 * sc, cy - 56 * sc, cx + 18 * sc, cy - 42 * sc,
                             cx, cy - 42 * sc, fill=_mix(col, "#000000", 0.2), outline="")
            gem(cx, cy - 49 * sc, 3.6 * sc, "#FFFFFF", acc)
        if t_idx == 5:
            for side in (-1, 1):
                c.create_polygon(
                    cx + side * 9 * sc, cy - 41 * sc, cx + side * 22 * sc, cy - 51 * sc, cx + side * 34 * sc, cy - 68 * sc,
                    cx + side * 32 * sc, cy - 45 * sc, cx + side * 20 * sc, cy - 34 * sc,
                    fill=_mix(col, "#000000", 0.25), outline=acc, width=lw(1.6)
                )
                c.create_polygon(
                    cx + side * 12 * sc, cy - 41 * sc, cx + side * 23 * sc, cy - 49 * sc,
                    cx + side * 32 * sc, cy - 63 * sc, cx + side * 26 * sc, cy - 44 * sc,
                    fill=_mix(col, "#FFFFFF", 0.3), outline=""
                )
        if t_idx in (3, 5):
            gem(cx, cy - 51 * sc, 6 * sc, _mix(acc, "#FFFFFF", 0.5), acc)
        # Legendary(6) 전용 상단 왕관 (성급별 그라데이션 및 상단 성급 스타 젬 표시)
        if t_idx == 6:
            crown_peak = (62 + min(5, leg_lv) * 2.5) * sc
            crown_fill = grad["col_core"] if leg_lv >= 1 else "#F59E0B"
            c.create_polygon(
                cx - 19 * sc, cy - 40 * sc,
                cx - 26 * sc, cy - 56 * sc,
                cx - 9 * sc, cy - 46 * sc,
                cx, cy - crown_peak,
                cx + 9 * sc, cy - 46 * sc,
                cx + 26 * sc, cy - 56 * sc,
                cx + 19 * sc, cy - 40 * sc,
                fill=crown_fill, outline=acc, width=max(1, int(2 * sc))
            )
            # 전설 ★1 이상: 왕관 위 성급 개수(1~5개)만큼 빛나는 스타 다이아몬드 각인 (직관적 성급 구분!)
            if leg_lv >= 1:
                gem_cnt = min(5, leg_lv)
                gem_gap = 9.5 * sc
                g_start_x = cx - ((gem_cnt - 1) * gem_gap) * 0.5
                for g_i in range(gem_cnt):
                    gx = g_start_x + g_i * gem_gap
                    gy = cy - (crown_peak / sc + 7) * sc + abs(g_i - (gem_cnt - 1) * 0.5) * 2.2 * sc
                    g_r = 3.6 * sc
                    c.create_polygon(
                        gx, gy - g_r,
                        gx + g_r * 0.75, gy,
                        gx, gy + g_r,
                        gx - g_r * 0.75, gy,
                        fill="#FFFFFF", outline=grad["col_main"], width=1
                    )

        # 중앙 로마 숫자 / 전설 심볼
        if t_idx == 6:
            if leg_lv >= 5:
                # 전설 ★5+ 전용: 무지개 프리즘 8각 스타 다이아몬드 코어
                c.create_polygon(
                    cx, cy - 24 * sc,
                    cx + 7 * sc, cy - 7 * sc,
                    cx + 24 * sc, cy - 2 * sc,
                    cx + 7 * sc, cy + 3 * sc,
                    cx, cy + 20 * sc,
                    cx - 7 * sc, cy + 3 * sc,
                    cx - 24 * sc, cy - 2 * sc,
                    cx - 7 * sc, cy - 7 * sc,
                    fill="#FFFFFF", outline=grad["col_core"], width=max(1, int(2 * sc))
                )
                c.create_polygon(
                    cx, cy - 11 * sc,
                    cx + 7 * sc, cy - 2 * sc,
                    cx, cy + 7 * sc,
                    cx - 7 * sc, cy - 2 * sc,
                    fill=grad["col_core"], outline="#FFFFFF", width=1
                )
            else:
                c.create_polygon(
                    cx, cy - 22 * sc,
                    cx + 6 * sc, cy - 7 * sc,
                    cx + 21 * sc, cy - 7 * sc,
                    cx + 9 * sc, cy + 2 * sc,
                    cx + 14 * sc, cy + 17 * sc,
                    cx, cy + 7 * sc,
                    cx - 14 * sc, cy + 17 * sc,
                    cx - 9 * sc, cy + 2 * sc,
                    cx - 21 * sc, cy - 7 * sc,
                    cx - 6 * sc, cy - 7 * sc,
                    fill=acc, outline=dark, width=max(1, int(1.5 * sc))
                )
        elif t_idx in (4, 5):
            # Master = 컷 크리스탈 / Grandmaster = 8방 컴퍼스 스타 (글자 대신 심볼)
            sy = cy - 2 * sc
            lite, mid, deep, rim = _mix(acc, "#FFFFFF", 0.65), acc, _mix(acc, col, 0.7), _mix(dark, "#000000", 0.4)

            def rose(r_out, r_in, rot, c_a, c_b):
                for j in range(4):
                    th = rot + j * math.pi / 2
                    tx, ty = cx + math.cos(th) * r_out * sc, sy + math.sin(th) * r_out * sc
                    for sgn, fill in ((-1, c_a), (1, c_b)):
                        va = th + sgn * math.pi / 4
                        c.create_polygon(cx, sy, cx + math.cos(va) * r_in * sc, sy + math.sin(va) * r_in * sc, tx, ty,
                                         fill=fill, outline=rim, width=1)

            if t_idx == 4:
                w, top, girdle, table, bot = 14 * sc, sy - 22 * sc, sy - 9 * sc, sy - 4 * sc, sy + 23 * sc
                c.create_polygon(cx - w, girdle, cx, table, cx, bot, fill=mid, outline=rim, width=1)
                c.create_polygon(cx + w, girdle, cx, table, cx, bot, fill=deep, outline=rim, width=1)
                c.create_polygon(cx, top, cx + w, girdle, cx, table, cx - w, girdle, fill=lite, outline=rim, width=1)
            else:
                rose(15, 5, math.pi / 4, deep, _mix(deep, "#000000", 0.3))
                rose(24, 6.5, 0.0, lite, mid)
        else:
            num_font = ("Georgia", max(8, int(round((17, 19)[t_idx] if t_idx < 2 else 21) * f_ratio)), "bold")
            num_y = cy - 4 * k * sc
            c.create_text(cx + 1.3 * sc, num_y + 1.6 * sc, text=rk["sub_roman"], fill=_mix(dark, "#000000", 0.6), font=num_font)
            c.create_text(cx, num_y, text=rk["sub_roman"], fill=("#C4C4CC", "#F1F1F4")[t_idx] if t_idx < 2 else "#FFFFFF", font=num_font)
        # 전설 ★1 ~ ★5+ 전용: 휘장 표면 반짝임(Sparkle Glints) 효과 (성급이 높을수록 반짝임 증가, ★5+는 무지개 반짝임!)
        if t_idx == 6 and leg_lv >= 1 and not is_mini_emblem:
            glint_anchors = [
                (-28, -18), (28, -18), (0, -34), (-18, 12), (18, 12),
                (-54, -14), (54, -14), (-44, 16), (44, 16), (0, -56),
                (-72, -32), (72, -32),
            ]
            active_glints = min(len(glint_anchors), 2 + leg_lv * 2)
            for g_idx in range(active_glints):
                gx_off, gy_off = glint_anchors[g_idx]
                tw_val = math.sin(self.anim_tick * (0.18 + (g_idx % 3) * 0.04) + g_idx * 1.9)
                if tw_val > 0.2:
                    gs = (3.5 + (leg_lv * 0.6)) * sc * tw_val
                    sx = cx + gx_off * sc
                    sy = cy + gy_off * sc
                    sp_col = "#FFFFFF" if (g_idx % 2 == 0 or leg_lv < 5) else grad["col_core"]
                    c.create_polygon(
                        sx, sy - gs,
                        sx + gs * 0.25, sy - gs * 0.25,
                        sx + gs, sy,
                        sx + gs * 0.25, sy + gs * 0.25,
                        sx, sy + gs,
                        sx - gs * 0.25, sy + gs * 0.25,
                        sx - gs, sy,
                        sx - gs * 0.25, sy - gs * 0.25,
                        fill=sp_col, outline=""
                    )

        # 하단 리본 배너 (접힌 꼬리 + 상단 하이라이트 / 미니 휘장은 생략, Rookie는 리본 없이 각인 텍스트만)
        if full and t_idx == 0:
            c.create_text(cx, cy + 46 * sc, text=rk["full_name"].upper(), fill="#8B8B94",
                          font=("Consolas", max(6, int(round(8 * f_ratio))), "bold"))
        elif full:
            badge_txt = rk.get("badge_text", rk["full_name"].upper())
            rib_w = (42 if t_idx < 2 else (54 if len(badge_txt) > 9 else 48)) * sc
            r_top, r_h = cy + (29 if t_idx >= 2 else 25) * sc, 19 * sc
            for s in (-1, 1):
                c.create_polygon(
                    cx + s * (rib_w - 8 * sc), r_top + 5 * sc,
                    cx + s * (rib_w + 12 * sc), r_top + 5 * sc,
                    cx + s * (rib_w + 6 * sc), r_top + 5 * sc + r_h * 0.5,
                    cx + s * (rib_w + 12 * sc), r_top + 5 * sc + r_h,
                    cx + s * (rib_w - 8 * sc), r_top + 5 * sc + r_h,
                    fill=_mix(dark, "#000000", 0.25), outline=_mix(acc, "#000000", 0.5), width=1
                )
            c.create_polygon(
                cx - rib_w, r_top, cx + rib_w, r_top,
                cx + rib_w - 5 * sc, r_top + r_h, cx - rib_w + 5 * sc, r_top + r_h,
                fill=_mix(dark, "#000000", 0.55), outline=acc, width=lw(1.6)
            )
            c.create_line(cx - rib_w + 6 * sc, r_top + 3 * sc, cx + rib_w - 6 * sc, r_top + 3 * sc, fill=_mix(acc, dark, 0.6), width=1)
            c.create_text(cx, r_top + r_h * 0.5, text=badge_txt, fill=acc,
                          font=("Consolas", max(6, int(round((9 if t_idx >= 2 else 8) * f_ratio))), "bold"))
        # 서브 티어 핍 (Elite 이상): 방패 상단에 박힌 다이아몬드 스터드
        if 2 <= t_idx < 6:
            gap = 10 * sc
            start_x = cx - ((sub_idx - 1) * gap) / 2.0
            for s_i in range(sub_idx):
                gem(start_x + s_i * gap, cy - 27 * sc, 3.4 * sc, _mix(acc, "#FFFFFF", 0.55), acc)
    def _build_cloud_summary(self) -> dict:
        rk, _, _, total_mins = self.get_my_rank_info()
        srv_rank, n_pop, s_eff = self._server_params_and_rank(total_mins)
        synced_total_sec = sum(max(0, int((r or {}).get("seconds", 0))) for r in self.data.get("records", {}).values())
        ab_snap = self._get_active_battle_snapshot()
        ab_out = None
        if ab_snap:
            ab_out = {
                "date": self.current_date_str,
                "slot_rank": ab_snap["slot_rank"],
                "rival_name": ab_snap["rv_name"],
                "target_min": ab_snap["target_min"],
                "win_rp": ab_snap["win_rp"],
                "wager_rp": ab_snap["wager"],
            }
        return {
            "name": (self.data.get("character_name") or "나").strip() or "나",
            "total_rp": total_mins,
            "synced_total_sec": synced_total_sec,
            "n_pop": n_pop,
            "s_eff": round(float(s_eff), 4),
            "tier": rk["full_name"],
            "tier_idx": rk["tier_idx"],
            "leg_lv": rk.get("leg_lv", 0),
            "cur_lp": rk.get("cur_lp", 0),
            "base_color": rk["base_color"],
            "accent_color": rk["accent_color"],
            "rank_str": format_server_rank(srv_rank, n_pop, total_mins),
            "daily_goal_mins": self.get_daily_goal_mins(),
            "streak": self.calculate_streak(),
            "active_battle": ab_out,
            "dday": {k: self.get_dday()[k] for k in ("title", "start", "end")},
        }

    def _server_params_and_rank(self, total_mins: int):
        n_pop, s_eff = self._server_params()
        srv_rank, _, _ = self.get_my_server_rank(total_mins)
        return srv_rank, n_pop, s_eff

    def _apply_remote_sync(self, remote: dict) -> int:
        """원격 Gist의 기록 증가분과 모바일 배틀 정산 내역을 로컬에 반영하고 반영 건수 반환."""
        changed = 0
        local_edits = self.data.setdefault("record_edits", {})
        for ds, diff in cloud_sync.compute_record_diffs(self.data["records"], remote, local_edits):
            if diff:
                self.add_study_seconds(ds, diff, is_live=False)
                self._resync_settled_date(ds)
                changed += 1
            r_at = cloud_sync.edit_stamp(remote.get("edits"), ds)
            if r_at > cloud_sync.edit_stamp(local_edits, ds):
                local_edits[ds] = r_at

        claimed = remote.get("claimed_battles") if isinstance(remote, dict) else None
        if isinstance(claimed, list):
            b_hist = self.data.get("battle_history", [])
            ab = self.data.get("active_battle")
            for cb in claimed:
                if not isinstance(cb, dict):
                    continue
                c_date = str(cb.get("date", ""))
                already_done = any(isinstance(b, dict) and b.get("date") == c_date for b in b_hist)
                if not already_done and isinstance(ab, dict) and ab.get("date") == c_date:
                    self._record_battle_result(
                        c_date,
                        int(ab.get("slot_rank", cb.get("slot_rank", 1))),
                        str(ab.get("rival_name", cb.get("rival_name", ""))),
                        int(cb.get("my_min", self.get_day_seconds(c_date) // 60)),
                        int(cb.get("rival_min", ab.get("rival_target_min", 0))),
                        int(ab.get("wager_rp", cb.get("wager_rp", 60))),
                        int(ab.get("win_rp", cb.get("delta_rp", 60))),
                        bool(cb.get("won", True)),
                    )
                    changed += 1
        return changed

    def sync_cloud_async(self, on_done=None):
        """항상 pull → 병합 → push. pull에 실패하면 덮어쓰지 않는다."""
        cfg = cloud_sync.load_sync_config(SYNC_CONFIG_FILE)
        token, gist_id = cfg["github_token"], cfg["gist_id"]
        if not token or not gist_id:
            if on_done:
                on_done(False, "토큰/Gist ID 미설정")
            return

        def _finish(ok: bool, msg: str):
            self._set_warning("sync", None if ok else "동기화 실패")
            if on_done:
                on_done(ok, msg)

        def _push(payload):
            try:
                cloud_sync.push_gist(token, gist_id, payload)
                self.root.after(0, _finish, True, "동기화 완료")
            except Exception as e:
                self.root.after(0, _finish, False, str(e))

        def _apply(remote):
            try:
                if self._apply_remote_sync(remote):
                    self.refresh_all_ui()
                self.save_data()
                payload = cloud_sync.build_sync_payload(self.data, self._build_cloud_summary())
            except Exception as e:
                _finish(False, str(e))
                return
            threading.Thread(target=_push, args=(payload,), daemon=True).start()

        def _pull():
            try:
                remote = cloud_sync.fetch_gist(token, gist_id)
            except Exception as e:
                self.root.after(0, _finish, False, str(e))
                return
            self.root.after(0, _apply, remote)

        threading.Thread(target=_pull, daemon=True).start()

    def open_cloud_sync_dialog(self):
        cfg = cloud_sync.load_sync_config(SYNC_CONFIG_FILE)
        win = tk.Toplevel(self.root)
        win.title("☁ 모바일 · 클라우드 동기화 (GitHub Gist)")
        win.configure(bg=BG_PANEL, padx=self.S(22), pady=self.S(16))
        win.resizable(True, True)
        win.minsize(self.S(460), self.S(340))
        win.transient(self.root)
        win.grab_set()

        tk.Label(win, text="☁ 폰 웹 타이머(PWA) 연동 설정", font=("맑은 고딕", 11, "bold"), bg=BG_PANEL, fg=TEXT_MAIN).pack(anchor="w")
        tk.Label(
            win,
            text="GitHub Token(gist 권한)을 입력하고 [저장 및 지금 동기화]를 누르면 PC와 폰이 자동 동기화됩니다.",
            font=("맑은 고딕", 9), bg=BG_PANEL, fg=TEXT_SUB, justify="left",
        ).pack(anchor="w", pady=(self.S(4), self.S(10)))

        tok_var = tk.StringVar(value=cfg["github_token"])
        gid_var = tk.StringVar(value=cfg["gist_id"])
        status_var = tk.StringVar(value="연결됨" if (cfg["github_token"] and cfg["gist_id"]) else "설정 필요")

        for lbl, var, show in (("GitHub Token (gist 권한):", tok_var, "*"), ("Gist ID (비워두면 새로 생성):", gid_var, "")):
            tk.Label(win, text=lbl, font=("맑은 고딕", 9, "bold"), bg=BG_PANEL, fg=TEXT_MAIN).pack(anchor="w")
            tk.Entry(win, textvariable=var, show=show, font=("Consolas", 10), bg=BG_MAIN, fg=TEXT_MAIN, insertbackground=TEXT_MAIN).pack(fill="x", pady=(self.S(2), self.S(8)))

        tk.Label(win, textvariable=status_var, font=("맑은 고딕", 9), bg=BG_PANEL, fg="#38BDF8").pack(anchor="w", pady=(0, self.S(8)))

        def save_and_sync():
            t, g = tok_var.get().strip(), gid_var.get().strip()
            if not t:
                messagebox.showerror("입력 오류", "GitHub Token을 입력해주세요.", parent=win)
                return
            try:
                if not g:
                    status_var.set("새 Private Gist 생성 중...")
                    win.update_idletasks()
                    g = cloud_sync.create_gist(t, cloud_sync.build_sync_payload(self.data, self._build_cloud_summary()))
                    gid_var.set(g)
                cloud_sync.save_sync_config(SYNC_CONFIG_FILE, t, g)
                status_var.set("동기화 중...")
                self.sync_cloud_async(on_done=lambda ok, m: status_var.set(("✔ " if ok else "✖ ") + m))
            except Exception as e:
                status_var.set(f"✖ 오류: {e}")

        def copy_mobile_hash():
            t, g = tok_var.get().strip(), gid_var.get().strip()
            if not t or not g:
                messagebox.showinfo("안내", "먼저 토큰과 Gist ID를 저장해주세요.", parent=win)
                return
            self.root.clipboard_clear()
            self.root.clipboard_append(f"#gist={g}&token={t}")
            status_var.set("✔ 모바일 연결 해시(#gist=...&token=...) 복사 완료! GitHub Pages 주소 뒤에 붙여넣어 여세요.")

        btn_f = tk.Frame(win, bg=BG_PANEL)
        btn_f.pack(fill="x", pady=(self.S(6), 0))
        self._small_btn(btn_f, "저장 및 지금 동기화", save_and_sync, bg=ACCENT_WHITE, fg="#0A0A0A", padx=12).pack(side="left", padx=(0, self.S(6)))
        self._small_btn(btn_f, "모바일 연결 해시 복사", copy_mobile_hash, fg=TEXT_MAIN, padx=10).pack(side="left")
        self._small_btn(btn_f, "닫기", win.destroy, padx=12).pack(side="right")
        self._center_window(win, 460, 340)

    def on_close(self):
        self.is_running = False
        self.save_data()
        cfg = cloud_sync.load_sync_config(SYNC_CONFIG_FILE)
        if cfg["github_token"] and cfg["gist_id"]:
            try:  # 실패해도 수정 시각이 저장돼 있어 다음 실행 때 다시 맞춰진다
                self._apply_remote_sync(cloud_sync.fetch_gist(cfg["github_token"], cfg["gist_id"], timeout=2.0))
                self.save_data()
                cloud_sync.push_gist(cfg["github_token"], cfg["gist_id"], cloud_sync.build_sync_payload(self.data, self._build_cloud_summary()), timeout=2.0)
            except Exception:
                pass
        if sys.platform == "win32":
            for attr in ("_raise_event", "_toggle_event"):
                h = getattr(self, attr, None)
                if h:
                    try:
                        ctypes.windll.kernel32.CloseHandle(h)
                    except Exception:
                        pass
                    setattr(self, attr, None)
        self.root.destroy()


def _acquire_single_instance():
    """중복 실행 방지 뮤텍스 + 기존 창 체크. 이미 실행 중이면 기존 창을 앞으로 띄우고 None 반환."""
    if sys.platform != "win32":
        return 1
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateMutexW.restype = ctypes.c_void_p
    u32 = ctypes.windll.user32
    existing_hwnd = u32.FindWindowW(None, "Study Tracker")
    handle = k32.CreateMutexW(None, False, "AntigravityStudyTrackerMutex")
    err = ctypes.get_last_error()
    if err == 183 or existing_hwnd:  # ERROR_ALREADY_EXISTS or pre-patch window already open
        if "--autostart" in sys.argv:
            t_evt = k32.OpenEventW(0x0002, False, "AntigravityStudyTrackerToggleEvent")
            if t_evt:
                k32.SetEvent(t_evt)
                k32.CloseHandle(t_evt)
        else:
            evt = k32.OpenEventW(0x0002, False, "AntigravityStudyTrackerRaiseEvent")
            if evt:
                k32.SetEvent(evt)
                k32.CloseHandle(evt)
            try:
                hwnd = existing_hwnd or u32.FindWindowW(None, "Study Tracker")
                if hwnd:
                    u32.ShowWindow(hwnd, 9)  # SW_RESTORE
                    u32.SetForegroundWindow(hwnd)
            except Exception:
                pass
        if handle:
            k32.CloseHandle(ctypes.c_void_p(handle))
        return None
    return handle


if __name__ == "__main__":
    mutex = _acquire_single_instance()
    if mutex is not None:
        try:
            root = tk.Tk()
            app = StudyTrackerApp(root)
            if "--minimized" in sys.argv:
                root.iconify()
            if "--autostart" in sys.argv and not app.is_running:
                app.toggle_stopwatch()
            root.mainloop()
        finally:
            if sys.platform == "win32" and isinstance(mutex, int) and mutex:
                ctypes.windll.kernel32.CloseHandle(ctypes.c_void_p(mutex))
