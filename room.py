#!/usr/bin/env python3
"""
room.py — 小猫的房间：背景、天空、阳光、可互动家具。

家具一览（都能和猫/玩家互动）：
    食盆        点击补粮（5 份），猫饿了自己来吃；空盆时猫会蹲在旁边讨饭
    水盆        点击补水，猫口渴自己来喝
    猫砂盆      猫吃完消化后自己去用（刨→蹲→埋→跑酷）；脏了猫会抗议，点击铲屎
    猫窝        猫困了优先回窝睡，睡前有时踩奶
    纸箱        "有箱必钻"，猫钻进去只露上半身
    猫抓板柱    猫定期去磨爪，磨完伸懒腰
    绿植        淘气值满了会被猫一巴掌推倒，点击扶正
    窗户        白天照进阳光（光斑随时间移动，猫爱在里面晒太阳）；
               猫会站在窗前看鸟，偶尔隔着玻璃扑一下

素材：run 时若 room/ 目录缺 png 会自动用 Pillow 生成（Zenit-241 调色板，
和 Free pack 的像素猫同源）。想换更精致的素材见 ASSETS.md。
"""

import os
import math
import time
import random

from PIL import Image, ImageDraw

# pygame 仅在运行时类里用到；生成素材不需要
try:
    import pygame
except Exception:  # pragma: no cover
    pygame = None


# ── 布局（屏幕像素，窗口 640x440，美术像素 = 4 屏幕像素）─────────────────────
PX = 4                     # 1 美术像素 = 4 屏幕像素（与猫的 SCALE 一致）
ROOM_W, ROOM_H = 640, 440
WALL_H = 152               # 墙壁高度，往下是地板
ASSET_DIR = "room"

LAYOUT = {
    # x, y 都是屏幕像素；家具图片的左上角
    "window":     (60, 16),     # 窗框 160x112
    "glass":      (72, 30, 136, 84),   # 玻璃洞（天空绘制区域）x,y,w,h
    "post":       (338, 44),    # 猫抓柱 84x168 → 落地
    "plant":      (584, 110),   # 绿植 52x84
    "bowl_food":  (44, 194),    # 食盆 76x44
    "bowl_water": (138, 198),   # 水盆 68x40
    "bed":        (32, 304),    # 猫窝 140x88
    "box":        (482, 198),   # 纸箱 116x104
    "litter":     (462, 328),   # 猫砂盆 152x96
}

# ── Zenit-241 里挑出来的房间配色 ─────────────────────────────────────────────
C = {
    "outline":   (43, 18, 16),
    "wood_hi":   (209, 171, 120),
    "wood_mid":  (174, 134, 89),
    "wood_dark": (135, 97, 65),
    "wood_seam": (100, 66, 47),
    "wall":      (204, 225, 187),
    "wall_dk":   (167, 194, 150),
    "wall_line": (130, 156, 114),
    "board":     (135, 97, 65),
    "board_hi":  (174, 134, 89),
    "rug":       (74, 132, 138),
    "rug_dk":    (48, 95, 105),
    "rug_hi":    (140, 219, 203),
    "cream":     (226, 211, 207),
    "cream_dk":  (194, 177, 169),
    "grey":      (154, 135, 126),
    "grey_dk":   (114, 99, 97),
    "red":       (204, 47, 65),
    "red_hi":    (240, 98, 96),
    "blue":      (39, 132, 182),
    "water":     (130, 220, 227),
    "white":     (225, 222, 231),
    "plum":      (132, 85, 94),
    "plum_dk":   (95, 58, 73),
    "teal":      (33, 138, 115),
    "green":     (86, 128, 66),
    "green_hi":  (124, 166, 93),
    "green_dk":  (59, 99, 50),
    "pot":       (171, 87, 44),
    "pot_hi":    (225, 136, 47),
    "soil":      (72, 40, 26),
    "sun_core":  (255, 228, 136),
    "sun":       (249, 199, 47),
    "moon":      (226, 211, 207),
    "night":     (16, 22, 51),
    "night_hi":  (32, 46, 64),
    "day_sky":   (81, 176, 213),
    "day_hor":   (130, 220, 227),
    "dawn_a":    (255, 187, 85),
    "dawn_b":    (161, 203, 255),
    "dusk_a":    (226, 89, 65),
    "dusk_b":    (89, 40, 138),
    "cloud":     (226, 211, 207),
    "hill":      (63, 117, 82),
    "hill_dk":   (47, 84, 67),
}


# ── 像素画小工具（在 1x 画布上画，最后 NEAREST 放大 PX 倍）────────────────────
def _canvas(w, h):
    return Image.new("RGBA", (w, h), (0, 0, 0, 0))


def _up(img):
    return img.resize((img.width * PX, img.height * PX), Image.NEAREST)


def _save(img, name):
    os.makedirs(ASSET_DIR, exist_ok=True)
    _up(img).save(os.path.join(ASSET_DIR, name))


def _outline_rect(d, x0, y0, x1, y1, fill, line=None):
    d.rectangle([x0, y0, x1, y1], fill=fill)
    if line:
        d.rectangle([x0, y0, x1, y1], outline=line)


# ── 各家具的像素画 ────────────────────────────────────────────────────────────
def _draw_bowl(color, hi, w=19, h=11):
    img = _canvas(w, h)
    d = ImageDraw.Draw(img)
    # 碗身（梯形）+ 底座
    d.polygon([(1, 3), (w - 2, 3), (w - 4, h - 3), (3, h - 3)], fill=color)
    d.rectangle([4, h - 2, w - 5, h - 2], fill=C["outline"])
    d.line([(1, 3), (3, h - 3)], fill=C["outline"])
    d.line([(w - 2, 3), (w - 4, h - 3)], fill=C["outline"])
    d.line([(2, 4), (2, 6)], fill=hi)
    # 碗口
    d.rectangle([1, 2, w - 2, 3], fill=hi)
    d.rectangle([1, 2, w - 2, 2], fill=C["outline"])
    return img, d


def gen_bowl_food():
    for state, name in ((2, "bowl_food_full"), (1, "bowl_food_half"), (0, "bowl_food_empty")):
        img, d = _draw_bowl(C["red"], C["red_hi"])
        rnd = random.Random(7)
        if state:
            top = 0 if state == 2 else 2
            # 猫粮小堆
            for _ in range(26 if state == 2 else 12):
                x = rnd.randint(4, 14)
                y = rnd.randint(1 + top, 3)
                d.point((x, y), fill=rnd.choice([C["wood_mid"], C["wood_dark"], C["wood_hi"]]))
            if state == 2:
                d.line([(6, 1), (12, 1)], fill=C["wood_mid"])
        _save(img, f"{name}.png")


def gen_bowl_water():
    for state, name in ((2, "bowl_water_full"), (1, "bowl_water_low"), (0, "bowl_water_empty")):
        img, d = _draw_bowl(C["blue"], C["water"], w=17, h=10)
        if state:
            d.rectangle([3, 3, 13, 3], fill=C["water"] if state == 2 else C["blue"])
            if state == 2:
                d.point((5, 3), fill=C["white"])
                d.point((10, 3), fill=C["white"])
        _save(img, f"{name}.png")


def gen_litter():
    rnd = random.Random(3)
    for dirt, name in ((0, "litter_clean"), (1, "litter_used"), (2, "litter_dirty")):
        w, h = 38, 24
        img = _canvas(w, h)
        d = ImageDraw.Draw(img)
        # 塑料盆体
        d.polygon([(2, 6), (w - 3, 6), (w - 1, h - 2), (0, h - 2)], fill=C["rug"])
        d.polygon([(2, 6), (w - 3, 6), (w - 1, h - 2), (0, h - 2)], outline=C["outline"])
        d.rectangle([1, h - 1, w - 2, h - 1], fill=C["outline"])
        # 盆口内沿
        d.rectangle([4, 7, w - 5, 8], fill=C["rug_dk"])
        # 猫砂
        d.rectangle([4, 9, w - 5, 12], fill=C["cream"])
        for _ in range(30):
            d.point((rnd.randint(4, w - 5), rnd.randint(9, 12)), fill=C["cream_dk"])
        # 便便团（含蓄的小土块）
        clumps = [(10, 10), (26, 11)] if dirt == 1 else \
                 [(8, 10), (15, 11), (22, 10), (29, 11), (18, 9)] if dirt == 2 else []
        for cx, cy in clumps:
            d.ellipse([cx - 1, cy - 1, cx + 1, cy], fill=C["grey_dk"])
        if dirt == 2:
            # 臭味线
            for sx in (9, 20, 31):
                d.point((sx, 4), fill=C["wall_line"])
                d.point((sx + 1, 2), fill=C["wall_line"])
        # 高光
        d.line([(3, 7), (6, 7)], fill=C["rug_hi"])
        _save(img, f"{name}.png")


def gen_bed():
    w, h = 35, 22
    img = _canvas(w, h)
    d = ImageDraw.Draw(img)
    # 外圈软垫
    d.rounded_rectangle([0, 4, w - 1, h - 2], radius=6, fill=C["plum"], outline=C["outline"])
    d.rounded_rectangle([0, 2, w - 1, h - 6], radius=6, fill=C["plum"], outline=C["outline"])
    d.rounded_rectangle([1, 3, w - 2, h - 8], radius=5, fill=C["plum_dk"])
    # 内垫
    d.rounded_rectangle([4, 5, w - 5, h - 8], radius=4, fill=C["cream"], outline=C["outline"])
    for x in range(7, w - 6, 4):
        d.point((x, 8), fill=C["cream_dk"])
        d.point((x + 2, 11), fill=C["cream_dk"])
    # 缝线
    d.point((3, h - 6), fill=C["plum_dk"])
    d.point((w - 4, h - 6), fill=C["plum_dk"])
    _save(img, "bed.png")


def gen_box():
    w, h = 29, 26
    img = _canvas(w, h)
    d = ImageDraw.Draw(img)
    # 后壁（低一点，露出猫头）
    d.rectangle([2, 4, w - 3, 10], fill=C["wood_mid"], outline=C["outline"])
    # 侧翻盖
    d.polygon([(2, 4), (0, 0), (6, 2), (4, 5)], fill=C["wood_hi"], outline=C["outline"])
    d.polygon([(w - 3, 4), (w - 1, 0), (w - 7, 2), (w - 5, 5)], fill=C["wood_hi"], outline=C["outline"])
    # 前壁（高，挡住猫下半身）
    d.rectangle([0, 9, w - 1, h - 2], fill=C["wood_hi"], outline=C["outline"])
    d.rectangle([1, 10, w - 2, 12], fill=C["wood_mid"])
    # 胶带 + 波浪纸箱纹
    d.rectangle([w // 2 - 1, 9, w // 2 + 1, h - 2], fill=C["cream"])
    d.line([(w // 2 - 1, 9), (w // 2 - 1, h - 2)], fill=C["cream_dk"])
    for y in (16, 20):
        for x in range(3, w - 3, 4):
            if abs(x - w // 2) > 2:
                d.point((x, y), fill=C["wood_mid"])
    # 箱底阴影线
    d.rectangle([1, h - 1, w - 2, h - 1], fill=C["outline"])
    _save(img, "box.png")


def gen_post():
    w, h = 21, 42
    img = _canvas(w, h)
    d = ImageDraw.Draw(img)
    cx = w // 2
    # 顶部小平台
    d.rounded_rectangle([1, 0, w - 2, 4], radius=2, fill=C["plum"], outline=C["outline"])
    # 剑麻柱（横纹）
    d.rectangle([cx - 3, 4, cx + 3, h - 6], fill=C["wood_hi"], outline=C["outline"])
    for y in range(5, h - 6, 2):
        d.line([(cx - 2, y), (cx + 2, y)], fill=C["wood_mid"])
    # 抓痕
    d.line([(cx - 1, 14), (cx - 1, 19)], fill=C["wood_dark"])
    d.line([(cx + 2, 22), (cx + 2, 26)], fill=C["wood_dark"])
    # 吊着的小球
    d.line([(w - 3, 2), (w - 3, 9)], fill=C["grey_dk"])
    d.ellipse([w - 5, 9, w - 1, 13], fill=C["red_hi"], outline=C["outline"])
    # 底座
    d.rounded_rectangle([0, h - 6, w - 1, h - 1], radius=2, fill=C["plum"], outline=C["outline"])
    d.rectangle([1, h - 3, w - 2, h - 2], fill=C["plum_dk"])
    _save(img, "post.png")


def gen_plant():
    # 站立
    w, h = 13, 21
    img = _canvas(w, h)
    d = ImageDraw.Draw(img)
    cx = w // 2
    leaves = [(-4, -3, 3), (0, -6, 3), (4, -3, 3), (-2, -1, 2), (2, -1, 2)]
    for dx, dy, r in leaves:
        d.ellipse([cx + dx - r, 8 + dy - r, cx + dx + r, 8 + dy + r],
                  fill=C["green"], outline=C["green_dk"])
    d.point((cx - 3, 4), fill=C["green_hi"])
    d.point((cx + 2, 3), fill=C["green_hi"])
    d.line([(cx, 8), (cx, 13)], fill=C["green_dk"])
    # 花盆
    d.polygon([(2, 13), (w - 3, 13), (w - 5, h - 2), (4, h - 2)], fill=C["pot"], outline=C["outline"])
    d.rectangle([1, 12, w - 2, 13], fill=C["pot_hi"])
    d.rectangle([1, 12, w - 2, 12], fill=C["outline"])
    d.rectangle([5, h - 1, w - 6, h - 1], fill=C["outline"])
    _save(img, "plant_ok.png")

    # 推倒（横躺 + 撒土）
    w2, h2 = 24, 12
    img2 = _canvas(w2, h2)
    d2 = ImageDraw.Draw(img2)
    # 横倒的花盆
    d2.polygon([(14, 2), (22, 4), (22, 9), (14, 11)], fill=C["pot"], outline=C["outline"])
    d2.rectangle([13, 2, 14, 11], fill=C["pot_hi"])
    d2.rectangle([13, 2, 13, 11], fill=C["outline"])
    # 撒出的土
    rnd = random.Random(11)
    for _ in range(16):
        d2.point((rnd.randint(2, 13), rnd.randint(8, 11)), fill=C["soil"])
    d2.ellipse([6, 8, 12, 11], fill=C["soil"])
    # 倒下的叶子
    for dx, dy in ((3, 4), (6, 2), (1, 6)):
        d2.ellipse([dx, dy, dx + 4, dy + 3], fill=C["green"], outline=C["green_dk"])
    _save(img2, "plant_fallen.png")


def gen_bg():
    """整个房间背景：墙 + 窗框（玻璃透明）+ 踢脚线 + 木地板 + 地毯 + 墙饰。"""
    w, h = ROOM_W // PX, ROOM_H // PX          # 160 x 110
    wall_h = WALL_H // PX                       # 38
    img = _canvas(w, h)
    d = ImageDraw.Draw(img)
    rnd = random.Random(42)

    # 墙（淡竖条纹）
    d.rectangle([0, 0, w - 1, wall_h - 1], fill=C["wall"])
    for x in range(0, w, 12):
        d.line([(x, 0), (x, wall_h - 5)], fill=C["wall_dk"])
    # 踢脚线
    d.rectangle([0, wall_h - 4, w - 1, wall_h - 1], fill=C["board"])
    d.rectangle([0, wall_h - 4, w - 1, wall_h - 4], fill=C["board_hi"])
    d.rectangle([0, wall_h - 1, w - 1, wall_h - 1], fill=C["outline"])

    # 木地板（横向木板 + 错缝）
    plank_h = 6
    for i, y in enumerate(range(wall_h, h, plank_h)):
        base = C["wood_hi"] if i % 2 == 0 else C["wood_mid"]
        d.rectangle([0, y, w - 1, y + plank_h - 1], fill=base)
        d.line([(0, y), (w - 1, y)], fill=C["wood_seam"])
        off = (i % 2) * 20
        for x in range(off, w, 40):
            d.line([(x, y), (x, y + plank_h - 1)], fill=C["wood_seam"])
        for _ in range(10):   # 木纹噪点
            d.point((rnd.randint(0, w - 1), rnd.randint(y + 1, y + plank_h - 1)),
                    fill=C["wood_dark"])

    # 地毯（中央偏右，猫和毛线球的主活动区）
    rx0, ry0, rx1, ry1 = 56, 58, 114, 96
    d.rounded_rectangle([rx0, ry0, rx1, ry1], radius=5, fill=C["rug"])
    d.rounded_rectangle([rx0, ry0, rx1, ry1], radius=5, outline=C["rug_dk"])
    d.rounded_rectangle([rx0 + 3, ry0 + 3, rx1 - 3, ry1 - 3], radius=4, outline=C["rug_hi"])
    for x in range(rx0 + 7, rx1 - 5, 8):
        for y in range(ry0 + 7, ry1 - 5, 8):
            d.point((x, y), fill=C["rug_hi"])
            d.point((x + 4, y + 4), fill=C["rug_dk"])

    # 窗框（玻璃留透明洞给天空）
    wx, wy = LAYOUT["window"][0] // PX, LAYOUT["window"][1] // PX   # 15, 4
    ww, wh = 40, 28
    gx, gy, gw, gh = (LAYOUT["glass"][0] // PX, LAYOUT["glass"][1] // PX,
                      LAYOUT["glass"][2] // PX, LAYOUT["glass"][3] // PX)
    d.rectangle([wx, wy, wx + ww - 1, wy + wh - 1], fill=C["wood_dark"])
    d.rectangle([wx, wy, wx + ww - 1, wy + wh - 1], outline=C["outline"])
    d.rectangle([wx + 1, wy + 1, wx + ww - 2, wy + 1], fill=C["wood_mid"])
    # 玻璃洞
    d.rectangle([gx, gy, gx + gw - 1, gy + gh - 1], fill=(0, 0, 0, 0))
    d.rectangle([gx - 1, gy - 1, gx + gw, gy + gh], outline=C["outline"])
    # 十字窗棂（画在天空之上——运行时先画天空再贴 bg，所以棂条留在 bg 上）
    mx = gx + gw // 2
    my = gy + gh // 2
    d.rectangle([mx - 1, gy, mx, gy + gh - 1], fill=C["wood_dark"])
    d.rectangle([gx, my - 1, gx + gw - 1, my], fill=C["wood_dark"])
    # 窗台
    d.rectangle([wx - 2, wy + wh - 2, wx + ww + 1, wy + wh], fill=C["wood_mid"])
    d.rectangle([wx - 2, wy + wh - 2, wx + ww + 1, wy + wh - 2], fill=C["wood_hi"])
    d.rectangle([wx - 2, wy + wh, wx + ww + 1, wy + wh], fill=C["outline"])

    # 挂画：一条鱼（猫的梦想）
    px0, py0 = 67, 8
    d.rectangle([px0, py0, px0 + 15, py0 + 12], fill=C["wood_dark"], outline=C["outline"])
    d.rectangle([px0 + 1, py0 + 1, px0 + 14, py0 + 11], fill=C["day_hor"])
    d.ellipse([px0 + 3, py0 + 4, px0 + 10, py0 + 8], fill=C["pot_hi"], outline=C["outline"])
    d.polygon([(px0 + 10, py0 + 6), (px0 + 13, py0 + 4), (px0 + 13, py0 + 8)],
              fill=C["pot_hi"], outline=C["outline"])
    d.point((px0 + 5, py0 + 5), fill=C["outline"])

    # 置物板 + 书 + 小相框
    sx0, sy0 = 108, 14
    d.rectangle([sx0, sy0 + 8, sx0 + 34, sy0 + 10], fill=C["wood_mid"], outline=C["outline"])
    bx = sx0 + 2
    for bw, bh, col in ((3, 7, C["teal"]), (3, 6, C["red"]), (2, 7, C["sun"]),
                        (3, 5, C["blue"]), (2, 6, C["plum"])):
        d.rectangle([bx, sy0 + 8 - bh, bx + bw - 1, sy0 + 7], fill=col, outline=C["outline"])
        bx += bw + 1
    # 小奖杯（猫界最佳睡觉奖）
    d.rectangle([sx0 + 26, sy0 + 3, sx0 + 30, sy0 + 6], fill=C["sun"], outline=C["outline"])
    d.rectangle([sx0 + 27, sy0 + 6, sx0 + 29, sy0 + 7], fill=C["wood_dark"])

    _save(img, "room_bg.png")


def ensure_assets(force=False):
    """缺素材时生成到 room/。返回 True 表示这次真的生成了。"""
    need = ["room_bg.png", "bed.png", "box.png", "post.png",
            "plant_ok.png", "plant_fallen.png",
            "bowl_food_full.png", "bowl_food_half.png", "bowl_food_empty.png",
            "bowl_water_full.png", "bowl_water_low.png", "bowl_water_empty.png",
            "litter_clean.png", "litter_used.png", "litter_dirty.png"]
    if not force and all(os.path.exists(os.path.join(ASSET_DIR, n)) for n in need):
        return False
    gen_bg()
    gen_bed()
    gen_box()
    gen_post()
    gen_plant()
    gen_bowl_food()
    gen_bowl_water()
    gen_litter()
    return True


# ── 运行时类 ─────────────────────────────────────────────────────────────────
def _load(name):
    return pygame.image.load(os.path.join(ASSET_DIR, name)).convert_alpha()


class Prop:
    """一件家具：位置 + 贴图 + 深度 + 猫的站位。"""

    def __init__(self, name, images, pos):
        self.name = name
        self.images = images          # dict state -> surface
        self.state = next(iter(images))
        self.x, self.y = pos

    @property
    def surf(self):
        return self.images[self.state]

    @property
    def rect(self):
        s = self.surf
        return pygame.Rect(self.x, self.y, s.get_width(), s.get_height())

    @property
    def base_y(self):
        return self.y + self.surf.get_height()

    @property
    def cx(self):
        return self.x + self.surf.get_width() / 2


class Bowl(Prop):
    def __init__(self, kind, images, pos, capacity):
        super().__init__(f"bowl_{kind}", images, pos)
        self.kind = kind
        self.capacity = capacity
        self.amount = capacity if kind == "water" else 2   # 开局给两份粮
        self._sync()

    def _sync(self):
        if self.kind == "food":
            self.state = ("bowl_food_full" if self.amount >= 4 else
                          "bowl_food_half" if self.amount >= 1 else "bowl_food_empty")
        else:
            self.state = ("bowl_water_full" if self.amount > 0.55 else
                          "bowl_water_low" if self.amount > 0.05 else "bowl_water_empty")

    def refill(self):
        self.amount = self.capacity
        self._sync()

    def take(self, n=1):
        got = min(self.amount, n)
        self.amount -= got
        self._sync()
        return got


class Litter(Prop):
    DIRTY_AT = 4   # 用满 4 次猫就嫌弃了

    def __init__(self, images, pos):
        super().__init__("litter", images, pos)
        self.dirt = 0
        self._sync()

    def _sync(self):
        self.state = ("litter_clean" if self.dirt <= 0 else
                      "litter_used" if self.dirt < self.DIRTY_AT else "litter_dirty")

    def usable(self):
        return self.dirt < self.DIRTY_AT

    def use(self):
        self.dirt += 1
        self._sync()

    def clean(self):
        self.dirt = 0
        self._sync()


class Plant(Prop):
    def __init__(self, images, pos):
        super().__init__("plant", images, pos)
        self.upright_pos = pos
        self.fallen = False

    def fall(self):
        if self.fallen:
            return
        self.fallen = True
        self.state = "plant_fallen"
        # 横倒的图更宽更矮，微调位置贴地
        self.x = self.upright_pos[0] - 44
        self.y = self.upright_pos[1] + 36

    def fix(self):
        self.fallen = False
        self.state = "plant_ok"
        self.x, self.y = self.upright_pos


class Room:
    """负责：素材、天空/阳光、家具集合、点击、存档。"""

    def __init__(self):
        ensure_assets()
        self.bg = _load("room_bg.png")
        gx, gy, gw, gh = LAYOUT["glass"]
        self.glass = pygame.Rect(gx, gy, gw, gh)

        self.bowl_food = Bowl("food", {k: _load(k + ".png") for k in
                              ("bowl_food_full", "bowl_food_half", "bowl_food_empty")},
                              LAYOUT["bowl_food"], capacity=5)
        self.bowl_water = Bowl("water", {k: _load(k + ".png") for k in
                               ("bowl_water_full", "bowl_water_low", "bowl_water_empty")},
                               LAYOUT["bowl_water"], capacity=1.0)
        self.litter = Litter({k: _load(k + ".png") for k in
                              ("litter_clean", "litter_used", "litter_dirty")},
                             LAYOUT["litter"])
        self.bed = Prop("bed", {"bed": _load("bed.png")}, LAYOUT["bed"])
        self.box = Prop("box", {"box": _load("box.png")}, LAYOUT["box"])
        self.post = Prop("post", {"post": _load("post.png")}, LAYOUT["post"])
        self.plant = Plant({"plant_ok": _load("plant_ok.png"),
                            "plant_fallen": _load("plant_fallen.png")}, LAYOUT["plant"])

        self.props = [self.bowl_food, self.bowl_water, self.litter,
                      self.bed, self.box, self.post, self.plant]
        self._sun_surf = pygame.Surface((ROOM_W, ROOM_H), pygame.SRCALPHA)

    # ── 时间 ──
    @staticmethod
    def hour_now():
        """小时（浮点）。CAT_FORCE_HOUR 环境变量可锁定时间，方便调试/截图。"""
        forced = os.environ.get("CAT_FORCE_HOUR")
        if forced:
            try:
                return float(forced) % 24.0
            except ValueError:
                pass
        t = time.localtime()
        return t.tm_hour + t.tm_min / 60.0

    # ── 天空（画在玻璃洞后面）──
    def draw_sky(self, screen, now_ms):
        h = self.hour_now()
        g = self.glass

        def lerp(a, b, t):
            return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))

        if 5 <= h < 8:        # 黎明
            t = (h - 5) / 3
            top, bot = lerp(C["night_hi"], C["day_sky"], t), lerp(C["dawn_a"], C["day_hor"], t)
        elif 8 <= h < 17:     # 白天
            top, bot = C["day_sky"], C["day_hor"]
        elif 17 <= h < 20:    # 黄昏
            t = (h - 17) / 3
            top, bot = lerp(C["day_sky"], C["dusk_b"], t), lerp(C["dawn_a"], C["dusk_a"], t)
        else:                 # 夜晚
            top, bot = C["night"], C["night_hi"]

        half = g.height // 2
        pygame.draw.rect(screen, top, (g.x, g.y, g.width, half))
        pygame.draw.rect(screen, bot, (g.x, g.y + half, g.width, g.height - half))

        # 远山
        pygame.draw.rect(screen, C["hill"], (g.x, g.bottom - 14, g.width, 14))
        pygame.draw.polygon(screen, C["hill_dk"],
                            [(g.x, g.bottom), (g.x + 42, g.bottom - 26), (g.x + 92, g.bottom)])

        # 太阳 / 月亮沿弧线移动
        day = 6 <= h < 19
        if day:
            t = (h - 6) / 13
            body, core = C["sun"], C["sun_core"]
        else:
            t = ((h - 19) % 24) / 11
            body, core = C["moon"], C["white"]
        cx = g.x + 10 + t * (g.width - 20)
        cy = g.y + 12 + (1 - math.sin(t * math.pi)) * (g.height - 30)
        pygame.draw.circle(screen, body, (int(cx), int(cy)), 8)
        pygame.draw.circle(screen, core, (int(cx) - 2, int(cy) - 2), 4)
        if not day:  # 月牙缺口 + 星星
            pygame.draw.circle(screen, top, (int(cx) + 4, int(cy) - 3), 6)
            rnd = random.Random(9)
            for i in range(9):
                sx = g.x + rnd.randint(4, g.width - 5)
                sy = g.y + rnd.randint(3, g.height - 22)
                if (now_ms // 500 + i) % 6:
                    screen.set_at((sx, sy), C["white"])
        else:        # 白云飘
            drift = int(now_ms / 260) % (g.width + 60) - 30
            for ox, oy, w in ((0, 14, 26), (46, 30, 20)):
                x = g.x + (drift + ox) % (g.width + 60) - 30
                pygame.draw.rect(screen, C["cloud"], (x, g.y + oy, w, 5))
                pygame.draw.rect(screen, C["cloud"], (x + 5, g.y + oy - 3, w - 10, 4))

    def draw_bg(self, screen):
        screen.blit(self.bg, (0, 0))

    # ── 阳光光斑 ──
    def sun_info(self, now_ms):
        """返回 (active, polygon, nap_spot, color, alpha)。光斑随时间从右往左扫过地板。"""
        h = self.hour_now()
        if not (6.5 <= h < 19):
            return False, None, None, None, 0
        g = self.glass
        t = (h - 6.5) / 12.5                        # 0 → 1
        offset = int(240 - 300 * t)                 # 早上偏右，傍晚偏左
        spread = 26
        floor_y = WALL_H + 156
        p1 = (g.x + 2, g.bottom)
        p2 = (g.right - 2, g.bottom)
        p3 = (g.right + offset + spread, floor_y)
        p4 = (g.x + offset - spread, floor_y)
        if 8 <= h < 17:
            color, alpha = C["sun_core"], 46
        else:
            color, alpha = C["dawn_a"], 30
        spot = ((p3[0] + p4[0]) // 2, floor_y - 44)
        spot = (max(70, min(ROOM_W - 70, spot[0])), spot[1])
        return True, (p1, p2, p3, p4), spot, color, alpha

    def draw_sun(self, screen, now_ms):
        active, poly, _, color, alpha = self.sun_info(now_ms)
        if not active:
            return
        self._sun_surf.fill((0, 0, 0, 0))
        pygame.draw.polygon(self._sun_surf, (*color, alpha), poly)
        screen.blit(self._sun_surf, (0, 0))

    def point_in_sun(self, x, y, now_ms):
        active, poly, _, _, _ = self.sun_info(now_ms)
        if not active:
            return False
        xs = [p[0] for p in poly]
        ys = [p[1] for p in poly]
        return min(xs) <= x <= max(xs) and min(ys) <= y <= max(ys)

    # ── 家具绘制（深度排序用；猫钻纸箱/趴猫窝/蹲砂盆时，
    #     前壁 base_y 比猫脚低 → 自动盖住猫下半身）──
    def drawables(self):
        return [(p.base_y, p.surf, (p.x, p.y)) for p in self.props]

    # ── 点击家具 ──
    def handle_click(self, pos, now, cat=None):
        """点到家具返回 True。补粮/补水/铲屎/扶花。"""
        if self.bowl_food.rect.collidepoint(pos):
            self.bowl_food.refill()
            if cat is not None:
                cat.on_food_refilled(now)
            return True
        if self.bowl_water.rect.collidepoint(pos):
            self.bowl_water.refill()
            return True
        if self.litter.rect.collidepoint(pos):
            self.litter.clean()
            return True
        if self.plant.rect.collidepoint(pos) and self.plant.fallen:
            self.plant.fix()
            return True
        return False

    # ── 猫的站位（屏幕坐标 = 期望的猫中心点）──
    def stand_for(self, what):
        if what == "eat":
            return (self.bowl_food.cx, self.bowl_food.base_y - 44)
        if what == "drink":
            return (self.bowl_water.cx, self.bowl_water.base_y - 44)
        if what == "litter":       # 直接踩进砂盆里（前壁会挡住下半身）
            return (self.litter.cx, self.litter.base_y - 62)
        if what == "bed":
            return (self.bed.cx, self.bed.base_y - 78)
        if what == "box":
            return (self.box.cx, self.box.base_y - 56)
        if what == "post":
            return (self.post.cx - 34, self.post.base_y - 26)
        if what == "window":
            return (self.glass.centerx + 8, WALL_H + 42)
        if what == "plant":
            return (self.plant.upright_pos[0] - 58, self.plant.base_y - 30)
        return (ROOM_W / 2, ROOM_H / 2)

    # ── 存档 ──
    def to_dict(self):
        return {"food": self.bowl_food.amount,
                "water": self.bowl_water.amount,
                "litter_dirt": self.litter.dirt,
                "plant_fallen": self.plant.fallen}

    def from_dict(self, data):
        try:
            self.bowl_food.amount = max(0, min(5, int(data.get("food", 2))))
            self.bowl_food._sync()
            self.bowl_water.amount = max(0.0, min(1.0, float(data.get("water", 1.0))))
            self.bowl_water._sync()
            self.litter.dirt = max(0, int(data.get("litter_dirt", 0)))
            self.litter._sync()
            if data.get("plant_fallen"):
                self.plant.fall()
        except Exception:
            pass


if __name__ == "__main__":
    ensure_assets(force=True)
    print("room assets regenerated into ./room/")
