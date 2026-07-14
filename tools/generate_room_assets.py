"""重新生成 room/ 下所有像素家具与背景 PNG。

用法：
    python tools/generate_room_assets.py

素材是用 PIL 按 Zenit-241 调色板程序化画出来的（1 美术像素 = 4 屏幕像素），
想改样式直接编辑 room.py 里的 gen_* 函数，再跑本脚本即可。
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import room

if __name__ == "__main__":
    room.ensure_assets(force=True)
    print("room assets regenerated ->", os.path.abspath(room.ASSET_DIR))
