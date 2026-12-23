# ChessBot MVP

选招回查日志：每次风格选招确定结果后，自动追加到
`game_history/decision_logs/<对局编号>.jsonl`。页面新开局会生成新编号，重试保留编号；
保存 PGN 时，同时导出同目录、同名前缀的 `_decisions.jsonl` 附件，PGN 的
`ChessBotGameId` 头信息用于关联原始日志。无需额外操作，未保存棋谱的选招也保留原始日志。
API 调用方可在 JSON 选招/对弈及保存请求中传入可选 `game_id`（1～80 个字母、数字、下划线或短横线）；
未提供编号的独立选招会使用独立日志文件。

日志记录当次实际 FEN/走棋历史、搜索参数、引擎身份与配置、候选排名/评价/主变化、
实际深度与评分上下界、风格画像和评分、最终排序及同分规则、低难度采样过程和程序代码指纹。
评价以当时行动方为视角；`raw_candidates` 保留全部返回候选，`scored_candidates` 保存最终排序。
这是当次数据快照，不会另开搜索或改变选招规则。写入/导出失败仅报告服务端错误，不阻断落子或 PGN 保存。
日志在服务端保存；exe 模式位于 exe 旁的 `game_history`，源码模式位于启动工作目录。
日志不会自动清理，可按需要备份或删除旧日志；旧版对局无法补回当时未记录的数据。

Python FastAPI backend using `python-chess` and Stockfish.

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
Copy-Item .env.example .env
```

Stockfish is configured through `STOCKFISH_PATH`. On this machine the detected path is:

```text
C:\stockfish\stockfish.exe
```

Version 1.2 can use OpenAI as the AI-assisted style profile provider. Add your
key to `.env`:

```text
OPENAI_API_KEY=your_key_here
OPENAI_MODEL=gpt-4o-mini
GEMINI_API_KEY=your_gemini_key_here
GEMINI_MODEL=gemini-2.0-flash
AI_STYLE_PROVIDER=openai
AI_STYLE_TIMEOUT=30
```

The web page can switch between No AI, OpenAI, Gemini, and Manual style
analysis. If an AI provider is not configured, unavailable, or out of quota, the
style analysis API falls back to the local mock provider and reports the
fallback in the response warnings.

## Run

```powershell
uvicorn app.main:app --reload
```

Open:

- `GET /health`
- `GET /engine/status`
- `POST /engine/best-move`
- `POST /engine/candidates`
- `POST /engine/style-move`
- `POST /engine/style-move/from-pgn`
- `POST /engine/play-turn/from-pgn`
- `POST /style-profile/from-pgn/ai`

Open the built-in web page at:

```text
http://127.0.0.1:8000/
```

The page provides a clickable chess board. Select one of your pieces, choose a
destination square, and the backend validates the move before the bot replies.
The side panel still lets you paste PGN text and tune the style-aware bot
weights without manually pasting the style profile JSON.

Example:

```powershell
Invoke-RestMethod -Method Post http://127.0.0.1:8000/engine/best-move `
  -ContentType "application/json" `
  -Body '{"fen":"startpos","time_limit":0.1}'
```

Return 5 to 10 ranked candidate moves with Stockfish scores:

```powershell
Invoke-RestMethod -Method Post http://127.0.0.1:8000/engine/candidates `
  -ContentType "application/json" `
  -Body '{"fen":"startpos","count":5,"time_limit":0.2}'
```

Each candidate includes:

```text
rank, move, san, score_cp, mate_in, pv
```

Choose a bot move by combining Stockfish strength, Version 1.1 feature-based
style similarity, and a small random factor:

```powershell
Invoke-RestMethod -Method Post http://127.0.0.1:8000/engine/style-move `
  -ContentType "application/json" `
  -Body '{
    "fen":"startpos",
    "count":5,
    "style_side":"auto",
    "engine_weight":0.65,
    "style_weight":0.30,
    "random_weight":0.05,
    "random_seed":42,
    "style_profile":{
      "games":1,
      "positions":2,
      "by_side":{
        "white":{
          "games":1,
          "opening":{"first_moves":{"e4":1},"lines":{}},
          "castling":{"kingside":0,"queenside":0,"uncastled":1,"average_castle_ply":0},
          "tendencies":{"played_moves":1,"captures":0,"capture_opportunities":0,"captures_when_available":0,"queen_trades":0}
        },
        "black":{
          "games":1,
          "opening":{"first_moves":{"e5":1},"lines":{}},
          "castling":{"kingside":0,"queenside":0,"uncastled":1,"average_castle_ply":0},
          "tendencies":{"played_moves":1,"captures":0,"capture_opportunities":0,"captures_when_available":0,"queen_trades":0}
        }
      }
    }
  }'
```

The response includes the selected move plus per-candidate `engine_score`,
`style_score`, `random_score`, `final_score`, and `style_features`. Each
`style_features` entry explains one feature match with:

```text
name, profile_value, candidate_value, weight, profile_confidence,
candidate_confidence, effective_weight, match_score, contribution, reason
```

Use `style_side` to choose which side of the PGN profile to imitate:
`auto` matches the side to move, `white` always imitates the PGN white profile,
and `black` always imitates the PGN black profile.

You can also paste PGN directly through the API:

```powershell
Invoke-RestMethod -Method Post http://127.0.0.1:8000/engine/style-move/from-pgn `
  -Form @{
    pgn_text = Get-Content "games\as_black.pgn" -Raw
    fen = "startpos"
    style_side = "auto"
    count = "5"
    time_limit = "0.2"
    engine_weight = "0.65"
    style_weight = "0.30"
    random_weight = "0.05"
  }
```

Play a full board turn by submitting the current FEN plus the player's UCI move.
The response includes the validated player move, bot reply, new FEN, legal moves,
and game status:

```powershell
Invoke-RestMethod -Method Post http://127.0.0.1:8000/engine/play-turn/from-pgn `
  -ContentType "application/json" `
  -Body '{
    "fen":"startpos",
    "player_move":"e2e4",
    "pgn_text":"[Event \"Style\"]`n[Result \"*\"]`n`n1. e4 e5 *",
    "style_side":"black",
    "count":5,
    "time_limit":0.2,
    "engine_weight":0.65,
    "style_weight":0.30,
    "random_weight":0.05
  }'
```

## 难度与棋手风格

玩家落子先通过不调用引擎的 `/engine/player-move` 确认，立即更新棋盘和棋谱；
然后请求机器人回应，界面显示“机器人思考中”，等待时间计入机器人棋钟。
人的走法分析也在这一等待阶段完成。机器人请求失败时保留已确认的玩家落子，
暂停棋钟，点击“重试机器人”继续，不会重复记录玩家步骤或重复加秒。
原有 `/engine/play-turn/from-pgn` 合并接口仍可使用。

简单至困难（`skill_level` 0～19）的风格对弈先按所选等级调用 Stockfish
`play()`，最多10次；任意连续5次返回同一走法就提前停止，换招重新计数。
此前收集的不同走法全部保留，并且只按目标棋手的风格匹配分选择。
风格同分时保留首次采样顺序，不用棋力分打破平局，也不额外过滤将杀候选。
原生等级的采样并不保证风格重选后具有完全相同的整盘棋力，仍需对局校准。

每次搜索沿用所设思考时间和深度，时间上限是单次搜索预算，并非整步总耗时。
采样后逐一分析已收集的走法，仅用于计算风格特征，不添加新的候选。
因此每步可能等待数秒。专家档（20）及 API 未指定等级时保留原来的候选分析、
棋力/风格/随机权重选择。页面的候选数量和三个权重仅用于专家档；
`/engine/candidates` 仍提供原来的分析候选接口。

## 指定开局练习

“常见开局 / Common openings”下拉框从项目根目录 `opening_presets.json`
加载开局，第一项始终为“自定义”。选中开局会替换下方步骤；主动选择
“自定义”会清空步骤。手动编辑步骤会切回“自定义”，保留编辑后的内容。
选择不会自动开始对局，“新开局”始终使用文本框中的实际步骤。

页面通过 `GET /engine/opening-presets` 加载一次。修改 JSON 后刷新页面即可
重新读取。格式为 `{"schema_version": 1, "openings": [...]}`，每项包含唯一的
非空 `id`、中英文显示名称 `name` 和 SAN 步骤 `moves`。数组顺序即下拉框顺序。
无效条目会被跳过并显示提示；文件缺失、损坏或版本不支持时仍可自定义输入。
源码运行时从项目目录读取；exe 从 `ChessBot.exe` 所在目录的独立附件
`opening_presets.json` 读取，与启动时的工作目录无关。修改附件后刷新页面即可
更新列表，无需重新打包或重启 exe。分发时请把 exe 和 JSON 放在同一个目录。
构建脚本和 `ChessBot.spec` 会在输出目录缺少 JSON 时复制默认文件，已有文件
会保留，避免覆盖自行编辑的开局。附件缺失或损坏时仍可自定义输入开局。

在“指定开局 / Opening”输入从标准初始局面开始的 SAN 步骤，例如
`1. e4 e5 2. Nf3 Nc6 3. Bb5 a6`。留空则正常开局。支持单盘 PGN
头信息、注释和注解；不支持变例或自定义 FEN。非法步骤会显示回合与执棋方。

开始前可点击“预览开局”查看最终棋盘及下一步由谁行动；点击“新开局”
会直接进入目标局面。预设步骤不消耗时间，也不增加每步加秒。
预设步骤完整保存在当前棋谱中；轮到机器人时按所选风格和难度自动走子，
轮到玩家时等待输入。若步骤已导致终局，显示结果并停止计时。
再次点击“新开局”会沿用文本框里的开局，换边后也可重复练习。

预览按钮前可选择“直接进入”（默认）或“逐步播放”。逐步播放先显示初始
棋盘，再每隔两秒走一方的一步。播放期间锁定步骤编辑、开局选择、新开局和
重复预览；“重置棋盘”仍可刷新页面。预览不会启动棋钟或触发机器人走子，
新开局仍直接从目标局面开始。

API：`POST /engine/opening`，JSON 字段 `moves_text` 和 `player_side`。
返回验证后的局面、规范化步骤、逐步局面和 `next_actor`。

## 开局训练报告（第一版）

开始对局后，点击棋谱下方“开局表现分析”。报告分析截至点击时的全部实际
走子，预设步骤和机器人走子不计入孩子得分；预设起点及玩家颜色在新开局时
固定，之后编辑设置不会改变这局的评分边界。超过第12回合会注明包含续弈。
分析和查看期间暂停棋钟并禁止落子，点击“继续对局”恢复；失败也可继续对局。
继续走棋后会标明报告已经过时，新开局则清除旧报告。

报告包含百分制表现分、最多3个明显失误及替代变化、起始与当前局面评价、
物质/子力发展/王安全/中心兵形观察，以及最多2条提示。无实际走子不评分，
不足5步注明样本较少。观察项只描述可计算的事实，不自动扣分或假装解释战略。
报告采用中英文对照：中文在前，英文紧随，覆盖标题、得分、失误原因、局面
观察、提示、说明和计算方法。SAN走法保持原样，评分规则不随显示语言变化。

分析完全离线：Stockfish 满强度单线程，每次搜索使用50000节点、深度18、
0.4秒上限（先达到者为准），与对弈难度无关。训练评分 v2 为自定义、尚未校准
的规则：普通评价步骤的单步分为 `100 * exp(-损失兵值)`，总分为平均单步分的
80%加最差单步分的20%。优势、均势、劣势中同样的评价损失扣分相同。
允许原本可避免的强制将杀记0分；漏掉己方强制将杀且未允许对手将杀记40分；
保持己方将杀、或原本已无法避免被将杀，不按将杀距离变化额外扣分。
报告列出逐步得分及计算依据。这不是准确率、孩子实际胜率或棋力等级。
将杀评价单独处理，固定预算有分析误差。
第一版不缓存分析，长棋谱需等待更久，最多支持200回合。

API：`POST /engine/opening-report`，提交 `fen`、`played_pgn_text`、
`preset_pgn_text` 和 `player_side`；不匹配的棋谱/起点会被拒绝。

## PGN Import

Import a PGN file and print basic stats:

```powershell
.\.venv\Scripts\python.exe -m app.cli.import_pgn path\to\games.pgn
```

Generate a rule-based style profile:

```powershell
.\.venv\Scripts\python.exe -m app.cli.import_pgn --style path\to\games.pgn
```

The importer records each position before the real played move:

```text
fen, turn, move_uci, move_san, result
```

The style profile summarizes both sides with the original Version 1.0 fields:

```text
opening.first_moves, opening.lines, castling, capture tendencies, queen trade tendencies
```

It also includes Version 1.1 feature fields under `features` using schema version
`1.1`. These features are used by the selector to compare the PGN-side profile
against each Stockfish candidate:

```text
opening_first_move, capture_when_available, queen_trade, castling,
simplification, complexity, king_attack, piece_activity, material_risk,
center_control, checking_move, threat_creation
```


默认难度为 Expert，风格棋手默认“引擎风格 / Engine Style”，权重为引擎 1、风格 0。
两个权重双向联动，总和始终为 1；界面不再提供随机权重，游戏请求固定随机权重为 0。
选择引擎风格重置权重为 1:0；选择棋手时，仅在当前权重为 1:0 时调整为 0.6:0.4。
引擎风格忽略已保存的棋手画像；低难度使用第一次原生等级采样的走法，不按棋手风格重选。
API 新增可选 `engine_style`（默认 false），原有 API 权重与画像选择默认行为保持兼容。
