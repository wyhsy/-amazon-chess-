# 亚马逊棋项目报告素材总汇

> 更新：2026-12-26｜当前版本：v1.5（终局判定按题目册修正 + 结束弹窗）
> 用途：写课程设计报告时直接取用；数据、模块、分工、测试、发布、进度都在这里。
> 仓库：<https://github.com/wyhsy/-amazon-chess-> ｜ 最新发布：<https://github.com/wyhsy/-amazon-chess-/releases/latest>

---

## 1. 项目基本信息

| 项目 | 内容 |
| --- | --- |
| 项目名 | 亚马逊棋（Amazon Chess）人机博弈程序 |
| 小组 | 肆如破竹 |
| 课程 | 计算机问题求解课程设计 |
| 技术栈 | Python 3.9+（本地 .venv 为 3.11）、Pygame、pytest、GitHub Actions |
| 代码规模 | 核心 6 个模块（`board` / `rule` / `ai_eval` / `ai_search` / `ui` / `main`） + 4 个工具 + 59 条自动化测试 |
| 发布 | Windows 64 位 exe（PyInstaller 打包）+ 启动脚本 + 试玩说明 |
| 当前状态 | 可运行、可测试、可发布；课程报告/答辩稿由组长最后统稿 |

### 成员分工

| 角色 | 负责人 | 负责文件 | 主要工作 |
| --- | --- | --- | --- |
| 组长 / AI 算法 / 整合 | @wyhsy | `ai_search.py`、`main.py`、集成/发布 | Minimax、Alpha-Beta、迭代加深、置换表、难度标定、CI/发布 |
| 游戏规则 | @xiong681 | `board.py`、`rule.py`、`test/test_rule.py` | 棋盘模型、8 方向走法、终局判定、边界测试 |
| 界面设计 | @guoyi1005 | `ui.py`、`test/test_ui.py` | 棋盘/棋子渲染、三段式交互、结束弹窗、终局修正 |
| 评估策略 / 实验 | @qiqiyuexi | `ai_eval.py`、`tools/benchmark.py`、`docs/experiments.md` | 估值特征与权重、深度/权重对比实验、合并版整合 |

> 说明：评估权重的实验数据由 @qiqiyuexi 完成；2026-12-26 的终局判定修正与“结束弹出窗口”由 @guoyi1005 提交（`cabecf8`、`a3c07e8`），已整合进主线。

---

## 2. 需求与规则（按题目册口径）

- 棋盘：10×10，黑白各 4 枚“亚马逊”。
- 一回合：先移动一枚己方棋子（走**皇后路线**：横、竖、斜 8 方向任意距离，路径上不能有棋子或箭头），再从落点射出一支箭（同样皇后路线），箭落点变成永久障碍。
- **没有马步**（题目册只规定“行棋方法与皇后相同”）。
- 不能吃子；棋子和箭头占据的格子不可通过、不可落子。
- **终局（v1.5 修正）**：某方走完后，**轮到走子的一方**若所有棋子都无法移动，该方判负；题目册**没有和棋条款**。自己走完把自己困住不算输，要等轮到自己时才检查。
- `territory()`（领地/可活动格数）只用于 AI 估值和界面显示，**不用于判胜负**。
- 界面支持：人机对战（pve）/ 双人对战（pvp）、执黑/执白、四档难度、悔棋、重开、合法走法提示、AI 后台思考与取消、计时、终局结算弹窗。

---

## 3. 系统架构与模块边界

```
        main.py
       /   |    \
    ui.py  |     ai_search.py
      \    |      /      \
       rule.py ← ai_eval.py
           \      /
          board.py          ← 谁都不允许依赖 ui
```

| 模块 | 职责 | 关键接口 |
| --- | --- | --- |
| `board.py` | 棋盘常量、一维数组表示（100 格）、坐标换算、开局、字符画 | `initial_board`、`empty_board`、`idx/rc`、`at`、`clone` |
| `rule.py` | 走法生成、合法性、落子/回溯、终局、领地 | `piece_targets`、`shot_targets`、`legal_moves`、`is_legal`、`apply_move`、`do_move/undo_move`、`has_any_move`、`game_result(board, turn)`、`territory` |
| `ai_eval.py` | 6 个估值特征与权重、纯函数估值 | `evaluate(board, color)`、`Evaluator(weights).evaluate`、`DEFAULT_WEIGHTS` |
| `ai_search.py` | Minimax + Alpha-Beta + 迭代加深 + 置换表 + 杀手/历史启发 | `search(...)`、`search_by_difficulty(board, color, difficulty, cancel=None)`、`DIFFICULTY_SETTINGS` |
| `ui.py` | Pygame 渲染、控制面板、三段点击、后台 AI、弹窗 | `GameUI`、`LEVELS`、`controls()`、`dialog_buttons()`、`stop_search`、`ai_result` |
| `main.py` | 命令行入口 | `--mode pvp|pve`、`--difficulty easy|normal|hard|expert`、`--color white|black`、`--smoke-test` |
| `tools/` | 自对弈、随机对局、基准实验、多开局难度验证 | `selfplay.py`、`random_game.py`、`benchmark.py`、`difficulty_match.py` |

依赖方向：`board ← rule ← ai_eval ← ai_search ← ui ← main`；`rule/board/ai_eval/ai_search` 禁止 import pygame，保证 CI 可在无图形环境测试。完整契约见 `docs/interface.md`（v1.6）。

---

## 4. 核心算法

### 4.1 搜索（`ai_search.py`）

- negamax + Alpha-Beta 剪枝，`do_move/undo_move` 就地回溯，不复制棋盘。
- 迭代加深 + `time_limit` 时限；超时返回当前已知最优，绝不返回非法走法。
- 走法排序：根节点静态估值排序（只算一次）；完成一层后按该层**真实分数重排根候选**（让深度精修优先搜索上一层真正靠前的走法）；内部节点“中心度 + 杀手走法 + 历史启发”。
- 每次搜索独立置换表（TT），`cancel` 支持后台取消。
- 候选裁剪：`candidate_limit`（根候选）、`inner_limit`（内部候选）；expert 额外支持 `deep_candidate_limit` / `deep_inner_limit`，用于“宽 depth2 + depth3 精修（根 32 / 内部 200）”。
- 终局（v1.5）：`_negamax` 只检查**轮到方** `has_any_move`；无路可走返回负分，不再有和棋分支。
- 关键性能：评估预计算 8 方向射线和 8 邻接表，单次评估约 **0.084 ms**；`_space_pair` 一次 BFS 同时算黑白空间；`has_any_move` 只查 8 方向相邻格；`_iter_moves` 用预计算射线直接生成；内部排序内联中心度 key。

### 4.2 评估（`ai_eval.py`）

默认权重（`DEFAULT_WEIGHTS`）：

| 特征 | 权重 | 说明 |
| --- | --- | --- |
| safety | 12.0 | 棋子 mobility ≤4 时逐级惩罚，防止把自己封死 |
| mobility | 2.5 | 双方可走格数之差（核心） |
| territory | 0.5 | 8 方向紧邻空格数之差 |
| position | 0.5 | 位置权值表（中心高、边角低） |
| pressure | 3.0 | 对手 mobility 很低时额外施压 |
| space | 2.0 | 棋子所在空区域最大连通块大小（长期活动空间） |

- 估值严格零和：`evaluate(board, WHITE) == -evaluate(board, BLACK)`；纯函数，不修改棋盘。
- easy 档只保留 `position` 权值（其余为 0），作为新手友好简化评估。

### 4.3 难度档位（当前配置）

| 档位 | depth | 时限 | 根/内部候选 | 评估 | 实测开局耗时 |
| --- | --- | --- | --- | --- | --- |
| easy | 1 | 1s | 24 | 仅 position | 约 0.14s |
| normal | 2 | 3s | 48 | 6 特征 | 约 0.26s |
| hard | 2 | 5s | 400 / 200 | 6 特征 | 约 1.2~1.5s |
| expert | 3 | 10s | 1000 / 300（depth3 精修 32/200） | 6 特征 | 约 4.1s |

### 4.4 难度层级验证（多开局，重要数据）

工具：`tools/difficulty_match.py`；口径：**4 个随机 4 步开局 × 双色互换，每对 8 局**。

| 对局 | 战绩 | 结论 |
| --- | --- | --- |
| normal vs easy | **normal 8-0** | easy 简化评估后明显更弱 |
| hard vs normal | **hard 7-1** | hard 远强于 normal |
| expert vs hard | **expert 7-1** | expert 明显强于 hard（宽内部精修 + 根排序优化后） |

> 注意：单开局 `tools/selfplay.py` 受先手/后手和单条线路影响极大（同一配置可能各胜一局），**不能**用单局判断强弱；难度验证请使用 `tools/difficulty_match.py --pair A B --openings 4`。
> 实验过程与候选对比（旧 hard 160/96、depth3 48/48、depth4 24/24、窄内部精修对 hard 0-4、纯加宽、权重变体、根排序 + 宽内部 7-1 等）见 `docs/experiments.md` 第 8、9 节。

### 4.5 性能数据（本机标准开局，可复现）

- 评估：约 0.084 ms/次（约 0.42 ms → 0.084 ms，5 倍提速）；2026-12-26 进一步优化空间 BFS/`has_any_move`/走法生成/排序。
- 搜索（`tools/benchmark.py timing`）：depth2 根48 约 0.25s；depth2 根160/内部96 约 0.51s；depth3 根32/内部32 约 1.23s；expert 最终配置开局约 4.06s（depth3 精修 32/200），均远低于各自时限。
- 等价性验证：`has_any_move` 邻居判定 vs 原 `piece_targets`（2001 个随机棋盘 0 mismatch）；`_iter_moves` vs `rule.legal_moves`（300 个随机棋盘 0 mismatch）。
- 复现命令：
  ```powershell
  .\.venv\Scripts\python.exe tools\benchmark.py timing
  .\.venv\Scripts\python.exe tools\selfplay.py --white normal --black easy --max-steps 120
  .\.venv\Scripts\python.exe tools\difficulty_match.py --pair normal hard --openings 4
  ```

---

## 5. 界面与交互（`ui.py`）

- 中文控制面板：模式（人机/双人）、执子（白先/黑后）、难度（简单/普通/困难/专家）、开始新对局（已有走子需二次确认）。
- 棋盘交互：左键选棋子 → 蓝色落点 → 橙色箭位；右键/ESC 取消选择；U 悔棋；R 重开。
- 高亮：选中金色、落点蓝色、箭位橙色、最后一步浅蓝底+深蓝边框。
- AI 后台线程：`ai_result` 为 `Future`，窗口不卡；状态栏显示 `AI 思考中… x.xs / Ns`；悔棋/重开可取消搜索。
- 终局弹窗（2026-12-26 新增）：`show_result` 控制；弹窗按钮「取消」「再来一局」；弹窗打开时棋盘不响应点击；`dialog_buttons()` 供测试/渲染使用。
- 截图：`docs/AmazonChess.png`。

---

## 6. 测试与质量保障

### 6.1 测试分布（共 59 条）

| 文件 | 数量 | 覆盖 |
| --- | --- | --- |
| `test/test_rule.py` | 20 | 开局、走法数、穿子、箭位、do/undo、围死与终局、无和棋、50 步随机对局 |
| `test/test_eval.py` | 8 | 零和、纯函数、空棋盘、位置表、中心/角落 |
| `test/test_search.py` | 10 | 合法走法、无路可走、不修改棋盘、超时、候选裁剪、自定义权重、难度入口 |
| `test/test_ui.py` | 12 | 无头点击状态机、非法点击、取消、重开、pve AI、悔棋、终局弹窗 |
| `test/test_smoke.py` | 2 | 环境自检 |
| `test/test_integration.py` | 7 | 完整对局、四档后台搜索、重开/悔棋取消搜索 |

运行：`.\.venv\Scripts\python.exe -m pytest -q` → **59 passed**（本地 Windows 实测；无头 UI 使用 `SDL_VIDEODRIVER=dummy`）。

### 6.2 CI / 工程化

- GitHub Actions：Ubuntu / Windows × Python 3.9 / 3.11 矩阵；运行 `pytest` 等检查。
- 无头启动自检：`python main.py --smoke-test`（绘制一帧后退出）。
- 随机对局压力：`python tools/random_game.py 200`。
- 多开局难度验证：`python tools/difficulty_match.py --pair normal hard --openings 4`。
- 打包发布：PyInstaller `--onefile --windowed` 生成 `AmazonChess.exe`；zip 内含 4 个启动 bat 和试玩说明。

---

## 7. 版本、分支与发布

- 分支策略：`dev` 开发、`main` 稳定；当前 `dev` 与 `main` 内容一致（v1.6）；旧功能分支已清理。
- PR 历史（关键）：#27 深度/权重实验与搜索优化（@qiqiyuexi）、#28 统一 main/dev + UI 重构、#31/#32 难度重标定与 easy/expert 调整（@wyhsy）、#34 main 同步、#35 终局修正/结束弹窗/报告素材整合、2026-12-26 expert 专项优化。
- 接口契约：`docs/interface.md` **v1.6**（含 `game_result(board, turn)`、`search` 的 `weights`/`cancel`/`deep_*`、UI `controls()`/`dialog_buttons()` 等）。
- GitHub Releases：最新 `v1.3.0`（Windows 64 位 zip，含终局修正、结束弹窗、expert 强化）；`v1.1.0`/`v1.2.0` 保留作历史版本（旧 `v1.0.0` 已清理）。
- 本地资料目录（`C:\Users\ASUS\Desktop\肆如破竹`）：`repo/`（仓库）、`发布包/AmazonChess-v1.3.0-win64.zip`、`课程资料/`（题目册/要求/模板/规则图）、`项目资料说明.md`。

---

## 8. 进度与里程碑

| 阶段 | 状态 | 说明 |
| --- | --- | --- |
| M1 规则地基 | 已完成 | `board.py`/`rule.py`、规则测试、随机对局；接口契约冻结 |
| M2 可玩界面 | 已完成 | Pygame 界面、三段点击、pvp/pve、悔棋/重开/提示 |
| M3 AI 接入 | 已完成 | Minimax/Alpha-Beta/迭代加深/置换表/杀手历史/6 特征/四档难度 |
| M4 打磨发布 | 大部分完成 | 难度标定与多种子验证、CI、Release、文档与报告素材；**课程报告定稿/答辩稿待组长统稿** |
| 2026-12-26 增量 | 已完成 | 终局判定按题目册修正（去和棋）、结束弹窗、expert 专项强化（7-1 hard）、59 测试、文档同步 |

---

## 9. 已知问题 / 后续可改进

1. **先手/后手与单开局偏差**：亚马逊棋先手优势明显，单局 selfplay 不适合判断强度；已用多开局 × 双色验证，进一步可扩大开局数统计。
2. **搜索性能上限**：纯 Python 下 depth3 全宽在 10 秒内跑不完；expert 采用“宽 depth2 + depth3 宽内部精修（根 32 / 内部 200）”折中；**教训：窄内部精修（内部 64）会漏对手关键应对，depth5 32/64 对 hard 曾 0-4**；后续可用更快语言（Cython/C++/Rust）、PVS/更强剪枝或更大置换表。
3. **评估是手工特征**：权重来自小样本自对弈实验，未做强化学学习/自动调参；可增加开局库或自动权重搜索。
4. **规则口径修正历史**：早期文档写过“双方无路和棋”，2026-12-26 已按题目册改为“轮到方无路判负；无和棋”；旧会议记录保留作历史。
5. **报告/答辩**：本次只整合了素材与文档；最终报告正文、答辩 PPT 和演示录屏还需要组长完成。
6. **平台差异**：Windows + pygame 2.5.2 曾有 `SysFont` 字体枚举环境问题；当前 `.venv`（pygame 2.6.1）本地 59 项全绿；CI 使用 Linux/Windows 矩阵覆盖。

---

## 10. 写报告的引用顺序建议

1. **摘要/概述**：取第 1、2 节。
2. **需求分析**：取第 2 节规则（强调“无马步/不能吃子/轮到时无路判负/无和棋/领地不判胜负”）。
3. **总体设计**：取第 3 节架构图、模块表、接口契约链接。
4. **详细设计/算法**：取第 4 节：搜索、评估特征表、难度表、多开局验证表、性能表。
5. **实现与界面**：取第 5 节 + `docs/AmazonChess.png`。
6. **测试与质量**：取第 6 节（59 项分布、CI 矩阵、命令）。
7. **项目管理和分工**：取第 1 节分工 + 第 7 节版本/PR + 第 8 节里程碑。
8. **总结与展望**：取第 9 节。

> 详细手册：`docs/WALKTHROUGH.md`；路演 Q&A：`docs/presentation.md`；实验明细：`docs/experiments.md`；接口契约：`docs/interface.md`（v1.6）；过程记录：`docs/meeting/`。
