# 亚马逊棋项目：从零到有完整手册

> 这份文档面向“想完整读懂并继续优化项目”的人。按顺序读，可以理解项目从规则、估值、搜索到界面的全部实现。
> 其他文档：`README.md`（快速开始）、`docs/presentation.md`（路演讲解稿）、`docs/PROGRESS.md`（进度对接）、`docs/interface.md`（接口契约）。

---

## 1. 项目概览

- **项目**：亚马逊棋（Amazon Chess）人机博弈程序，课程设计作品。
- **规则**：10×10 棋盘，黑白各 4 枚“亚马逊”；走法与国际象棋的**皇后**相同（8 方向任意距离），**没有马步**。
- **一回合**：先移动一枚己方棋子，再从落点射一支箭；箭头变成永久障碍。
- **胜负**：某方走完后，轮到走子的一方无任何合法走法，该方判负（题目册没有和棋条款）。领地只用于 AI 估值，**不判胜负**。
- **技术栈**：Python 3.9+、Pygame、pytest；AI 使用 Minimax + Alpha-Beta。
- **最终形态**：人人对战（pvp）、人机对战（pve，四档难度）、59 个自动化测试、完整路演材料与报告素材。

---

## 2. 从零到有的时间线

| 阶段 | 做了什么 | 关键决策/踩坑 |
| --- | --- | --- |
| M1 规则地基 | `board.py`、`rule.py`、13 条规则测试、控制台随机对局 | 棋盘用一维 `list[int]`；接口契约冻结 v1.0 |
| M2 可玩 | `ui.py` 两段式交互、胜负/重开、非法提示 | UI 不 import `ai_eval`；规则与 UI 解耦 |
| M3 AI 接入 | Minimax + Alpha-Beta、估值、pve、三档难度 | 开局 2176 条走法，全宽 depth=2 不可行；必须做候选裁剪 |
| M3 强度调优 | 新增空间/压迫特征、加宽 hard 候选 | depth=3 + 内部只留 16 条会“看得深但看得窄”，反而输给 depth=1 |
| 收尾 | 文档、测试、CI、路演讲解稿 | CI 的 ubuntu 3.9 用 `python:3.9` 容器绕过 setup-python 失败 |

---

## 3. 环境与运行

### 3.1 首次准备

```powershell
git clone https://github.com/wyhsy/-amazon-chess-.git
cd "-amazon-chess-"

python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
```

### 3.2 运行

```powershell
python main.py                      # 人机对战，普通难度，人类执白
python main.py --mode pvp           # 人人对战
python main.py --difficulty easy    # 简单 AI（约 0.7 秒/步）
python main.py --difficulty hard    # 困难 AI（开局约 4 秒/步，中后期通常 1 秒内）
python main.py --color black        # 人类执黑，AI 先手
```

操作：

- 左键点己方棋子 → 点蓝色高亮落点 → 点橙色高亮箭位；
- 右键 / ESC 退回上一步；
- R 重新开局；
- 非法操作只在状态栏提示，不崩溃。

### 3.3 测试与工具

```powershell
.\.venv\Scripts\python.exe -m pytest -q        # 59 项（规则/评估/搜索/UI/冒烟/集成）
.\.venv\Scripts\python.exe tools\random_game.py 200   # 无界面随机对局
```

> 一定要用 `.venv` 里的 Python。直接用系统 Python 会报 `ModuleNotFoundError: No module named 'pygame'`。

---

## 4. 目录与文件职责

```
.
├── board.py            # 棋盘常量、坐标换算、开局、字符画
├── rule.py             # 走法生成、合法性、落子/回溯、终局、领地
├── ai_eval.py          # 估值函数（5 个特征）与权重
├── ai_search.py        # Minimax + Alpha-Beta + 迭代加深 + 时限
├── ui.py               # Pygame 渲染、三段式点击、pve
├── main.py             # 命令行参数与启动
├── test/
│   ├── test_rule.py    # 19 条：规则、边界、终局、随机对局
│   ├── test_eval.py    # 8 条：零和、纯函数、位置表
│   ├── test_search.py  # 8 条：合法走法、超时、难度入口
│   ├── test_ui.py      # 8 条：无头点击状态机、pve
│   └── test_smoke.py   # 2 条：环境自检
├── tools/random_game.py# 控制台随机对局
├── docs/               # 文档（本文件、讲解稿、接口契约、进度）
├── .github/            # CI、Issue/PR 模板、CODEOWNERS
├── pytest.ini
├── requirements.txt
└── requirements-dev.txt
```

**依赖方向（单向）**：

```
            main.py
          /    |     \
      ui.py    |    ai_search.py
        \      |      /      \
         rule.py ← ai_eval.py
              \      /
             board.py
```

- `board.py` 只依赖标准库；
- `rule.py` 只依赖 `board`；
- `ai_eval.py` 依赖 `board`、`rule`；
- `ai_search.py` 依赖 `board`、`rule`、`ai_eval`；
- `ui.py` 依赖 `board`、`rule`、`ai_search`，**不 import `ai_eval`**；
- `main.py` 负责组装。

---

## 5. 规则与数据结构

### 5.1 一维棋盘

`board.py`：

```python
BOARD_SIZE = 10
CELL_COUNT = 100
EMPTY, BLACK, WHITE, ARROW = 0, 1, 2, 3
Board = list[int]          # board[r * 10 + c]
```

为什么用一维 list：

- `board[:]` 复制 100 个 int，AI 每层回溯都很快；
- 索引 `r * 10 + c` 是一次乘加；
- `board.count(ARROW)` 统计箭头很方便。

坐标约定：`(row, col)`，`row=0` 是最上面一行，`col=0` 是最左列。

标准开局：

| 颜色 | 位置 |
| --- | --- |
| 黑 | `(0,3)`、`(3,0)`、`(6,9)`、`(9,6)` |
| 白 | `(0,6)`、`(3,9)`、`(6,0)`、`(9,3)` |

### 5.2 走法结构

```python
Move = namedtuple("Move", "src dst arrow")
```

三段都是 `(row, col)`。一步棋 = 起点 → 落点 → 射箭位置。

---

## 6. 规则引擎（`rule.py`）

### 6.1 8 方向扫描

```python
DIRECTIONS = ((1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1))

def piece_targets(board, r, c):
    targets = []
    for dr, dc in DIRECTIONS:
        nr, nc = r + dr, c + dc
        while in_bounds(nr, nc):
            if board[idx(nr, nc)] != EMPTY:
                break          # 遇到棋子或箭头就停
            targets.append((nr, nc))
            nr += dr; nc += dc
    return targets
```

- 棋子移动和射箭规则相同，`shot_targets` 直接复用；
- `legal_moves` 枚举“每枚棋子 × 每个落点 × 每个箭位”，开局约 **2176 条**。

### 6.2 合法性

`is_legal(board, move, color)`：

1. 起点必须是己方棋子；
2. 落点必须在 `piece_targets` 里；
3. 临时移动棋子后，箭位必须在移动后的 `piece_targets` 里（箭不能射到自己落点）。

### 6.3 落子的两套 API

| API | 行为 | 用途 |
| --- | --- | --- |
| `apply_move(board, move, color)` | 返回新棋盘，不修改入参 | UI、测试、随机对局 |
| `do_move(board, move, color)` | 就地修改，返回 `(起点旧值, 落点旧值, 箭位旧值)` | AI 搜索 |
| `undo_move(board, move, color, old)` | 与 `do_move` 配对，完全还原 | AI 搜索 |

`do_move/undo_move` 是性能优化：每层只改 3 个格子，不复制整个棋盘。

### 6.4 终局

```python
def has_any_move(board, color):
    for 每枚己方棋子:
        if piece_targets(board, r, c):
            return True
    return False

def game_result(board, turn):
    """turn = 当前轮到走子的一方；轮到方无棋可走则对方胜。"""
    if has_any_move(board, turn):
        return None
    return BLACK_WIN if turn == WHITE else WHITE_WIN
```

关键优化：判断终局只看“棋子能不能移动”，不用看能否射箭。因为如果棋子能从 A 走到 B，A 移开后空出来，把箭射回 A 一定合法。

题目册第 3 条只看向**轮到走子的一方**：自己走完被困住不算输，要等轮到自己；没有和棋条款（双方都动不了时轮到的一方判负）。

`territory()` 只给 AI 估值和界面显示用，**不判胜负**。

---

## 7. 估值函数（`ai_eval.py`）

### 7.1 契约

```python
evaluate(board, color) -> int   # 正数对 color 有利
```

- **零和**：`evaluate(board, WHITE) == -evaluate(board, BLACK)`；
- **纯函数**：不修改棋盘；
- 不 import pygame。

实现技巧：永远以白方视角算一次，再按 `color` 取正负，零和天然成立。

### 7.2 五个特征

| 特征 | 含义 | 权重 |
| --- | --- | --- |
| `mobility` | 双方所有棋子可走格数之差 | 2.5 |
| `territory` | 双方棋子 8 邻域空格数之差 | 0.5 |
| `position` | 100 格位置表：中心 +8、边约 0、角 -8 | 0.5 |
| `pressure` | 可走格数低于 20 时的压迫分 | 3.0 |
| `space` | 棋子所在空区域连通块大小 | 2.0 |

公式（白方视角）：

```python
score = 2.5 * (white_mobility - black_mobility)
      + 0.5 * (white_territory - black_territory)
      + 0.5 * (white_position - black_position)
      + 3.0 * (pressure(black_mobility) - pressure(white_mobility))
      + 2.0 * (white_space - black_space)
```

其中 `pressure(m) = max(0, 20 - m)`。

### 7.3 为什么加 `space` 和 `pressure`

- 只看一步 `mobility` 太短视：棋子可能当前能走，但已经被箭头分割到小角落；
- `space` 用一次 BFS 把空格分成 8 邻接连通块，取每枚棋子邻域最大块的大小，能反映长期活动空间；
- `pressure` 在 mobility 低于 20 时加分，让 AI 在空间开始紧张时就警觉，而不是等到快被围死。

性能：优化后评估约 **0.084 ms/次**（旧实现约 0.42 ms）；预计算 8 邻接与 8 方向射线，一次扫描同时算双方 mobility，一次邻接表 BFS 同时算双方 space；与原实现在 280 个随机局面上逐项一致。

---

## 8. 搜索算法（`ai_search.py`）

### 8.1 Minimax / negamax

- 我方走棋取最大分，对方走棋取最小分；
- 代码用 negamax：`score = -search(对方)`；
- 叶子节点用 `evaluate(board, color) + TEMPO` 打分。

`TEMPO = 20` 是给“当前走棋方”的固定小奖励，缓解奇数深度搜索的奇偶偏差。

### 8.2 Alpha-Beta

维护窗口 `[alpha, beta]`，`alpha >= beta` 时剪枝。走法排序越接近最优，剪枝越多。

### 8.3 为什么不能全宽搜索

- 开局一方 2176 条走法；
- 全宽 depth=2 叶节点约 400 万；
- Python 每个叶节点还要估值，几秒内不可能完成。

### 8.4 主要工程优化

1. **分步生成**：`piece_targets + shot_targets` 惰性生成，不一次性构造几千个 `Move`；
2. **就地回溯**：`do_move/undo_move`，每层只改 3 个格子；
3. **迭代加深**：depth 1 → 2，超时返回上一层最优；
4. **时限控制**：每 512 节点检查 `perf_counter()`，超时抛 `_Timeout`；
5. **走法排序 + 候选裁剪**：
   - 根节点：对每条走法做一次静态估值并按分数降序；排序在 `search` 开头只做一次，迭代加深各层复用，本层完成后再把最优走法移到最前；
   - 内部节点：按“中心度 + 杀手走法 + 历史启发”排序，取前 `inner_limit` 条；
   - `candidate_limit` 控制根节点，`inner_limit` 控制内部节点；
   - 超时则退回已评估候选或原合法走法，保证不返回 `None`/非法走法。
6. **评估预计算**：预计算邻接表与 8 方向射线，单次评估从约 0.42 ms 降到约 0.084 ms。

### 8.5 难度参数

```python
easy:   depth=1, time_limit=1.0,  candidate_limit=24,
        weights={safety:0, mobility:0, territory:0, pressure:0, space:0}  # 仅位置权值
normal: depth=2, time_limit=3.0,  candidate_limit=48
hard:   depth=2, time_limit=5.0,  candidate_limit=400, inner_limit=200
expert: depth=3, time_limit=10.0, candidate_limit=1000, inner_limit=300,
        deep_candidate_limit=32, deep_inner_limit=64  # 宽 depth2 后做 depth3 精修
```

实测（本机 Python 3.11，标准开局；`docs/experiments.md` 含各深度/宽度明细）：

| 档位 | 开局耗时 | 完成深度 |
| --- | --- | --- |
| easy | 约 0.14 s | depth 1（简化评估） |
| normal | 约 0.26 s | depth 2 |
| hard | 约 1.16 s | depth 2 |
| expert | 约 4.09 s | depth 3（深度精修） |

强度验证（2026-12-24，4 个随机 4 步开局 × 双色，每对 8 局）：

- **normal 8-0 easy**；
- **hard 7-1 normal**；
- **expert 6-2 hard**。

> 关键踩坑：早期版本尝试 depth=3 + 内部只留 16 条候选，结果“看得深但看得窄”，实战反而输给 depth=1；2026-12-24 复测又发现 depth3 48/48、d3 64/48、d4 24/24 对 normal 只有 4-4、5-3、5-3，而 depth2 根400/内部200 能 7-1 胜 normal。**当前实现下宽度比“窄而深”更有效**；expert 用宽 depth2 保证下限，再用剩余时间对前 32 个根候选做 depth3 精修。复现：`tools/difficulty_match.py --pair normal hard --openings 4`。

---

## 9. 界面状态机（`ui.py`）

### 9.1 三段点击

```
点击己方棋子  → selected，高亮所有 piece_targets（蓝）
点击合法落点  → pending_move，高亮所有箭位（橙）
点击合法箭位  → apply_move、切换 turn、清空状态
```

- 同一棋子再点一次取消选中；
- 右键 / ESC 退回上一步；
- R 重新开局。

### 9.2 非法提示

点到对方棋子、路径被挡、箭射到自己脚下等，写状态栏 `self.message`，不抛异常、不崩溃。

### 9.3 pve

```
人类落子 → 轮到 AI → 状态栏“AI 思考中…” + 刷新画面
        → search_by_difficulty(...)
        → AI 落子、切回人类
```

hard 档开局会卡约 4 秒（同步搜索），状态栏会提前显示提示。如果后续要完全流畅，可以把搜索放到线程里。

---

## 10. 测试体系

| 文件 | 数量 | 覆盖 |
| --- | --- | --- |
| `test/test_rule.py` | 20 | 开局、走法数、穿子、箭位、do/undo、围死与终局、50 步随机对局 |
| `test/test_eval.py` | 8 | 零和、纯函数、空棋盘、位置表、中心/角落 |
| `test/test_search.py` | 10 | 合法走法、无路可走、不修改棋盘、超时、候选裁剪、自定义权重、难度入口 |
| `test/test_ui.py` | 12 | 无头点击状态机、非法点击、取消、重开、pve AI 走棋、终局弹窗 |
| `test/test_smoke.py` | 2 | 环境自检 |
| `test/test_integration.py` | 7 | 完整对局、四档后台搜索、重开/悔棋取消搜索 |

运行：

```powershell
.\.venv\Scripts\python.exe -m pytest -q    # 59 项（规则20+评估8+搜索10+UI12+冒烟2+集成7）
```

无头 UI 测试通过 `SDL_VIDEODRIVER=dummy` 创建窗口，不弹真实界面。

---

## 11. 关键设计决策与踩坑

1. **一维数组**：复制/回溯快，AI 每层都要用。
2. **不可变 + 就地回溯两套 API**：UI 用 `apply_move` 不易写错，AI 用 `do_move/undo_move` 提速。
3. **无马步**：题目册只规定皇后走法；不要被 README 旧版本误导。
4. **领地不判胜负**：胜负只看 `has_any_move`；`territory` 只是估值特征。
5. **depth=3 窄候选失败**：选择搜索盲区会让 AI 低估对手威胁；宁可用 depth=2 + 宽候选。
6. **`space` 性能**：最初白/黑各做一次 BFS，导致 easy 1 秒内连 depth=1 都跑不完；改为一次 BFS 同时算双方。
7. **CRLF/LF**：`board.py` 历史提交是 CRLF，和 `.gitattributes` 的 LF 冲突；曾导致 PR 整文件冲突。
8. **CI ubuntu 3.9**：`setup-python` 在 ubuntu-24.04 下载 3.9 失败；改用 `python:3.9` 容器。
9. **先手/后手偏差**：搜索深度/评估权重会改变黑白平衡；加 `TEMPO` 并做双色对局验证，不能只看单色。

---

## 12. 演示流程

### 12.1 演示前

```powershell
.\.venv\Scripts\python.exe -m pytest -q    # 共 59 项；本地全绿（无头 UI）
```

准备一局 pvp、一局 pve 的录屏备份，防止现场环境问题。

### 12.2 pvp

```powershell
.\.venv\Scripts\python.exe main.py --mode pvp
```

- 白棋 (0,6) → 蓝色落点 → 橙色箭位；
- 故意点非法位置 → 状态栏提示；
- R 重开。

### 12.3 pve

```powershell
.\.venv\Scripts\python.exe main.py --difficulty hard
```

- 人类走一步；
- 状态栏“AI 思考中…”，开局约 4 秒；
- AI 自动移动 + 射箭。

如果现场不想等，用 `--difficulty normal`（约 1.6 秒/步）。

### 12.4 无界面规则演示

```powershell
.\.venv\Scripts\python.exe tools\random_game.py 200
```

---

## 13. 继续优化方向

| 方向 | 收益 | 成本 |
| --- | --- | --- |
| 置换表（根排序缓存 / 杀手/历史启发已完成） | 进一步减少重复搜索 | 中 |
| 搜索放线程 | UI 不再卡顿 | 低 |
| 扩大权重自对弈样本 | 找到更稳的黑白平衡（初版见 `docs/experiments.md`） | 低（但需要多局对弈） |
| 开局库 | 避免开局弱手 | 低 |
| 更多评估特征（连通性、箭头封锁） | 提升中后期判断 | 中 |
| 线程/进度条、悔棋、动画 | 演示体验 | 低 |

---

## 14. 代码阅读路线

1. `board.py`：`initial_board`、`idx`、`rc`；
2. `rule.py`：`piece_targets` → `legal_moves` → `do_move/undo_move` → `has_any_move`；
3. `ai_eval.py`：`DEFAULT_WEIGHTS` → `_mobility_pair` → `_space_pair` → `evaluate`；
4. `ai_search.py`：`_iter_moves` → `_negamax` → `_search_root` → `search`；
5. `ui.py`：`click_cell` → `_apply_move` → `_ai_move` → `run`；
6. `test/`：先看 `test_rule.py`，再看 `test_search.py` 和 `test_ui.py`。

---

## 15. 一句话总结

**规则用一维棋盘 + 8 方向扫描；估值用 6 个特征；搜索用 negamax + Alpha-Beta + 迭代加深 + 宽候选裁剪；界面用三段式点击；测试覆盖规则、估值、搜索、UI、集成五层。**
