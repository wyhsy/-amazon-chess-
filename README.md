# -amazon-chess-

亚马逊棋人机博弈课程设计项目 | 肆如破竹小组

## 项目简介

基于 Python + Pygame 的亚马逊棋（Amazon Chess）人机对战游戏：完整棋规、Minimax + Alpha-Beta AI、人人/人机两种模式、三档难度、47 个自动化测试。

## 技术栈

- Python 3.9+
- Pygame
- Minimax + Alpha-Beta 剪枝
- pytest + GitHub Actions

## 快速开始

```powershell
git clone https://github.com/wyhsy/-amazon-chess-.git
cd "-amazon-chess-"
git checkout dev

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
python main.py --color black        # 人类执黑，AI 先手
```

操作：

- 左键点己方棋子 → 点蓝色高亮落点 → 点橙色高亮箭位；
- 右键 / ESC 退回上一步；
- R 重新开局；
- 非法操作只在状态栏提示，不崩溃。

测试与工具：

```powershell
.\.venv\Scripts\python.exe -m pytest -q          # 47 passed（Linux CI 全绿）
.\.venv\Scripts\python.exe tools\random_game.py 200
.\.venv\Scripts\python.exe tools\benchmark.py timing       # 深度/宽度耗时表
.\.venv\Scripts\python.exe tools\benchmark.py weight-timing # 权重耗时表
.\.venv\Scripts\python.exe tools\benchmark.py weights --max-plies 120  # 权重强度表
.\.venv\Scripts\python.exe tools\benchmark.py depths --max-plies 120   # 深度强度表
```

> 本机 Windows 若出现 pygame `SysFont` 的 `TypeError: expected str, bytes or os.PathLike object, not int`，属于 pygame 2.5.2 读取注册表字体的环境问题，只影响 `test_ui.py` 的 8 项用例，不影响游戏运行与 AI 相关 39 项测试。

> 一定要用 `.venv` 里的 Python。直接用系统 Python 会报 `ModuleNotFoundError: No module named 'pygame'`。

## 目录结构

```
- amazon-chess-/
├── main.py              # 入口：命令行参数 + 启动界面
├── board.py             # 棋盘常量、坐标换算、开局、字符画
├── rule.py              # 走法生成、合法性、落子/回溯、终局、领地
├── ai_eval.py           # 估值函数（5 个特征）与权重
├── ai_search.py         # Minimax + Alpha-Beta + 迭代加深 + 时限
├── ui.py                # Pygame 渲染、三段式点击、pve
├── test/
│   ├── test_rule.py     # 19 条：规则、边界、终局、随机对局
│   ├── test_eval.py     # 8 条：零和、纯函数、位置表
│   ├── test_search.py   # 10 条：合法走法、超时、权重、难度入口
│   ├── test_ui.py       # 8 条：无头点击状态机、pve
│   └── test_smoke.py    # 2 条：环境自检
├── tools/random_game.py # 控制台随机对局（无界面规则演示）
├── tools/benchmark.py   # 深度/权重强度与耗时对比实验
├── docs/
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
- **无法走子的一方判负**；若双方都无法走子则为和棋。
- 题目册只规定“行棋方法与皇后相同”，**没有马步**。
- `territory()`（领地/可活动格数）只给 AI 估值和界面显示用，**不用于判定胜负**。

> 规则的细节以课程题目册与 `docs/` 内说明为准；实现上以 `rule.py` 的测试用例为准。

## AI 设计概要

- **搜索**：Minimax + Alpha-Beta；按“移动 + 射箭”拆分搜索层，配合走法排序提升剪枝效率。
- **评估**：机动性、领地、位置权值、压迫分、空间连通性 5 个特征加权求和。
- **时限**：迭代加深 + `time_limit`；超时返回当前最优，绝不返回非法走法。
- **难度**：

| 档位 | 参数 | 开局耗时 |
| --- | --- | --- |
| easy | depth=1，候选 24 | 约 0.2 s |
| normal | depth=2，候选 48 | 约 1.6 s |
| hard | depth=2，根 160 / 内部 96 | 约 4.2 s（中后期通常 1 秒内） |

- **强度**：hard 双色胜 easy；hard 胜 normal（自对弈验证）。完整深度/权重对比见 `docs/experiments.md`。

## 开发进度

- [x] 仓库创建、协作规范（README / CONTRIBUTING / CI / 分支保护）
- [x] 接口契约冻结（`docs/interface.md` v1.0 → v1.1）
- [x] **M1 规则地基**：`board.py` + `rule.py` + 规则测试全绿
- [x] **M2 可玩**：两段式交互、pvp 完整一局、胜负/重开、非法提示
- [x] **M3 AI 接入**：Minimax + Alpha-Beta、pve 完整一局、三档难度
- [x] **AI 强度调优**：空间/压迫特征、hard 宽候选（2026-12-08）
- [x] **AI 速度优化**：评估函数约 5 倍提速、根排序复用、杀手/历史启发；hard 开局降到约 4 秒（2026-12-18）
- [x] **M4 实验数据**：不同深度/宽度的耗时与强度、不同权重的耗时与强度对比（见 `docs/experiments.md`）
- [ ] **M4 打磨**：报告定稿、演示彩排、README 截图/GIF

里程碑验收标准见 `docs/plan.md`。

## 文档索引

| 文档 | 用途 |
| --- | --- |
| `docs/WALKTHROUGH.md` | **从零到有完整手册**（原理 + 代码 + 踩坑） |
| `docs/experiments.md` | 深度/权重对比实验数据与复现命令 |
| `docs/PROGRESS.md` | **进度对接**（队友先看这个） |
| `docs/presentation.md` | 路演讲解稿 / 答辩 Q&A |
| `docs/interface.md` | 接口契约：棋盘、Move、模块签名 |
| `docs/plan.md` | 分工、里程碑、风险清单 |
| `docs/setup.md` | 环境搭建与常用 Git 操作 |
| `docs/meeting/` | 过程记录（M1/M2 验收、AI 强度调优） |
| `CONTRIBUTING.md` | 协作流程、分支与提交规范 |

## 环境要求

- Python 3.9 或更高（CI 覆盖 3.9 / 3.11）
- Windows / macOS / Linux
- 依赖见 `requirements.txt`、`requirements-dev.txt`
