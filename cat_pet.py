#!/usr/bin/env python3
"""
cat_pet.py — Desktop cat pet with behavior scripts.

Run:
    python3 cat_pet.py

Controls:
    Left click on cat      touch / pet cat
    Left click elsewhere   cat runs to clicked point
    Left drag              move window
    Space                  random action
    S                      force deep sleep
    A                      random attack
    Y                      force yarn-ball play loop
    Q / Esc                quit
    Right click            quit
"""

import sys
import os
import time
import math
import random
from dataclasses import dataclass
from typing import Optional, Tuple

import pygame
from pygame._sdl2.video import Window
from PIL import Image


# ── Config ────────────────────────────────────────────────────────────────────
SHEET_PATH = "Free pack/cat 1.png"

SLOT = 32
SCALE = 4
CAT_SIZE = SLOT * SCALE

WIN_W = 480
WIN_H = 480

LOOP_FPS = 60

BG = (28, 24, 36)

# New toy sprite. This is a separate object, not baked into the cat sheet,
# so cat/ball depth sorting can stay correct while the ball rolls away.
YARN_SHEET_PATH = "Free pack/yarn_ball_32_r4.png"
YARN_DRAW_SCALE = 2  # 改这里可以整体缩放线球显示大小：3 更小，4 当前，5 更大
YARN_SRC_RADIUS = 4  # 改这里需要重新生成 sprite；当前源图半径 4px
YARN_SIZE = SLOT * YARN_DRAW_SCALE

# 球被踢出时的初始速度 = 猫运动速度 × 此系数
KICK_SPEED_FACTOR = 52.0
# 球滚动指数衰减常数 (1/s)，越大停得越快
ROLL_DECAY = 2.0

STATE_PATH = "cat_state.json"


# ── Sprite sheet manifest ─────────────────────────────────────────────────────
# row / col 都从 0 开始数

WALK = {
    "down":       [(4, c) for c in range(4)],
    "up":         [(5, c) for c in range(4)],
    "right":      [(6, c) for c in range(8)],
    "left":       [(7, c) for c in range(8)],

    "down_left":  [(8, c) for c in range(6)],
    "down_right": [(9, c) for c in range(6)],
    "up_right":   [(10, c) for c in range(6)],
    "up_left":    [(11, c) for c in range(6)],
}


ACTIONS = {
    # REST
    "rest_1": [(0, c) for c in range(6)],
    "rest_2": [(1, c) for c in range(8)],
    "rest_3": [(2, c) for c in range(6)],
    "rest_4": [(3, c) for c in range(10)],

    # SLEEP
    "sleep_1_l": [(12, c) for c in range(2)],
    "sleep_1_r": [(13, c) for c in range(2)],
    "sleep_2_l": [(14, c) for c in range(2)],
    "sleep_2_r": [(15, c) for c in range(2)],
    "sleep_3_l": [(16, c) for c in range(2)],
    "sleep_3_r": [(17, c) for c in range(2)],
    "sleep_4_l": [(18, c) for c in range(2)],
    "sleep_4_r": [(19, c) for c in range(2)],

    # EAT，也可以伪装成 purr / 打呼噜 / 踩奶
    "eat_down":       [(20, c) for c in range(8)],
    "eat_up":         [(21, c) for c in range(8)],
    "eat_left":       [(22, c) for c in range(8)],
    "eat_right":      [(23, c) for c in range(8)],
    "eat_down_right": [(24, c) for c in range(8)],
    "eat_down_left":  [(25, c) for c in range(8)],
    "eat_up_right":   [(26, c) for c in range(8)],
    "eat_up_left":    [(27, c) for c in range(8)],

    # MEOW
    "meow_sit":   [(28, c) for c in range(3)],
    "meow_stand": [(29, c) for c in range(3)],
    "meow_sit_2": [(30, c) for c in range(3)],
    "meow_lie":   [(31, c) for c in range(3)],

    # YAWN
    "yawn_sit":   [(32, c) for c in range(8)],
    "yawn_stand": [(33, c) for c in range(8)],
    "yawn_sit_2": [(34, c) for c in range(8)],
    "yawn_lie":   [(35, c) for c in range(8)],

    # WASH
    "wash_sit":   [(36, c) for c in range(9)],
    "wash_stand": [(37, c) for c in range(9)],
    "wash_lie":   [(38, c) for c in range(7)],

    # SCRATCH / ITCH
    "scratch_l": [(39, c) for c in range(11)],
    "scratch_r": [(40, c) for c in range(11)],

    # HISS
    "hiss_l": [(41, c) for c in range(2)],
    "hiss_r": [(42, c) for c in range(2)],

    # 过渡帧
    "attack_ready": [(43, 0)],

    # PAW ATTACK
    "paw_attack_down":       [(44, c) for c in range(9)],
    "paw_attack_up":         [(45, c) for c in range(5)],
    "paw_attack_left":       [(46, c) for c in range(7)],
    "paw_attack_right":      [(47, c) for c in range(7)],
    "paw_attack_down_right": [(48, c) for c in range(9)],
    "paw_attack_down_left":  [(49, c) for c in range(9)],
    "paw_attack_up_right":   [(50, c) for c in range(5)],
    "paw_attack_up_left":    [(51, c) for c in range(5)],

    # ON HIND LEGS
    "on_hind_legs": [(52, c) for c in range(4)],

    # 拎起过渡（on_hind_legs 前 3 帧站立）+ 静态悬空用 attack_ready
    "lift_rise": [(52, c) for c in range(3)],
}


ATTACK_KEYS = [
    key for key in ACTIONS
    if key == "attack_ready" or key.startswith("paw_attack")
]


# ── Behavior script ───────────────────────────────────────────────────────────
@dataclass
class Behavior:
    name: str

    # "walk" or "action"
    kind: str

    # walk direction key or action key
    key: str

    # animation speed
    frame_interval_ms: int

    # movement
    move_mode: str = "still"  # still / direction / target / away_from
    speed: float = 0.0
    target: Optional[Tuple[float, float]] = None
    move_angle: Optional[float] = None  # direction 模式任意角度移动（弧度）；None 则退化到 key 的 8 方向

    # duration / repeat
    duration_ms: Optional[int] = None
    repeat: Optional[int] = None

    # after finishing
    next_name: str = "auto"

    # can user touch interrupt this behavior?
    interruptible: bool = True


# ── Sprite helpers ────────────────────────────────────────────────────────────
def extract_frame(sheet: Image.Image, row: int, col: int) -> pygame.Surface:
    x0 = col * SLOT
    y0 = row * SLOT

    cell = sheet.crop((x0, y0, x0 + SLOT, y0 + SLOT)).convert("RGBA")
    cell = cell.resize((SLOT * SCALE, SLOT * SCALE), Image.NEAREST)

    return pygame.image.frombytes(
        cell.tobytes(),
        cell.size,
        "RGBA"
    ).convert_alpha()


def load_all(sheet: Image.Image, manifest: dict) -> dict:
    result = {}

    for name, coords in manifest.items():
        result[name] = [
            extract_frame(sheet, row, col)
            for row, col in coords
        ]

    return result


def extract_frame_with_scale(sheet: Image.Image, row: int, col: int, scale: int) -> pygame.Surface:
    x0 = col * SLOT
    y0 = row * SLOT

    cell = sheet.crop((x0, y0, x0 + SLOT, y0 + SLOT)).convert("RGBA")
    cell = cell.resize((SLOT * scale, SLOT * scale), Image.NEAREST)

    return pygame.image.frombytes(
        cell.tobytes(),
        cell.size,
        "RGBA"
    ).convert_alpha()


def load_yarn_strip(sheet: Image.Image) -> list:
    """
    yarn_ball_32_r4.png is an 8-frame horizontal strip.
    Ball render size is controlled by YARN_DRAW_SCALE.
    If you want the ball only slightly smaller/larger, change YARN_DRAW_SCALE.
    If you want different pixel-art detail, change YARN_SRC_RADIUS and regenerate the PNG.
    """
    frames = []
    cols = sheet.width // SLOT

    for col in range(cols):
        frames.append(extract_frame_with_scale(sheet, 0, col, YARN_DRAW_SCALE))

    return frames

# ── Direction helpers ─────────────────────────────────────────────────────────
def direction_from_vector(dx: float, dy: float) -> str:
    """
    屏幕坐标：x 向右，y 向下。
    返回 WALK 的方向 key。
    """
    if abs(dx) < 1e-6 and abs(dy) < 1e-6:
        return random.choice(list(WALK.keys()))

    angle = math.degrees(math.atan2(dy, dx))

    if -22.5 <= angle < 22.5:
        return "right"
    elif 22.5 <= angle < 67.5:
        return "down_right"
    elif 67.5 <= angle < 112.5:
        return "down"
    elif 112.5 <= angle < 157.5:
        return "down_left"
    elif angle >= 157.5 or angle < -157.5:
        return "left"
    elif -157.5 <= angle < -112.5:
        return "up_left"
    elif -112.5 <= angle < -67.5:
        return "up"
    else:
        return "up_right"


def opposite_direction(direction: str) -> str:
    table = {
        "right": "left",
        "left": "right",
        "up": "down",
        "down": "up",
        "down_left": "up_right",
        "down_right": "up_left",
        "up_left": "down_right",
        "up_right": "down_left",
    }
    return table.get(direction, random.choice(list(WALK.keys())))


def eat_key_from_direction(direction: str) -> str:
    table = {
        "down": "eat_down",
        "up": "eat_up",
        "left": "eat_left",
        "right": "eat_right",
        "down_left": "eat_down_left",
        "down_right": "eat_down_right",
        "up_left": "eat_up_left",
        "up_right": "eat_up_right",
    }
    return table.get(direction, "eat_down")


def paw_key_from_direction(direction: str) -> str:
    table = {
        "down": "paw_attack_down",
        "up": "paw_attack_up",
        "left": "paw_attack_left",
        "right": "paw_attack_right",
        "down_left": "paw_attack_down_left",
        "down_right": "paw_attack_down_right",
        "up_left": "paw_attack_up_left",
        "up_right": "paw_attack_up_right",
    }
    return table.get(direction, "paw_attack_down")


# ── Cat state machine ─────────────────────────────────────────────────────────
class Cat:
    def __init__(self, walk_frames: dict, action_frames: dict):
        self.walk_frames = walk_frames
        self.action_frames = action_frames

        self.x = random.randint(0, WIN_W - CAT_SIZE)
        self.y = random.randint(0, WIN_H - CAT_SIZE)

        self.direction = random.choice(list(self.walk_frames.keys()))

        self.behavior: Optional[Behavior] = None

        self.fi = 0
        self.last_frame_time = 0
        self.behavior_start_time = 0
        self.loop_count = 0

        self.last_auto_change = 0
        self.next_auto_change_after = random.randint(2500, 6000)

        self.touch_times = []
        self.sleep_key_memory = "sleep_3_l"

        # ── §0 地基：动机 / 特质 / 关系 ──
        self.motives = {"fun": 0.6, "energy": 0.75, "social": 0.5, "patience": 1.0}
        self.traits = {
            "lazy": random.uniform(0.6, 1.0),       # 低精力：懒
            "energetic": random.uniform(0.0, 0.25), # 低精力：不旺盛
            "skittish": random.uniform(0.2, 0.5),
            "affectionate": random.uniform(0.4, 0.7),
            "curious": random.uniform(0.2, 0.5),
        }
        self.relationship = 0.3
        self.last_motives_time = 0
        self.toy = None  # 由 main 注入，用于自主玩球
        self.sound = None  # 由 main 注入，用于发声
        # §4 hiding / §5 中断恢复 / §8 情境记忆
        self.hiding = False
        self.hide_until = 0
        self.pending_resume = None
        self.bad_places = []   # [(x, y, expire_ms), ...]
        self.good_places = []
        self.lifted = False    # 被拎起悬空
        self.lift_phase = None  # rising（过渡）/ holding（静态）

        self.start_slow_patrol(pygame.time.get_ticks())

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x), int(self.y), CAT_SIZE, CAT_SIZE)

    @property
    def center(self) -> Tuple[float, float]:
        return self.x + CAT_SIZE / 2, self.y + CAT_SIZE / 2

    @property
    def frame(self) -> pygame.Surface:
        if self.behavior.kind == "walk":
            seq = self.walk_frames[self.behavior.key]
        else:
            seq = self.action_frames[self.behavior.key]

        return seq[self.fi % len(seq)]

    def set_behavior(self, behavior: Behavior, now: int):
        self.behavior = behavior

        if behavior.kind == "walk":
            self.direction = behavior.key

        self.fi = 0
        self.loop_count = 0
        self.last_frame_time = now
        self.behavior_start_time = now

    def update(self, now: int):
        if self.hiding:
            if now >= self.hide_until:
                self._come_back(now)
            return
        if self.lifted:
            self._update_motives(now)
            self._update_animation(now)
            # 过渡动画播完 → 切静态悬空
            if self.lift_phase == "rising" and self.loop_count >= 1:
                self.lift_phase = "holding"
                self.set_behavior(Behavior(
                    name="lifted", kind="action", key="attack_ready",
                    frame_interval_ms=9999, move_mode="still",
                    duration_ms=999999, interruptible=False), now)
            return
        self._update_motives(now)
        self._update_animation(now)
        self._update_movement()
        self._check_finish(now)

    # ── Motives (§0) ───────────────────────────────────────────────────────────
    def _update_motives(self, now: int):
        # 始终先 clamp + 清理（第一次 update 和外部/load 越界也兜住）
        for k in ("fun", "energy", "social", "patience"):
            self.motives[k] = max(0.0, min(1.0, self.motives[k]))
        self.bad_places = [p for p in self.bad_places if now < p[2]]
        self.good_places = [p for p in self.good_places if now < p[2]]
        if self.last_motives_time == 0:
            self.last_motives_time = now
            return
        dt = max(0.0, min((now - self.last_motives_time) / 1000.0, 0.05))
        self.last_motives_time = now
        if dt <= 0:
            return

        m = self.motives
        t = self.traits
        name = self.behavior.name if self.behavior else ""
        dm = dt / 60.0  # 速率单位"每分钟"，折算到 dt 秒

        # traits 乘子
        e_dec = 1.0 + 0.5 * t["energetic"] - 0.4 * t["lazy"]      # 精力旺盛能耗快，懒者慢
        f_dec = 1.0 + 0.5 * t["energetic"] + 0.3 * t["curious"]   # 好动好奇易无聊
        s_dec = 1.0 - 0.5 * t["affectionate"]                     # 黏人者不易孤独

        # 默认缓变（每分钟）
        m["patience"] += 0.15 * dm                                 # ~7 分钟回满
        m["fun"]      -= 0.05 * f_dec * dm                         # ~20 分钟无聊
        m["social"]   -= 0.02 * s_dec * dm                         # ~50 分钟孤独
        m["energy"]   -= 0.02 * e_dec * dm                         # 基础代谢
        # 移动消耗：速度越快 energy 掉越多
        if self.behavior.kind == "walk" and self.behavior.speed > 0:
            m["energy"] -= self.behavior.speed * 0.06 * dm

        # 按当前行为叠加
        if name in ("deep_sleep", "light_sleep", "sleep_purr_fast"):
            m["energy"]   += 0.20 * dm + 0.10 * e_dec * dm         # 睡觉回精力，~5 分钟回满
            m["patience"] += 0.02 * dm
        elif name == "bat_yarn":
            m["fun"]    += 0.30 * dm                               # 玩球回 fun，~3 分钟回满
            m["energy"] -= 0.04 * dm
        elif name == "purr_touched":
            m["social"] += 0.12 * dm
            self.relationship = min(1.0, self.relationship + 0.04 * dm)
        elif name == "fast_run":
            m["fun"]     += 0.03 * dm                              # energy 已由速度消耗覆盖
        elif name == "annoyed_hiss":
            self.relationship = max(0.0, self.relationship - 0.05 * dm)

        # clamp 0~1
        for k in ("fun", "energy", "social", "patience"):
            m[k] = max(0.0, min(1.0, m[k]))

        # §9 偶发发声：低 fun 饥饿叫、低 fun+social 不满
        if random.random() < 0.002:
            if m["fun"] < 0.15:
                self._snd("hungry", 8.0)
            elif m["fun"] < 0.25 and m["social"] < 0.25:
                self._snd("unhappy", 8.0)

    # ── Helpers (§4/§6/§8/§9) ─────────────────────────────────────────────────
    def _snd(self, name, cooldown=1.5):
        if self.sound is not None:
            self.sound.play(name, cooldown)

    def _day_phase(self):
        h = time.localtime().tm_hour
        if 5 <= h < 8:   return "dawn"
        if 8 <= h < 17:  return "day"
        if 17 <= h < 20: return "dusk"
        return "night"

    def _go_hiding(self, now):
        self.hiding = True
        self.hide_until = now + random.randint(10000, 40000)
        self._snd("unhappy", 3.0)

    def _come_back(self, now):
        edge = random.choice(["top", "bottom", "left", "right"])
        if edge == "top":       self.x, self.y = random.randint(0, WIN_W - CAT_SIZE), 0
        elif edge == "bottom":  self.x, self.y = random.randint(0, WIN_W - CAT_SIZE), WIN_H - CAT_SIZE
        elif edge == "left":    self.x, self.y = 0, random.randint(0, WIN_H - CAT_SIZE)
        else:                   self.x, self.y = WIN_W - CAT_SIZE, random.randint(0, WIN_H - CAT_SIZE)
        self.hiding = False
        self.motives["social"] *= 0.7   # 冷淡期
        self.motives["patience"] = max(self.motives["patience"], 0.5)
        self.start_slow_patrol(now)

    def _resume_named(self, name, now):
        if name in ("slow_patrol", "walk_change_direction"):
            self.start_slow_patrol(now)
        elif name == "fast_run":
            self.start_fast_run(now)
        elif name == "deep_sleep":
            self.start_deep_sleep(now)
        else:
            self.start_slow_patrol(now)

    def lift(self, now):
        # 被拎起：先播 on_hind_legs 前 3 帧站立过渡，再切 attack_ready 静态悬空
        self.lifted = True
        self.lift_phase = "rising"
        self.set_behavior(Behavior(
            name="lift_rise", kind="action", key="lift_rise",
            frame_interval_ms=120, move_mode="still",
            repeat=1, interruptible=False), now)

    def drop(self, now):
        # 松手放下：落回窗口内，恢复自主行为
        self.lifted = False
        self.lift_phase = None
        self.x = max(0.0, min(self.x, WIN_W - CAT_SIZE))
        self.y = max(0.0, min(self.y, WIN_H - CAT_SIZE))
        self.start_slow_patrol(now)

    # ── Animation ─────────────────────────────────────────────────────────────
    def _current_seq_len(self) -> int:
        if self.behavior.kind == "walk":
            return len(self.walk_frames[self.behavior.key])
        return len(self.action_frames[self.behavior.key])

    def _update_animation(self, now: int):
        if now - self.last_frame_time < self.behavior.frame_interval_ms:
            return

        seq_len = self._current_seq_len()
        old_fi = self.fi

        self.fi = (self.fi + 1) % seq_len
        self.last_frame_time = now

        if self.fi == 0 and old_fi != 0:
            self.loop_count += 1

        # 单帧动画也要正常计数
        if seq_len == 1:
            self.loop_count += 1

    # ── Movement ──────────────────────────────────────────────────────────────
    def _direction_vector(self, direction: str) -> Tuple[float, float]:
        diag = 0.7071

        table = {
            "right": (1, 0),
            "left": (-1, 0),
            "down": (0, 1),
            "up": (0, -1),
            "down_left": (-diag, diag),
            "down_right": (diag, diag),
            "up_left": (-diag, -diag),
            "up_right": (diag, -diag),
        }

        return table.get(direction, (0, 0))

    def _update_movement(self):
        b = self.behavior

        if b.move_mode == "still" or b.speed <= 0:
            return

        if b.move_mode == "direction":
            if b.move_angle is not None:
                vx = math.cos(b.move_angle)
                vy = math.sin(b.move_angle)
            else:
                vx, vy = self._direction_vector(b.key)

        elif b.move_mode == "target" and b.target is not None:
            cx, cy = self.center
            tx, ty = b.target
            dx = tx - cx
            dy = ty - cy
            dist = math.hypot(dx, dy)

            if dist < max(8, b.speed + 2):
                return

            vx = dx / dist
            vy = dy / dist

            new_dir = direction_from_vector(dx, dy)
            if new_dir != self.behavior.key:
                self.behavior.key = new_dir
                self.direction = new_dir
                self.fi = 0

        elif b.move_mode == "away_from" and b.target is not None:
            cx, cy = self.center
            tx, ty = b.target
            dx = cx - tx
            dy = cy - ty
            dist = math.hypot(dx, dy)

            if dist < 1:
                dx = random.uniform(-1, 1)
                dy = random.uniform(-1, 1)
                dist = math.hypot(dx, dy)

            vx = dx / dist
            vy = dy / dist

            new_dir = direction_from_vector(vx, vy)
            if new_dir != self.behavior.key:
                self.behavior.key = new_dir
                self.direction = new_dir
                self.fi = 0

        else:
            return

        self.x += vx * b.speed
        self.y += vy * b.speed

        self._clamp_and_bounce()

    def _clamp_and_bounce(self):
        bounced = False

        if self.x < 0:
            self.x = 0
            bounced = True
        elif self.x + CAT_SIZE > WIN_W:
            self.x = WIN_W - CAT_SIZE
            bounced = True

        if self.y < 0:
            self.y = 0
            bounced = True
        elif self.y + CAT_SIZE > WIN_H:
            self.y = WIN_H - CAT_SIZE
            bounced = True

        if bounced and self.behavior.kind == "walk":
            # §4 烦躁爆表且关系差 → 跑出屏幕躲起来
            if self.motives["patience"] < 0.1 and self.relationship < 0.2 and not self.hiding:
                self._go_hiding(pygame.time.get_ticks())
                return
            if self.behavior.move_angle is not None:
                self.behavior.move_angle = (self.behavior.move_angle + math.pi) % (2 * math.pi)
                new_dir = direction_from_vector(math.cos(self.behavior.move_angle), math.sin(self.behavior.move_angle))
                self.behavior.key = new_dir
                self.direction = new_dir
            else:
                self.direction = opposite_direction(self.behavior.key)
                self.behavior.key = self.direction
            self.fi = 0

        # §12 边缘蹭脸标记地盘
        if not bounced and self.behavior.kind == "walk":
            near = (self.x < 16 or self.x > WIN_W - CAT_SIZE - 16 or
                    self.y < 16 or self.y > WIN_H - CAT_SIZE - 16)
            if near and random.random() < 0.002:
                self.relationship = min(1.0, self.relationship + 0.01)
                self.start_action(
                    key=random.choice(["wash_sit", "wash_stand"]),
                    now=pygame.time.get_ticks(), name="mark_edge",
                    frame_interval_ms=150, repeat=3,
                )

    # ── Finish logic ──────────────────────────────────────────────────────────
    def _check_finish(self, now: int):
        b = self.behavior

        duration_done = (
            b.duration_ms is not None
            and now - self.behavior_start_time >= b.duration_ms
        )

        repeat_done = (
            b.repeat is not None
            and self.loop_count >= b.repeat
        )

        target_done = False
        if b.move_mode == "target" and b.target is not None:
            cx, cy = self.center
            tx, ty = b.target
            target_done = math.hypot(tx - cx, ty - cy) < 14

        finished = duration_done or repeat_done or target_done

        if not finished:
            if b.kind == "walk":
                self._maybe_auto_behavior(now)
            return

        self._finish_behavior(now)

    def _finish_behavior(self, now: int):
        name = self.behavior.name

        if name == "deep_sleep":
            self.wake_up_sequence(now)

        elif name == "light_sleep":
            # 浅睡结束：转深睡或醒
            if random.random() < 0.5:
                self.start_deep_sleep(now)
            else:
                self.wake_up_sequence(now)

        elif name == "sleep_purr_fast":
            self.resume_deep_sleep(now)

        elif name == "purr_touched":
            self.after_purr(now)

        elif name == "run_to_target":
            self.arrive_at_target(now)

        elif name == "annoyed_hiss":
            self.run_away_from_last_touch(now)

        elif name == "run_away":
            self.start_slow_patrol(now)

        elif name.startswith("attack"):
            self.start_action(
                key=random.choice(["wash_sit", "wash_stand"]),
                now=now,
                name="wash_after_attack",
                frame_interval_ms=150,
                repeat=5,
            )

        elif name in ("wake_yawn", "woken_up", "sleepy_reply"):
            # §11 醒来后理毛
            if random.random() < 0.5:
                self.start_action(
                    key=random.choice(["wash_sit", "wash_stand"]),
                    now=now, name="wake_wash",
                    frame_interval_ms=150, repeat=5,
                )
            else:
                self.start_slow_patrol(now)
        else:
            # §5 中断恢复：有几率回去继续被打断的事
            if self.pending_resume and random.random() < 0.35:
                rname = self.pending_resume
                self.pending_resume = None
                self._resume_named(rname, now)
            else:
                self.pending_resume = None
                self.start_slow_patrol(now)

    def _maybe_auto_behavior(self, now: int):
        # toy 控制的行为不被自主切换打断
        if self.behavior.name in ("run_to_yarn", "bat_yarn"):
            return
        if now - self.last_auto_change < self.next_auto_change_after:
            return

        self.last_auto_change = now
        self.next_auto_change_after = random.randint(2500, 7000)
        self.choose_behavior_by_utility(now)

    def choose_behavior_by_utility(self, now: int):
        """§1 效用驱动：对候选行为算分，选最高（带 ±10% 扰动）。"""
        m = self.motives
        t = self.traits
        jitter = lambda: random.uniform(-0.1, 0.1)

        candidates = []

        # deep_sleep：energy 越低越想睡（懒猫基础分高）
        s = 0.25 + (1.0 - m["energy"]) * 1.3 * (1.0 + 0.5 * t["lazy"]) * (1.0 - 0.4 * t["energetic"])
        candidates.append(("deep_sleep", s + jitter()))

        # play_yarn：fun 越低越想玩（需 toy 在场且未激活）
        if self.toy is not None and not self.toy.active:
            s = (1.0 - m["fun"]) * 1.6 * (1.0 + 0.4 * t["curious"] + 0.3 * t["energetic"]) * (1.0 - 0.6 * t["lazy"])
            candidates.append(("play_yarn", s + jitter()))

        # fast_run：精力旺盛想跑（低精力猫少跑）
        s = m["energy"] * m["fun"] * 0.4 * (1.0 + 0.6 * t["energetic"]) * (1.0 - 0.5 * t["lazy"])
        candidates.append(("fast_run", s + jitter()))

        # wash：放松理毛（懒猫爱舔毛）
        s = 0.45 + 0.35 * m["patience"] * (0.5 + m["energy"] * 0.5)
        candidates.append(("wash", s + jitter()))

        # meow_idle：social 低想讨关注
        s = 0.25 + (1.0 - m["social"]) * 0.6
        candidates.append(("meow_idle", s + jitter()))

        # slow_patrol：基础闲逛（低精力少逛）
        s = 0.3 + m["energy"] * 0.15
        candidates.append(("slow_patrol", s + jitter()))

        # §7 idle 微动作：偶发 scratch/yawn
        s = 0.2 + 0.3 * (0.5 + m["energy"] * 0.5)
        candidates.append(("idle_micro", s + jitter()))

        # §6 作息节律修正
        phase = self._day_phase()
        def _pm(n):
            if phase == "night":
                if n == "deep_sleep": return 1.5
                if n in ("play_yarn", "fast_run"): return 0.4
                return 0.7
            if phase in ("dawn", "dusk"):
                if n in ("play_yarn", "fast_run", "slow_patrol"): return 1.4
                return 1.0
            return 1.0
        candidates = [(n, sc * _pm(n)) for n, sc in candidates]

        best = max(candidates, key=lambda c: c[1])[0]

        if best == "deep_sleep":
            self.start_deep_sleep(now)
        elif best == "play_yarn":
            self.toy.start(now)
        elif best == "fast_run":
            self.start_fast_run(now)
        elif best == "wash":
            self.start_action(
                key=random.choice(["wash_sit", "wash_stand", "wash_lie"]),
                now=now, name="random_wash",
                frame_interval_ms=random.randint(130, 180), repeat=5,
            )
        elif best == "meow_idle":
            self._snd("ask_pet", 4.0)
            self.start_action(
                key=random.choice(["meow_sit", "meow_stand", "meow_lie"]),
                now=now, name="random_meow",
                frame_interval_ms=random.randint(120, 170), repeat=4,
            )
        elif best == "idle_micro":
            self.start_action(
                key=random.choice(["scratch_l", "scratch_r", "yawn_sit", "yawn_stand"]),
                now=now, name="idle_micro",
                frame_interval_ms=random.randint(130, 180), repeat=2,
            )
        else:
            self.start_slow_patrol(now)

    # ── High level behaviors ─────────────────────────────────────────────────
    def start_slow_patrol(self, now: int):
        # §12 偏好高处（窗口顶部）：40% 选上半角度
        if random.random() < 0.4:
            angle = random.uniform(-math.pi, 0)
        else:
            angle = random.uniform(0, 2 * math.pi)
        # §8 避开不愉快地点
        for bx, by, _ in self.bad_places:
            dx, dy = bx - self.x, by - self.y
            if math.hypot(dx, dy) < 120:
                bad_angle = math.atan2(dy, dx)
                if abs((angle - bad_angle + math.pi) % (2 * math.pi) - math.pi) < math.pi / 2:
                    angle = (angle + math.pi) % (2 * math.pi)
                    break
        direction = direction_from_vector(math.cos(angle), math.sin(angle))

        self.set_behavior(
            Behavior(
                name="slow_patrol",
                kind="walk",
                key=direction,
                frame_interval_ms=random.randint(180, 260),
                move_mode="direction",
                speed=random.uniform(0.3, 0.7),
                move_angle=angle,
                duration_ms=random.randint(3000, 7000),
                interruptible=True,
            ),
            now,
        )

    def start_fast_run(self, now: int):
        angle = random.uniform(0, 2 * math.pi)
        direction = direction_from_vector(math.cos(angle), math.sin(angle))

        self.set_behavior(
            Behavior(
                name="fast_run",
                kind="walk",
                key=direction,
                frame_interval_ms=random.randint(70, 100),
                move_mode="direction",
                speed=random.uniform(1.0, 2.0),
                move_angle=angle,
                duration_ms=random.randint(1500, 3500),
                interruptible=True,
            ),
            now,
        )

    def change_walk_direction(self, now: int):
        # 选一个与当前移动方向夹角较大的新角度，避免原地来回抖
        cur_angle = self.behavior.move_angle if (self.behavior and self.behavior.move_angle is not None) else 0.0
        angle = random.uniform(0, 2 * math.pi)
        diff = abs((angle - cur_angle + math.pi) % (2 * math.pi) - math.pi)
        if diff < math.pi / 2:
            angle = (angle + math.pi) % (2 * math.pi)
        direction = direction_from_vector(math.cos(angle), math.sin(angle))

        self.set_behavior(
            Behavior(
                name="walk_change_direction",
                kind="walk",
                key=direction,
                frame_interval_ms=random.randint(120, 200),
                move_mode="direction",
                speed=random.uniform(0.6, 1.2),
                move_angle=angle,
                duration_ms=random.randint(2500, 5500),
                interruptible=True,
            ),
            now,
        )

    def run_to(self, target: Tuple[float, float], now: int):
        cx, cy = self.center
        tx, ty = target
        direction = direction_from_vector(tx - cx, ty - cy)

        self.set_behavior(
            Behavior(
                name="run_to_target",
                kind="walk",
                key=direction,
                frame_interval_ms=random.randint(70, 95),
                move_mode="target",
                speed=random.uniform(1.5, 2.5),
                target=target,
                duration_ms=8000,
                interruptible=True,
            ),
            now,
        )

    def arrive_at_target(self, now: int):
        roll = random.random()

        if roll < 0.45:
            self.start_action(
                key="meow_stand",
                now=now,
                name="arrive_meow",
                frame_interval_ms=130,
                repeat=3,
            )
        elif roll < 0.75:
            self.start_action(
                key="on_hind_legs",
                now=now,
                name="arrive_look",
                frame_interval_ms=140,
                repeat=3,
            )
        else:
            self.start_action(
                key=random.choice(["wash_sit", "wash_stand"]),
                now=now,
                name="arrive_wash",
                frame_interval_ms=150,
                repeat=5,
            )

    def start_deep_sleep(self, now: int):
        self.sleep_key_memory = random.choice([
            "sleep_1_l", "sleep_1_r",
            "sleep_2_l", "sleep_2_r",
            "sleep_3_l", "sleep_3_r",
            "sleep_4_l", "sleep_4_r",
        ])
        deep = random.random() < 0.6   # 60% 深睡，40% 浅睡
        self.set_behavior(
            Behavior(
                name="deep_sleep" if deep else "light_sleep",
                kind="action",
                key=self.sleep_key_memory,
                frame_interval_ms=1500 if deep else 1000,   # 深睡 1.5s/帧、浅睡 1s/帧
                move_mode="still",
                duration_ms=60000 if deep else random.randint(10000, 20000),
                interruptible=True,
            ),
            now,
        )

    def resume_deep_sleep(self, now: int):
        self.set_behavior(
            Behavior(
                name="deep_sleep",
                kind="action",
                key=self.sleep_key_memory,
                frame_interval_ms=1500,
                move_mode="still",
                duration_ms=60000,
                interruptible=True,
            ),
            now,
        )

    def wake_up_sequence(self, now: int):
        self.start_action(
            key=random.choice(["yawn_lie", "yawn_sit", "yawn_stand"]),
            now=now,
            name="wake_yawn",
            frame_interval_ms=190,
            repeat=2,
        )

    def sleep_purr_fast(self, now: int):
        self.set_behavior(
            Behavior(
                name="sleep_purr_fast",
                kind="action",
                key=self.sleep_key_memory,
                frame_interval_ms=random.randint(300, 500),
                move_mode="still",
                duration_ms=5000,
                interruptible=True,
            ),
            now,
        )

    def purr_when_touched(self, now: int):
        self.good_places.append((self.x, self.y, pygame.time.get_ticks() + 120000))
        self._snd("purr", 2.0)
        key = eat_key_from_direction(self.direction)

        self.set_behavior(
            Behavior(
                name="purr_touched",
                kind="action",
                key=key,
                frame_interval_ms=random.randint(90, 140),
                move_mode="still",
                duration_ms=5000,
                interruptible=True,
            ),
            now,
        )

    def after_purr(self, now: int):
        roll = random.random()

        if roll < 0.35:
            self._snd("meow", 3.0)
            self.start_action(
                key=random.choice(["meow_sit", "meow_stand"]),
                now=now,
                name="happy_meow",
                frame_interval_ms=130,
                repeat=3,
            )
        elif roll < 0.65:
            self.start_action(
                key=random.choice(["wash_sit", "wash_stand"]),
                now=now,
                name="comfortable_wash",
                frame_interval_ms=150,
                repeat=5,
            )
        elif roll < 0.80:
            self.start_deep_sleep(now)
        else:
            self.start_slow_patrol(now)

    def start_action(
        self,
        key: str,
        now: int,
        name: str = "generic_action",
        frame_interval_ms: int = 140,
        repeat: Optional[int] = None,
        duration_ms: Optional[int] = None,
    ):
        if repeat is None and duration_ms is None:
            if key in ATTACK_KEYS:
                repeat = 3
            else:
                repeat = 5

        self.set_behavior(
            Behavior(
                name=name,
                kind="action",
                key=key,
                frame_interval_ms=frame_interval_ms,
                move_mode="still",
                repeat=repeat,
                duration_ms=duration_ms,
                interruptible=True,
            ),
            now,
        )

    def start_random_action(self, now: int):
        key = self.weighted_random_action_key()

        if key in ATTACK_KEYS:
            interval = random.randint(60, 90)
            repeat = 3
            name = "attack_random"
        elif key.startswith("sleep"):
            self.start_deep_sleep(now)
            return
        elif key.startswith("yawn"):
            interval = random.randint(160, 220)
            repeat = 2
            name = "random_yawn"
        elif key.startswith("wash"):
            interval = random.randint(130, 180)
            repeat = 5
            name = "random_wash"
        elif key.startswith("meow"):
            interval = random.randint(120, 170)
            repeat = 4
            name = "random_meow"
        elif key.startswith("hiss"):
            interval = random.randint(90, 130)
            repeat = 2
            name = "random_hiss"
        else:
            interval = random.randint(110, 170)
            repeat = 5
            name = "random_action"

        self.start_action(
            key=key,
            now=now,
            name=name,
            frame_interval_ms=interval,
            repeat=repeat,
        )

    def weighted_random_action_key(self) -> str:
        keys = list(self.action_frames.keys())
        weights = []

        for key in keys:
            weight = 1.0

            if key.startswith("rest"):
                weight = 1.0
            elif key.startswith("sleep"):
                weight = 0.8
            elif key.startswith("eat"):
                weight = 0.8
            elif key.startswith("meow"):
                weight = 1.0
            elif key.startswith("yawn"):
                weight = 0.9
            elif key.startswith("wash"):
                weight = 1.3
            elif key.startswith("scratch"):
                weight = 0.8
            elif key.startswith("hiss"):
                weight = 0.35
            elif key in ATTACK_KEYS:
                weight = 0.45
            elif key == "on_hind_legs":
                weight = 0.8

            weights.append(weight)

        return random.choices(keys, weights=weights, k=1)[0]

    def start_random_attack(self, now: int, target: Optional[Tuple[float, float]] = None):
        if target is not None:
            cx, cy = self.center
            tx, ty = target
            direction = direction_from_vector(tx - cx, ty - cy)
            key = paw_key_from_direction(direction)
        else:
            key = random.choice(ATTACK_KEYS)

        self.start_action(
            key=key,
            now=now,
            name="attack_mouse",
            frame_interval_ms=random.randint(60, 90),
            repeat=3,
        )

    def run_away_from_last_touch(self, now: int):
        if self.touch_times:
            target = getattr(self, "last_touch_pos", self.center)
        else:
            target = self.center

        cx, cy = self.center
        tx, ty = target
        away_dir = direction_from_vector(cx - tx, cy - ty)

        self.set_behavior(
            Behavior(
                name="run_away",
                kind="walk",
                key=away_dir,
                frame_interval_ms=random.randint(70, 95),
                move_mode="away_from",
                speed=random.uniform(1.5, 2.5),
                target=target,
                duration_ms=2200,
                interruptible=False,
            ),
            now,
        )

    # ── Input reactions ───────────────────────────────────────────────────────
    def handle_cat_touch(self, pos: Tuple[int, int], now: int):
        if self.hiding:
            return
        self.last_touch_pos = pos

        # §5 记下被打断的可恢复行为
        if (self.behavior and self.behavior.interruptible
                and self.behavior.name not in ("purr_touched", "annoyed_hiss", "run_away", "woken_up")):
            self.pending_resume = self.behavior.name

        # 每次摸扣耐心（skittish 扣得多）；睡着时不动 patience
        if self.behavior.name != "deep_sleep":
            self.motives["patience"] = max(0.0, self.motives["patience"] - 0.08 * (1.0 + 0.8 * self.traits["skittish"]))

        # §3 玩球中被打断：大概率不理继续玩，小概率转移注意
        if self.toy is not None and self.toy.active:
            if random.random() < 0.80:
                return
            self.toy.stop(now)

        # 睡觉时被摸：呼噜变快或被吵醒（不掉 patience，social 回升）
        if self.behavior.name == "deep_sleep":
            self.motives["social"] = min(1.0, self.motives["social"] + 0.03)
            if self.motives["patience"] < 0.3 or random.random() < 0.3:
                self._snd("trouble", 3.0)
                self.start_action(
                    key=random.choice(["yawn_lie", "meow_lie"]),
                    now=now, name="woken_up",
                    frame_interval_ms=170, repeat=2,
                )
            else:
                self.sleep_purr_fast(now)
            return

        # §2 效用三选一：accept / hiss / walk_away
        p = self.motives["patience"]
        s = self.motives["social"]
        r = self.relationship
        jitter = lambda: random.uniform(-0.1, 0.1)
        accept = (p * 0.5 + s * 0.3 + r * 0.4) * (1.0 + jitter())
        hiss   = (1.0 - p) * 1.2 * (1.0 + jitter())
        walk   = (1.0 - p) * (1.0 - r) * 1.2 * (1.0 + jitter())

        best = max([("accept", accept), ("hiss", hiss), ("walk", walk)], key=lambda c: c[1])[0]

        if best == "accept":
            self.purr_when_touched(now)
        elif best == "hiss":
            self.bad_places.append((self.x, self.y, pygame.time.get_ticks() + 60000))
            self._snd("hiss", 2.0)
            self.start_action(
                key=random.choice(["hiss_l", "hiss_r"]),
                now=now, name="annoyed_hiss",
                frame_interval_ms=100, repeat=3,
            )
        else:
            self._snd("unhappy", 3.0)
            self.run_away_from_last_touch(now)

    def handle_world_click(self, pos: Tuple[int, int], now: int):
        if self.hiding:
            return
        # 如果正在深睡，小猫可能假装没听见
        if self.behavior.name == "deep_sleep":
            roll = random.random()

            if roll < 0.70:
                self.sleep_purr_fast(now)
            else:
                self.start_action(
                    key="meow_lie",
                    now=now,
                    name="sleepy_reply",
                    frame_interval_ms=180,
                    repeat=2,
                )
            return

        # 有时候猫不想理人
        if random.random() < 0.15:
            self.start_action(
                key=random.choice(["wash_sit", "wash_stand", "meow_stand"]),
                now=now,
                name="ignore_click",
                frame_interval_ms=150,
                repeat=5,
            )
            return

        self.run_to(pos, now)

    # ── 状态持久化 (§0) ──
    def save_state(self, path: str):
        import json
        data = {
            "motives": self.motives,
            "traits": self.traits,
            "relationship": self.relationship,
        }
        try:
            with open(path, "w") as f:
                json.dump(data, f)
        except Exception:
            pass

    def load_state(self, path: str):
        import json
        try:
            with open(path) as f:
                data = json.load(f)
            self.motives = data.get("motives", self.motives)
            self.traits = data.get("traits", self.traits)
            self.relationship = data.get("relationship", self.relationship)
        except Exception:
            pass


# ── Paw contact helpers ────────────────────────────────────────────────────────
DIR_UNIT = {
    "right": (1.0, 0.0),
    "left": (-1.0, 0.0),
    "down": (0.0, 1.0),
    "up": (0.0, -1.0),
    "down_left": (-0.7071, 0.7071),
    "down_right": (0.7071, 0.7071),
    "up_left": (-0.7071, -0.7071),
    "up_right": (0.7071, -0.7071),
}


def pose_direction_from_key(key: str, fallback: str = "right") -> str:
    if key in WALK:
        return key
    if key.startswith("paw_attack_"):
        return key[len("paw_attack_"):]
    if key.startswith("eat_"):
        return key[len("eat_"):]
    if key.endswith("_l"):
        return "left"
    if key.endswith("_r"):
        return "right"
    return fallback



# 球心相对主动脚点的微调。单位是显示像素，不是源图像素。
# 如果某个方向仍有 1-2 像素偏差，优先只调这里。
YARN_CONTACT_NUDGE = {
    "right": (0, -2),
    "left": (0, -2),
    "down": (0, -2),
    "up": (0, 2),
    "down_right": (-2, -2),
    "down_left": (2, -2),
    "up_right": (-2, 2),
    "up_left": (2, 2),
}

# v4: 每个动作、每一帧都单独标脚点。
# 坐标单位是原始 32x32 sprite 像素；运行时再乘以 SCALE。
# 每帧 4 个点：只允许这些点参与球碰撞。
PAW_POINTS_BY_KEY_FRAME = {'down': [[[13, 23], [14, 23], [16, 27], [18, 26]], [[13, 26], [14, 26], [16, 26], [18, 25]],
          [[12, 26], [14, 27], [16, 23], [17, 23]], [[13, 26], [14, 26], [16, 26], [18, 25]]],
 'down_left': [[[13, 23], [14, 23], [18, 19], [22, 19]], [[12, 22], [14, 20], [17, 18], [22, 17]],
               [[13, 24], [14, 24], [18, 20], [22, 20]], [[10, 23], [14, 22], [16, 21], [21, 20]],
               [[9, 21], [14, 18], [18, 20], [20, 19]], [[10, 24], [14, 23], [16, 22], [21, 21]]],
 'down_right': [[[10, 21], [15, 22], [16, 23], [21, 24]], [[11, 19], [14, 20], [19, 19], [22, 21]],
                [[10, 20], [15, 21], [16, 22], [21, 23]], [[10, 20], [14, 20], [17, 24], [19, 23]],
                [[9, 17], [14, 18], [18, 21], [20, 22]], [[10, 19], [14, 19], [17, 23], [19, 22]]],
 'left': [[[10, 24], [13, 23], [20, 24], [21, 24]], [[8, 23], [12, 23], [17, 22], [22, 23]],
          [[4, 21], [12, 20], [17, 20], [25, 21]], [[8, 23], [12, 23], [17, 22], [22, 23]],
          [[10, 24], [14, 19], [18, 24], [22, 24]], [[7, 22], [12, 23], [17, 22], [22, 23]],
          [[5, 21], [14, 21], [17, 21], [25, 21]], [[7, 22], [12, 23], [17, 22], [22, 23]]],
 'paw_attack_down': [[[15, 26], [13, 26], [18, 25], [18, 25]], [[15, 26], [13, 26], [18, 25], [18, 25]],
                     [[15, 26], [13, 26], [18, 25], [18, 25]], [[15, 26], [13, 26], [18, 24], [20, 25]],
                     [[18, 27], [13, 26], [14, 26], [20, 27]], [[17, 28], [13, 26], [14, 26], [14, 26]],
                     [[14, 28], [12, 25], [17, 24], [17, 24]], [[15, 26], [13, 26], [18, 25], [18, 25]],
                     [[15, 26], [13, 26], [18, 25], [18, 25]]],
 'paw_attack_down_left': [[[10, 21], [15, 23], [16, 24], [20, 24]], [[10, 21], [15, 23], [16, 24], [20, 24]],
                          [[10, 21], [15, 23], [16, 24], [20, 24]], [[12, 24], [17, 21], [20, 24], [20, 24]],
                          [[13, 26], [10, 21], [16, 24], [20, 24]], [[10, 21], [15, 25], [16, 26], [20, 24]],
                          [[10, 21], [15, 22], [18, 26], [19, 26]], [[10, 21], [15, 23], [16, 24], [20, 24]],
                          [[10, 21], [15, 23], [16, 24], [20, 24]]],
 'paw_attack_down_right': [[[21, 21], [11, 24], [15, 24], [17, 21]], [[21, 21], [11, 24], [15, 24], [17, 21]],
                           [[21, 21], [11, 24], [15, 24], [17, 21]], [[19, 24], [11, 24], [16, 22], [21, 21]],
                           [[18, 26], [11, 24], [16, 25], [21, 21]], [[21, 21], [11, 24], [15, 26], [17, 22]],
                           [[21, 21], [12, 26], [14, 25], [17, 20]], [[21, 21], [11, 24], [15, 24], [17, 21]],
                           [[21, 21], [11, 24], [15, 24], [17, 21]]],
 'paw_attack_left': [[[7, 19], [10, 24], [13, 22], [20, 24]], [[6, 17], [10, 24], [12, 23], [20, 24]],
                     [[4, 17], [9, 24], [11, 24], [19, 23]], [[4, 17], [8, 23], [12, 23], [19, 23]],
                     [[4, 17], [9, 22], [12, 23], [19, 23]], [[4, 17], [9, 24], [11, 24], [19, 23]],
                     [[6, 17], [10, 24], [12, 23], [20, 24]]],
 'paw_attack_right': [[[24, 19], [10, 24], [12, 23], [19, 23]], [[25, 17], [10, 24], [12, 23], [19, 23]],
                      [[27, 17], [10, 24], [12, 23], [20, 24]], [[27, 17], [10, 24], [12, 23], [20, 23]],
                      [[27, 17], [10, 24], [12, 23], [20, 23]], [[27, 17], [10, 24], [12, 23], [20, 24]],
                      [[25, 17], [10, 24], [12, 23], [19, 23]]],
 'paw_attack_up': [[[10, 12], [21, 12], [13, 26], [18, 26]], [[10, 13], [21, 13], [13, 26], [18, 26]],
                   [[10, 13], [21, 13], [13, 26], [18, 26]], [[10, 13], [21, 13], [13, 26], [18, 26]],
                   [[10, 13], [21, 13], [13, 26], [18, 26]]],
 'paw_attack_up_left': [[[11, 13], [9, 10], [12, 22], [16, 26]], [[11, 13], [10, 10], [12, 22], [16, 26]],
                        [[11, 13], [10, 10], [12, 22], [16, 26]], [[11, 13], [10, 10], [12, 22], [16, 26]],
                        [[11, 13], [10, 10], [12, 22], [16, 26]]],
 'paw_attack_up_right': [[[21, 13], [22, 10], [11, 26], [13, 26]], [[21, 13], [21, 10], [11, 26], [13, 26]],
                         [[21, 13], [21, 10], [11, 26], [13, 26]], [[21, 13], [21, 10], [11, 26], [13, 26]],
                         [[21, 13], [21, 10], [11, 26], [13, 26]]],
 'right': [[[10, 24], [12, 23], [18, 23], [22, 24]], [[8, 23], [14, 22], [20, 23], [24, 22]],
           [[6, 21], [14, 20], [19, 20], [27, 21]], [[8, 23], [14, 22], [20, 23], [24, 22]],
           [[9, 24], [13, 24], [19, 23], [21, 24]], [[10, 23], [14, 22], [19, 23], [24, 22]],
           [[6, 21], [15, 21], [17, 21], [26, 21]], [[10, 23], [14, 22], [19, 23], [24, 22]]],
 'up': [[[10, 12], [21, 12], [13, 25], [17, 27]], [[10, 13], [21, 13], [13, 26], [18, 26]],
        [[10, 12], [21, 12], [13, 27], [17, 24]], [[10, 13], [21, 13], [13, 26], [18, 26]]],
 'up_left': [[[11, 21], [16, 24], [18, 25], [20, 24]], [[8, 18], [15, 20], [18, 24], [20, 21]],
             [[11, 22], [16, 25], [18, 26], [20, 25]], [[12, 21], [15, 24], [18, 22], [21, 25]],
             [[13, 21], [16, 22], [21, 22], [23, 24]], [[12, 22], [15, 25], [18, 23], [21, 26]]],
 'up_right': [[[11, 24], [14, 25], [16, 21], [20, 21]], [[12, 24], [13, 24], [17, 19], [22, 18]],
              [[11, 25], [14, 26], [16, 22], [20, 22]], [[10, 25], [13, 22], [16, 24], [19, 21]],
              [[8, 24], [11, 21], [16, 22], [18, 20]], [[10, 26], [13, 23], [16, 25], [19, 22]]]}

# v4: 拨球时使用的主动接触脚点。黄色 A 点用于把球贴到正在拨球的那只脚。
ACTIVE_PAW_BY_KEY_FRAME = {'down': [[17, 27], [15, 26], [13, 27], [15, 26]],
 'down_left': [[11, 21], [11, 22], [13, 24], [9, 22], [9, 21], [9, 23]],
 'down_right': [[22, 23], [23, 20], [22, 22], [21, 21], [20, 22], [21, 20]],
 'left': [[7, 19], [6, 21], [3, 20], [6, 21], [7, 19], [6, 21], [4, 20], [6, 21]],
 'paw_attack_down': [[15, 26], [15, 26], [15, 26], [15, 26], [18, 27], [17, 28], [14, 28], [15, 26], [15, 26]],
 'paw_attack_down_left': [[10, 21], [10, 21], [10, 21], [12, 24], [13, 26], [10, 21], [10, 21], [10, 21], [10, 21]],
 'paw_attack_down_right': [[21, 21], [21, 21], [21, 21], [19, 24], [18, 26], [21, 21], [21, 21], [21, 21], [21, 21]],
 'paw_attack_left': [[7, 19], [6, 17], [4, 17], [4, 17], [4, 17], [4, 17], [6, 17]],
 'paw_attack_right': [[24, 19], [25, 17], [27, 17], [27, 17], [27, 17], [27, 17], [25, 17]],
 'paw_attack_up': [[16, 12], [16, 12], [16, 12], [16, 12], [16, 12]],
 'paw_attack_up_left': [[11, 13], [11, 13], [11, 13], [11, 13], [11, 13]],
 'paw_attack_up_right': [[21, 13], [21, 13], [21, 13], [21, 13], [21, 13]],
 'right': [[24, 19], [25, 21], [28, 20], [25, 21], [24, 19], [25, 21], [27, 20], [25, 21]],
 'up': [[16, 12], [16, 11], [16, 11], [16, 11]],
 'up_left': [[10, 10], [9, 10], [9, 10], [10, 10], [9, 10], [9, 10]],
 'up_right': [[21, 10], [22, 10], [22, 10], [21, 10], [22, 10], [22, 10]]}


def _frame_index_for_key(cat, key: str, frame_idx: Optional[int] = None) -> int:
    if key in WALK:
        n = len(WALK[key])
    elif key in ACTIONS:
        n = len(ACTIONS[key])
    else:
        n = 1
    if frame_idx is None:
        frame_idx = getattr(cat, "fi", 0)
    return int(frame_idx) % max(1, n)


def get_paw_points_src_for_key(key: str, frame_idx: int):
    frames = PAW_POINTS_BY_KEY_FRAME.get(key)
    if frames:
        return frames[frame_idx % len(frames)]

    direction = pose_direction_from_key(key)
    frames = PAW_POINTS_BY_KEY_FRAME.get(direction)
    if frames:
        return frames[frame_idx % len(frames)]

    return [(16, 24), (12, 24), (20, 24), (16, 20)]


def get_active_paw_src_for_key(key: str, frame_idx: int):
    frames = ACTIVE_PAW_BY_KEY_FRAME.get(key)
    if frames:
        return frames[frame_idx % len(frames)]

    direction = pose_direction_from_key(key)
    ux, uy = DIR_UNIT.get(direction, (1.0, 0.0))
    paws = get_paw_points_src_for_key(key, frame_idx)
    return max(paws, key=lambda p: p[0] * ux + p[1] * uy)


def get_paw_points_world(cat, pose_key: Optional[str] = None, frame_idx: Optional[int] = None):
    key = pose_key or cat.behavior.key
    fi = _frame_index_for_key(cat, key, frame_idx)
    pts = get_paw_points_src_for_key(key, fi)
    return [(cat.x + px * SCALE, cat.y + py * SCALE) for px, py in pts]


def get_active_paw_world(cat, pose_key: Optional[str] = None, frame_idx: Optional[int] = None):
    key = pose_key or cat.behavior.key
    fi = _frame_index_for_key(cat, key, frame_idx)
    px, py = get_active_paw_src_for_key(key, fi)
    return cat.x + px * SCALE, cat.y + py * SCALE


def choose_contact_paw(cat, ball_center, pose_key: Optional[str] = None, frame_idx: Optional[int] = None):
    paws = get_paw_points_world(cat, pose_key=pose_key, frame_idx=frame_idx)
    bx, by = ball_center
    best = min(paws, key=lambda p: math.hypot(p[0] - bx, p[1] - by))
    return best, paws


# ── Yarn ball toy ─────────────────────────────────────────────────────────────
class YarnBall:
    """
    小线球，独立 object。

    可调大小：
    - YARN_DRAW_SCALE：只改显示缩放，不用重画 sprite
    - YARN_SRC_RADIUS：源 sprite 的半径；改这个要重新生成 yarn_ball_32_r4.png

    运动：
    - speed(t) = a * exp(-decay * t)   指数衰减
    - a 与猫的运动速度成正比 (cat_speed * KICK_SPEED_FACTOR)
    """
    CENTER_SRC_X = 16
    CENTER_SRC_Y = 16

    def __init__(self, frames: list):
        self.frames = frames
        self.x = WIN_W * 0.60
        self.y = WIN_H * 0.58

        self.fi = 0
        self.last_frame_time = 0
        self.frame_interval_ms = 85

        self.roll_dir = (1.0, 0.0)
        self.roll_t = 0.0
        self.roll_a = 0.0          # 初始速度 (px/s)
        self.roll_decay = ROLL_DECAY  # 指数衰减常数 (1/s)
        self.rolling = False
        self.last_update_time = 0

    @property
    def frame(self) -> pygame.Surface:
        return self.frames[self.fi % len(self.frames)]

    @property
    def radius_world(self) -> float:
        return YARN_SRC_RADIUS * YARN_DRAW_SCALE

    @property
    def center_offset_x(self) -> float:
        return self.CENTER_SRC_X * YARN_DRAW_SCALE

    @property
    def center_offset_y(self) -> float:
        return self.CENTER_SRC_Y * YARN_DRAW_SCALE

    @property
    def center(self) -> Tuple[float, float]:
        return self.x + self.center_offset_x, self.y + self.center_offset_y

    def set_center(self, center: Tuple[float, float]):
        cx, cy = center
        self.x = cx - self.center_offset_x
        self.y = cy - self.center_offset_y
        self._clamp_inside_window()

    @property
    def hit_rect(self) -> pygame.Rect:
        cx, cy = self.center
        r = int(self.radius_world + 5)
        return pygame.Rect(int(cx - r), int(cy - r), r * 2, r * 2)

    @property
    def depth_y(self) -> float:
        return self.center[1] + self.radius_world

    def _clamp_inside_window(self):
        r = self.radius_world
        self.x = min(max(self.x, -self.center_offset_x + r), WIN_W - self.center_offset_x - r)
        self.y = min(max(self.y, -self.center_offset_y + r), WIN_H - self.center_offset_y - r)

    def place_near_cat(self, cat: Cat):
        paws = get_paw_points_world(cat, pose_key=cat.direction)
        ux, uy = DIR_UNIT.get(cat.direction, (1.0, 0.0))
        front_paw = max(paws, key=lambda p: p[0] * ux + p[1] * uy)
        self.align_to_paw(front_paw, cat.direction)

    def align_to_paw(self, paw_point: Tuple[float, float], direction: str):
        ux, uy = DIR_UNIT.get(direction, (1.0, 0.0))
        nx, ny = YARN_CONTACT_NUDGE.get(direction, (0, 0))
        # 球心 = 脚点 + 攻击方向 * 半径 + 微调。
        cx = paw_point[0] + ux * (self.radius_world - 1) + nx
        cy = paw_point[1] + uy * (self.radius_world - 1) + ny
        self.set_center((cx, cy))

    def kick(self, direction: str, cat_speed: float = 8.0, decay: float = ROLL_DECAY):
        ux, uy = DIR_UNIT.get(direction, (1.0, 0.0))
        self.roll_dir = (ux, uy)
        self.roll_t = 0.0
        # 初始速度与猫的运动速度成正相关
        self.roll_a = cat_speed * KICK_SPEED_FACTOR
        self.roll_decay = decay
        self.rolling = True

    def kick_vec(self, ux: float, uy: float, cat_speed: float = 8.0, decay: float = ROLL_DECAY):
        # 任意角度版本：方向用真实单位向量，力度模型与 kick 一致
        n = math.hypot(ux, uy) or 1.0
        self.roll_dir = (ux / n, uy / n)
        self.roll_t = 0.0
        self.roll_a = cat_speed * KICK_SPEED_FACTOR
        self.roll_decay = decay
        self.rolling = True

    def current_speed(self) -> float:
        return self.roll_a * math.exp(-self.roll_decay * self.roll_t)

    def update(self, now: int):
        if self.last_update_time == 0:
            self.last_update_time = now
        dt = max(0.0, min((now - self.last_update_time) / 1000.0, 0.05))
        self.last_update_time = now

        animate = self.rolling and self.current_speed() > 15
        if animate and now - self.last_frame_time >= self.frame_interval_ms:
            self.fi = (self.fi + 1) % len(self.frames)
            self.last_frame_time = now

        if not self.rolling:
            return

        speed = self.current_speed()
        if speed <= 8.0:
            self.rolling = False
            return

        ux, uy = self.roll_dir
        self.x += ux * speed * dt
        self.y += uy * speed * dt
        self.roll_t += dt

        bounced = False
        cx, cy = self.center
        r = self.radius_world
        if cx - r < 0:
            cx = r
            ux = abs(ux)
            bounced = True
        elif cx + r > WIN_W:
            cx = WIN_W - r
            ux = -abs(ux)
            bounced = True

        if cy - r < 0:
            cy = r
            uy = abs(uy)
            bounced = True
        elif cy + r > WIN_H:
            cy = WIN_H - r
            uy = -abs(uy)
            bounced = True

        if bounced:
            current = self.current_speed()
            self.set_center((cx, cy))
            norm = math.hypot(ux, uy) or 1.0
            self.roll_dir = (ux / norm, uy / norm)
            self.roll_a = current * 0.55
            self.roll_t = 0.0
        else:
            self._clamp_inside_window()


class ToyPlayController:
    """
    run to yarn -> paw-only collision -> bat -> yarn rolls -> repeat
    """
    def __init__(self, cat: Cat, yarn: YarnBall):
        self.cat = cat
        self.yarn = yarn
        self.active = False
        self.state = "idle"
        self.remaining_bats = 0
        self.last_state_time = 0
        self._cat_run_speed = 2.0  # 记录猫跑向球时的速度
        # bat 击球信息
        self.bat_dir = (1.0, 0.0)      # 真实击球方向（单位向量，任意角度）
        self.contact_frame = 0
        self.kicked = False
        self.bat_repeats = 1           # 一次玩球挥拍次数

    def start(self, now: int, bats: Optional[int] = None):
        self.active = True
        self.remaining_bats = random.randint(3, 8) if bats is None else bats
        self.state = "running"
        self._run_to_yarn(now)

    def _compute_run_target(self):
        bx, by = self.yarn.center
        cx, cy = self.cat.center
        direction = direction_from_vector(bx - cx, by - cy)
        ux, uy = DIR_UNIT.get(direction, (1.0, 0.0))

        attack_key = paw_key_from_direction(direction)
        seq_len = len(ACTIONS.get(attack_key, [])) or 1
        contact_frame = min(seq_len // 2, seq_len - 1)
        px_src, py_src = get_active_paw_src_for_key(attack_key, contact_frame)

        nx, ny = YARN_CONTACT_NUDGE.get(direction, (0, 0))
        desired_paw_x = bx - ux * (self.yarn.radius_world - 1) - nx
        desired_paw_y = by - uy * (self.yarn.radius_world - 1) - ny

        target_center_x = desired_paw_x - px_src * SCALE + CAT_SIZE / 2
        target_center_y = desired_paw_y - py_src * SCALE + CAT_SIZE / 2
        target_center_x = min(max(target_center_x, CAT_SIZE / 2), WIN_W - CAT_SIZE / 2)
        target_center_y = min(max(target_center_y, CAT_SIZE / 2), WIN_H - CAT_SIZE / 2)
        return direction, (target_center_x, target_center_y)

    def _run_to_yarn(self, now: int):
        direction, target_center = self._compute_run_target()
        self._cat_run_speed = random.uniform(1.5, 2.5)
        self.cat.set_behavior(
            Behavior(
                name="run_to_yarn",
                kind="walk",
                key=direction,
                frame_interval_ms=random.randint(70, 95),
                move_mode="target",
                speed=self._cat_run_speed,
                target=target_center,
                duration_ms=8000,
                interruptible=True,
            ),
            now,
        )
        self.state = "running"
        self.last_state_time = now

    def _paw_ball_dist(self):
        _, paws = choose_contact_paw(self.cat, self.yarn.center)
        bx, by = self.yarn.center
        hit = self.yarn.radius_world + 10
        best = min(math.hypot(px - bx, py - by) for px, py in paws)
        return best, hit

    def _start_bat(self, now: int):
        bx, by = self.yarn.center
        cx, cy = self.cat.center
        dx, dy = bx - cx, by - cy
        dist = math.hypot(dx, dy) or 1.0
        self.bat_dir = (dx / dist, dy / dist)  # 真实方向，任意角度

        direction = direction_from_vector(dx, dy)
        key = paw_key_from_direction(direction)

        self.cat.direction = direction
        seq_len = len(ACTIONS.get(key, [])) or 1
        self.contact_frame = min(seq_len // 2, seq_len - 1)

        # 摆位一次：球贴到接触帧的击球脚
        paw = get_active_paw_world(self.cat, pose_key=key, frame_idx=self.contact_frame)
        self.yarn.align_to_paw(paw, direction)

        self.kicked = False
        self.bat_repeats = random.randint(1, 3)
        self.cat.start_action(
            key=key,
            now=now,
            name="bat_yarn",
            frame_interval_ms=random.randint(70, 95),
            repeat=self.bat_repeats,
        )
        self.state = "batting"
        self.last_state_time = now

    def _do_kick(self, now: int):
        # 在最后一遍的接触帧那一刻击球，前几遍空挥蓄势
        if self.kicked:
            return
        if self.cat.fi != self.contact_frame:
            return
        if self.cat.loop_count < self.bat_repeats - 1:
            return
        self.kicked = True

        # 力度随机，10% 玩疯了一发大的
        if random.random() < 0.10:
            cat_speed = random.uniform(8.0, 11.0)
        else:
            cat_speed = random.uniform(4.0, 7.0)

        ux, uy = self.bat_dir
        self.yarn.kick_vec(ux, uy, cat_speed=cat_speed)

    def _after_roll(self, now: int):
        # §3 fun 回升够了或次数用完，自然停
        if self.remaining_bats <= 0 or self.cat.motives["fun"] > 0.8:
            self._finish(now)
            return

        # §3 traits 调概率：curious/energetic 更爱追，lazy 更易失兴趣
        t = self.cat.traits
        p_chase = 0.55 + 0.15 * t["curious"] + 0.10 * t["energetic"] - 0.20 * t["lazy"]
        p_sit = 0.25

        roll = random.random()
        if roll < p_chase:
            self._run_to_yarn(now)
        elif roll < p_chase + p_sit:
            self.cat.start_action(
                key=random.choice(["wash_sit", "wash_stand", "rest_1"]),
                now=now,
                name="sit_look",
                frame_interval_ms=160,
                duration_ms=random.randint(1200, 2500),
            )
            self.state = "sit_look"
            self.last_state_time = now
        else:
            self._finish(now)

    def _finish(self, now: int):
        self.active = False
        self.state = "idle"
        self.cat.start_slow_patrol(now)

    def stop(self, now: int):
        # 外部（点击猫/空白）打断玩球，把猫交还给自主行为
        self.active = False
        self.state = "idle"
        self.cat.start_slow_patrol(now)

    def update(self, now: int):
        if not self.active:
            # §3 猫路过静止球且 fun 低，自主开始玩
            if self.cat.motives["fun"] < 0.4 and not self.yarn.rolling:
                best, hit = self._paw_ball_dist()
                if best <= hit and random.random() < 0.15:
                    self.start(now)
            return

        if self.state == "running":
            if self.cat.behavior.name == "run_to_yarn":
                best, hit = self._paw_ball_dist()
                # 近距降速，避免冲过头
                if best < 45 and self.cat.behavior.speed > 2.0:
                    self.cat.behavior.speed = 1.8
                if best <= hit:
                    self._start_bat(now)
                    return
            # 跑到 target 或被打断：兜底直接进 bat，摆位时会修正对齐
            if self.cat.behavior.name != "run_to_yarn":
                self._start_bat(now)

        elif self.state == "batting":
            # 接触帧击球；球在此之前静止停在摆位点
            self._do_kick(now)
            if self.cat.behavior.name != "bat_yarn":
                if not self.kicked:
                    # 兜底：动画结束仍未触发接触帧，补一脚
                    ux, uy = self.bat_dir
                    self.yarn.kick_vec(ux, uy, cat_speed=random.uniform(4.0, 7.0))
                    self.kicked = True
                self.remaining_bats -= 1
                self.state = "rolling"
                self.last_state_time = now

        elif self.state == "rolling":
            if not self.yarn.rolling:
                self._after_roll(now)

        elif self.state == "sit_look":
            if self.cat.behavior.name != "sit_look":
                if self.remaining_bats > 0 and random.random() < 0.7:
                    self._run_to_yarn(now)
                else:
                    self._finish(now)

# ── Sound bank (§9) ───────────────────────────────────────────────────────────
SOUND_MAP = {
    "purr":     "soothing-cat-purr.mp3",
    "meow":     "sound-of-a-cat39s-quotmeowquot-version-3.mp3",
    "hiss":     "nervous-cat-released-its-claws.mp3",
    "unhappy":  "the-sound-when-a-cat-is-unhappy-with-something.mp3",
    "hungry":   "cry-of-a-hungry-cat.mp3",
    "ask_pet":  "the-cat-asks-to-be-petted.mp3",
    "ask_food": "domestic-cat-asks-for-food.mp3",
    "trouble":  "meowing-of-a-cat-in-trouble.mp3",
}

class SoundBank:
    def __init__(self, dir_path="sound"):
        self.sounds = {}
        self.last_play = {}
        self.ok = False
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init()
            for key, fname in SOUND_MAP.items():
                p = os.path.join(dir_path, fname)
                if os.path.exists(p):
                    self.sounds[key] = pygame.mixer.Sound(p)
            self.ok = bool(self.sounds)
        except Exception:
            self.ok = False

    def play(self, name, cooldown=1.5):
        if not self.ok:
            return
        s = self.sounds.get(name)
        if s is None:
            return
        now = pygame.time.get_ticks()
        if now - self.last_play.get(name, -999999) < int(cooldown * 1000):
            return
        self.last_play[name] = now
        try:
            s.play()
        except Exception:
            pass


# ── Debug overlay ─────────────────────────────────────────────────────────────
def draw_debug_overlay(screen, font, cat, toy):
    rows = [
        ("fun",       cat.motives["fun"],      (90, 220, 120)),
        ("energy",    cat.motives["energy"],   (240, 200, 80)),
        ("social",    cat.motives["social"],   (90, 170, 240)),
        ("patience",  cat.motives["patience"], (240, 90, 90)),
        ("relation",  cat.relationship,        (240, 120, 200)),
    ]
    h = 16 * len(rows) + 16 + 16 + 16 + 8 + 32
    bg = pygame.Surface((210, h), pygame.SRCALPHA)
    bg.fill((0, 0, 0, 150))
    screen.blit(bg, (4, 4))

    y = 8
    for label, v, col in rows:
        screen.blit(font.render(f"{label:9s}{v:.2f}", True, (235, 235, 235)), (8, y))
        bx, by, bw, bh = 120, y + 5, 80, 8
        pygame.draw.rect(screen, (55, 55, 65), (bx, by, bw, bh))
        pygame.draw.rect(screen, col, (bx, by, int(bw * max(0.0, min(1.0, v))), bh))
        y += 16

    tlabel = "  ".join(f"{k[:2]}{v:.1f}" for k, v in cat.traits.items())
    screen.blit(font.render(tlabel, True, (200, 200, 160)), (8, y)); y += 16
    b = cat.behavior
    screen.blit(font.render(f"beh {b.name}/{b.key}", True, (235, 235, 235)), (8, y)); y += 16
    screen.blit(font.render(f"toy {toy.state} bats={toy.remaining_bats}", True, (235, 235, 235)), (8, y)); y += 16
    if cat.hiding:
        screen.blit(font.render("HIDING (躲)", True, (255, 150, 150)), (8, y)); y += 16
    screen.blit(font.render(f"phase {cat._day_phase()}", True, (200, 200, 160)), (8, y))


# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    sheet = Image.open(SHEET_PATH).convert("RGBA")

    pygame.mixer.pre_init(44100, -16, 2, 512)
    pygame.init()
    try:
        pygame.mixer.init()
    except Exception:
        pass
    screen = pygame.display.set_mode((WIN_W, WIN_H))
    pygame.display.set_caption("Cat Pet")
    font = pygame.font.SysFont("couriernew,monospace,arial", 14)

    sdl_win = Window.from_display_module()
    sdl_win.borderless = True

    walk_frames = load_all(sheet, WALK)
    action_frames = load_all(sheet, ACTIONS)

    yarn_sheet = Image.open(YARN_SHEET_PATH).convert("RGBA")
    yarn_frames = load_yarn_strip(yarn_sheet)

    cat = Cat(walk_frames, action_frames)
    cat.load_state(STATE_PATH)
    yarn = YarnBall(yarn_frames)
    yarn.place_near_cat(cat)
    toy = ToyPlayController(cat, yarn)
    cat.toy = toy
    cat.sound = SoundBank("sound")

    clock = pygame.time.Clock()

    dragging = False
    mouse_down_pos = (0, 0)
    drag_orig = (0, 0)
    win_orig = (0, 0)

    drag_threshold = 12
    did_drag = False
    down_on_cat = False
    down_time = 0
    pending_mode = None
    lift_offset = (0, 0)
    show_paws = False
    show_debug = True

    while True:
        now = pygame.time.get_ticks()

        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                cat.save_state(STATE_PATH)
                pygame.quit()
                sys.exit()

            elif ev.type == pygame.KEYDOWN:
                if ev.key in (pygame.K_q, pygame.K_ESCAPE):
                    cat.save_state(STATE_PATH)
                    pygame.quit()
                    sys.exit()

                elif ev.key == pygame.K_SPACE:
                    cat.start_random_action(now)

                elif ev.key == pygame.K_s:
                    cat.start_deep_sleep(now)

                elif ev.key == pygame.K_a:
                    mouse_pos = pygame.mouse.get_pos()
                    cat.start_random_attack(now, target=mouse_pos)

                elif ev.key == pygame.K_y:
                    toy.start(now)

                elif ev.key == pygame.K_p:
                    show_paws = not show_paws

                elif ev.key == pygame.K_d:
                    show_debug = not show_debug

            elif ev.type == pygame.MOUSEBUTTONDOWN:
                if ev.button == 1:
                    dragging = True
                    did_drag = False
                    mouse_down_pos = pygame.mouse.get_pos()
                    drag_orig = pygame.mouse.get_pos()
                    win_orig = sdl_win.position
                    down_on_cat = (cat.rect.collidepoint(mouse_down_pos)
                                   and not cat.hiding and not cat.lifted)
                    down_time = now
                    pending_mode = None

                elif ev.button == 3:
                    cat.save_state(STATE_PATH)
                    pygame.quit()
                    sys.exit()

            elif ev.type == pygame.MOUSEBUTTONUP:
                if ev.button == 1:
                    dragging = False
                    up_pos = pygame.mouse.get_pos()

                    if pending_mode == "lift":
                        cat.drop(now)
                    elif pending_mode == "pet":
                        pass  # purr_touched 自然 finish
                    elif not did_drag:
                        if yarn.hit_rect.collidepoint(up_pos):
                            if not toy.active:
                                toy.start(now)
                        elif cat.rect.collidepoint(up_pos) and not cat.hiding:
                            toy.stop(now)
                            cat.handle_cat_touch(up_pos, now)
                        else:
                            toy.stop(now)
                            cat.handle_world_click(up_pos, now)
                    pending_mode = None

            elif ev.type == pygame.MOUSEMOTION and dragging:
                mx, my = pygame.mouse.get_pos()
                if pending_mode == "pet":
                    if cat.behavior.name != "purr_touched":
                        cat.purr_when_touched(now)      # 持续抚摸刷新呼噜
                elif not down_on_cat:
                    total_dx = mx - mouse_down_pos[0]
                    total_dy = my - mouse_down_pos[1]
                    if abs(total_dx) > drag_threshold or abs(total_dy) > drag_threshold:
                        did_drag = True
                        sdl_win.position = (
                            win_orig[0] + (mx - drag_orig[0]),
                            win_orig[1] + (my - drag_orig[1]),
                        )

        # 长按拎起 / 拖动抚摸 判定（每帧检查，因为按住不动时没有 MOUSEMOTION）
        if dragging and down_on_cat and pending_mode is None:
            mx, my = pygame.mouse.get_pos()
            dist = math.hypot(mx - mouse_down_pos[0], my - mouse_down_pos[1])
            if dist > 6:
                pending_mode = "pet"
                cat.purr_when_touched(now)          # 拖动=抚摸
            elif (now - down_time) > 300 and dist < 4:
                pending_mode = "lift"
                lift_offset = (cat.x - mx, cat.y - my)
                cat.lift(now)                       # 长按=拎起
        if pending_mode == "lift":
            mx, my = pygame.mouse.get_pos()
            cat.x = mx + lift_offset[0]             # 猫跟鼠标
            cat.y = my + lift_offset[1]

        cat.update(now)
        yarn.update(now)
        toy.update(now)

        screen.fill(BG)

        drawables = []
        if not cat.hiding:
            drawables.append((cat.y + CAT_SIZE * 0.82, cat.frame, (int(cat.x), int(cat.y))))
        drawables.append((yarn.depth_y, yarn.frame, (int(yarn.x), int(yarn.y))))

        for _, surf, pos in sorted(drawables, key=lambda item: item[0]):
            screen.blit(surf, pos)

        if show_paws:
            # Press P to show four paw anchors (red), active batting paw (yellow), and ball radius (white).
            for px, py in get_paw_points_world(cat):
                pygame.draw.circle(screen, (255, 40, 40), (int(px), int(py)), 5, 2)
            ax, ay = get_active_paw_world(cat)
            pygame.draw.circle(screen, (255, 215, 0), (int(ax), int(ay)), 7, 2)
            cx, cy = yarn.center
            pygame.draw.circle(screen, (255, 255, 255), (int(cx), int(cy)), int(yarn.radius_world), 1)

        if show_debug:
            draw_debug_overlay(screen, font, cat, toy)

        pygame.display.flip()

        clock.tick(LOOP_FPS)


if __name__ == "__main__":
    main()