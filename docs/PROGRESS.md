# 项目进度对接（队友看这一份）

> 更新：2026-12-08。当前代码以 `dev` 分支为准；本文只保留对当前对接有用的信息。
> 详细原理见 `docs/WALKTHROUGH.md`，路演讲解见 `docs/presentation.md`。

## 1. 当前状态

| 项目 | 状态 |
| --- | --- |
| `dev` | `2be8a13`，已包含 M1/M2/M3 + AI 强度调优（PR #18） |
| `main` | `ac80b5c`，是 M2/M3 的较早版本，**尚未同步最新 AI 强度** |
| 测试 | **45 passed**（规则 19 + 评估 8 + 搜索 8 + UI 8 + 冒烟 2） |
| 运行 | `python main.py`（pve，默认 normal）、`python main.py --mode pvp` |
| AI | easy 0.75s / normal 2.9s / hard 开局约 10s（中后期 1~2s） |

## 2. 已完成

- **M1 规则**：10×10 一维棋盘、8 方向走法、射箭、终局、do/undo、边界测试。
- **M2 界面**：三段式点击（棋子→落点→箭位）、蓝色/橙色高亮、非法提示、右键/ESC 取消、R 重开、胜负/和棋提示。
- **M3 AI**：Minimax + Alpha-Beta + 迭代加深 + 时限 + 候选裁剪；三档难度；pve 可完整对局。
- **强度调优**：新增 `space`（空间连通性）和 `pressure`（压迫）特征；hard 根候选 160、内部 96；hard 双色胜 easy、胜 normal。
- **工程**：CI 四组检查（ubuntu/windows × 3.9/3.11）、无头 UI 测试、性能记录。

## 3. 未完成（M4）

- [ ] 不同深度/权重下的强度与耗时对比表（目前只有单点数据）。
- [ ] 课程报告定稿（`docs/presentation.md` 可直接作为讲解稿）。
- [ ] 路演彩排 + 录屏备份。

## 4. 运行方式

```powershell
cd "C:\Users\ASUS\Desktop\肆如破竹\repo"
.\.venv\Scripts\Activate.ps1        # 或直接用 .\.venv\Scripts\python.exe
python main.py                      # 人机，normal，人类执白
python main.py --mode pvp           # 人人
python main.py --difficulty hard    # 困难（开局约 10 秒/步）
python -m pytest -q                 # 45 passed
```

操作：左键选棋子 → 落点 → 箭位；右键/ESC 取消；R 重开。

## 5. 文件归属

| 模块 | 负责人 | 文件 |
| --- | --- | --- |
| 规则 | @xiong681 | `board.py`、`rule.py`、`test/test_rule.py` |
| 界面 | @guoyi1005 | `ui.py` |
| AI | @wyhsy | `ai_search.py`、`test/test_search.py`、`main.py` |
| 评估/文档 | @qiqiyuexi | `ai_eval.py`、`test/test_eval.py`、`docs/` |

> 当前实际由组长 @wyhsy 完成整合；路演时按上表分工讲解即可。

## 6. 协作方式

- 所有功能 **PR 到 `dev`**，不要直接 push `dev`/`main`（分支保护）。
- PR 需要 4 个 CI check 全绿；合并由组长执行。
- 只改自己负责的文件；接口改动先看 `docs/interface.md`，并在群里说一声。
- 提交前必须 `python -m pytest -q` 全绿。

## 7. 注意事项

1. **用 `.venv` 的 Python**，否则会报 `No module named 'pygame'`。
2. `board.py` 历史上是 CRLF，`git status` 可能显示 `M`；内容未变，不影响运行。提交时不要 `git add .` 把它带进去。
3. hard 档开局单步约 10 秒，现场演示如果不想等，用 `--difficulty normal`。
4. 远程只保留 `dev`/`main`；`chore/*`、`feature/*` 旧分支已合并/清理（见 GitHub）。

## 8. 下一步怎么接

| 事项 | 建议 |
| --- | --- |
| 规则/测试 | 如需继续加强，补终局/边界用例到 `test/test_rule.py` |
| 界面 | 可加悔棋、动画、AI 思考进度条；搜索放线程可消除卡顿 |
| AI | 置换表、根排序缓存、杀手走法；目标把 hard 降到 5 秒 |
| 评估 | 做权重对比实验，填 M4 的数据表 |
| 报告 | 以 `docs/presentation.md` 为骨架，补实验数据与截图 |

## 9. 文档入口

| 文档 | 用途 |
| --- | --- |
| `docs/WALKTHROUGH.md` | 从零到有完整手册（先读这个） |
| `docs/presentation.md` | 路演讲解稿 / Q&A |
| `docs/interface.md` | 接口契约 |
| `docs/plan.md` | 里程碑与分工 |
| `docs/meeting/` | 过程记录（含 AI 强度调优） |
