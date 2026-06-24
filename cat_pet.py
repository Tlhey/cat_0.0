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
    Q / Esc                quit
    Right click            quit
"""

import sys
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


# ── Direction helpers ─────────────────────────────────────────────────────────
def direction_from_vector(dx: float, dy: float) -> str:
    """
    屏幕坐标：x 向右，y 向下。
    返回 WALK 的方向 key。
    """
    if abs(dx) < 1 and abs(dy) < 1:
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
        self._update_animation(now)
        self._update_movement()
        self._check_finish(now)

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
            self.direction = opposite_direction(self.behavior.key)
            self.behavior.key = self.direction
            self.fi = 0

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

        else:
            self.start_slow_patrol(now)

    def _maybe_auto_behavior(self, now: int):
        if now - self.last_auto_change < self.next_auto_change_after:
            return

        self.last_auto_change = now
        self.next_auto_change_after = random.randint(2500, 7000)

        roll = random.random()

        if roll < 0.20:
            self.start_random_action(now)
        elif roll < 0.36:
            self.start_slow_patrol(now)
        elif roll < 0.45:
            self.start_fast_run(now)
        elif roll < 0.52:
            self.start_deep_sleep(now)
        else:
            self.change_walk_direction(now)

    # ── High level behaviors ─────────────────────────────────────────────────
    def start_slow_patrol(self, now: int):
        direction = random.choice(list(self.walk_frames.keys()))

        self.set_behavior(
            Behavior(
                name="slow_patrol",
                kind="walk",
                key=direction,
                frame_interval_ms=random.randint(180, 260),
                move_mode="direction",
                speed=random.uniform(1.8, 3.4),
                duration_ms=random.randint(3000, 7000),
                interruptible=True,
            ),
            now,
        )

    def start_fast_run(self, now: int):
        direction = random.choice(list(self.walk_frames.keys()))

        self.set_behavior(
            Behavior(
                name="fast_run",
                kind="walk",
                key=direction,
                frame_interval_ms=random.randint(55, 85),
                move_mode="direction",
                speed=random.uniform(6.0, 10.0),
                duration_ms=random.randint(1500, 3500),
                interruptible=True,
            ),
            now,
        )

    def change_walk_direction(self, now: int):
        direction = random.choice([
            d for d in self.walk_frames
            if d != self.direction
        ])

        self.set_behavior(
            Behavior(
                name="walk_change_direction",
                kind="walk",
                key=direction,
                frame_interval_ms=random.randint(120, 200),
                move_mode="direction",
                speed=random.uniform(2.5, 5.5),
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
                frame_interval_ms=random.randint(55, 80),
                move_mode="target",
                speed=random.uniform(7.0, 11.0),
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

        self.set_behavior(
            Behavior(
                name="deep_sleep",
                kind="action",
                key=self.sleep_key_memory,
                frame_interval_ms=3000,
                move_mode="still",
                duration_ms=60000,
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
                frame_interval_ms=3000,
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
                frame_interval_ms=random.randint(55, 85),
                move_mode="away_from",
                speed=random.uniform(7.0, 10.0),
                target=target,
                duration_ms=2200,
                interruptible=False,
            ),
            now,
        )

    # ── Input reactions ───────────────────────────────────────────────────────
    def handle_cat_touch(self, pos: Tuple[int, int], now: int):
        self.last_touch_pos = pos

        self.touch_times = [
            t for t in self.touch_times
            if now - t <= 10000
        ]
        self.touch_times.append(now)

        # 10 秒内摸太多次：不耐烦
        if len(self.touch_times) >= 6:
            self.touch_times.clear()
            self.start_action(
                key=random.choice(["hiss_l", "hiss_r"]),
                now=now,
                name="annoyed_hiss",
                frame_interval_ms=100,
                repeat=3,
            )
            return

        # 睡觉时被摸：呼噜变快，但不立刻醒
        if self.behavior.name == "deep_sleep":
            if len(self.touch_times) >= 3:
                self.touch_times.clear()
                self.start_action(
                    key=random.choice(["yawn_lie", "meow_lie"]),
                    now=now,
                    name="woken_up",
                    frame_interval_ms=170,
                    repeat=2,
                )
            else:
                self.sleep_purr_fast(now)
            return

        # 走路时被摸：停下来打呼噜 5 秒
        if self.behavior.kind == "walk":
            self.purr_when_touched(now)
            return

        # 普通动作时被摸：高概率打呼噜，小概率拍一下
        roll = random.random()
        if roll < 0.75:
            self.purr_when_touched(now)
        else:
            self.start_random_attack(now, target=pos)

    def handle_world_click(self, pos: Tuple[int, int], now: int):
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


# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    sheet = Image.open(SHEET_PATH).convert("RGBA")

    pygame.init()
    screen = pygame.display.set_mode((WIN_W, WIN_H))
    pygame.display.set_caption("Cat Pet")

    sdl_win = Window.from_display_module()
    sdl_win.borderless = True

    walk_frames = load_all(sheet, WALK)
    action_frames = load_all(sheet, ACTIONS)

    cat = Cat(walk_frames, action_frames)

    clock = pygame.time.Clock()

    dragging = False
    mouse_down_pos = (0, 0)
    drag_orig = (0, 0)
    win_orig = (0, 0)

    drag_threshold = 6
    did_drag = False

    while True:
        now = pygame.time.get_ticks()

        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                pygame.quit()
                sys.exit()

            elif ev.type == pygame.KEYDOWN:
                if ev.key in (pygame.K_q, pygame.K_ESCAPE):
                    pygame.quit()
                    sys.exit()

                elif ev.key == pygame.K_SPACE:
                    cat.start_random_action(now)

                elif ev.key == pygame.K_s:
                    cat.start_deep_sleep(now)

                elif ev.key == pygame.K_a:
                    mouse_pos = pygame.mouse.get_pos()
                    cat.start_random_attack(now, target=mouse_pos)

            elif ev.type == pygame.MOUSEBUTTONDOWN:
                if ev.button == 1:
                    dragging = True
                    did_drag = False
                    mouse_down_pos = pygame.mouse.get_pos()
                    drag_orig = pygame.mouse.get_pos()
                    win_orig = sdl_win.position

                elif ev.button == 3:
                    pygame.quit()
                    sys.exit()

            elif ev.type == pygame.MOUSEBUTTONUP:
                if ev.button == 1:
                    dragging = False

                    up_pos = pygame.mouse.get_pos()

                    if not did_drag:
                        if cat.rect.collidepoint(up_pos):
                            cat.handle_cat_touch(up_pos, now)
                        else:
                            cat.handle_world_click(up_pos, now)

            elif ev.type == pygame.MOUSEMOTION and dragging:
                mx, my = pygame.mouse.get_pos()
                dx = mx - drag_orig[0]
                dy = my - drag_orig[1]

                total_dx = mx - mouse_down_pos[0]
                total_dy = my - mouse_down_pos[1]

                if abs(total_dx) > drag_threshold or abs(total_dy) > drag_threshold:
                    did_drag = True
                    sdl_win.position = (
                        win_orig[0] + dx,
                        win_orig[1] + dy,
                    )

        cat.update(now)

        screen.fill(BG)
        screen.blit(cat.frame, (int(cat.x), int(cat.y)))
        pygame.display.flip()

        clock.tick(LOOP_FPS)


if __name__ == "__main__":
    main()