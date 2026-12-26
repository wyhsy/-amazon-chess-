# 项目进度对接（队友看这一份）

> 更新：2026-12-22。当前代码以 `dev`/`main` 为准（两者内容一致，`f40f8d8` / `24e1e12`）。

## 1. 当前状态

| 项目 | 状态 |
| --- | --- |
| 最新提交 | `dev` = `f40f8d8`（PR #28），`main` = `24e1e12`（PR #20） |
| 测试 | **56 passed**（规则 19 + 评估 8 + 搜索 10 + UI 10 + 冒烟 2 + 集成 7） |
| CI | dev/main 最新运行 success |
| 运行 | `python main.py`（默认 pve/normal/人类执白）；`--mode pvp`、`--difficulty easy|normal|hard|expert` |
| 实验 | `tools/benchmark.py`、`docs/experiments.md`（深度/权重对比数据） |

## 2. 主要功能

- 规则：10×10 一维棋盘、皇后 8 方向移动 + 射箭、终局判定（轮到走子的一方无路可走判负；题目册无和棋）。
- 界面：中文控制面板，支持人机/双人、执黑/执白、四档难度、悔棋、重开、合法走法提示、AI 后台思考与取消、计时。
- AI：Minimax + Alpha-Beta、迭代加深、置换表、杀手/历史启发、6 项评估特征（机动性/领地/位置/压迫/空间/安全）。
- 难度：easy(1/1s/24，仅位置权值简化评估)、normal(2/3s/48)、hard(2/5s/根400/内部200)、expert(3/10s/根1000/内部300 + depth3精修32/64)。2026-12-24 多开局复测：normal 8-0 easy、hard 7-1 normal、expert 6-2 hard。
- 测试：规则/评估/搜索/UI/冒烟 + 端到端集成测试（`test/test_integration.py`）。

## 3. 运行方式

```powershell
cd "C:\Users\ASUS\Desktop\肆如破竹\repo"
.\.venv\Scripts\Activate.ps1
python main.py                      # 人机，normal，人类执白
python main.py --mode pvp           # 人人
python main.py --difficulty hard    # 困难
python main.py --difficulty expert  # 专家
python main.py --smoke-test         # 无头启动自检
python -m pytest -q                 # 56 passed
```

操作：左键选棋子 → 蓝色落点 → 橙色箭位；右键/ESC 取消；U 悔棋；R 重开。

## 4. 最近合并记录

- PR #27（@qiqiyuexi，12/19）：深度/权重对比实验、`tools/benchmark.py`、`docs/experiments.md`、杀手/历史启发、评估再加速。
- PR #28（@qiqiyuexi，12/22）：统一 main/dev、中文 UI 重构、四档难度面板、后台搜索取消、7 项集成测试。
- 旧分支已清理：远程/本地只剩 `dev` 和 `main`。

## 5. 注意

- 合并版 README 写明“合并后未复测棋力”：2026-12-24 已用 4 个随机开局 × 双色复测（`tools/difficulty_match.py`）：normal 8-0 easy，hard 7-1 normal，expert 6-2 hard。
- 详细实验数据见 `docs/experiments.md`；接口契约见 `docs/interface.md`（v1.4）。
- Windows 发布包：GitHub Releases 最新为 v1.1.0（含 2026-12-24 难度调整：easy 简化评估、expert 深度精修）；下载：https://github.com/wyhsy/-amazon-chess-/releases/latest 。
- 课程报告/答辩材料尚未按合并版更新。

## 6. 文档入口

| 文档 | 用途 |
| --- | --- |
| `docs/WALKTHROUGH.md` | 从零到有手册（部分内容可能基于旧版，以代码/interface 为准） |
| `docs/interface.md` | 接口契约 v1.4 |
| `docs/experiments.md` | 深度/权重对比实验数据 |
| `tools/difficulty_match.py` | 多开局难度强度验证工具 |
| `docs/playtest.md` | 队友试玩指南 |
| `README.md` | 运行与目录结构 |
