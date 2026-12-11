# 队友试玩指南

> 目标：让队友用最少步骤试玩，并给出能定位问题的反馈。
> 不需要改代码，也不需要懂 Git。

## 方式 A：直接运行试玩包（推荐，Windows）

找组长要 **`亚马逊棋-试玩包.zip`**，解压后：

| 文件 | 用途 |
| --- | --- |
| `启动-普通.bat` | 人机普通难度，约 3 秒/步 |
| `启动-困难.bat` | 人机困难，约 5 秒/步 |
| `启动-专家.bat` | 人机专家，约 10 秒/步（当前最强） |
| `启动-人人对战.bat` | 两人同屏 |
| `AmazonChess.exe` | 游戏本体，可单独双击（默认普通难度） |
| `试玩说明.txt` | 操作与反馈模板 |

如果 Windows 提示“已保护你的电脑”，点“更多信息 → 仍要运行”。这是未签名的自打包程序，不是病毒。

## 方式 B：从 GitHub 运行（需要 Python）

```powershell
git clone https://github.com/wyhsy/-amazon-chess-.git
cd "-amazon-chess-"
git checkout dev

python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt

python main.py                      # 普通难度
python main.py --difficulty hard    # 困难
python main.py --difficulty expert  # 专家
```

要求 Python 3.9+；Windows/macOS/Linux 都可以。

## 方式 C：已经有仓库的队友

```powershell
cd "自己的仓库路径"
git fetch origin
git checkout dev
git reset --hard origin/dev
.\.venv\Scripts\python.exe main.py
```

## 试玩建议

1. 先玩 2 局 **普通**，熟悉操作；
2. 再玩 2 局 **困难/专家**，重点感受 AI 的防守和进攻；
3. 尽量把 AI 棋子围死、或诱导 AI 自己射箭封路；
4. 记录 AI 哪一步“明显不会下”。

## 反馈模板（直接复制发群里）

```text
难度：普通 / 困难 / 专家
执棋：白 / 黑
结果：赢 / 输 / 和

AI 明显失误的回合（第几步、大致走法）：
截图：

是否卡顿 / 报错 / 窗口无响应：
你觉得 AI 最需要改的地方：
```

> 有截图最好；没有截图的话，描述“第几步、AI 把箭射在哪、你接下来怎么赢”也能帮助定位。
