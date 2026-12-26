# 亚马逊棋项目路演讲解稿

> 用途：课程设计路演 / 答辩。按“规则 → 架构 → 规则引擎 → 估值 → 搜索 → 界面 → 测试 → 演示”的顺序讲，约 15~20 分钟。
> 代码位置：仓库根目录 `board.py`、`rule.py`、`ai_eval.py`、`ai_search.py`、`ui.py`、`main.py`，测试在 `test/`。

---

## 0. 一页速览（开场 1 分钟）

- **项目**：亚马逊棋（Amazon Chess）人机博弈程序。
- **棋盘**：10×10，黑白各 4 枚“亚马逊”，走法与国际象棋的皇后相同（8 方向任意距离）。
- **一回合**：先移动一枚己方棋子，再从落点射一支箭；箭头变成永久障碍。
- **胜负**：某方走完后，轮到走子的一方无任何合法走法，该方判负（题目册没有和棋条款）。
- **技术栈**：Python 3.11 + Pygame + pytest；核心算法 Minimax + Alpha-Beta。
- **交付**：可运行的人人/人机对战界面、59 个自动化测试、AI 四档难度、路演讲解稿与报告素材。

---

## 1. 规则：30 秒讲清

1. 棋盘 10×10，初始每方 4 枚棋子（黑 `(0,3)(3,0)(6,9)(9,6)`，白 `(0,6)(3,9)(6,0)(9,3)`）。
2. 一步棋分两段：
   - **移动**：选一枚己方棋子，沿 8 个方向（横、竖、斜）走任意距离，路径上不能有棋子或箭头；
   - **射箭**：从落点再沿 8 个方向射一支箭，规则同上；箭落下的格子永久变成障碍。
3. 棋子和箭头都不可通过、不可落子；**不能吃子**。
4. 某方走完后，轮到走子的一方如果一枚棋子都动不了，该方输（题目册没有和棋条款；自己走完被困住不算输，要等轮到自己）。
5. 题目册只规定“行棋方法与皇后相同”，**没有马步**。

> 判断终局只需要看“棋子能不能移动”：如果某枚棋子能从 A 走到 B，那么把箭射回 A 一定合法，所以“有棋子能移动”等价于“存在完整合法走法”。

---

## 2. 架构与模块

### 2.1 依赖方向（单向，禁止反向 import）

```
            main.py
          /    |     \
      ui.py    |    ai_search.py
        \      |      /      \
         rule.py ← ai_eval.py
              \      /
             board.py
```

| 模块 | 职责 | 允许 import |
| --- | --- | --- |
| `board.py` | 棋盘常量、坐标换算、开局、字符画 | 仅标准库 |
| `rule.py` | 走法生成、合法性、落子/回溯、终局、领地 | `board` |
| `ai_eval.py` | 估值函数与权重 | `board`、`rule` |
| `ai_search.py` | Minimax + Alpha-Beta + 时限 | `board`、`rule`、`ai_eval` |
| `ui.py` | Pygame 渲染与交互 | `board`、`rule`、`ai_search`（**禁止** `ai_eval`） |
| `main.py` | 命令行参数与启动 | 全部 |

**为什么这样分**：规则是地基，UI 和 AI 都依赖它；AI 的估值细节不暴露给 UI；每个模块可以单独测试，规则和 AI 能在无图形环境（CI）里跑。

### 2.2 文件职责一览

- `board.py`：`EMPTY/BLACK/WHITE/ARROW`、`idx/rc/at`、`initial_board/empty_board`、`to_text`。
- `rule.py`：`piece_targets`、`shot_targets`、`legal_moves`、`is_legal`、`apply_move`、`do_move/undo_move`、`has_any_move`、`game_result`、`territory`。
- `ai_eval.py`：`POSITION_TABLE`、`DEFAULT_WEIGHTS`、`_space_pair`、`evaluate`、`Evaluator`。
- `ai_search.py`：`search`、`search_by_difficulty`、`DIFFICULTY_SETTINGS`、`last_stats`。
- `ui.py`：`GameUI`（渲染、点击状态机、AI 回合）。
- `main.py`：`--mode pvp|pve`、`--difficulty easy|normal|hard`、`--color white|black`。

---

## 3. 核心数据结构：一维棋盘

`board.py`：

```python
BOARD_SIZE = 10
CELL_COUNT = 100
EMPTY, BLACK, WHITE, ARROW = 0, 1, 2, 3
Board = list[int]          # 长度 100，board[r * 10 + c]
```

- 用**一维 list** 而不是 10×10 嵌套 list：
  - 复制一层的成本是 `board[:]`（100 个 int），AI 搜索每层都要复制/回溯，比嵌套 list 快很多；
  - 索引 `r * 10 + c` 是一次乘加，缓存友好；
  - `board.count(ARROW)` 之类统计非常方便。
- 走法结构：`Move = namedtuple("Move", "src dst arrow")`，三段都是 `(row, col)`，可读、可解包、比自定义类轻。

---

## 4. 规则引擎（`rule.py`）

### 4.1 走法生成：8 方向扫描

```python
DIRECTIONS = ((1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1))

def piece_targets(board, r, c):
    targets = []
    for dr, dc in DIRECTIONS:
        nr, nc = r + dr, c + dc
        while in_bounds(nr, nc):
            if board[idx(nr, nc)] != EMPTY:
                break          # 遇到棋子或箭头就停，不能穿过
            targets.append((nr, nc))
            nr += dr; nc += dc
    return targets
```

- 棋子移动和射箭的规则完全相同，所以 `shot_targets` 直接复用 `piece_targets`。
- 开局时一方约有 **2176 条**完整走法（`legal_moves` 返回“移动 + 射箭”的组合）。

### 4.2 完整走法与合法性

- `legal_moves(board, color)`：枚举每枚棋子、每个落点、每个箭位。
- `is_legal(board, move, color)`：先检查起点是己方棋子、落点在 `piece_targets` 里；再临时移动棋子，检查箭位在移动后的 `piece_targets` 里。
- 注意：**箭不能射到自己落点**（落点已被自己占住），测试里有专门用例。

### 4.3 两套落子 API：不可变 vs 就地回溯

| API | 行为 | 用途 |
| --- | --- | --- |
| `apply_move(board, move, color)` | 返回**新棋盘**，不修改入参 | UI、测试、随机对局 |
| `do_move(board, move, color)` | 就地修改，返回 `(起点旧值, 落点旧值, 箭位旧值)` | AI 搜索，追求速度 |
| `undo_move(board, move, color, old)` | 与 `do_move` 配对，完全还原 | AI 搜索 |

`do_move/undo_move` 是纯性能优化：搜索每层如果都复制 100 个格子，节点一多就很慢；就地改 + 回溯只改 3 个格子。

### 4.4 终局判定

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

- 题目册第 3 条：只看**轮到走子的一方**能否走子；没有和棋条款。
- `has_any_move` 只检查“棋子能否移动”，不检查射箭；理由见第 1 节。
- `territory()` 只给 AI 估值/界面显示用，**不判胜负**（题目册没有领地胜负规则）。

### 4.5 规则测试

`test/test_rule.py` 共 19 条，覆盖：

- 开局布局（黑白各 4 枚、位置正确）；
- 空棋盘中心 35 格、角落 27 格、贴边 27 格；
- 不能穿棋子/箭头、没有马步；
- 非法走法（射自己落点、起点非己方、越界）；
- `do_move/undo_move` 三元组完全还原；
- 8 箭头围死判负、自己被困但未轮到自己时对局继续、双方无路时轮到方判负；
- 50 步随机对局：每步合法、不吃子、箭头数等于步数。

---

## 5. 估值函数（`ai_eval.py`）

### 5.1 契约

```python
evaluate(board, color) -> int   # 正数对 color 有利，负数不利
```

硬约束：

- **零和**：`evaluate(board, WHITE) == -evaluate(board, BLACK)`；
- **纯函数**：不修改棋盘；
- 不 import pygame。

实现技巧：永远以**白方视角**算一次分，再按 `color` 取正负，零和天然成立。

### 5.2 六个特征

| 特征 | 含义 | 权重 |
| --- | --- | --- |
| `mobility` | 双方所有棋子可走格数之差 | 2.5 |
| `territory` | 双方棋子 8 邻域空格数之差 | 0.5 |
| `position` | 100 格位置权值表：中心 +8、边约 0、角 -8 | 0.5 |
| `pressure` | 可走格数低于 20 时的压迫分（鼓励围死对手） | 3.0 |
| `space` | 棋子所在空区域的连通块大小（长期活动空间） | 2.0 |
| `safety` | mobility≤4 的棋子逐级惩罚（避免被压缩/围死） | 12.0 |

位置表：

```python
POSITION_TABLE = tuple(
    10 - round(2 * (abs(r - 4.5) + abs(c - 4.5)))
    for r in range(10) for c in range(10)
)
```

- 中心 `(4,4)` 是 +8，角 `(0,0)` 是 -8；
- 鼓励棋子占中心、不要缩在角落。

### 5.3 为什么这样设计

- 机动性是最直接的优势：可走格数越多，后续选择越多；
- `pressure` 让 AI 在空间开始紧张时就警觉，而不是等到快被围死；
- `space` 用一次 BFS 把空格分成连通块，能区分“棋子被箭头分割到小角落”和“棋子身处大片空区域”，比一步 mobility 更有长期性；
- `safety` 对 mobility≤4 的棋子逐级惩罚，避免 AI 把自己的棋子一步步封死；
- 位置表是手工先验，权重不宜太高（后期中心会被箭头占据）；
- 权重可以调，`Evaluator({"mobility": 2.0})` 支持实验对比。

---

## 6. 搜索算法（`ai_search.py`，重点）

### 6.1 Minimax 思想

- 我方走棋：选让分数**最大**的走法；
- 对方走棋：假设对方也会选让分数**最小**的走法；
- 叶子节点用 `evaluate` 打分。

代码用 **negamax** 写法统一双方：

```python
score = -negamax(棋盘, 对方, depth-1, -beta, -alpha)
```

因为 `evaluate` 是零和的，“对方的好分”取负就是“我的好分”。

### 6.2 Alpha-Beta 剪枝

维护一个窗口 `[alpha, beta]`：

- `alpha`：我方目前已知的最好分数；
- `beta`：对方能接受的最差分数；
- 一旦 `alpha >= beta`，后面的分支不用再搜（对方不会允许走到这里）。

走法排序越接近最优，剪枝越多。这是搜索能跑进 3 秒的关键。

### 6.3 为什么不能“全宽搜索”

- 开局一方 2176 条走法；
- 深度 2 的叶节点约 `2176 × 2000 ≈ 400 万`；
- Python 每个叶节点还要做估值，3 秒内不可能跑完。

所以做了 5 个工程优化：

1. **分步生成走法**：用 `piece_targets + shot_targets` 惰性生成，避免一次性构造几千个 `Move`；
2. **就地回溯**：`do_move/undo_move`，每层只改 3 个格子；
3. **迭代加深**：先 depth=1，再 depth=2，超时返回上一层已经算完的最优；
4. **时限控制**：每 512 个节点检查一次 `time.perf_counter()`，超时抛 `_Timeout`；
5. **走法排序 + 候选裁剪**：
   - 根节点：对每条走法做一次静态估值，按分数降序；
   - 内部节点：按“落点/箭位靠中心”排序；
   - 只展开前 `candidate_limit` 条（默认 32）。

### 6.4 难度档位

```python
DIFFICULTY_SETTINGS = {
    "easy":   {"depth": 1, "time_limit": 1.0, "candidate_limit": 24,
               "weights": {"safety": 0, "mobility": 0, "territory": 0,
                           "pressure": 0, "space": 0}},      # 仅位置权值
    "normal": {"depth": 2, "time_limit": 3.0,
               "candidate_limit": 48},
    "hard":   {"depth": 2, "time_limit": 5.0,
               "candidate_limit": 400, "inner_limit": 200},
    "expert": {"depth": 3, "time_limit": 10.0,
               "candidate_limit": 1000, "inner_limit": 300,
               "deep_candidate_limit": 32, "deep_inner_limit": 200},
}
```

- `candidate_limit`：根节点最多展开多少条走法；
- `inner_limit`：内部节点（对手回合）最多展开多少条；
- `deep_candidate_limit` / `deep_inner_limit`：d≥3 精修时的根/内部候选上限（根候选按 depth2 真实分数重排）；
- 四档通过“评估简化 + 候选宽度 + 思考时间”递增：easy 仅位置 → normal 48 → hard 400/200 → expert 1000/300 + depth3 精修 32/200；
- 搜索在后台线程运行，窗口不卡；状态栏显示计时。

UI 只调 `search_by_difficulty(board, color, difficulty)`，不需要知道内部参数。

### 6.5 超时保底

- 搜索开始前先取一条合法走法做 `fallback`；
- 即使 `time_limit=0.01`，也返回一条合法走法，绝不返回 `None` 或非法走法；
- 只有真正无路可走时才返回 `None`。

### 6.6 实测性能（本机 Python 3.11，标准开局）

| 档位 | 耗时 | 完成深度 |
| --- | --- | --- |
| easy | 约 0.14 s | depth 1（仅位置权值） |
| normal | 约 0.26 s | depth 2 |
| hard | 约 1.16 s（开局） | depth 2（根400/内部200） |
| expert | 约 4.06 s（开局） | depth 3（宽 depth2 + 深度精修 32/200） |

强度验证（2026-12-26，4 个随机 4 步开局 × 双色，每对 8 局）：

- **normal 8-0 easy**；
- **hard 7-1 normal**；
- **expert 7-1 hard**。

结论：当前实现下“宽度（尤其内部候选）”比“窄而深”更有效；expert 用宽 depth2 + 宽内部 depth3 精修 + 根候选按 depth2 分数重排。比赛/人类对局建议 expert。

---

## 7. 界面状态机（`ui.py`）

### 7.1 三段点击

```
点击己方棋子  → selected = (r, c)，高亮所有 piece_targets（蓝色）
点击合法落点  → pending_move = (src, dst)，高亮所有箭位（橙色）
点击合法箭位  → apply_move 落子、切换 turn、清空状态
```

- 同一棋子再点一次 = 取消选中；
- 右键 / ESC = 退回上一步（先取消射箭，再取消选中）；
- U = 悔棋（pve 自动撤到人类回合）；
- R = 重新开局；
- 最后一步用绿色边框标出。

### 7.2 非法操作提示

- 点到对方棋子、路径被挡、箭射到自己脚下：写状态栏 `self.message`，不抛异常、不崩；
- 高亮走的都是 `piece_targets/shot_targets`，所以正常点击不会产生非法走法。

### 7.3 pve 流程

```
人类落子 → turn 变成 AI → 主循环检测到 AI 回合
        → 启动后台线程，状态栏“AI 思考中… x.xs / 5s”
        → search_by_difficulty(...) 完成后 apply_move、切回人类
```

搜索在后台线程运行，窗口不卡；如果期间按 R 重开，旧线程结果会被丢弃。

### 7.4 依赖约束

- `ui.py` 只 import `board / rule / ai_search`，**不 import ai_eval**；
- 估值细节属于 AI 模块，UI 不需要知道。

---

## 8. 测试与质量

### 8.1 测试分布（共 59 条）

| 文件 | 数量 | 内容 |
| --- | --- | --- |
| `test/test_rule.py` | 20 | 规则、走法、终局（无和棋）、边界、随机对局 |
| `test/test_eval.py` | 8 | 零和、纯函数、位置表、自定义权重 |
| `test/test_search.py` | 10 | 合法走法、None、不改棋盘、超时、候选裁剪、难度 |
| `test/test_ui.py` | 12 | 无头点击状态机、非法提示、取消、重开、pve AI、悔棋、终局弹窗 |
| `test/test_smoke.py` | 2 | 环境自检 |
| `test/test_integration.py` | 7 | 完整对局、四档后台搜索、重开/悔棋取消搜索 |

### 8.2 无头 UI 测试

- 设置 `SDL_VIDEODRIVER=dummy`，不弹真实窗口；
- 直接调用 `GameUI.click_cell(r, c)` 模拟点击；
- 验证“选中 → 落点 → 箭位”三步、非法点击、取消、重开、AI 走棋。

### 8.3 验收命令

```powershell
python -m pytest -q                 # 59 passed
python tools/random_game.py 200     # 控制台随机对局
python main.py --mode pvp           # 手动完整一局
python main.py --difficulty hard    # 人机困难档
```

---

## 9. 现场演示脚本（路演用，约 3 分钟）

### 9.1 演示前检查

1. 进入仓库目录，激活 `.venv`；
2. `python -m pytest -q` 确认 59 passed（可提前跑好，避免现场等）；
3. 准备备用录屏：pvp 一局 + pve 一局。

### 9.2 演示步骤

1. **人人对战**：`python main.py --mode pvp`
   - 点白棋 (0,6) → 展示蓝色可走点；
   - 点一个落点 → 展示橙色可射箭位；
   - 点箭位 → 棋子移动、箭头出现、轮到黑方；
   - 故意点一个非法位置 → 状态栏提示，不崩；
   - 按 R 重开。
2. **人机对战**：`python main.py --difficulty hard`
   - 人类走一步；
   - 状态栏出现“AI 思考中… x.xs / 5s”，开局约 5 秒后 AI 落子；
   - 展示 AI 也会射箭形成障碍。
3. **规则兜底**：`python tools/random_game.py 200`
   - 不依赖界面，证明规则引擎能独立跑完一局。

### 9.3 讲解节奏建议

- 规则 1 分钟；
- 架构 + 规则引擎 3 分钟；
- 估值 + 搜索 5 分钟（重点讲“为什么不能全宽、怎么做时限”）；
- UI 2 分钟；
- 演示 3 分钟；
- Q&A 5 分钟。

---

## 10. 答辩 Q&A（提前准备）

**Q1：为什么用一维数组表示棋盘？**
A：AI 每层都要复制/回溯棋盘，`board[:]` 复制 100 个 int 比嵌套 list 快；索引 `r*10+c` 也简单；统计箭头数 `board.count(3)` 很方便。

**Q2：为什么没有马步？**
A：课程题目册只规定“行棋方法与皇后相同”，没有骑士走法。如果老师要求加，只需在 `DIRECTIONS` 里补 8 个骑士偏移，其余函数不用改。

**Q3：Minimax 深度只有 2，是不是太浅？**
A：开局分支因子约 2176，纯 Python 全宽 depth=2 约 400 万叶节点，3 秒跑不完。我们用“迭代加深 + 走法排序 + 候选裁剪”在时限内做到 depth=2；深度不是唯一指标，估值和排序同样重要。

**Q4：Alpha-Beta 真的有效吗？**
A：有效，但前提是走法排序。根节点先按静态估值排序，内部按中心度排序；`alpha >= beta` 时剪掉后续分支。实测 hard 档根候选 400、内部 200，开局约 1.5 秒；expert 根 1000、内部 300，开局约 3.3 秒；2026-12-24 多开局复测 hard 7-1 normal、expert 6-2 hard。

**Q5：估值权重怎么定的？**
A：先用手工先验，再用双色自对弈调整。当前权重：机动性 2.5、领地 0.5、位置 0.5、压迫 3.0、空间 2.0、安全 12.0。`Evaluator` 支持自定义权重，方便做对比实验。

**Q6：怎么保证 AI 不走出非法走法？**
A：AI 的走法全部由 `piece_targets + shot_targets` 生成，和规则引擎共用同一套逻辑；测试里还断言 `search` 返回的走法通过 `is_legal`。

**Q7：超时了怎么办？**
A：搜索前先拿一条合法走法做保底；每 512 节点检查时限，超时抛异常并返回上一层最优；即使 `time_limit=0.01` 也返回合法走法。

**Q8：为什么 UI 不 import ai_eval？**
A：依赖方向约束。UI 只关心“给我一条走法”，估值属于 AI 内部细节；这样换估值函数不需要改 UI。

**Q9：终局怎么判？**
A：某方走完后，用 `has_any_move` 检查**轮到走子的一方**是否还有棋子能移动；不能移动则该方判负（题目册没有和棋条款）。`territory` 只用于估值，不判胜负。

**Q10：如果要做更强 AI，下一步做什么？**
A：置换表（缓存重复局面）、更好的走法排序（杀手走法/历史启发）、继续调评估特征和权重；线程化已经在 UI 里实现。

---

## 11. 分工与讲解分配（路演用）

| 模块 | 负责人 | 讲解内容 |
| --- | --- | --- |
| 游戏规则 | @xiong681 | 棋盘表示、走法生成、终局判定、边界测试 |
| 界面设计 | @guoyi1005 | 三段式交互、高亮、非法提示、pve 流程 |
| AI 算法 | @wyhsy | Minimax、Alpha-Beta、迭代加深、时限、性能数据 |
| 评估策略 | @qiqiyuexi | 六个特征（机动性/领地/位置/压迫/空间/安全）、权重调优 |
| 测试与总结 | 组长 @wyhsy | 59 个测试、验收数据、问题与改进 |

> 路演建议：每人讲自己负责的模块 2~3 分钟，组长串场并做现场演示；提前准备一局 pvp 和一局 pve 的录屏，防止现场环境问题。

---

## 12. 关键文件索引

| 文件 | 先看哪个函数 |
| --- | --- |
| `board.py` | `initial_board`、`idx` |
| `rule.py` | `piece_targets`、`legal_moves`、`do_move/undo_move`、`has_any_move` |
| `ai_eval.py` | `POSITION_TABLE`、`_space_pair`、`evaluate` |
| `ai_search.py` | `_negamax`、`_search_root`、`search`、`DIFFICULTY_SETTINGS` |
| `ui.py` | `click_cell`、`_apply_move`、`_ai_move`、`run` |
| `test/` | `test_rule.py`、`test_search.py`、`test_ui.py` |
