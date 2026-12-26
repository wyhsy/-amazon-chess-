# -amazon-chess-

亚马逊棋人机博弈课程设计项目 | 肆如破竹小组

## 合并版快速开始

Windows 64 位压缩包（v1.3.0）请从 [GitHub Releases](https://github.com/wyhsy/-amazon-chess-/releases/latest) 下载：解压整个压缩包后双击 `AmazonChess.exe`（或「启动-普通/困难/专家/人人对战.bat」）。源码运行请先进入含 main.py 的目录。Linux 建议安装 Noto Sans CJK，Windows 默认使用微软雅黑。

默认人机普通档，白方先手。右侧可选择对战模式、执子和难度，点击「开始新对局」生效。已有走子时再按一次按钮确认。左键选棋、点蓝色落点、点橙色圆环射箭。右键或 Esc 撤销选择。U 悔棋，R 立即重开。AI 思考时也可悔棋或重开。

![界面](docs/AmazonChess.png)

### 源码启动

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1        # Windows PowerShell
# source .venv/bin/activate         # macOS / Linux
pip install -r requirements-dev.txt
```

运行：

```powershell
python main.py                      # 人机对战，普通难度，人类执白
python main.py --mode pvp           # 人人对战
python main.py --difficulty easy    # 简单 AI（约 0.2~0.4 秒/步）
python main.py --difficulty hard    # 困难 AI（开局约 4 秒/步，中后期通常 1 秒内）
python main.py --difficulty expert  # 专家 AI
python main.py --color black        # 人类执黑，AI 先手
```

测试与工具：

```powershell
.\.venv\Scripts\python.exe -m pytest -q          # 59 passed
.\.venv\Scripts\python.exe tools\random_game.py 200
.\.venv\Scripts\python.exe tools\benchmark.py timing       # 深度/宽度耗时表
.\.venv\Scripts\python.exe tools\benchmark.py weight-timing # 权重耗时表
.\.venv\Scripts\python.exe tools\benchmark.py weights --max-plies 120  # 权重强度表
.\.venv\Scripts\python.exe tools\benchmark.py depths --max-plies 120   # 深度强度表
.\.venv\Scripts\python.exe tools\difficulty_match.py --pair normal hard --openings 4  # 多开局难度验证
```

## 目录结构

```
- amazon-chess-/
├── main.py              # 入口：命令行参数 + 启动界面
├── board.py             # 棋盘常量、坐标换算、开局、字符画
├── rule.py              # 走法生成、合法性、落子/回溯、终局、领地
├── ai_eval.py           # 估值函数（6 个特征）与权重
├── ai_search.py         # Minimax + Alpha-Beta + 迭代加深 + 时限
├── ui.py                # Pygame 渲染、三段式点击、pve
├── test/
│   ├── test_rule.py     # 20 条：规则、边界、终局（无和棋）、随机对局
│   ├── test_eval.py     # 8 条：零和、纯函数、位置表
│   ├── test_search.py   # 10 条：合法走法、超时、权重、难度入口
│   ├── test_ui.py       # 12 条：无头点击状态机、pve、终局弹窗
│   ├── test_smoke.py    # 2 条：环境自检
│   └── test_integration.py # 7 条：完整对局、面板、后台搜索取消
├── tools/selfplay.py    # 自对弈
├── tools/random_game.py # 控制台随机对局（无界面规则演示）
├── tools/benchmark.py   # 深度/权重强度与耗时对比实验
├── tools/difficulty_match.py # 多开局难度强度验证
├── docs/
│   ├── REPORT-MATERIALS.md # 项目报告素材（综合）
│   ├── WALKTHROUGH.md   # 从零到有完整手册（先读这个）
│   ├── experiments.md   # 深度/权重对比实验数据
│   ├── PROGRESS.md      # 进度对接（队友看这个）
│   ├── presentation.md  # 路演讲解稿 / Q&A
│   ├── interface.md     # 接口契约
│   ├── plan.md          # 里程碑与分工
│   ├── setup.md         # 环境搭建与常用 Git 操作
│   └── meeting/         # 过程记录
├── .github/             # CI、Issue/PR 模板、CODEOWNERS
├── pytest.ini
├── requirements.txt
└── requirements-dev.txt
```

## 团队分工

| 角色 | 负责人 | 负责文件 | 主要工作 |
| --- | --- | --- | --- |
| 界面设计 | @guoyi1005 | `ui.py` | 棋盘与棋子渲染、三段式交互、提示、pve |
| 游戏规则 | @xiong681 | `board.py`、`rule.py`、`test/test_rule.py` | 棋盘模型、8 方向走法、终局、边界测试 |
| AI 算法 | @wyhsy | `ai_search.py`、`test/test_search.py`、`main.py` | Minimax、Alpha-Beta、迭代加深、时限 |
| 评估策略 | @qiqiyuexi | `ai_eval.py`、`test/test_eval.py`、`docs/` | 估值特征、权重调优、报告材料 |

> 当前由组长 @wyhsy 完成整合；路演时按上表分工讲解即可。模块归属见 `.github/CODEOWNERS`。

## 玩法与规则要点

亚马逊棋：10×10 棋盘，黑白各 4 个“亚马逊”。

- 一回合内，当前方**依次**完成：
  1. 移动一个己方亚马逊，走**皇后路线**（8 方向横竖斜任意距离，路径上不能有棋子或箭头）；
  2. 该亚马逊从落点**射出一支箭**（同样走皇后路线），箭头落点变成永久障碍。
- 已被占据（棋子或箭头）的格子不可通过、不可落子。
- 某方走完后，**轮到走子的一方无棋可走则判负**（题目册没有和棋条款；自己走完被困住不算输，要等轮到自己）。
- 题目册只规定“行棋方法与皇后相同”，**没有马步**。
- `territory()`（领地/可活动格数）只给 AI 估值和界面显示用，**不用于判定胜负**。

> 规则的细节以课程题目册与 `docs/` 内说明为准；实现上以 `rule.py` 的测试用例为准。

## AI 设计概要

- **搜索**：Minimax + Alpha-Beta；按“移动 + 射箭”拆分搜索层，配合走法排序提升剪枝效率。
- **评估**：机动性、领地、位置权值、压迫分、空间连通性、安全性 6 个特征加权求和。
- **时限**：迭代加深 + `time_limit`；超时返回当前最优，绝不返回非法走法。
- **难度**：

| 档位 | 搜索深度上限 | 目标时限 | 候选宽度（根/内部） | 说明 |
| --- | --- | --- | --- | --- |
| easy | 1 | 1 秒 | 24 | 仅位置权值（简化评估） |
| normal | 2 | 3 秒 | 48 | 完整评估 |
| hard | 2 | 5 秒 | 400 / 200 | 完整评估 |
| expert | 3 | 10 秒 | 1000 / 300（depth3 精修 32 / 200） | 先宽 depth2，再按 depth2 真实分数取前 32 根候选深度精修（内部 200） |

使用每次搜索独立的置换表、杀手走法与历史启发。2026-12-24 多开局复测（4 个随机 4 步开局 × 双色，每对 8 局）：**normal 8-0 easy，hard 7-1 normal**；2026-12-26 合并终局判定修正（题目册口径：轮到走子方无路可走判负，无和棋）与结束弹窗，并专项优化 expert（宽内部精修 + 根候选按 depth2 分数重排 + 搜索/评估提速），**expert 7-1 hard**；旧版本实验结果保留在 `docs/experiments.md`。

## 文档索引

| 文档 | 用途 |
| --- | --- |
| `docs/interface.md` | 接口契约 v1.6（含 `game_result(board, turn)` 终局修正、`weights`/`cancel`/`expert`/UI 面板与 expert 难度参数） |
| `docs/REPORT-MATERIALS.md` | **项目报告素材总汇**（写报告先看这份） |
| `docs/PROGRESS.md` | 当前进度对接（最新状态、运行、注意事项） |
| `docs/experiments.md` | 深度/权重/耗时对比实验数据 |
| `docs/WALKTHROUGH.md` | 从零到有手册（部分内容基于旧版，以代码为准） |
| `docs/presentation.md` | 路演讲解稿 / Q&A |
| `docs/playtest.md` | 队友试玩指南与反馈模板 |
| `docs/meeting/` | 过程记录 |
