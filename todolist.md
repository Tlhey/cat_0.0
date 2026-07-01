# 小猫行为系统改造大纲

> 目标：从现有"硬阈值 + 单次 roll"升级到 The Sims 式"效用 AI + 动机/特质/关系"。
> 地基先行，表现层在后。每条尽量标了现有代码位置，方便对照。
> 习性依据来自维基百科猫条目（行为章节），见下方速查。

优先级建议：§0 → §1 → §2 → §3 → §4，表现层 §9~§12 可随时穿插。

---

## 参考：猫生活习性速查（设计依据）

> 来源：维基百科猫条目 §行为。只列对桌面宠物设计有用的事实。

- **睡眠/节律**：每日睡 12–16h，仅约 30% 为深睡，其余浅睡易醒（cat nap）；REM 期常伴肌肉抽动（做梦）；**晨昏性（crepuscular）**——黎明黄昏最活跃，并非夜行；会部分适配主人作息。
- **发声**：meow 主要对人发；purr = 满足/放松，但生病烦躁时也 purr（自我安抚）；hiss 威慑；chirping 看远处鸟/移动物时凝视发颤音；growl 低吼不满。
- **肢体语言**：尾竖=友好问候；尾轻弹=思考/将转攻击；尾速摆+耳平贴+瞳孔放大+弓背炸毛=恐惧/生气；翻肚皮=信任但**非邀请摸**（摸了可能被咬）；缓慢眨眼=信任；耳后压=害怕/生气。
- **游戏**：本质是模拟狩猎；饥饿时更爱玩；偏好快速移动的小物体；**对同一玩具迅速习惯化失兴趣**（需轮换）；玩过头会 overstimulation 突然咬（转向攻击 redirected aggression）。
- **理毛**：大量时间舔毛；醒后/饭后/受惊后理毛是自我安抚；长时间理毛=放松态；互相理毛/蹭人=社交联结。
- **空间/领地**：高度地域性，蹭脸/下巴留气味标记地盘；偏好垂直空间与高处观察位；喜欢封闭小空间（纸箱隐喻）；领地间有中立区。
- **社交/依恋**：独居猎手但可社交；人扮演"母亲替身"角色（neoteny 幼态延续）；**选择性黏人**——有时求关注、有时想独处不被摸。
- **好奇/挑食**：对新事物 neophobia（先谨慎后接受）；条件性味觉厌恶（吃后不适会回避）；多餐少量。
- **记忆/学习**：记忆可保持 10 年+；靠观察学习 + 试错；能适配主人作息规律。

---

## 0. 地基：三个核心状态量（必做，其他模块都依赖它）

- [x] 新增 `Motives` 数据：`fun` / `energy` / `social` / `patience`，均为 0~1 浮点
- [x] 在 `Cat.update()` (cat_pet.py:362) 里按 dt 衰减/回升：
  - `patience` 慢回升（被摸时下降）
  - `energy` 睡觉时回升，平时缓降
  - `fun` 玩球回升，平时缓降
  - `social` 被正向互动回升，长期独处下降
- [x] 新增 `traits`：一组权重表（`lazy` / `energetic` / `skittish` / `affectionate` / `curious`），影响各行为分数
  - 同一套代码换张权重表就出不同性格的猫
  - > 习性：性格由基因与环境复杂互作决定，毛色决定性格的说法无科学依据
- [x] 新增 `relationship`：0~1
  - 正向互动（接受抚摸、玩球、喂食）上升
  - 呲牙 / 攻击 / 被强行摸下降
  - > 习性：人扮演"母亲替身"，关系高时选择性黏人倾向更强
- [x] 状态量可选持久化到 json，重启不丢（参考现有 `paw_points_v4.json` 写法）

---

## 1. 决策层：效用驱动（必做）

- [x] 改 `_maybe_auto_behavior` (cat_pet.py:618)：把纯 `random` roll 换成"对每个候选行为算分，选最高"
  - 分数 = 需求迫切度 × traits 权重 × mood 修正
  - 候选：patrol / fast_run / sleep / play_yarn / wash / meow_idle
  - `fun` 低 → play 分数高；`energy` 低 → sleep 分数高；`social` 低 → meow 讨关注分数高
- [x] 新增 `choose_behavior_by_utility()` 工具函数，集中算分
- [x] 加 ±10% 随机扰动，避免太确定
- [x] 保留 `Space`/`S`/`A`/`Y` 手动键作为调试/强制触发
- [x] > 习性：猫是独居猎手、无群体策略，决策应是个体效用而非群体行为

---

## 2. 触摸反应：效用三选一（必做）

- [x] 改 `handle_cat_touch` (cat_pet.py:993)：去掉 10 秒 6 次的硬阈值
- [x] 每次摸扣 `patience`（扣多少受 traits 影响，`skittish` 扣得多）
- [x] 三选一打分：
  - `accept`(purr) 分数 ∝ `patience` + `social` + `relationship`
  - `hiss/swipe` 分数 ∝ `(1 - patience)`，patience 极低时主导
  - `walk_away` 分数 ∝ `(1 - patience) × (1 - relationship)`
- [x] `patience` 见底且关系低 → 触发"逃出屏幕"（hiding 已实现于 §4，walk_away 已接）
- [x] 睡觉被摸逻辑保留，但接入：摸睡着的不掉 patience，`social` 回升
- [x] 现有 `run_away_from_last_touch` 复用为 walk_away 的执行段
- [x] > 习性：overstimulation——摸着摸着突然咬/拍，是猫的转向攻击；翻肚皮≠邀请摸，摸肚子更易触发

---

## 3. 自主玩球 + 球滚动吸引（重要）

- [x] `fun < 阈值` 且球在场 → 自主 `toy.start()`（`choose_behavior_by_utility` 的 play_yarn 候选 + 路过静止球自主玩）
- [x] 每次 bat 后 roll"再打一发"（玩疯了链），也有几率中途失去兴趣走开（`_after_roll` 用 traits 调追/坐看/走开概率）
- [x] 玩球中 `fun` 回升，回升够了自然停（`fun>0.8` 提前 finish，不打满 bats）
- [ ] 球在 `rolling` 时附近猫有几率被吸引去扑——只做了"路过静止球自主玩"，球滚动吸引严格场景待做
- [x] 玩球中被摸打断时 roll：继续玩 / 转移注意 / 不理人继续玩（80% 不理 / 20% `toy.stop` 转三选一）
- [x] `Y` 键保留为强制触发
- [x] > 习性：游戏=模拟狩猎；饥饿时更想玩（`energy`/`fun` 关联）；对同玩具习惯化快，需轮换力度/方向；玩过头会 overstimulation

---

## 4. 跑出屏幕 / 躲藏状态（重要）

- [x] 改 `_clamp_and_bounce` (cat_pet.py:592)：贴边触发 hiding（猫到边缘消失，替代"出口"概念）
- [x] 烦躁爆表（`patience`<0.1 且 `relationship`<0.2）→ 切 `hiding` 状态（猫消失）
- [x] `hiding` 持续 10~40 秒后从随机边缘溜回
- [x] 回来后 `social` 暂时偏低（冷淡期，打 0.7 折）
- [x] `hiding` 期间不响应点击
- [ ] 复用 `run_away_from_last_touch` 作为逃跑段——改用 `_clamp_and_bounce` 直接触发 hiding，未复用该函数
- [x] > 习性：受惊/威胁时弓背炸毛虚张声势后逃跑；高度地域性，受惊会躲到封闭小空间

---

## 5. 中断恢复（中等）

- [x] 改 `_finish_behavior`：被打断的行为记下 `pending_resume`
- [ ] 按几率（traits 影响）回去继续——当前固定 35%，未接 traits
- [x] 限制恢复——单次恢复后清 `pending_resume`，避免无限循环
- [x] > 习性：猫记忆可保持 10 年+，会"回去继续刚才的事"

---

## 6. 作息节律（中等）

- [x] 用系统时间算 day phase（dawn/day/dusk/night）
- [ ] 夜间 `energy` 衰减更快——仅做了分数修正，energy 衰减未按 phase
- [x] 白天/夜间分数相反（`_pm` 修正：night sleep↑、play↓）
- [x] 黎明/黄昏窗口：play/patrol 分数加成（×1.4）
- [x] 让猫有"白天多浅睡、黄昏活跃"的节律（分数体现）
- [ ] 可选：记录用户高频互动时段适配——未做
- [x] > 习性：晨昏性（crepuscular）；每日睡 12–16h，仅 30% 深睡，浅睡易醒（cat nap）

---

## 7. idle 微动作（锦上添花，便宜）

- [ ] 尾巴摆/耳朵转/抖耳朵/盯某处——sprite 无独立尾/耳帧，用 `idle_micro`（scratch/yawn）近似
- [x] 优先用现有 sprite 帧或简单叠加图层，不新增状态机
- [ ] 浅睡时偶发肌肉抽动（REM 做梦）——未做
- [x] 让静止状态不显呆——`idle_micro` 候选偶发 scratch/yawn
- [x] > 习性：浅睡易醒、REM 期肌肉抽动；静止时耳朵会转向声源

---

## 8. 情境记忆（锦上添花）

- [x] 被呲牙过的位置短期回避（`bad_places` 存坐标+时间戳，patrol 避开、过期清）
- [ ] 舒服位置（`good_places`）偏好——仅记录，patrol 未偏向 good
- [ ] 被某方向滚来的球砸到会躲——未做
- [x] > 习性：记忆与情绪交织，能回忆与特定地点相关的正/负面经历

---

## 9. 发声系统（表现层，新）

> 习性：meow 主要对人；purr 满足/自我安抚；hiss 威慑；chirping 看移动物凝视；growl 不满。

- [x] 给关键行为挂发声（`SoundBank` 加载 8 个 mp3）
- [x] `meow`：`social` 低时 meow_idle 用 ask_pet 音效
- [x] `purr`：被摸接受时触发
- [x] `hiss`：触摸 overstimulation 时触发
- [ ] `chirping`：看移动物凝视发颤音——未做
- [x] `growl`/不满：低 fun+social 偶发 unhappy 音效
- [ ] 发声频率受 traits 调——未做

---

## 10. 肢体语言（表现层，新）

> 习性：尾竖=友好；尾轻弹=思考将转攻击；尾速摆+耳平贴+瞳孔放大+弓背炸毛=恐惧/生气；翻肚皮=信任非邀请摸；缓慢眨眼=信任。

- [ ] 尾巴/耳朵姿态接入 mood——未做（无独立尾/耳帧）
- [ ] 翻肚皮动作——未做（无素材）
- [ ] 缓慢眨眼——未做
- [x] 受惊/威胁姿态：弓背炸毛（`hiss_*` 动画）
- [x] 攻击前兆：hiss 即前兆提示
- [x] > 限制：sprite 只有 8 方向 + 有限动作，肢体语言优先用朝向 + 帧选择实现

---

## 11. 理毛（表现层，新）

> 习性：醒后/饭后/受惊后理毛=自我安抚；长时间理毛=放松；互相理毛/蹭人=社交联结。

- [x] 用现有 `wash_sit` / `wash_stand` / `wash_lie`
- [ ] 触发时机：深睡醒来后、玩球结束后、被摸受惊后——仅做了醒后，玩后/受惊后未接
- [x] `energy` 高 + `patience` 高时进入理毛（`choose` 的 wash 候选）
- [x] 蹭脸/蹭人：`relationship` 高时边缘蹭脸标记（见 §12）
- [x] > 习性：蹭物体留气味标记地盘、获得安心感

---

## 12. 空间与领地（表现层，新）

> 习性：高度地域性，蹭脸标记；偏好垂直空间/高处观察；喜欢封闭小空间；领地有中立区。

- [x] 屏幕边缘设标记点，猫路过有几率停下蹭脸（`relationship` 回升）
- [ ] 偏好边缘/角落钻——未专门做
- [x] "高处观察"：patrol 40% 选上半角度（窗口顶部偏好）
- [ ] 领地警醒（久未去区域先停下评估）——未做
- [x] > 限制：桌面宠物是 2D 平面，"垂直空间"用窗口顶部条带近似

---

## 附：建议的落地顺序

1. 先做 §0 地基（纯数据 + tick 衰减），不影响现有行为，可单独验证
2. §1 决策层接上动机，旧 roll 先并存，逐步替换
3. §2 触摸改效用，体验上最明显
4. §3 §4 玩球和逃跑，表现力最大的两块
5. §6 作息节律 + §9 发声 + §10 肢体语言，让"像猫"感陡增
6. §5 §7 §8 §11 §12 按兴趣和余力做

### 已完成（本轮）
- [x] §1 决策层：`choose_behavior_by_utility` 按 motives×traits 算分选行为（deep_sleep/play_yarn/fast_run/wash/meow_idle/slow_patrol），±10% 扰动
- [x] §2 触摸反应：效用三选一（accept/hiss/walk_away），去掉硬阈值；玩球被打断 80% 不理/20% 转移
- [x] §3 自主玩球：`fun` 低自主 `toy.start`、路过静止球自主玩、`fun>0.8` 提前停、`_after_roll` traits 调追/坐看/走开
- [x] 动机速率改分钟级（`dm=dt/60`：patience~7min、energy~25min、fun~20min、social~50min）
- [x] §4 hiding：贴边+patience<0.1+rel<0.2 → 跑出屏幕躲 10~40s，从随机边缘溜回、social 冷淡期
- [x] §5 中断恢复：`pending_resume` 记被打断行为，finish 时 35% 几率回去继续
- [x] §6 作息：`_day_phase`（dawn/day/dusk/night）修正分数，night 多睡、dawn/dusk 多玩
- [x] §7 idle 微动作：`idle_micro` 候选（scratch/yawn 偶发）
- [x] §8 情境记忆：`bad_places`(hiss)/`good_places`(purr)，patrol 避开 bad、过期清理
- [x] §9 发声：`SoundBank` 加载 8 个 mp3，purr/meow/hiss/hungry/unhappy/ask_pet/trouble 按行为触发 + 冷却
- [x] §10 肢体语言：hiss 弓背炸毛、攻击前兆、朝向（受 sprite 8 方向限制）
- [x] §11 理毛：醒后(wake_yawn/woken_up)50% 触发 wash
- [x] §12 空间领地：边缘蹭脸标记(relationship+)、patrol 40% 偏好高处(窗口顶部)
- [x] §0 地基：动机(fun/energy/social/patience) + traits + relationship，按 dt 衰减/回升，触摸扣 patience，save/load 到 `cat_state.json`
- [x] 速度下调（patrol/fast_run/run_to/run_away 全方位降速）
- [x] 全方位跑（`move_angle` 任意角度移动 + 动画 8 方向量化，`direction_from_vector` 阈值修复）
- [x] 玩球踢法重写（paw_attack 挥 1~3 次、接触帧击球、真实方向 `kick_vec`、近距降速、概率决策追/坐看/走开）
- [x] 点击响应（`drag_threshold` 调大、`toy.stop` 打断玩球）
