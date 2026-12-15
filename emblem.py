"""티어 휘장: 평면 셀 셰이딩 벡터 디자인을 Pillow로 4배 크기에 그린 뒤 줄여서 매끈하게 만든다.

좌표 단위: 방패 중심 (0, 0), 전체가 대략 x ±104, y -98..76 안에 들어온다.
"""

import colorsys
import math

from PIL import Image, ImageColor, ImageDraw, ImageFont

SIZE_W, SIZE_H = 216, 180  # 단위 좌표계의 캔버스 크기
ORIGIN_X, ORIGIN_Y = 108, 101  # 방패 중심 위치
SS = 4
OUTLINE = "#0B0A24"
SILVER, SILVER_DK = "#EEF2FF", "#AAB6D6"

# 전설 성급별 (밝은색, 중간색, 진한색, 강조색)
LEGEND_PALETTES = {
    0: ("#FFE9A3", "#EDA21E", "#9A4F0A", "#E0453A"),
    1: ("#FFD9A0", "#F9702C", "#B8264E", "#F5B30B"),
    2: ("#B7F7E0", "#14B8A6", "#0B6488", "#7DC81A"),
    3: ("#72E8FA", "#3D74F5", "#7A2BEA", "#F0369A"),
    4: ("#FFC2EC", "#D94BE0", "#5A2BD6", "#22D3EE"),
    5: ("#FFF3B0", "#FFB020", "#DC2F68", "#22D3EE"),
}


def _mix(a: str, b: str, t: float) -> str:
    ca, cb = ImageColor.getrgb(a), ImageColor.getrgb(b)
    return "#%02X%02X%02X" % tuple(round(x + (y - x) * t) for x, y in zip(ca, cb))


def shift_color(color: str, turn: float) -> str:
    """색상환을 turn바퀴(0~1) 돌린 색."""
    h, s, v = colorsys.rgb_to_hsv(*(c / 255 for c in ImageColor.getrgb(color)))
    return "#%02X%02X%02X" % tuple(round(c * 255) for c in colorsys.hsv_to_rgb((h + turn) % 1.0, s, v))


def shift_image(im: Image.Image, turn: float) -> Image.Image:
    """휘장 전체의 색상을 돌린다. 흰색·외곽선(채도/명도가 낮은 곳)은 거의 그대로, 투명도는 유지."""
    h, s, v = im.convert("RGB").convert("HSV").split()
    out = Image.merge("HSV", (h.point(lambda x: (x + round(turn * 256)) % 256), s, v)).convert("RGBA")
    out.putalpha(im.getchannel("A"))
    return out


# 성급별 색 변화: (기본색에서 벗어나는 폭(색상환 비율), 왕복 주기 틱). ★5만 한 바퀴를 다 돈다.
HUE_SWING = {1: (0.03, 900), 2: (0.05, 900), 3: (0.08, 900), 4: (0.13, 900)}
RAINBOW_PERIOD = 1200  # 약 40초


def hue_turn(leg_lv: int, tick: int) -> float:
    """전설 ★leg_lv 휘장이 tick 시점에 색상환을 돌린 양 (-0.5 ~ 1.0바퀴)."""
    if leg_lv >= 5:
        return (tick % RAINBOW_PERIOD) / RAINBOW_PERIOD
    swing, period = HUE_SWING.get(leg_lv, (0.0, 1))
    return swing * math.sin(tick * math.tau / period)


def palette_for(rk: dict) -> tuple:
    if rk["tier_idx"] == 6:
        return LEGEND_PALETTES[min(5, max(0, int(rk.get("leg_lv", 0))))]
    base, acc = rk["base_color"], rk["accent_color"]
    return acc, base, _mix(base, rk["dark_color"], 0.45), acc


class _Pen:
    def __init__(self, scale: float):
        self.k = scale * SS
        self.scale = scale
        self.im = Image.new("RGBA", (round(SIZE_W * self.k), round(SIZE_H * self.k)))
        self.d = ImageDraw.Draw(self.im)

    def pt(self, x, y):
        return (ORIGIN_X + x) * self.k, (ORIGIN_Y + y) * self.k

    def poly(self, pts, fill, line=2.2):
        p = [self.pt(*xy) for xy in pts]
        self.d.polygon(p, fill=fill)
        if line:
            self.d.line(p + p[:2], fill=OUTLINE, width=max(1, round(line * self.k)), joint="curve")

    def pair(self, pts, fill, line=2.2):
        """좌우 대칭으로 한 번씩"""
        self.poly(pts, fill, line)
        self.poly([(-x, y) for x, y in pts], fill, line)

    def diamond(self, x, y, rx, ry, left, right, line=1.4):
        self.poly([(x, y - ry), (x + rx, y), (x, y + ry), (x - rx, y)], right, line)
        self.poly([(x, y - ry), (x, y + ry), (x - rx, y)], left, 0)

    def text(self, x, y, s, size, fill):
        try:
            font = ImageFont.truetype("georgiab.ttf", round(size * self.k))
        except OSError:
            font = ImageFont.load_default(round(size * self.k))
        self.d.text(self.pt(x, y), s, font=font, fill=fill, anchor="mm",
                    stroke_width=round(1.6 * self.k), stroke_fill=OUTLINE)


def render_emblem(rk: dict, scale: float) -> Image.Image:
    """rk(get_rank_info 결과)의 휘장 RGBA 이미지. scale = 단위당 픽셀."""
    t = rk["tier_idx"]
    leg = min(5, int(rk.get("leg_lv", 0))) if t == 6 else 0
    light, mid, deep, hot = palette_for(rk)
    pen = _Pen(scale)

    # 방패 뒤 교차 검 (그랜드마스터 이상)
    if t >= 5:
        pen.pair([(-72, -66), (-59, -61), (-24, -25), (-34, -15), (-69, -52)], _mix(light, "#FFFFFF", 0.2))
        pen.pair([(-72, -66), (-69, -52), (-34, -15), (-29, -20)], mid, 0)

    # 날개: 뒤(아래) 깃부터 겹쳐 그린다
    wing_tips = [(96, -52), (103, -34), (96, -18), (85, -5), (73, 6)]
    n = (0, 2, 3, 4, 5, 5, 5)[t]
    tips = wing_tips[:n]
    reach = (0, 0.66, 0.76, 0.86, 0.93, 1.0, 1.0)[t]
    for j in range(len(tips) - 1, -1, -1):
        tx, ty = tips[j][0] * reach, tips[j][1] * reach
        root_y = -16 + j * 9
        top, bot = (26, root_y - 6), (26, root_y + 10)
        low = (tx - 9, ty + 11)
        fill = _mix(light, mid, j / 4)
        pen.pair([top, (tx, ty), low, bot], fill)
        pen.pair([(tx, ty), low, bot, (30, root_y + 3)], deep if j % 2 else mid, 0)
        if t >= 5:  # 두 번째 깃 겹
            pen.pair([(26, root_y - 2), (tx * 0.72, ty * 0.72 + 1), (tx * 0.66, ty * 0.72 + 9), (26, root_y + 8)],
                     _mix(light, "#FFFFFF", 0.15) if j % 2 == 0 else light, 1.8)

    # 리본 꼬리
    if t >= 2:
        pen.pair([(24, 14), (74, 44), (60, 48), (69, 66), (22, 38)], deep)
        pen.pair([(30, 20), (62, 39), (54, 49), (26, 31)], hot, 0)

    # 하단 장식 촉 (전설)
    if t == 6:
        pen.poly([(-12, 36), (12, 36), (12, 60), (0, 74), (-12, 60)], SILVER)
        pen.poly([(-6, 40), (6, 40), (6, 58), (0, 66), (-6, 58)], deep, 0)

    # 방패: 테두리 → 띠 → 좌우 2톤 면
    shape = [(-44, -28), (0, -38), (44, -28), (40, 12), (25, 34), (0, 52), (-25, 34), (-40, 12)]

    def shield(k, fill, line=2.2):
        pen.poly([(x * k, y * k) for x, y in shape], fill, line)

    shield(1.0, SILVER if t >= 4 else _mix(light, "#FFFFFF", 0.35), 2.8)
    shield(0.90, SILVER_DK if t >= 4 else mid, 0)
    shield(0.80, deep)
    shield(0.68, mid, 1.6)
    half = [(0, -38), (-44, -28), (-40, 12), (-25, 34), (0, 52)]
    pen.poly([(x * 0.68, y * 0.68) for x, y in half], _mix(mid, deep, 0.45), 0)

    # 중앙 문양
    if t == 6:
        star = [(0, -26), (7, -10), (25, -8), (12, 4), (16, 22), (0, 13), (-16, 22), (-12, 4), (-25, -8), (-7, -10)]
        pen.poly(star, _mix(light, "#FFFFFF", 0.35), 2.4)
        pen.poly([(0, -26), (-7, -10), (-25, -8), (-12, 4), (-16, 22), (0, 13)], "#F4F8FF", 0)
    elif t >= 4:
        pen.diamond(0, -1, 15, 22, _mix(light, "#FFFFFF", 0.6), light, 2.2)
        if t == 5:
            pen.diamond(0, -1, 25, 7, "#FFFFFF", light)
    else:
        pen.text(0, -1, rk["sub_roman"], 26, "#FFFFFF")

    # 상단 왕관 / 크레스트
    if t == 6:
        pen.poly([(-30, -32), (-38, -66), (-21, -50), (-11, -58), (0, -74), (11, -58), (21, -50), (38, -66), (30, -32)], hot)
        pen.poly([(0, -74), (11, -58), (21, -50), (38, -66), (30, -32), (0, -32)], _mix(hot, deep, 0.5), 0)
        pen.poly([(-31, -40), (31, -40), (29, -29), (-29, -29)], SILVER, 2)
        for x in (-18, 0, 18):
            pen.diamond(x, -34.5, 3.4, 4, "#FFFFFF", hot, 1)
        pen.diamond(0, -54, 6, 9, "#FFFFFF", light)
    elif t >= 4:
        pen.poly([(-20, -32), (-22, -52), (-10, -44), (0, -60), (10, -44), (22, -52), (20, -32)], light)
        pen.diamond(0, -44, 4, 6, "#FFFFFF", mid, 1)
    elif t == 3:
        pen.diamond(0, -46, 8, 11, "#FFFFFF", light, 2)

    # 디비전 핍 (Elite ~ Grandmaster)
    if 2 <= t < 6:
        count = rk["sub_idx"]
        for i in range(count):
            pen.diamond((i - (count - 1) / 2) * 10, -27, 3.2, 4.2, "#FFFFFF", light, 1)

    # 전설 성급 별
    for i in range(leg):
        x = (i - (leg - 1) / 2) * 17
        y = -86 + abs(i - (leg - 1) / 2) * 3
        r = 9 if i == (leg - 1) / 2 else 7.5
        points = [(x, y - r), (x + r * 0.28, y - r * 0.28), (x + r * 0.75, y), (x + r * 0.28, y + r * 0.28),
                  (x, y + r), (x - r * 0.28, y + r * 0.28), (x - r * 0.75, y), (x - r * 0.28, y - r * 0.28)]
        pen.poly(points, _mix(light, "#FFFFFF", 0.4), 1.4)

    size = (max(1, round(SIZE_W * scale)), max(1, round(SIZE_H * scale)))
    return pen.im.resize(size, Image.Resampling.LANCZOS)


def image_center_offset(scale: float) -> tuple[float, float]:
    """방패 중심을 (cx, cy)에 두려면 이미지 중심을 이만큼 옮긴다."""
    return (SIZE_W / 2 - ORIGIN_X) * scale, (SIZE_H / 2 - ORIGIN_Y) * scale
