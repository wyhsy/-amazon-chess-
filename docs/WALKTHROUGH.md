# 亚马逊棋项目：从零到有完整手册

> 这份文档面向“想完整读懂并继续优化项目”的人。按顺序读，可以理解项目从规则、估值、搜索到界面的全部实现。
> 其他文档：`README.md`（快速开始）、`docs/presentation.md`（路演讲解稿）、`docs/PROGRESS.md`（进度对接）、`docs/interface.md`（接口契约）。

---

## 1. 项目概览

- **项目**：亚马逊棋（Amazon Chess）人机博弈程序，课程设计作品。
- **规则**：10×10 棋盘，黑白各 4 枚“亚马逊”；走法与国际象棋的**皇后**相同（8 方向任意距离），**没有马步**。
- **一回合**：先移动一枚己方棋子，再从落点射一支箭；箭头变成永久障碍。
- **胜负**：轮到某方时无任何合法走法，该方判负；双方都无路可走为和棋。领地只用于 AI 估值，**不判胜负**。
- **技术栈**：Python 3.9+、Pygame、pytest；AI 使用 Minimax + Alpha-Beta。
- **最终形态**：人人对战（pvp）、人机对战（pve，三档难度）、47 个自动化测试、完整路演材料。

---

## 2. 从零到有的时间线

| 阶段 | 做了什么 | 关键决策/踩坑 |
| --- | --- | --- |
| M1 规则地基 | `board.py`、`rule.py`、13 条规则测试、控制台随机对局 | 棋盘用一维 `list[int]`；接口契约冻结 v1.0 |
| M2 可玩 | `ui.py` 两段式交互、胜负/重开、非法提示 | UI 不 import `ai_eval`；规则与 UI 解耦 |
| M3 AI 接入 | Minimax + Alpha-Beta、估值、pve、三档难度 | 开局 2176 条走法，全宽 depth=2 不可行；必须做候选裁剪 |
| M3 强度调优 | 新增空间/压迫特征、加宽 hard 候选 | depth=3 + 内部只留 16 条会“看得深但看得窄”，反而输给 depth=1 |
| 收尾 | 文档、测试、CI、路演讲解稿 | CI 的 ubuntu 3.9 用 `python:3.9` 容器绕过 setup-python 失败 |
| 体验优化 | 根排序缓存、后台线程、悔棋、最后一步标记 | hard 10s→5s，窗口不卡；测试 47 |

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
python main.py --difficulty hard    # 困难 AI（开局约 5 秒/步，中后期 1~2 秒）
python main.py --color black        # 人类执黑，AI 先手
```

操作：

- 左键点己方棋子 → 点蓝色高亮落点 → 点橙色高亮箭位；
- 右键 / ESC 退回上一步；
- U 悔棋（pve 自动撤到人类回合）；
- R 重新开局；
- 最后一步用绿色边框标出；
- 非法操作只在状态栏提示，不崩溃。

### 3.3 测试与工具

```powershell
.\.venv\Scripts\python.exe -m pytest -q        # 47 passed
.\.venv\Scripts\python.exe tools\random_game.py 200   # 无界面随机对局
```

> 一定要用 `.venv` 里的 Python。直接用系统 Python 会报 `ModuleNotFoundError: No module named 'pygame'`。

---

## 4. 目录与文件职责

```
.
├── board.py            # 棋盘常量、坐标换算、开局、字符画
├── rule.py             # 走法生成、合法性、落子/回溯、终局、领地
├── ai_eval.py          # 估值函数（6 个特征）与权重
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

def game_result(board):
    white_can = has_any_move(board, WHITE)
    black_can = has_any_move(board, BLACK)
    if not white_can and not black_can: return DRAW
    if not white_can: return BLACK_WIN
    if not black_can: return WHITE_WIN
    return None
```

关键优化：判断终局只看“棋子能不能移动”，不用看能否射箭。因为如果棋子能从 A 走到 B，A 移开后空出来，把箭射回 A 一定合法。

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

### 7.2 六个特征

| 特征 | 含义 | 权重 |
| --- | --- | --- |
| `mobility` | 双方所有棋子可走格数之差 | 2.5 |
| `territory` | 双方棋子 8 邻域空格数之差 | 0.5 |
| `position` | 100 格位置表：中心 +8、边约 0、角 -8 | 0.5 |
| `pressure` | 可走格数低于 20 时的压迫分 | 3.0 |
| `space` | 棋子所在空区域连通块大小 | 2.0 |
| `safety` | mobility≤4 的棋子逐级惩罚（避免被压缩/围死） | 12.0 |

公式（白方视角）：

```python
score = 2.5 * (white_mobility - black_mobility)
      + 0.5 * (white_territory - black_territory)
      + 0.5 * (white_position - black_position)
      + 3.0 * (pressure(black_mobility) - pressure(white_mobility))
      + 2.0 * (white_space - black_space)
      + 12.0 * (black_vuln - white_vuln)
```

其中 `pressure(m) = max(0, 20 - m)`，`vuln = sum(max(0, 5 - mobility))`。

### 7.3 为什么加 `space`、`pressure` 和 `safety`

- 只看一步 `mobility` 太短视：棋子可能当前能走，但已经被箭头分割到小角落；
- `space` 用一次 BFS 把空格分成 8 邻接连通块，取每枚棋子邻域最大块的大小，能反映长期活动空间；
- `pressure` 在 mobility 低于 20 时加分，让 AI 在空间开始紧张时就警觉，而不是等到快被围死；
- `safety` 对 mobility≤4 的棋子逐级惩罚，避免 AI 把自己的棋子一步步封死（人类最容易利用的弱点）。

性能：评估约 **0.08 ms/次**（预计算 8 邻接表；`_space_pair` 一次 BFS 同时算黑白，`_territory_pair` / `_position_pair` / `_mobility_stats` 均一次遍历算双方）。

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
- Python 每个叶节点还要估值，3 秒内不可能完成。

### 8.4 五个工程优化

1. **分步生成**：`piece_targets + shot_targets` 惰性生成，不一次性构造几千个 `Move`；
2. **就地回溯**：`do_move/undo_move`，每层只改 3 个格子；
3. **迭代加深**：depth 1 → 2，超时返回上一层最优；
4. **时限控制**：每 512 节点检查 `perf_counter()`，超时抛 `_Timeout`；
5. **走法排序 + 候选裁剪**：
   - 根节点：对每条走法做一次静态估值，按分数降序；
   - 内部节点：按落点/箭位中心度排序；
   - `candidate_limit` 控制根节点，`inner_limit` 控制内部节点。

### 8.5 难度参数

```python
easy:   depth=1, time_limit=1.0,  candidate_limit=24
normal: depth=2, time_limit=3.0,  candidate_limit=160, inner_limit=96
hard:   depth=2, time_limit=6.0,  candidate_limit=160, inner_limit=96
expert: depth=3, time_limit=10.0, candidate_limit=160, inner_limit=96
```

实测（本机 Python 3.11，标准开局）：

| 档位 | 开局耗时 | 完成深度 |
| --- | --- | --- |
| easy | 0.6~0.8 s | depth 1 |
| normal | 约 3 s | 开局 depth 1；中后期走法减少后可到 depth 2 |
| hard | 约 5.5 s | depth 2（6 秒内完成） |
| expert | 约 10 s | 通常 depth 2；后期走法少时尝试 depth 3 |

强度验证（2026-12-11 加速后）：

- normal 执白 vs easy：白胜，60 步，评估 +389；
- easy 执白 vs normal（depth2 黑方）：白胜，82 步，评估 +23（depth2 对弱对手偏保守）；
- 黑方用 depth1 宽候选：黑胜，37 步，评估 −470。

> hard / expert 使用同一套特征和更长时间；比赛/人类对局建议 depth2/3 档。

> 关键踩坑：曾尝试 depth=3 + 内部只留 16 条候选，结果“看得深但看得窄”，漏掉对手关键回应，实战反而输给 depth=1。**候选宽度比盲目加深更重要。**

> 体验优化：根节点排序只做一次（iteration 各层复用）；搜索放到后台线程，窗口不卡，状态栏显示计时。置换表（Zobrist）已接入，供更深搜索使用。

> 2026-12-11 性能加速：`rule.py` 预计算皇后射线、`ai_eval.py` 预计算邻接表并合并遍历，评估从约 0.25ms 降到约 0.08ms；hard 6 秒可完成 depth2，expert 10 秒通常 depth2、后期尝试 depth3。

> 注意：在当前评估下，depth2 面对弱对手时偏保守（容易输给贪心的 easy 白方）；depth1 宽候选对弱对手更强。比赛/人类对局建议用 hard 或 expert。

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
- U 悔棋；
- R 重新开局。

### 9.2 非法提示

点到对方棋子、路径被挡、箭射到自己脚下等，写状态栏 `self.message`，不抛异常、不崩溃。

### 9.3 pve

```
人类落子 → 轮到 AI → 启动后台线程
        → 主循环继续绘制，状态栏“AI 思考中… x.xs / 5s”
        → search_by_difficulty(...) 完成后应用走法、切回人类
```

搜索在 `threading.Thread` 中运行，窗口不会卡死；如果期间按 R 重开，旧线程结果会被丢弃。

---

## 10. 测试体系

| 文件 | 数量 | 覆盖 |
| --- | --- | --- |
| `test/test_rule.py` | 19 | 开局、走法数、穿子、箭位、do/undo、围死、和棋、50 步随机对局 |
| `test/test_eval.py` | 8 | 零和、纯函数、空棋盘、位置表、中心/角落 |
| `test/test_search.py` | 8 | 合法走法、无路可走、不修改棋盘、超时、候选裁剪、难度入口 |
| `test/test_ui.py` | 10 | 无头点击状态机、非法点击、取消、重开、pve AI 走棋、悔棋 |
| `test/test_smoke.py` | 2 | 环境自检 |

运行：

```powershell
.\.venv\Scripts\python.exe -m pytest -q    # 47 passed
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
.\.venv\Scripts\python.exe -m pytest -q    # 确认 47 passed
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
- 状态栏“AI 思考中… x.xs / 5s”，开局约 5 秒；
- AI 自动移动 + 射箭。

如果现场不想等，用 `--difficulty normal`（约 3 秒/步）。

### 12.4 无界面规则演示

```powershell
.\.venv\Scripts\python.exe tools\random_game.py 200
```

---

## 13. 继续优化方向

| 方向 | 收益 | 成本 |
| --- | --- | --- |
| 置换表 | 缓存重复局面，5 秒内搜索更深 | 中 |
| 杀手走法 / 历史启发 | 提高剪枝率，间接提升强度 | 中 |
| 权重实验 | 找到更稳的黑白平衡 | 低（但需要多局对弈） |
| 开局库 | 避免开局弱手 | 低 |
| 更多评估特征（箭头封锁、连通性） | 提升中后期判断 | 中 |
| 动画、音效、AI 思考进度条 | 演示体验 | 低 |

---

## 14. 代码阅读路线

1. `board.py`：`initial_board`、`idx`、`rc`；
2. `rule.py`：`piece_targets` → `legal_moves` → `do_move/undo_move` → `has_any_move`；
3. `ai_eval.py`：`DEFAULT_WEIGHTS` → `_mobility_stats` → `_space_pair` → `evaluate`；
4. `ai_search.py`：`_iter_moves` → `_negamax` → `_search_root` → `search`；
5. `ui.py`：`click_cell` → `_apply_move` → `_ai_move` → `run`；
6. `test/`：先看 `test_rule.py`，再看 `test_search.py` 和 `test_ui.py`。

---

## 15. 一句话总结

**规则用一维棋盘 + 8 方向扫描；估值用 6 个特征；搜索用 negamax + Alpha-Beta + 置换表 + 迭代加深 + 宽候选裁剪；界面用三段式点击；测试覆盖规则、估值、搜索、UI 五层。**
