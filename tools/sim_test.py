"""长时模拟测试：快进虚拟时钟，验证"真猫作息"确实会发生。

原理：monkeypatch pygame.time.get_ticks 提供虚拟时钟，每步推进 50ms
（motive 积分器每次调用最多吃 50ms，所以必须小步快跑而不是大步跳），
无头跑若干虚拟分钟，统计猫进入过哪些行为、家具状态有没有被消耗。

用法：
    python tools/sim_test.py            # 默认模拟 90 虚拟分钟
    python tools/sim_test.py 180        # 模拟 180 虚拟分钟
"""
import os
import sys
import collections

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("CAT_FORCE_HOUR", "10")   # 锁在白天，行为最丰富

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.chdir(os.path.join(os.path.dirname(__file__), ".."))

import pygame

STEP_MS = 50             # 每步推进的虚拟毫秒（≤50ms，见 _update_motives 的 dt 上限）

# ── 假时钟：必须在 import cat_pet 之前打上 ──
_fake_now = [0]
pygame.time.get_ticks = lambda: _fake_now[0]

from PIL import Image
import cat_pet as cp
import room as room_mod

pygame.init()
pygame.display.set_mode((cp.WIN_W, cp.WIN_H))

sheet = Image.open(cp.SHEET_PATH).convert("RGBA")
cat = cp.Cat(cp.load_all(sheet, cp.WALK), cp.load_all(sheet, cp.ACTIONS))
room = room_mod.Room()
cat.room = room
yarn = cp.YarnBall(cp.load_yarn_strip(Image.open(cp.YARN_SHEET_PATH).convert("RGBA")))
toy = cp.ToyPlayController(cat, yarn)
cat.toy = toy


def simulate(virtual_minutes):
    seen = collections.Counter()
    peak_food_gone = 0
    litter_ever_dirty = False

    steps = int(virtual_minutes * 60_000 / STEP_MS)
    for i in range(steps):
        _fake_now[0] += STEP_MS
        now = _fake_now[0]
        cat.update(now)
        yarn.update(now)
        toy.update(now)
        seen[cat.behavior.name] += 1

        peak_food_gone = max(peak_food_gone, 5 - room.bowl_food.amount)
        litter_ever_dirty = litter_ever_dirty or room.litter.dirt > 0

        # 铲屎官挂机剧本：粮吃光了过一会儿补上，砂盆脏了铲一下
        if room.bowl_food.amount <= 0 and i % 6000 == 3000:
            room.bowl_food.refill()
            cat.on_food_refilled(now)
        if not room.litter.usable() and i % 8000 == 4000:
            room.litter.clean()
        if room.bowl_water.amount <= 0.05 and i % 5000 == 2500:
            room.bowl_water.refill()

    return seen, peak_food_gone, litter_ever_dirty


def main():
    minutes = int(sys.argv[1]) if len(sys.argv) > 1 else 90
    seen, food_gone, litter_dirty = simulate(minutes)

    print(f"\n== 模拟 {minutes} 虚拟分钟，行为出现帧数 Top ==")
    for name, n in seen.most_common(26):
        print(f"  {name:22s} {n}")

    checks = [
        ("吃过饭 (eat_meal)",          seen["eat_meal"] > 0),
        ("喝过水 (drink)",             seen["drink"] > 0),
        ("上过厕所 (litter_sit)",       seen["litter_sit"] > 0),
        ("如厕全流程 (dig→sit→cover)",  seen["litter_dig"] > 0 and seen["litter_cover"] > 0),
        ("磨过爪 (scratch_post)",       seen["scratch_post"] > 0),
        ("睡过觉 (deep/light sleep)",   seen["deep_sleep"] + seen["light_sleep"] > 0),
        ("粮被消耗",                    food_gone > 0),
        ("砂盆被用过",                  litter_dirty),
    ]
    soft = [
        ("看过窗 (window_look)",       seen["window_look"] > 0),
        ("钻过箱 (in_box)",            seen["in_box"] > 0),
        ("晒过太阳 (sunbathe)",         seen["sunbathe"] > 0),
        ("跑酷过 (zoomies)",            seen["zoomies"] > 0),
        ("面包坐 (loaf)",               seen["loaf"] > 0),
        ("讨过饭 (beg_food)",           seen["beg_food"] > 0),
        ("踩过奶 (knead)",              seen["knead"] > 0),
        ("推过花盆 (knock_plant)",      seen["knock_plant"] > 0),
    ]

    print("\n== 硬性检查 ==")
    failed = 0
    for label, ok in checks:
        print(f"  [{'PASS' if ok else 'FAIL'}] {label}")
        failed += 0 if ok else 1

    print("\n== 概率行为（出现是加分项，不出现不算失败）==")
    for label, ok in soft:
        print(f"  [{'seen' if ok else '  — '}] {label}")

    if failed:
        print(f"\n{failed} 项硬性检查失败")
        sys.exit(1)
    print("\n全部硬性检查通过 ✔")


if __name__ == "__main__":
    main()
