# 项目进度对接（队友看这一份）

> 更新：2026-12-10。当前代码以 `dev` 分支为准；本文只保留对当前对接有用的信息。
> 详细原理见 `docs/WALKTHROUGH.md`，路演讲解见 `docs/presentation.md`。

## 1. 当前状态

| 项目 | 状态 |
| --- | --- |
| `dev` | `de59604`，已包含 M1/M2/M3 + AI 强度调优 + 体验优化 + 试玩指南 |
| `main` | `e147f9d`，上次 release 版本；最新 AI 改进待同步 |
| 测试 | **47 passed**（规则 19 + 评估 8 + 搜索 8 + UI 10 + 冒烟 2） |
| 运行 | `python main.py`（pve，默认 normal）、`python main.py --mode pvp` |
| AI | easy 0.6~0.8s / normal 约 3s / hard 约 6s / expert 约 10s |
| 体验 | 后台线程搜索（窗口不卡）、思考计时、悔棋（U）、最后一步标记 |

## 2. 已完成

- **M1 规则**：10×10 一维棋盘、8 方向走法、射箭、终局、do/undo、边界测试。
- **M2 界面**：三段式点击（棋子→落点→箭位）、蓝色/橙色高亮、非法提示、右键/ESC 取消、R 重开、胜负/和棋提示。
- **M3 AI**：Minimax + Alpha-Beta + 迭代加深 + 时限 + 候选裁剪；四档难度；pve 可完整对局。
- **强度调优**：`space`（空间）、`pressure`（压迫）、`safety`（安全，mobility≤4 逐级惩罚）；normal/hard 根 160、内部 96。
- **搜索优化**：Zobrist 置换表、根节点排序缓存、内部 `heapq.nlargest` 只取前 N 条；预计算皇后射线 + 评估邻接表（评估快约 3 倍）。
- **体验优化**：后台线程、思考计时、悔棋、最后一步标记。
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
python main.py --difficulty hard    # 困难（约 6 秒/步）
python main.py --difficulty expert  # 专家（约 10 秒/步）
python -m pytest -q                 # 47 passed
```

操作：左键选棋子 → 落点 → 箭位；右键/ESC 取消；U 悔棋；R 重开。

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
2. `board.py` 行尾已统一为 LF，`git status` 应该干净。
3. normal 约 3 秒、hard 约 6 秒、expert 约 10 秒；搜索在后台线程运行，窗口不会卡死。
4. 远程只保留 `dev`/`main`；旧分支已清理。

## 8. 下一步怎么接

| 事项 | 建议 |
| --- | --- |
| 规则/测试 | 如需继续加强，补终局/边界用例到 `test/test_rule.py` |
| 界面 | 可加动画、音效、AI 思考进度条；当前已有悔棋/最后一步 |
| AI | 杀手走法/历史启发、评估权重实验；expert 档可再加深 |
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
