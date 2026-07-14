# 素材来源与替换指南

## 现有素材

### 猫 & 毛线球（`Free pack/`）
- 来源：**last-tick — Animated Pixel Cats**（免费包）
  https://last-tick.itch.io/animated-pixel-cats
- `cat 1.png`：352×1696 精灵表，32px 网格，含走路 8 方向、吃、睡、洗、挠、哈气、扑击等全部动作
- `yarn_ball_32_r4.png`：毛线球滚动帧条
- `palette.gpl`：**Zenit-241** 调色板（房间贴图配色与之统一）
- 许可：免费使用于项目，**不允许把素材本身再分发/转卖**——所以本仓库只含免费包内容，升级素材请去原页面

### 房间与家具（`room/`，程序化生成）
- 由 `room.py` 用 PIL 按 Zenit-241 调色板逐像素画出（1 美术像素 = 4 屏幕像素），首次运行自动生成
- 包含：墙地背景、窗户四时天空、食盆/水盆（各 3 态）、猫砂盆（3 态）、猫窝、纸箱、猫抓柱、绿植（立/倒）
- 改样式：编辑 `room.py` 里的 `gen_*` 函数 → `python tools/generate_room_assets.py`
- 为什么不直接用网上的素材包：本项目在受限网络环境里搭建，且多数素材包许可不允许把文件再分发进仓库；程序化生成保证开箱即用、许可干净

### 音效（`sound/`）
- 仓库自带 8 个 mp3：purr / meow / hiss / unhappy / hungry / ask_pet / ask_food / trouble

## 想换更精致的家具？

这两个包风格与本项目非常搭，下载后把对应 PNG 改名放进 `room/` 即可覆盖
（尺寸对不上就等比缩放到现有贴图大小；文件名见 `room.py` 的 `ensure_assets`）：

1. **LimeZu — Modern Interiors**（有免费版，室内家具超全，32px）
   https://limezu.itch.io/moderninteriors
2. **sierrassets — Pixel Art Furniture Pack**（免费，猫窝/沙发/绿植风格接近）
   https://sierrassets.itch.io/pixel-art-furniture-pack

> 注意各包自己的许可条款：一般"可用于项目、禁止再分发素材文件本身"，
> 所以替换后不要把这些 PNG 提交进公开仓库。

## 换一只猫？

last-tick 同系列还有其他毛色，或任意 32px 网格、行列布局一致的猫表都能直接换：
把新表存为 `Free pack/cat 1.png` 即可。行列清单见 `cat_pet.py` 顶部的 `WALK` / `ACTIONS`。
