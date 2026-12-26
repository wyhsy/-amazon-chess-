# 接口契约（Interface Contract）

> **这是全队最重要的文档。** `ui.py`、`ai_search.py`、`ai_eval.py` 都建立在 `board.py` / `rule.py` 的公开接口之上。
> 任何人改动本文件描述的接口，都必须走第 6 节的变更流程。
>
> 状态：**已冻结 v1.6（2026-12-26，expert 难度专项强化）**——第 1 节的 5 个决策点沿用 v1.0；v1.1 修正 `ai_eval` 依赖方向；v1.2 同步合并版新增的 `weights`/`cancel`/`expert`/UI 面板接口；v1.3 更新候选宽度；v1.4 新增 `deep_candidate_limit`/`deep_inner_limit`；v1.5 `game_result(board, turn)` 终局修正（无和棋）；v1.6 expert 深度精修内部候选 64→200，根候选按 depth2 真实分数重排，并做 `has_any_move`/走法生成/排序/空间评估性能优化（接口签名不变）。
> 如需调整接口，走第 8 节的变更流程（由组长评估后统一同步给队友）。

---

## 1. 已冻结的决策点（v1.1）

| # | 决策点 | 结论（v1.0 冻结） | 理由 |
| --- | --- | --- | --- |
| D1 | 棋盘表示 | **一维 `list[int]`，长度 100，索引 `r * 10 + c`** | 拷贝/哈希极快（AI 搜索每步都要复制棋盘），比 10×10 嵌套 list 快得多 |
| D2 | 坐标顺序 | **`(row, col)`，row=0 为最上面一行，col=0 为最左列** | 与打印输出、二维思维一致；渲染时 `x=col, y=row` |
| D3 | 走法结构 | **`Move = namedtuple("Move", "src dst arrow")`**，三个元素都是 `(row, col)` | 可读、可解包、比自定义类轻；`from` 是关键字，不能作字段名 |
| D4 | 走法生成粒度 | **两种都提供**：`legal_moves()` 一次性生成全部完整走法（UI/测试用）、`piece_targets()` + `shot_targets()` 分步生成（AI 搜索用，可按需剪枝） | UI 要方便，AI 要性能和剪枝空间 |
| D5 | 棋盘可变性 | **`apply_move()` 返回新棋盘（不可变语义）**；AI 内部若性能不足，另用 `do_move()` / `undo_move()` 就地回溯 | 不可变语义最不容易写出 bug；回溯版是纯性能优化，接口分开以免污染语义 |

**以上为组长定稿结论，直接执行，不要在 PR 里重新争论。** 真有必要调整，走第 8 节流程。

## 2. 棋盘数据模型（`board.py`）

```python
BOARD_SIZE = 10
CELL_COUNT = BOARD_SIZE * BOARD_SIZE   # 100

# 格子取值：只用这 4 个常量，禁止裸写 0/1/2/3
EMPTY = 0
BLACK = 1
WHITE = 2
ARROW = 3

Board = list[int]          # 长度 100，board[r * BOARD_SIZE + c]

def idx(r: int, c: int) -> int                  # (r, c) -> 一维下标
def rc(i: int) -> tuple[int, int]               # 一维下标 -> (r, c)
def in_bounds(r: int, c: int) -> bool           # 坐标是否在棋盘内
def at(board: Board, r: int, c: int) -> int     # 取格子内容；越界返回 -1
def clone(board: Board) -> Board                # 浅拷贝一维 list，O(100)
def initial_board() -> Board                    # 标准开局
def empty_board() -> Board                      # 全空棋盘（测试与工具用）
def count(board: Board, value: int) -> int      # 统计某类格子数量
def to_text(board: Board) -> str                # 渲染成字符画（调试/演示用）
```

**标准开局布局**（`(row, col)`，0 起）：

| 颜色 | 亚马逊所在格 |
| --- | --- |
| BLACK | `(0, 3)`、`(3, 0)`、`(6, 9)`、`(9, 6)` |
| WHITE | `(0, 6)`、`(3, 9)`、`(6, 0)`、`(9, 3)` |

> ⚠️ **标准开局以课程题目册/老师给的图示为准**（行 0 在顶还是底、黑白谁在哪个角）。
> 组长核对后把结论写成 `test/test_rule.py::test_initial_board` 的断言；之后一律以测试为准，禁止口头约定漂移。
> 若图示与上表不一致，以图示为准并更新本文件。

## 3. 规则引擎（`rule.py`）

```python
WHITE_WIN = 1
BLACK_WIN = -1

def piece_targets(board: Board, r: int, c: int) -> list[tuple[int, int]]:
    """单个棋子的可移动目标格（皇后 8 方向直线），不包含射箭。
    注意：r,c 上不是棋子时返回空列表。"""

def shot_targets(board: Board, r: int, c: int) -> list[tuple[int, int]]:
    """从 (r, c) 射箭的可选落点（规则与移动完全相同：皇后 8 方向直线）。"""

def legal_moves(board: Board, color: int) -> list[Move]:
    """生成该方全部合法完整走法（移动 + 射箭）。开局量级为数千条，注意性能。"""

def is_legal(board: Board, move: Move, color: int) -> bool:
    """校验一条完整走法是否合法（供 UI 与测试使用）。"""

def apply_move(board: Board, move: Move, color: int) -> Board:
    """返回走完后的新棋盘，不修改入参 board。"""

def do_move(board: Board, move: Move, color: int) -> tuple:
    """就地执行走法，返回三元组 (原起点值, 原落点值, 原箭位值)，供 undo_move 复原。"""

def piece_targets(board: Board, r: int, c: int) -> list[tuple[int, int]]:
    """单个棋子的可移动目标格（皇后 8 方向直线），不包含射箭。**r,c 上不是棋子时返回空列表。**"""

def undo_move(board: Board, move: Move, color: int, old: tuple) -> None:
    """与 do_move 配对，恢复棋盘；old 即 do_move 返回的三元组。"""

def has_any_move(board: Board, color: int) -> bool:
    """该方是否还有棋可走（用于终局判定，应比 legal_moves 早退更高效）。"""

def territory(board: Board) -> tuple[int, int]:
    """(黑方领地, 白方领地)：每枚棋子 8 方向紧邻空格各记 1 分；只作估值特征与界面显示用，不判定胜负。"""

def game_result(board: Board, turn: int) -> int | None:
    """turn=当前轮到走子的一方（WHITE / BLACK）。
    None=未结束；轮到方无棋可走时返回对方胜（WHITE_WIN / BLACK_WIN）。题目册无和棋条款。"""
```

**规则要点（实现时必须逐条写测试）**：

1. 一回合 = **先移动己方亚马逊，再从落点射箭**，两段都走皇后路线（8 方向直线；题目册未规定马步，因此不实现），路径上不能有障碍（棋子或箭头）。
2. 射箭落点从落点出发计算，**箭不能射到自己所在格**。
3. 棋子和箭头占据的格子：不可通过、不可落子。
4. 某方走完后，轮到走子的一方（`turn`）`has_any_move` 为 `False` 时该方判负；题目册没有和棋条款（自己走完被困住不算输，要等轮到自己；双方都无法走子时轮到的一方判负）。
5. 胜负只按第 4 条判定；`territory()` 仅供 AI 估值与界面显示，**不用于判定胜负**（题目册没有这条规则）。

## 4. 估值函数（`ai_eval.py`）

```python
DEFAULT_WEIGHTS: dict[str, float] = {...}

def evaluate(board: Board, color: int) -> int:
    """返回局面分数，正数表示对 color 有利，负数不利。"""

class Evaluator:
    def __init__(self, weights: dict[str, float] | None = None) -> None: ...
    def evaluate(self, board: Board, color: int) -> int: ...
```

**硬约束**：

- **零和一致性**：对任意棋盘，`evaluate(board, WHITE) == -evaluate(board, BLACK)`。写进测试。
- 建议特征集（可增减，但改动需与 AI 组同步）：机动性（双方可走格数之差）、领地差、棋子中心/边角权值、连通性与空间分割。
- 评估函数必须是纯函数，**不允许修改传入的 board**，也不允许 import pygame。

> **v1.1 变更**：允许 `ai_eval.py` import `rule`，直接复用 `piece_targets()` / `territory()` 等纯规则特征。
> 依赖方向仍是 DAG（`ai_eval → rule → board`），不会形成循环；这样避免在估值里重复实现规则逻辑，也避免两处实现漂移。

## 5. 搜索（`ai_search.py`）与界面（`ui.py`）

```python
# ai_search.py
def search(
    board: Board,
    color: int,
    depth: int = 2,
    time_limit: float | None = 3.0,
    candidate_limit: int | None = 32,
    inner_limit: int | None = None,
    weights: dict | None = None,
    cancel=None,
    deep_candidate_limit: int | None = None,
    deep_inner_limit: int | None = None,
) -> Move | None:
    """返回该方最佳走法；无棋可走返回 None。超时返回当前已知最优。

    candidate_limit: 根节点最多展开的候选走法数
    inner_limit:     内部节点最多展开的候选走法数（None 表示沿用 candidate_limit）
    weights:         自定义评估权重；None 使用 ai_eval.DEFAULT_WEIGHTS
    cancel:          可取消对象（threading.Event 等）；被 set 时尽快中止搜索
    deep_candidate_limit / deep_inner_limit: d>=3 时使用的根/内部候选上限
                     （expert 用来做“宽 depth2 + depth3 精修”）
    """

DIFFICULTY_SETTINGS: dict[str, dict]   # easy / normal / hard / expert -> search 参数
# 当前默认（2026-12-26 v1.6）：easy(1,1s,24,仅位置权值)、normal(2,3s,48)、
# hard(2,5s,根400/内部200)、expert(3,10s,根1000/内部300 + depth3精修32/200)；
# 多开局复测 normal 8-0 easy、hard 7-1 normal、expert 7-1 hard。

def search_by_difficulty(
    board: Board, color: int, difficulty: str = "normal", cancel=None
) -> Move | None:
    """按难度档位调用 search；ui.py 直接使用这个函数。"""

# ui.py
LEVELS = {"easy": "简单", "normal": "普通", "hard": "困难", "expert": "专家"}

class GameUI:
    def __init__(self, mode: str = "pve", human_color: int = WHITE,
                 difficulty: str = "normal") -> None: ...
    def run(self) -> None:
        """进入主循环，阻塞直到退出。"""
    def controls(self) -> list:
        """返回控制面板按钮：(rect, group, value, label) 列表，供界面/集成测试使用。"""

# 后台搜索：GameUI.ai_result 是 concurrent.futures.Future；GameUI.stop_search 是 threading.Event。

# main.py
def main() -> None:
    """参数：--mode pvp|pve、--difficulty easy|normal|hard|expert、
    --color white|black、--smoke-test（绘制一帧后退出）。"""
```

## 6. 依赖方向（单向，禁止反向 import）

```
        main.py
       /   |    \
    ui.py  |     ai_search.py
      \    |      /      \
       rule.py ← ai_eval.py
           \      /
          board.py          ← 谁都不允许依赖 ui
```

| 模块 | 允许 import | 禁止 import |
| --- | --- | --- |
| `board.py` | 仅标准库 | 其它所有项目模块 |
| `rule.py` | `board` | `ui`、`ai_*` |
| `ai_eval.py` | `board`、`rule` | `ui`、`ai_search`（禁止反向依赖） |
| `ai_search.py` | `board`、`rule`、`ai_eval` | `ui` |
| `ui.py` | `board`、`rule`、`ai_search` | `ai_eval`（估值细节属于 AI 组） |
| `main.py` | 全部 | — |

**禁止 `rule.py` / `board.py` / `ai_eval.py` / `ai_search.py` 中 import pygame**——保证这些模块能在无图形环境的 CI 里被测试。

## 7. 性能约定（Python 写棋类搜索的生死线）

- 棋盘复制一律用 `board[:]` 或 `list.copy()`，**禁止 `copy.deepcopy`**。
- AI 搜索优先使用 `do_move` / `undo_move` 就地回溯，避免每层复制。
- 单步思考时间上限默认 3 秒，通过 `time_limit` 控制，超时返回当前最优（不能卡住界面）。
- 建议在第 1 周先写一个性能基线脚本（临时文件，不入库）测量：`legal_moves()` 生成耗时、单层搜索节点数，用来决定是否需要置换表/走法排序优化。

## 8. 接口变更流程

接口由**组长统一维护**（本文件是唯一口径）：

1. 队友如果认为某个接口需要改，先在群里说明理由，**不要直接改别人的模块签名**。
2. 组长确认后，在 GitHub 开一个 Issue（标题以 `[interface]` 开头），写清改什么、为什么、影响谁。
3. 修改代码 + **同一 PR 内更新本文件**（版本号 +1，并在第 9 节登记）。
4. 排查并同步所有调用点：`grep -rn "被改的函数名" .`
5. 合并后，组长把变更点直接发给受影响模块的同学，并确认对方已同步。

## 9. 变更记录

| 版本 | 日期 | 改动 | 作者 |
| --- | --- | --- | --- |
| v0.1 | 2026-09-13 | 初稿：确定模块边界与签名草案 | @wyhsy |
| **v1.0** | **2026-09-13** | **冻结 D1~D5：棋盘一维数组、`(row, col)` 坐标、`Move` namedtuple、双粒度走法生成、不可变 + 回溯两套 API；作为全队编码契约** | **@wyhsy** |
| **v1.1** | **2026-10-25** | **允许 `ai_eval.py` → `rule`（依赖仍是 DAG）；补全 `do_move` 三元组返回值说明；清理第 3 节重复条目** | **@wyhsy** |
| **v1.2** | **2026-12-22** | **合并版接口同步：`search` 新增 `weights`/`cancel`；`DIFFICULTY_SETTINGS` 增加 `expert`；UI 增加 `LEVELS`/`controls()`/后台 Future 取消；`main` 增加 `--smoke-test`** | **@wyhsy** |
| **v1.3** | **2026-12-24** | **难度参数重标定：hard 改为根400/内部200、expert 改为根1000/内部300（仍 depth2）；多开局复测 hard 7-1 normal、expert 6-2 hard** | **@wyhsy** |
| **v1.4** | **2026-12-24** | **easy 改为仅位置权值评估；`search` 新增 `deep_candidate_limit`/`deep_inner_limit`；expert 改为宽 depth2 + depth3 精修（32/64），多开局复测 6-2 hard** | **@wyhsy** |
| **v1.5** | **2026-12-26** | **终局判定按题目册修正：`game_result(board, turn)` 接收轮到走子方，轮到方无棋可走判负；移除 `DRAW`/和棋。同步 `ui.py`、`ai_search.py`、`tools/` 与 `test/test_rule.py`** | **@guoyi1005（组长 @wyhsy 同意）** |
| **v1.6** | **2026-12-26** | **expert 专项强化：深度精修内部候选 64→200；根候选按 depth2 真实分数重排；`has_any_move`/走法生成/排序/空间评估提速；接口签名不变，多开局复测 expert 7-1 hard** | **@wyhsy** |
