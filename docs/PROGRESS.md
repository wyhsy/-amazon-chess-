# 项目进度对接（队友看这一份）

> 更新：2026-12-26。当前代码以 `dev`/`main` 为准（两者已同步，最新版本 v1.6）。

## 1. 当前状态

| 项目 | 状态 |
| --- | --- |
| 最新版本 | v1.6（2026-12-26）：终局修正 + 结束弹窗 + expert 专项强化（7-1 hard） |
| 测试 | **59 passed**（规则 20 + 评估 8 + 搜索 10 + UI 12 + 冒烟 2 + 集成 7） |
| CI | dev/main 最新运行 success |
| 运行 | `python main.py`（默认 pve/normal/人类执白）；`--mode pvp`、`--difficulty easy|normal|hard|expert` |
| 发布 | GitHub Release `v1.3.0`（Windows 64 位 exe + 启动 bat + 试玩说明） |
| 实验 | `tools/benchmark.py`、`tools/difficulty_match.py`、`docs/experiments.md` |

## 2. 主要功能

- 规则：10×10 一维棋盘、皇后 8 方向移动 + 射箭；**轮到走子的一方无路可走判负（题目册无和棋）**；自己走完被困住不算输。
- 界面：中文控制面板，支持人机/双人、执黑/执白、四档难度、悔棋、重开、合法走法提示、AI 后台思考与取消、计时、**终局结算弹窗（取消/再来一局）**。
- AI：Minimax + Alpha-Beta、迭代加深、置换表、杀手/历史启发、6 项评估特征（机动性/领地/位置/压迫/空间/安全）。
- 难度：easy(1/1s/24，仅位置权值简化评估)、normal(2/3s/48)、hard(2/5s/根400/内部200)、expert(3/10s/根1000/内部300 + depth3精修32/200)。2026-12-26 专项优化后多开局复测：normal 8-0 easy、hard 7-1 normal、expert 7-1 hard。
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
python -m pytest -q                 # 59 passed
```

操作：左键选棋子 → 蓝色落点 → 橙色箭位；右键/ESC 取消；U 悔棋；R 重开；终局可点「再来一局」。

## 4. 最近合并记录

- PR #27（@qiqiyuexi，12/19）：深度/权重对比实验、`tools/benchmark.py`、`docs/experiments.md`、杀手/历史启发、评估再加速。
- PR #28（@qiqiyuexi，12/22）：统一 main/dev、中文 UI 重构、四档难度面板、后台搜索取消、7 项集成测试。
- PR #31/#32（@wyhsy，12/24）：难度层级重标定（hard 7-1 normal、expert 6-2 hard）；easy 简化评估 + expert 深度精修；Release v1.1.0。
- PR #34（@wyhsy，12/26）：同步 main 到 dev（v1.1.0）。
- 2026-12-26（@guoyi1005，已整合）：`补漏洞` 修正终局判定（题目册口径，无和棋）；`添加结束弹出窗口`（UI 结算弹窗 + 测试）。
- 2026-12-26（@wyhsy，expert 专项优化）：发现“窄内部深度精修”是漏洞（depth5 32/64 对 hard 0-4）；改为深度精修内部 200 + 根候选按 depth2 真实分数重排，并优化 `has_any_move`/走法生成/排序/空间评估；复测 expert 7-1 hard（4 开局 × 双色）。
- 旧分支/旧 Release 已清理；当前远程/本地只保留 `dev` 和 `main`。

## 5. 注意

- 多开局复测（2026-12-26，4 个随机 4 步开局 × 双色）：normal 8-0 easy，hard 7-1 normal，expert 7-1 hard。
- 详细实验数据见 `docs/experiments.md`；接口契约见 `docs/interface.md`（v1.6）。
- 写课程报告请先看 `docs/REPORT-MATERIALS.md`（项目内容/数据/分工/进度综合素材）。
- Windows 发布包：GitHub Releases 最新为 `v1.3.0`（含终局修正、结束弹窗、expert 强化）；下载：https://github.com/wyhsy/-amazon-chess-/releases/latest 。

## 6. 文档入口

| 文档 | 用途 |
| --- | --- |
| `docs/REPORT-MATERIALS.md` | **项目报告素材总汇（写报告先看）** |
| `docs/interface.md` | 接口契约 v1.6 |
| `docs/experiments.md` | 深度/权重/耗时对比实验数据 |
| `docs/WALKTHROUGH.md` | 从零到有手册（部分内容基于旧版，以代码/interface 为准） |
| `docs/presentation.md` | 路演讲解稿 / Q&A |
| `docs/playtest.md` | 队友试玩指南 |
| `tools/difficulty_match.py` | 多开局难度强度验证工具 |
| `README.md` | 运行与目录结构 |
