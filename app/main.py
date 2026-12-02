from fastapi import FastAPI
from fastapi.responses import HTMLResponse

from app.api.engine import router as engine_router
from app.api.style_profile import router as style_profile_router

app = FastAPI(title="ChessBot API", version="0.1.0")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
def home() -> str:
    return """
<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>ChessBot Board</title>
  <style>
    :root {
      color-scheme: light;
      --bg: #eef2f3;
      --panel: #ffffff;
      --ink: #172126;
      --muted: #647176;
      --line: #ced8dc;
      --accent: #0f7a70;
      --accent-dark: #0b5952;
      --danger: #a13d28;
      --light-square: #e7d8b8;
      --dark-square: #6b8f72;
      --selected: #f4c542;
      --target: #2d6cdf;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      min-height: 100vh;
      background: var(--bg);
      color: var(--ink);
      font-family: "Segoe UI", Arial, sans-serif;
      letter-spacing: 0;
    }
    main {
      width: min(1180px, calc(100vw - 28px));
      margin: 0 auto;
      padding: 24px 0 38px;
    }
    header {
      display: flex;
      align-items: end;
      justify-content: space-between;
      gap: 18px;
      margin-bottom: 18px;
    }
    h1 {
      margin: 0;
      font-size: 30px;
      font-weight: 760;
    }
    .status {
      min-height: 24px;
      color: var(--muted);
      text-align: right;
    }
    .layout {
      display: grid;
      grid-template-columns: minmax(340px, 560px) minmax(300px, 1fr);
      gap: 18px;
      align-items: start;
    }
    .board-shell, .controls {
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 16px;
      min-width: 0;
    }
    .board-wrap {
      display: grid;
      grid-template-columns: 24px minmax(0, 1fr);
      gap: 8px;
      align-items: stretch;
      max-width: 560px;
      margin: 0 auto;
    }
    .ranks, .files {
      color: var(--muted);
      font-size: 12px;
      font-weight: 700;
      user-select: none;
    }
    .ranks {
      display: grid;
      grid-template-rows: repeat(8, 1fr);
      text-align: center;
    }
    .ranks span, .files span {
      display: grid;
      place-items: center;
    }
    .files {
      grid-column: 2;
      display: grid;
      grid-template-columns: repeat(8, 1fr);
      margin-top: 6px;
      min-height: 18px;
    }
    .board {
      aspect-ratio: 1;
      width: min(100%, 520px);
      justify-self: center;
      display: grid;
      grid-template-columns: repeat(8, minmax(0, 1fr));
      grid-template-rows: repeat(8, minmax(0, 1fr));
      border: 2px solid #2f4546;
      border-radius: 6px;
      overflow: hidden;
    }
    .square {
      position: relative;
      width: 100%;
      height: 100%;
      min-width: 0;
      min-height: 0;
      padding: 0;
      border: 0;
      border-radius: 0;
      display: grid;
      place-items: center;
      font-size: clamp(24px, 7vw, 54px);
      font-family: "Segoe UI Symbol", "Noto Sans Symbols 2", "Segoe UI", Arial, sans-serif;
      line-height: 1;
      cursor: pointer;
      color: #111;
      text-shadow: 0 1px 1px rgba(255,255,255,0.35);
    }
    .square.light { background: var(--light-square); }
    .square.dark { background: var(--dark-square); }
    .square.selected { outline: 4px solid var(--selected); outline-offset: -4px; }
    .square.target::after {
      content: "";
      width: 30%;
      height: 30%;
      border-radius: 50%;
      background: rgba(45,108,223,0.52);
      position: absolute;
    }
    .square.capture::after {
      content: "";
      width: 76%;
      height: 76%;
      border: 4px solid rgba(45,108,223,0.55);
      border-radius: 50%;
      position: absolute;
    }
    .square:disabled {
      cursor: wait;
    }
    .game-strip {
      display: grid;
      grid-template-columns: repeat(5, minmax(0, 1fr));
      gap: 10px;
      margin-top: 14px;
    }
    .metric {
      min-width: 0;
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 10px;
      background: #f9fbfb;
    }
    .metric span {
      display: block;
      color: var(--muted);
      font-size: 12px;
      margin-bottom: 4px;
    }
    .metric strong {
      display: block;
      font-size: 18px;
      overflow-wrap: anywhere;
    }
    .metric.active-clock {
      border-color: var(--accent);
      box-shadow: inset 0 0 0 1px var(--accent);
    }
    label {
      display: grid;
      gap: 7px;
      margin-bottom: 13px;
      font-size: 13px;
      font-weight: 650;
    }
    input, textarea, select {
      width: 100%;
      border: 1px solid var(--line);
      border-radius: 6px;
      padding: 8px 10px;
      font: inherit;
      color: var(--ink);
      background: #fff;
    }
    input, select { min-height: 38px; }
    textarea {
      min-height: 150px;
      resize: vertical;
      font-family: Consolas, "Courier New", monospace;
      line-height: 1.35;
    }
    textarea[readonly] {
      background: #f6f8f8;
      color: #263238;
    }
    .feature-output {
      min-height: 230px;
      white-space: pre;
    }
    .move-list-output {
      min-height: 130px;
      white-space: pre;
    }
    .label-row {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
    }
    .label-row button.command {
      min-height: 34px;
      padding: 0 14px;
      white-space: nowrap;
    }
    .grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 10px;
    }
    .actions {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 10px;
      margin: 4px 0 14px;
    }
    .game-actions { grid-template-columns: repeat(3, minmax(0, 1fr)); }
    button.command {
      min-height: 40px;
      border: 0;
      border-radius: 6px;
      background: var(--accent);
      color: #fff;
      font: inherit;
      font-weight: 750;
      cursor: pointer;
    }
    button.command.secondary {
      background: #425b63;
    }
    button.command:disabled {
      opacity: 0.58;
      cursor: wait;
    }
    .position {
      margin-top: 12px;
      color: var(--muted);
      font-size: 12px;
      overflow-wrap: anywhere;
    }
    .log {
      min-height: 82px;
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 10px;
      background: #f9fbfb;
      color: var(--muted);
      font-size: 13px;
      line-height: 1.45;
    }
    .log strong { color: var(--ink); }
    .opening-presets-note {
      color: var(--muted);
      font-size: 12px;
      line-height: 1.45;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }
    .opening-presets-note.has-errors {
      white-space: pre-wrap;
      overflow-wrap: anywhere;
      color: var(--danger);
      border: 1px solid var(--line);
      border-radius: 6px;
      padding: 8px;
      background: #f9fbfb;
    }
    .error { color: var(--danger); }
    .promotion {
      display: none;
      gap: 8px;
      margin-top: 12px;
    }
    .promotion.open { display: grid; grid-template-columns: repeat(4, 1fr); }
    .promotion button {
      min-height: 40px;
      border: 1px solid var(--line);
      border-radius: 6px;
      background: #fff;
      font-size: 22px;
      cursor: pointer;
    }
    @media (max-width: 860px) {
      header, .layout { display: block; }
      .status { text-align: left; margin-top: 8px; }
      .board-shell { margin-bottom: 16px; }
      .game-strip, .grid, .actions { grid-template-columns: 1fr; }
      .square { font-size: clamp(22px, 10vw, 48px); }
    }
  </style>
</head>
<body>
  <main>
    <header>
      <h1>ChessBot Board</h1>
      <div>
        <div id="status" class="status">White to move.</div>
        <div class="status"><a href="/target-player-styles">设定目标棋手风格 / Configure target player style</a></div>
      </div>
    </header>

    <div class="layout">
      <section class="board-shell">
        <div class="board-wrap">
          <div id="rank-labels" class="ranks">
            <span>8</span><span>7</span><span>6</span><span>5</span>
            <span>4</span><span>3</span><span>2</span><span>1</span>
          </div>
          <div id="board" class="board" aria-label="Chess board"></div>
          <div id="file-labels" class="files">
            <span>a</span><span>b</span><span>c</span><span>d</span>
            <span>e</span><span>f</span><span>g</span><span>h</span>
          </div>
        </div>
        <div id="promotion" class="promotion" aria-label="Promotion choices">
          <button type="button" data-piece="q">Q</button>
          <button type="button" data-piece="r">R</button>
          <button type="button" data-piece="b">B</button>
          <button type="button" data-piece="n">N</button>
        </div>
        <div class="game-strip">
          <div class="metric"><span>Turn</span><strong id="turn">White</strong></div>
          <div class="metric"><span>White time</span><strong id="white-clock">15:00</strong></div>
          <div class="metric"><span>Black time</span><strong id="black-clock">15:00</strong></div>
          <div class="metric"><span>Player</span><strong id="player-move">-</strong></div>
          <div class="metric"><span>Bot</span><strong id="bot-move">-</strong></div>
        </div>
        <div id="fen" class="position"></div>
        <div class="pgn-move-panel" title="只读区域。这里按照 PGN 格式记录当前棋局，每一行显示一个完整回合：白方一步和黑方一步。Read-only. This records the current game in PGN format, with one full move per line: White move and Black move.">
          <div class="label-row">
            <label for="pgn-move-list">棋局步骤 / PGN move list</label>
            <button id="save-game" type="button" class="command secondary" title="保存当前棋局 PGN。Save the current game PGN.">保存棋局 / Save game</button>
          </div>
          <textarea id="pgn-move-list" class="move-list-output" readonly aria-readonly="true" placeholder="棋局步骤会显示在这里。PGN moves appear here."></textarea>
          <div class="actions">
            <button id="opening-report" type="button" class="command secondary">开局表现分析 / Opening report</button>
            <button id="resume-report" type="button" class="command" hidden>继续对局 / Resume</button>
          </div>
          <section id="opening-report-panel" hidden aria-label="开局训练报告">
            <strong>开局训练报告 / Opening training report</strong>
            <div id="opening-report-note" class="opening-presets-note" role="status"></div>
            <textarea id="opening-report-output" readonly aria-label="开局训练报告内容" style="min-height: 420px; white-space: pre-wrap;"></textarea>
          </section>
        </div>
      </section>

      <aside class="controls">
        <div class="grid">
          <label title="Set each side's starting clock for a new game, in minutes.">
            棋局时长 / Time (minutes)
            <input id="time-control-minutes" type="number" min="1" max="180" step="1" value="15" placeholder="15" title="Set each side's starting clock for a new game, in minutes.">
          </label>
          <label title="Seconds added to the mover's clock after each move.">
            每步加秒 / Increment (seconds)
            <input id="increment-seconds" type="number" min="0" max="180" step="1" value="0" placeholder="0" title="Seconds added to the mover's clock after each move.">
          </label>
        </div>
        <div>指定开局 / Opening (SAN，可留空)</div>
        <label>常见开局 / Common openings
          <select id="opening-preset"><option value="">自定义 / Custom</option></select>
        </label>
        <div id="opening-presets-note" class="opening-presets-note" role="status">正在加载常见开局…</div>
        <textarea id="opening-moves" aria-label="指定开局 / Opening" rows="3" placeholder="1. e4 e5 2. Nf3 Nc6 3. Bb5 a6"></textarea>
        <div class="grid">
          <select id="opening-preview-mode" aria-label="开局预览方式">
            <option value="instant" selected>直接进入</option>
            <option value="step">逐步播放</option>
          </select>
          <button id="preview-opening" type="button" class="command secondary">预览开局 / Preview opening</button>
        </div>
        <div class="actions game-actions">
          <button id="new-game" type="button" class="command" title="重新开始一盘棋。Start a new game from the initial position.">新开局 / New game</button>
          <button id="reset-board" type="button" class="command secondary" title="刷新页面并重置棋盘。Reload the page and reset the board.">重置棋盘 / Reset board</button>
          <button id="flip-board" type="button" class="command secondary" title="翻转棋盘视角，不改变当前局面。Flip the board view without changing the position.">翻转棋盘 / Flip board</button>
          <button id="retry-bot" type="button" class="command secondary" hidden>重试机器人 / Retry bot</button>
        </div>
        <label title="选择玩家实际执白还是执黑。Choose whether the player plays White or Black.">
          玩家执棋方 / Player side
          <select id="player-side" title="选择玩家实际执白还是执黑。Choose whether the player plays White or Black.">
            <option value="white" selected>白方 / White</option>
            <option value="black">黑方 / Black</option>
          </select>
        </label>
        <label title="选择要模仿的目标棋手。Choose the target player style profile.">
          风格棋手 / Style player
          <select id="target-player" title="选择要模仿的目标棋手。Choose the target player style profile.">
            <option value="">Loading target players...</option>
          </select>
        </label>
        <div id="target-player-note" class="log">Loading target player styles.</div>
        <div class="log">
          <strong>设定目标棋手风格 / Target player style setup</strong><br>
          当前主流程使用 target_player_styles 目录中的棋手 JSON。PGN/AI 分析入口暂时保留为后续 profile 编辑工具。
        </div>
        <label style="display: none;" title="范围：至少 1 个字符。粘贴用于分析和模仿风格的 PGN 棋局文本。Range: at least 1 character. Paste PGN games used to analyze and imitate playing style.">
          PGN 风格来源 / PGN style source (至少 1 个字符 / min 1 char)
          <textarea id="pgn-text" name="pgn_text" required placeholder="粘贴 PGN 棋局文本 / Paste PGN game text" title="粘贴用于分析和模仿风格的 PGN 棋局文本。Paste PGN games used to analyze and imitate playing style.">[Event "Example"]
[TargetSide "b"]
[Result "*"]

1. e4 e5 2. Nf3 Nc6 *</textarea>
        </label>
        <label style="display: none;" title="选择风格分析工具。Choose the style analysis tool.">
          风格分析工具 / Style analysis tool
          <select id="style-tool" title="选择风格分析工具。Choose the style analysis tool.">
            <option value="mock">无AI / No AI</option>
            <option value="openai">OpenAI</option>
            <option value="gemini" selected>Gemini</option>
            <option value="manual">手动 / Manual</option>
          </select>
        </label>
        <label id="manual-style-panel" style="display: none;" title="手动粘贴 Style Profile JSON，然后点击确认手动内容。Paste Style Profile JSON manually, then confirm it.">
          手动风格 JSON / Manual style JSON
          <textarea id="manual-style-json" class="feature-output" placeholder="在这里粘贴 combined_profile JSON，或完整分析结果 JSON。Paste combined_profile JSON, or the full analysis result JSON here."></textarea>
          <button id="confirm-manual-style" type="button" class="command secondary" title="确认手动 JSON 并关闭输入框。Confirm manual JSON and close this input.">确认手动内容 / Confirm manual content</button>
        </label>
        <div class="actions" style="display: none;">
          <button id="analyze-style" type="button" class="command" title="分析上方 PGN 并生成风格特征画像。Analyze the PGN above and generate a style feature profile.">风格分析 / Analyze style</button>
        </div>
        <label title="只读区域。点击风格分析后，这里显示中英文风格特征分析结果。Read-only. After Analyze style, this shows bilingual style feature analysis results.">
          风格特征分析结果 / Style feature analysis result
          <textarea id="style-analysis-result" class="feature-output" readonly aria-readonly="true" placeholder="风格分析结果会显示在这里。Style analysis results appear here."></textarea>
        </label>
        <div class="grid">
          <label title="选择 Bot 难度。Easy 使用 Stockfish Skill Level 5；Medium 使用 10；Medium+ 使用 12；Hard 使用 15；Expert 使用满血 Stockfish。Choose bot difficulty. Easy uses Stockfish Skill Level 5; Medium uses 10; Medium+ uses 12; Hard uses 15; Expert uses full-strength Stockfish.">
            Bot 难度 / Bot difficulty
            <select id="bot-difficulty" title="选择 Bot 难度。Easy 使用 Stockfish Skill Level 5；Medium 使用 10；Medium+ 使用 12；Hard 使用 15；Expert 使用满血 Stockfish。Choose bot difficulty. Easy uses Stockfish Skill Level 5; Medium uses 10; Medium+ uses 12; Hard uses 15; Expert uses full-strength Stockfish.">
              <option value="5">Easy / 简单</option>
              <option value="10" selected>Medium / 中等</option>
              <option value="12">Medium+ / 中等偏难</option>
              <option value="15">Hard / 困难</option>
              <option value="20">Expert / 专家（满血）</option>
            </select>
          </label>
          <label title="范围：5 到 10。候选步数越多，机器人会比较更多可能走法，但耗时略高。Range: 5 to 10. More candidates means the bot compares more possible moves, with slightly more cost.">
            候选步数 / Candidate count (5 ~ 10)
            <input id="count" type="number" min="5" max="10" value="10" placeholder="5 ~ 10" title="候选步数越多，机器人会比较更多可能走法，但耗时略高。More candidates means the bot compares more possible moves, with slightly more cost.">
          </label>
          <label title="范围：0.01 到 10 秒。每步给 Stockfish 的思考时间；越大通常越强但等待更久。Range: 0.01 to 10 seconds. Thinking time per move for Stockfish; higher is usually stronger but slower.">
            思考时间 / Time limit (0.01 ~ 10 秒 / sec)
            <input id="time-limit" type="number" min="0.01" max="10" step="0.01" value="0.2" placeholder="0.01 ~ 10" title="每步给 Stockfish 的思考时间；越大通常越强但等待更久。Thinking time per move for Stockfish; higher is usually stronger but slower.">
          </label>
        </div>
        <p class="muted">简单至困难：在所选难度的走法中按棋手风格选择，每步可能等待数秒。候选数量和下方权重仅用于专家档。<br>Easy to Hard: choose by player style among moves sampled at the selected difficulty; replies may take several seconds. Candidate count and weights below apply only to Expert.</p>
        <div class="grid">
          <label title="范围：0 到 1。引擎强度权重；越接近 1，越偏向 Stockfish 推荐。Range: 0 to 1. Engine strength weight; closer to 1 favors Stockfish recommendations more.">
            引擎权重 / Engine weight (0 ~ 1)
            <input id="engine-weight" type="number" min="0" max="1" step="0.01" value="0.35" placeholder="0 ~ 1" title="引擎强度权重；越接近 1，越偏向 Stockfish 推荐。Engine strength weight; closer to 1 favors Stockfish recommendations more.">
          </label>
          <label title="范围：0 到 1。风格模仿权重；越接近 1，越偏向 PGN 中的走棋习惯。Range: 0 to 1. Style imitation weight; closer to 1 favors the PGN player's habits more.">
            风格权重 / Style weight (0 ~ 1)
            <input id="style-weight" type="number" min="0" max="1" step="0.01" value="0.60" placeholder="0 ~ 1" title="风格模仿权重；越接近 1，越偏向 PGN 中的走棋习惯。Style imitation weight; closer to 1 favors the PGN player's habits more.">
          </label>
        </div>
        <div class="grid">
          <label title="范围：0 到 1。随机性权重；越高越不可预测，但棋力可能下降。Range: 0 to 1. Randomness weight; higher is less predictable but may weaken play.">
            随机权重 / Random weight (0 ~ 1)
            <input id="random-weight" type="number" min="0" max="1" step="0.01" value="0.05" placeholder="0 ~ 1" title="随机性权重；越高越不可预测，但棋力可能下降。Randomness weight; higher is less predictable but may weaken play.">
          </label>
          <label title="范围：任意整数，可留空。填写后同一局面和参数会产生可复现的随机结果。Range: any integer, optional. Set it to make randomness reproducible for the same position and parameters.">
            随机种子 / Random seed (整数或留空 / integer or blank)
            <input id="random-seed" type="number" placeholder="可选 / optional" title="填写后同一局面和参数会产生可复现的随机结果。Set it to make randomness reproducible for the same position and parameters.">
          </label>
        </div>
        <div id="log" class="log">Select a white piece, then choose a destination square.</div>
        <label title="只读区域。每次机器人走棋后，这里只显示当前这一步的全部 Version 1.1 风格特征字段和值。Read-only. After each bot move, this shows only the current move's Version 1.1 style feature fields and values.">
          Bot 特征字段 / Bot feature fields
          <textarea id="bot-feature-log" class="feature-output" readonly aria-readonly="true" placeholder="显示 Bot 当前步特征字段 / Current bot move feature fields appear here."></textarea>
        </label>
      </aside>

    </div>
  </main>

  <script>
    const START_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";
    const START_LEGAL_MOVES = [
      "a2a3","a2a4","b2b3","b2b4","c2c3","c2c4","d2d3","d2d4",
      "e2e3","e2e4","f2f3","f2f4","g2g3","g2g4","h2h3","h2h4",
      "b1a3","b1c3","g1f3","g1h3"
    ];
    const PIECES = {
      p: "♟", r: "♜", n: "♞", b: "♝", q: "♛", k: "♚",
      P: "♙", R: "♖", N: "♘", B: "♗", Q: "♕", K: "♔"
    };
    const FILES = ["a", "b", "c", "d", "e", "f", "g", "h"];

    const boardEl = document.querySelector("#board");
    const rankLabelsEl = document.querySelector("#rank-labels");
    const fileLabelsEl = document.querySelector("#file-labels");
    const statusEl = document.querySelector("#status");
    const turnEl = document.querySelector("#turn");
    const whiteClockEl = document.querySelector("#white-clock");
    const blackClockEl = document.querySelector("#black-clock");
    const playerMoveEl = document.querySelector("#player-move");
    const botMoveEl = document.querySelector("#bot-move");
    const fenEl = document.querySelector("#fen");
    const logEl = document.querySelector("#log");
    const botFeatureLogEl = document.querySelector("#bot-feature-log");
    const styleAnalysisResultEl = document.querySelector("#style-analysis-result");
    const pgnMoveListEl = document.querySelector("#pgn-move-list");
    const styleToolEl = document.querySelector("#style-tool");
    const manualStylePanelEl = document.querySelector("#manual-style-panel");
    const manualStyleJsonEl = document.querySelector("#manual-style-json");
    const playerSideEl = document.querySelector("#player-side");
    const timeControlMinutesEl = document.querySelector("#time-control-minutes");
    const incrementSecondsEl = document.querySelector("#increment-seconds");
    const engineWeightEl = document.querySelector("#engine-weight");
    const styleWeightEl = document.querySelector("#style-weight");
    const randomWeightEl = document.querySelector("#random-weight");
    const targetPlayerEl = document.querySelector("#target-player");
    const targetPlayerNoteEl = document.querySelector("#target-player-note");
    const promotionEl = document.querySelector("#promotion");
    const saveGameButton = document.querySelector("#save-game");

    let game = {
      fen: START_FEN,
      turn: "white",
      legalMoves: START_LEGAL_MOVES,
      isGameOver: false
    };
    let selected = null;
    let pendingPromotion = null;
    let isBusy = false;
    let pendingBotTurn = null;
    let isFlipped = false;
    let botFeatureMoveCount = 0;
    let moveHistory = [];
    let bestReplyHistory = [];
    let activeTargetPlayerProfile = null;
    let gameStarted = false;
    let gamePlayerSide = "white";
    let presetPgnText = "";
    let reportPaused = false;
    let reportResumeSide = null;
    let reportFen = null;
    let clockTimer = null;
    let clocks = createClockState();
    const openingPresetEl = document.querySelector("#opening-preset");
    const openingMovesEl = document.querySelector("#opening-moves");
    const openingPresetsNoteEl = document.querySelector("#opening-presets-note");
    let openingPresets = [];
    openingPresetEl.addEventListener("change", selectOpeningPreset);
    openingMovesEl.addEventListener("input", editOpeningMoves);
    document.querySelector("#preview-opening").addEventListener("click", previewOpening);

    async function previewOpening() {
      if (isBusy || gameStarted) return;
      isBusy = true;
      render();
      try {
        const body = await validateOpening();
        selected = null;
        pendingPromotion = null;
        promotionEl.classList.remove("open");
        isFlipped = playerSideEl.value === "black";
        if (document.querySelector("#opening-preview-mode").value === "step") {
          game = {fen: START_FEN, turn: "white", legalMoves: START_LEGAL_MOVES, isGameOver: false};
          render();
          statusEl.textContent = "正在播放指定开局…";
          for (let index = 0; index < body.frames.length; index++) {
            await new Promise(resolve => setTimeout(resolve, 2000));
            game = openingState(body.frames[index]);
            render();
            statusEl.textContent = `开局预览 ${index + 1}/${body.frames.length}：${body.moves[index].san}`;
          }
        }
        game = openingState(body);
        render();
        statusEl.textContent = body.status;
        logEl.textContent = "开局预览完成。点击新开局开始对弈。";
      } catch (error) {
        statusEl.textContent = "开局校验失败。";
        logEl.textContent = error.message;
      } finally { isBusy = false; render(); }
    }

    function selectOpeningPreset() {
      const preset = openingPresets.find(item => item.id === openingPresetEl.value);
      openingMovesEl.value = preset ? preset.moves : "";
    }

    function editOpeningMoves() {
      openingPresetEl.value = "";
    }

    async function loadOpeningPresets() {
      try {
        const response = await fetch("/engine/opening-presets", {cache: "no-store"});
        const body = await response.json();
        if (!response.ok) throw new Error(body.detail || "Loading openings failed");
        openingPresets = body.openings;
        for (const preset of openingPresets) {
          const option = document.createElement("option");
          option.value = preset.id;
          option.textContent = preset.name;
          openingPresetEl.appendChild(option);
        }
        openingPresetsNoteEl.classList.toggle("has-errors", body.warnings.length > 0);
        openingPresetsNoteEl.textContent = body.warnings.length
          ? body.warnings.join("\\n")
          : `已加载 ${openingPresets.length} 个常见开局，可选择后继续编辑步骤。`;
      } catch (error) {
        openingPresetsNoteEl.classList.add("has-errors");
        openingPresetsNoteEl.textContent = `常见开局加载失败，仍可自定义输入。${error.message}`;
      }
    }

    function openingState(body) {
      return {fen: body.fen, turn: body.turn, legalMoves: body.legal_moves, isGameOver: body.is_game_over};
    }

    async function validateOpening() {
      const response = await fetch("/engine/opening", {
        method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify({moves_text: document.querySelector("#opening-moves").value, player_side: playerSideEl.value})
      });
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail || "Opening validation failed");
      return body;
    }

    const FEATURE_LABELS = {
      opening_first_move: "开局首着 / Opening first move",
      capture_when_available: "有吃子机会时吃子 / Capture when available",
      queen_trade: "换后 / Queen trade",
      castling: "易位 / Castling",
      simplification: "简化兑子 / Simplification",
      complexity: "复杂度 / Complexity",
      king_attack: "王翼攻击 / King attack",
      piece_activity: "子力活跃度 / Piece activity",
      material_risk: "物质风险 / Material risk",
      center_control: "中心控制 / Center control",
      checking_move: "将军步 / Checking move",
      threat_creation: "制造威胁 / Threat creation"
    };

    const FEATURE_FIELD_LABELS = {
      profile_value: "画像值 / Profile value",
      candidate_value: "候选步值 / Candidate value",
      weight: "权重 / Weight",
      profile_confidence: "画像置信度 / Profile confidence",
      candidate_confidence: "候选步置信度 / Candidate confidence",
      effective_weight: "有效权重 / Effective weight",
      match_score: "匹配分 / Match score",
      contribution: "贡献值 / Contribution",
      reason: "原因 / Reason"
    };

    document.querySelector("#new-game").addEventListener("click", resetGame);
    document.querySelector("#retry-bot").addEventListener("click", () => {
      if (!isBusy && pendingBotTurn && !game.isGameOver && !clocks.flagged) {
        startTurnClock(game.turn);
        playBotOpeningMove();
      }
    });
    document.querySelector("#reset-board").addEventListener("click", () => window.location.reload());
    document.querySelector("#opening-report").addEventListener("click", analyzeOpeningReport);
    document.querySelector("#resume-report").addEventListener("click", resumeAfterReport);
    saveGameButton.addEventListener("click", saveGame);
    document.querySelector("#analyze-style").addEventListener("click", analyzeStyleProfile);
    document.querySelector("#confirm-manual-style").addEventListener("click", confirmManualStyle);
    styleWeightEl.addEventListener("input", syncEngineWeightFromStyle);
    document.querySelector("#bot-difficulty").addEventListener("change", updateDifficultyControls);
    updateDifficultyControls();
    styleToolEl.addEventListener("change", () => {
      manualStylePanelEl.style.display = styleToolEl.value === "manual" ? "grid" : "none";
    });
    targetPlayerEl.addEventListener("change", () => {
      activateSelectedTargetPlayer();
    });
    playerSideEl.addEventListener("change", () => {
      updateTargetPlayerNote();
    });
    document.querySelector("#flip-board").addEventListener("click", () => {
      isFlipped = !isFlipped;
      selected = null;
      render();
    });
    promotionEl.addEventListener("click", (event) => {
      const button = event.target.closest("button[data-piece]");
      if (!button || !pendingPromotion) {
        return;
      }
      const move = pendingPromotion + button.dataset.piece;
      pendingPromotion = null;
      promotionEl.classList.remove("open");
      playMove(move);
    });

    initializeClocksFromControls();
    render();
    statusEl.textContent = "Press New game to start.";
    logEl.textContent = "Press New game to start the clock and begin play.";
    loadTargetPlayers();
    loadOpeningPresets();

    async function loadTargetPlayers() {
      try {
        const response = await fetch("/style-profile/target-players");
        const body = await parseJsonResponse(response);
        if (!response.ok) {
          throw new Error(body.detail || "Loading target players failed");
        }

        const players = body.players || [];
        targetPlayerEl.innerHTML = "";
        if (players.length === 0) {
          const option = document.createElement("option");
          option.value = "";
          option.textContent = "No target players found";
          targetPlayerEl.appendChild(option);
          targetPlayerEl.disabled = true;
          targetPlayerNoteEl.textContent = "No target player profiles were found under target_player_styles.";
          styleAnalysisResultEl.value = "No target player profiles found.";
          return;
        }

        for (const player of players) {
          const option = document.createElement("option");
          option.value = player.name;
          option.textContent = player.name;
          targetPlayerEl.appendChild(option);
        }
        targetPlayerEl.disabled = false;
        await activateSelectedTargetPlayer();
      } catch (error) {
        targetPlayerNoteEl.innerHTML = `<span class="error">${escapeHtml(error.message)}</span>`;
        styleAnalysisResultEl.value = `Target player loading failed\n${error.message}`;
      }
    }

    async function activateSelectedTargetPlayer() {
      const playerName = targetPlayerEl.value;
      if (!playerName) {
        activeTargetPlayerProfile = null;
        updateTargetPlayerNote();
        return;
      }

      targetPlayerNoteEl.textContent = `Loading ${playerName}...`;
      try {
        const response = await fetch(`/style-profile/target-players/${encodeURIComponent(playerName)}/active`, {
          method: "POST"
        });
        const body = await parseJsonResponse(response);
        if (!response.ok) {
          throw new Error(body.detail || "Activating target player failed");
        }

        activeTargetPlayerProfile = body;
        styleAnalysisResultEl.value = formatTargetPlayerProfileResult(body);
        updateTargetPlayerNote();
        statusEl.textContent = "Target player style ready.";
      } catch (error) {
        activeTargetPlayerProfile = null;
        targetPlayerNoteEl.innerHTML = `<span class="error">${escapeHtml(error.message)}</span>`;
        styleAnalysisResultEl.value = `Target player activation failed\n${error.message}`;
      }
    }

    function updateTargetPlayerNote() {
      if (!activeTargetPlayerProfile) {
        targetPlayerNoteEl.textContent = "No active target player style.";
        return;
      }
      const botSide = playerSideEl.value === "white" ? "black" : "white";
      const sideAvailable = botSide === "white"
        ? activeTargetPlayerProfile.has_white
        : activeTargetPlayerProfile.has_black;
      const availability = sideAvailable ? "available" : "missing or low confidence";
      targetPlayerNoteEl.textContent =
        `Bot will imitate ${activeTargetPlayerProfile.name}'s ${botSide} style (${availability}).`;
      styleAnalysisResultEl.value = formatTargetPlayerProfileResult(activeTargetPlayerProfile);
    }

    function clearOpeningReport() {
      reportPaused = false;
      reportResumeSide = null;
      reportFen = null;
      document.querySelector("#opening-report-panel").hidden = true;
      document.querySelector("#resume-report").hidden = true;
    }

    function resumeAfterReport() {
      if (isBusy || !reportPaused) return;
      reportPaused = false;
      if (reportResumeSide && !game.isGameOver && !clocks.flagged) startTurnClock(reportResumeSide);
      reportResumeSide = null;
      document.querySelector("#resume-report").hidden = true;
      render();
    }

    function formatOpeningReport(body) {
      const pair = (zh, en) => en ? `${zh}\\n${en}` : zh;
      const side = body.player_side === "white" ? "White" : "Black";
      const loss = body.average_cp_loss === null ? null : (body.average_cp_loss / 100).toFixed(2);
      const rows = [
        `本次走子质量 / Move quality：${body.score === null ? "暂无评分 / Not scored" : body.score + "/100"}`,
        pair(`评估${body.player_side === "white" ? "白方" : "黑方"}实际走子 ${body.evaluated_moves} 步；排除预设 ${body.preset_plies} 步；截止第 ${body.total_plies} 个半回合。`,
          `Scored ${body.evaluated_moves} actual ${side} moves; excluded ${body.preset_plies} preset plies; snapshot after ply ${body.total_plies}.`),
        body.score === null ? pair("尚无你实际走出的步骤，暂不评分。", "No actual player moves to score yet.")
          : pair(`明显失误 ${body.mistake_count} 次；普通评价步骤的平均损失 ${loss === null ? "不适用" : loss + " 兵"}。`,
            `Significant mistakes: ${body.mistake_count}; average loss for ordinary evaluations: ${loss === null ? "not applicable" : loss + " pawns"}.`),
        body.score === null ? "" : pair(`评分 v2：平均单步分 ${body.mean_move_score} × 80% + 最差单步分 ${body.worst_move_score} × 20%。`,
          `Score v2: mean move score ${body.mean_move_score} × 80% + worst move score ${body.worst_move_score} × 20%.`),
        "", "单步评分 / Move-by-move scores：",
        ...body.moves.map(item => pair(`第 ${item.move_number} 回合 ${item.san}：${item.cp_loss === null ? "将杀情况单独评分" : "评价损失 " + (item.cp_loss / 100).toFixed(2) + " 兵"}，${item.quality}/100`,
          `Move ${item.move_number}, ${item.san}: ${item.cp_loss === null ? "mate scored separately" : "evaluation loss " + (item.cp_loss / 100).toFixed(2) + " pawns"}; ${item.quality}/100`)),
        "", "一、明显的失误步骤 / 1. Significant mistakes"
      ];
      if (!body.mistakes.length) rows.push(body.evaluated_moves
        ? pair("本次未发现达到报告标准的明显失误。", "No significant mistakes meeting this report's threshold were found.")
        : pair("暂无可分析的实际走子。", "No actual player moves to analyze yet."));
      for (const item of body.mistakes) {
        rows.push(pair(`第 ${item.move_number} 回合 ${item.san}：${item.reason}`,
          item.reason_en ? `Move ${item.move_number}, ${item.san}: ${item.reason_en}` : ""),
          `替代走法 / Alternative：${item.best_san}；参考变化 / Suggested line：${item.variation}`);
      }
      rows.push("", "二、当前局面评价 / 2. Current position",
        pair(`训练起点：${body.start_evaluation.text}`, body.start_evaluation.text_en ? `Starting position: ${body.start_evaluation.text_en}` : ""),
        pair(`当前局面：${body.current_evaluation.text}`, body.current_evaluation.text_en ? `Current position: ${body.current_evaluation.text_en}` : ""));
      for (const item of body.observations) rows.push("", pair(`${item.title}：${item.text}`, item.text_en ? `${item.title_en}: ${item.text_en}` : ""));
      rows.push("", "三、有限的提示 / 3. Focused tips",
        ...body.hints.map((hint, index) => pair(`${index + 1}. ${hint}`, (body.hints_en || [])[index])),
        "", "说明 / Notes", ...body.warnings.map((warning, index) => pair(warning, (body.warnings_en || [])[index])),
        "", "分析方法 / Analysis method：", pair(body.method, body.method_en));
      return rows.join("\\n");
    }

    async function analyzeOpeningReport() {
      if (isBusy || !gameStarted) return;
      if (!reportPaused) {
        reportResumeSide = clocks.runningSide;
        stopClock();
        reportPaused = true;
        if (clocks.flagged) handleClockFlag(clocks.flagged);
      }
      selected = null;
      pendingPromotion = null;
      promotionEl.classList.remove("open");
      isBusy = true;
      const panel = document.querySelector("#opening-report-panel");
      const output = document.querySelector("#opening-report-output");
      panel.hidden = false;
      reportFen = null;
      output.value = "正在用本地 Stockfish 逐步分析，请稍候。棋钟已暂停；步骤较多时分析需要更长时间。\\nAnalyzing with local Stockfish. Clocks are paused; longer games take more time.";
      render();
      try {
        const response = await fetch("/engine/opening-report", {
          method: "POST", headers: {"Content-Type": "application/json"},
          body: JSON.stringify({fen: game.fen, played_pgn_text: pgnMoveListEl.value,
            preset_pgn_text: presetPgnText, player_side: gamePlayerSide})
        });
        const body = await response.json();
        if (!response.ok) throw new Error(body.detail || "Report analysis failed");
        output.value = formatOpeningReport(body);
        reportFen = body.fen;
      } catch (error) {
        output.value = `报告生成失败 / Report failed：${error.message}。\\n可重试，或点击继续对局。 / Retry or click Resume to continue playing.`;
      } finally {
        isBusy = false;
        document.querySelector("#resume-report").hidden = game.isGameOver || Boolean(clocks.flagged);
        render();
      }
    }

    async function resetGame() {
      if (isBusy) return;
      isBusy = true;
      let opening;
      try { opening = await validateOpening(); }
      catch (error) {
        statusEl.textContent = "开局校验失败。";
        logEl.textContent = error.message;
        isBusy = false;
        return;
      }
      stopClock();
      clearOpeningReport();
      gamePlayerSide = playerSideEl.value;
      pendingBotTurn = null;
      presetPgnText = opening.moves.map(move => move.san).join(" ");
      initializeClocksFromControls();
      gameStarted = true;
      game = {
        fen: START_FEN,
        turn: "white",
        legalMoves: START_LEGAL_MOVES,
        isGameOver: false
      };
      selected = null;
      pendingPromotion = null;
      playerMoveEl.textContent = "-";
      botMoveEl.textContent = "-";
      botFeatureMoveCount = 0;
      botFeatureLogEl.value = "";
      moveHistory = [];
      bestReplyHistory = [];
      pgnMoveListEl.value = "";
      logEl.textContent = "Select a white piece, then choose a destination square.";
      statusEl.textContent = "White to move.";
      promotionEl.classList.remove("open");
      isFlipped = playerSideEl.value === "black";
      for (const move of opening.moves) {
        appendBotOnlyPgnMove({bot_san: move.san}, move.side);
      }
      game = openingState(opening);
      isBusy = false;
      statusEl.textContent = opening.status;
      logEl.textContent = opening.is_game_over ? opening.status : "指定开局已就绪，按当前轮次继续对弈。";
      render();
      if (game.isGameOver) return;
      startTurnClock(game.turn);
      if (game.turn !== playerSideEl.value) {
        await playBotOpeningMove();
      }
    }

    function render() {
      const retryBot = document.querySelector("#retry-bot");
      retryBot.hidden = !pendingBotTurn || isBusy || reportPaused || game.isGameOver || !!clocks.flagged;
      retryBot.disabled = isBusy;
      document.querySelector("#new-game").disabled = isBusy;
      document.querySelector("#preview-opening").disabled = isBusy || gameStarted;
      document.querySelector("#opening-preview-mode").disabled = isBusy;
      openingPresetEl.disabled = isBusy;
      openingMovesEl.disabled = isBusy;
      document.querySelector("#opening-report").disabled = isBusy || !gameStarted;
      document.querySelector("#opening-report-note").textContent = reportFen
        ? (reportFen === game.fen
          ? (reportPaused && !game.isGameOver ? "当前局面报告；棋钟暂停，点击继续对局。 / Current report; clocks paused. Click Resume." : "报告对应当前局面。 / Report matches the current position.")
          : "棋局已更新，可重新分析。 / Position changed; analyze again to update the report.")
        : "";
      playerSideEl.disabled = isBusy;
      const pieces = parseFen(game.fen);
      const squares = boardSquares();
      renderBoardLabels();
      boardEl.innerHTML = "";

      for (const square of squares) {
        const button = document.createElement("button");
        const piece = pieces[square];
        button.type = "button";
        button.className = `square ${squareColor(square)}`;
        button.dataset.square = square;
        button.disabled = isBusy || reportPaused;
        button.textContent = piece ? PIECES[piece] : "";
        if (selected === square) {
          button.classList.add("selected");
        }
        if (selected && game.legalMoves.some((move) => move.slice(0, 2) === selected && move.slice(2, 4) === square)) {
          button.classList.add(piece ? "capture" : "target");
        }
        button.addEventListener("click", () => onSquareClick(square));
        boardEl.appendChild(button);
      }

      turnEl.textContent = title(game.turn);
      fenEl.textContent = game.fen;
      renderClocks();
    }

    function renderBoardLabels() {
      const ranks = isFlipped ? [1,2,3,4,5,6,7,8] : [8,7,6,5,4,3,2,1];
      const files = isFlipped ? [...FILES].reverse() : FILES;
      rankLabelsEl.innerHTML = ranks.map((rank) => `<span>${rank}</span>`).join("");
      fileLabelsEl.innerHTML = files.map((file) => `<span>${file}</span>`).join("");
    }

    function boardSquares() {
      const ranks = isFlipped ? [1,2,3,4,5,6,7,8] : [8,7,6,5,4,3,2,1];
      const files = isFlipped ? [...FILES].reverse() : FILES;
      const squares = [];
      for (const rank of ranks) {
        for (const file of files) {
          squares.push(`${file}${rank}`);
        }
      }
      return squares;
    }

    function squareColor(square) {
      const file = FILES.indexOf(square[0]);
      const rank = Number(square[1]);
      return (file + rank) % 2 === 0 ? "light" : "dark";
    }

    function onSquareClick(square) {
      if (!gameStarted) {
        logEl.textContent = "Press New game to start the clock and begin play.";
        return;
      }
      if (isBusy || pendingBotTurn || reportPaused || game.isGameOver || clocks.flagged) {
        return;
      }

      const pieces = parseFen(game.fen);
      const piece = pieces[square];
      if (!selected) {
        if (piece && colorOf(piece) === game.turn) {
          selected = square;
          render();
        }
        return;
      }

      if (selected === square) {
        selected = null;
        render();
        return;
      }

      if (piece && colorOf(piece) === game.turn) {
        selected = square;
        render();
        return;
      }

      const move = selected + square;
      selected = null;
      if (needsPromotion(move, pieces)) {
        pendingPromotion = move;
        promotionEl.classList.add("open");
        render();
        return;
      }
      playMove(move);
    }

    async function analyzeStyleProfile() {
      const analyzeButton = document.querySelector("#analyze-style");
      const pgnText = document.querySelector("#pgn-text").value;
      const selectedTool = styleToolEl.value;

      if (selectedTool === "manual") {
        await useManualStyleProfile();
        return;
      }

      analyzeButton.disabled = true;
      styleAnalysisResultEl.value = "正在分析 PGN 风格特征...\\nAnalyzing PGN style features...";
      statusEl.textContent = "Analyzing style profile...";

      try {
        const response = await fetch("/style-profile/from-pgn/ai", {
          method: "POST",
          headers: {"Content-Type": "application/json"},
          body: JSON.stringify({
            pgn_text: pgnText,
            provider: selectedTool
          })
        });
        const body = await response.json();
        if (!response.ok) {
          throw new Error(body.detail || "Style analysis failed");
        }

        styleAnalysisResultEl.value = formatStyleAnalysisResult(body);
        await saveActiveStyleProfile(JSON.stringify(body.combined_profile));
        statusEl.textContent = "Style profile ready.";
        logEl.innerHTML = `风格分析已完成并保存，之后 Bot 会读取本地风格文件。<br>Style analysis is complete and saved. Later bot moves will read the local style file.<br><strong>${escapeHtml(body.saved_profile_path)}</strong>`;
      } catch (error) {
        styleAnalysisResultEl.value = `风格分析失败 / Style analysis failed\n${error.message}`;
        statusEl.textContent = "Style analysis failed.";
        logEl.innerHTML = `<span class="error">${escapeHtml(error.message)}</span>`;
      } finally {
        analyzeButton.disabled = false;
      }
    }

    async function confirmManualStyle() {
      await useManualStyleProfile();
      manualStylePanelEl.style.display = "none";
    }

    async function useManualStyleProfile() {
      const body = await saveActiveStyleProfile(manualStyleJsonEl.value);
      styleAnalysisResultEl.value = formatCombinedProfileResult(body.combined_profile, body.saved_profile_path);
      statusEl.textContent = "Manual style profile saved.";
      logEl.innerHTML = `手动风格特征已保存，之后 Bot 会从本地文件读取它。<br>Manual style features saved. Later bot moves will read it from local file.<br><strong>${escapeHtml(body.saved_profile_path)}</strong>`;
    }

    async function saveGame() {
      if (moveHistory.length === 0) {
        logEl.innerHTML = `<span class="error">没有可保存的走棋记录。No moves to save.</span>`;
        return;
      }

      if (!game.isGameOver && !clocks.flagged) {
        const shouldSave = window.confirm("棋局尚未结束，是否仍然保存？\\nThe game is not over. Save anyway?");
        if (!shouldSave) {
          return;
        }
      }

      saveGameButton.disabled = true;
      applyElapsedToRunningSide();
      renderClocks();
      const finalStatus = statusEl.textContent;
      const result = currentGameResult(finalStatus);
      statusEl.textContent = "Saving game...";
      try {
        const response = await fetch("/engine/games/save", {
          method: "POST",
          headers: {"Content-Type": "application/json"},
          body: JSON.stringify({
            moves_text: pgnMoveListEl.value,
            player_side: playerSideEl.value,
            target_player_name: targetPlayerEl.value || "Unknown",
            bot_difficulty: botDifficultyLabel(),
            is_game_over: game.isGameOver || Boolean(clocks.flagged),
            result: result,
            final_status: finalStatus,
            time_control_minutes: Math.round(clampNumber(Number(timeControlMinutesEl.value), 1, 180, 15)),
            increment_seconds: Math.round(clampNumber(Number(incrementSecondsEl.value), 0, 180, 0)),
            white_remaining_seconds: clockSeconds(clocks.whiteMs),
            black_remaining_seconds: clockSeconds(clocks.blackMs),
            best_reply_history: bestReplyHistory
          })
        });
        const body = await parseJsonResponse(response);
        if (!response.ok) {
          throw new Error(body.detail || "Saving game failed");
        }
        if (body.pgn_text) {
          pgnMoveListEl.value = body.pgn_text;
          pgnMoveListEl.scrollTop = 0;
        }
        statusEl.textContent = "Game saved.";
        logEl.innerHTML = `棋局已保存。<br>Game saved.<br><strong>${escapeHtml(body.saved_path)}</strong>`;
      } catch (error) {
        statusEl.textContent = "Saving game failed.";
        logEl.innerHTML = `<span class="error">${escapeHtml(error.message)}</span>`;
      } finally {
        saveGameButton.disabled = false;
      }
    }

    function updateDifficultyControls() {
      const limited = Number(document.querySelector("#bot-difficulty").value) < 20;
      for (const control of [engineWeightEl, styleWeightEl, randomWeightEl, document.querySelector("#count")]) {
        control.disabled = limited;
      }
    }

    function botDifficultyLabel() {
      const difficultyEl = document.querySelector("#bot-difficulty");
      const option = difficultyEl.options[difficultyEl.selectedIndex];
      const name = option.textContent.split("/")[0].trim();
      return `${name} - Stockfish level ${difficultyEl.value}`;
    }

    function currentGameResult(statusText = statusEl.textContent) {
      if (clocks.flagged === "white") {
        return "0-1";
      }
      if (clocks.flagged === "black") {
        return "1-0";
      }

      const normalizedStatus = statusText.toLowerCase();
      if (normalizedStatus.includes("white wins")) {
        return "1-0";
      }
      if (normalizedStatus.includes("black wins")) {
        return "0-1";
      }
      if (normalizedStatus.includes("draw") || normalizedStatus.includes("stalemate")) {
        return "1/2-1/2";
      }
      return "*";
    }

    async function saveActiveStyleProfile(profileText) {
      const response = await fetch("/style-profile/active", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({
          profile_text: profileText
        })
      });
      const body = await response.json();
      if (!response.ok) {
        throw new Error(body.detail || "Saving style profile failed");
      }
      return body;
    }

    function formatStyleAnalysisResult(body) {
      const aiProfile = body.ai_profile || {};
      const bySide = aiProfile.by_side || {};
      const lines = [
        "风格特征分析结果 / Style Feature Analysis Result",
        `Provider / 分析提供方: ${body.provider || "-"}`,
        `Model / 模型: ${body.model || "-"}`,
        `Fallback / 回退模式: ${body.fallback_used ? "是 / Yes" : "否 / No"}`,
        `Saved file / 本地保存文件: ${body.saved_profile_path || "-"}`,
        `Schema / 结构版本: ${aiProfile.schema_version || "-"}; Feature schema / 特征版本: ${aiProfile.feature_schema_version || "-"}`,
        ""
      ];

      const warnings = body.warnings || [];
      if (warnings.length > 0) {
        lines.push("Warnings / 警告:");
        warnings.forEach((warning) => lines.push(`- ${warning}`));
        lines.push("");
      }

      for (const [side, profile] of Object.entries(bySide)) {
        lines.push(`${sideLabel(side)} / ${side.toUpperCase()}`);
        lines.push(`Summary / 风格摘要: ${profile.style_summary || "-"}`);

        const plans = profile.preferred_plans || [];
        lines.push("Preferred plans / 偏好的典型计划:");
        if (plans.length === 0) {
          lines.push("- 无 / None");
        } else {
          plans.forEach((plan) => lines.push(`- ${plan}`));
        }

        const avoidances = profile.avoidances || [];
        lines.push("Avoidances / 避免倾向:");
        if (avoidances.length === 0) {
          lines.push("- 无 / None");
        } else {
          avoidances.forEach((avoidance) => lines.push(`- ${avoidance}`));
        }

        lines.push("Feature values / 风格特征数值:");
        const preferences = profile.feature_preferences || {};
        const weights = profile.feature_weights || {};
        for (const name of Object.keys(preferences)) {
          lines.push(
            `- ${analysisFeatureLabel(name)} [${name}]: ` +
            `Preference / 偏好值 ${formatFeatureValue(preferences[name])}; ` +
            `Weight / 权重 ${formatFeatureValue(weights[name])}`
          );
        }
        lines.push("");
      }

      lines.push("Usage / 使用方式:");
      lines.push("后续下棋请求会携带 combined_profile，Bot 会参考以上风格特征。");
      lines.push("Later move requests send combined_profile, so the bot uses the style features above.");

      return lines.join("\\n");
    }

    function formatTargetPlayerProfileResult(body) {
      const profile = body.combined_profile || {};
      const lines = [
        "风格棋手 / Target Player Style",
        `Player / 棋手: ${body.name || "-"}`,
        `Saved active file / 当前启用文件: ${body.saved_profile_path || "-"}`,
        `Profile file / 棋手风格文件: ${body.profile_path || "-"}`,
        `White profile / 白方资料: ${body.has_white ? "available" : "missing or low confidence"}`,
        `Black profile / 黑方资料: ${body.has_black ? "available" : "missing or low confidence"}`,
        ""
      ];

      const botSide = playerSideEl.value === "white" ? "black" : "white";
      lines.push(`Current use / 当前使用: Bot imitates ${body.name || "-"} as ${botSide}.`);
      lines.push("");

      const bySide = profile.by_side || {};
      for (const [side, sideProfile] of Object.entries(bySide)) {
        lines.push(`${sideLabel(side)} / ${side.toUpperCase()}`);
        lines.push(`Games / 棋局数: ${sideProfile.games || 0}`);
        lines.push("Feature values / 风格特征数值:");
        const features = sideProfile.features || {};
        for (const [name, feature] of Object.entries(features)) {
          lines.push(
            `- ${analysisFeatureLabel(name)} [${name}]: ` +
            `Preference / 偏好值 ${formatFeatureValue(feature.profile_value)}; ` +
            `Weight / 权重 ${formatFeatureValue(feature.weight)}; ` +
            `Confidence / 置信度 ${formatFeatureValue(feature.confidence)}`
          );
        }
        lines.push("");
      }
      return lines.join("\\n");
    }

    function formatCombinedProfileResult(profile, savedProfilePath) {
      const lines = [
        "风格特征分析结果 / Style Feature Analysis Result",
        "Provider / 分析提供方: manual",
        `Saved file / 本地保存文件: ${savedProfilePath || "-"}`,
        ""
      ];
      const bySide = profile.by_side || {};
      for (const [side, sideProfile] of Object.entries(bySide)) {
        lines.push(`${sideLabel(side)} / ${side.toUpperCase()}`);
        lines.push("Feature values / 风格特征数值:");
        const features = sideProfile.features || {};
        for (const [name, feature] of Object.entries(features)) {
          lines.push(
            `- ${analysisFeatureLabel(name)} [${name}]: ` +
            `Preference / 偏好值 ${formatFeatureValue(feature.profile_value)}; ` +
            `Weight / 权重 ${formatFeatureValue(feature.weight)}`
          );
        }
        lines.push("");
      }
      return lines.join("\\n");
    }

    function sideLabel(side) {
      if (side === "white") {
        return "白方风格";
      }
      if (side === "black") {
        return "黑方风格";
      }
      return "风格方";
    }

    function analysisFeatureLabel(name) {
      return ({
        opening_first_move: "开局首着",
        capture_when_available: "有吃子机会时吃子",
        queen_trade: "换后",
        castling: "易位",
        simplification: "简化兑子",
        complexity: "复杂度",
        king_attack: "攻击敌王",
        piece_activity: "子力活跃",
        material_risk: "物质风险",
        center_control: "中心控制",
        checking_move: "将军步",
        threat_creation: "制造威胁"
      })[name] || `${name} / ${name}`;
    }

    async function playMove(move) {
      const playerSideBeforeMove = game.turn;
      const botSideBeforeMove = oppositeSide(playerSideBeforeMove);
      const clockSnapshot = snapshotClockState();
      finishMoveClock(playerSideBeforeMove);
      if (clocks.flagged) {
        handleClockFlag(clocks.flagged);
        return;
      }
      startTurnClock(botSideBeforeMove);
      isBusy = true;
      promotionEl.classList.remove("open");
      statusEl.textContent = "正在确认落子 / Confirming move...";
      logEl.textContent = "正在确认你的走法 / Confirming your move.";
      render();

      const payload = {
        fen: game.fen,
        player_move: move,
        pgn_text: document.querySelector("#pgn-text").value,
        played_pgn_text: pgnMoveListEl.value,
        count: Number(document.querySelector("#count").value),
        skill_level: Number(document.querySelector("#bot-difficulty").value),
        time_limit: Number(document.querySelector("#time-limit").value),
        engine_weight: Number(document.querySelector("#engine-weight").value),
        style_weight: Number(document.querySelector("#style-weight").value),
        random_weight: Number(document.querySelector("#random-weight").value)
      };
      const randomSeed = document.querySelector("#random-seed").value;
      if (randomSeed) {
        payload.random_seed = Number(randomSeed);
      }

      try {
        const response = await fetch("/engine/player-move", {
          method: "POST",
          headers: {"Content-Type": "application/json"},
          body: JSON.stringify(payload)
        });
        const body = await response.json();
        if (!response.ok) {
          throw new Error(body.detail || "Move failed");
        }
        game = {
          fen: body.fen,
          turn: body.turn,
          legalMoves: body.legal_moves,
          isGameOver: body.is_game_over
        };
        playerMoveEl.textContent = body.player_san;
        botMoveEl.textContent = "-";
        statusEl.textContent = body.status;
        appendPgnMove(body, playerSideBeforeMove);
        recordHumanMoveAnalysis({player_move_analysis: {
          move_number: body.player_move_number, move: body.player_move,
          san: body.player_san, score_cp: null, mate_in: null, pv: []
        }});
        selected = null;
        pendingPromotion = null;
        if (clocks.flagged) {
          handleClockFlag(clocks.flagged);
          return;
        }
        if (body.is_game_over) {
          logEl.innerHTML = renderLog(body);
          stopClock();
          return;
        }
        pendingBotTurn = {
          player: body,
          payload: {...payload, fen: body.fen, played_pgn_text: pgnMoveListEl.value,
            previous_fen: payload.fen, previous_move: move}
        };
        // Paint the confirmed human move before any Stockfish work starts.
        render();
        await playBotOpeningMove();
      } catch (error) {
        restoreClockState(clockSnapshot);
        startTurnClock(playerSideBeforeMove);
        statusEl.textContent = "Move was rejected.";
        logEl.innerHTML = `<span class="error">${escapeHtml(error.message)}</span>`;
      } finally {
        isBusy = false;
        render();
      }
    }

    async function playBotOpeningMove() {
      const botSideBeforeMove = game.turn;
      isBusy = true;
      statusEl.textContent = "机器人思考中 / Bot is thinking...";
      botMoveEl.textContent = "思考中 / Thinking...";
      logEl.textContent = "正在等待机器人回应。 / Waiting for the bot's reply.";
      render();

      const payload = {
        fen: game.fen,
        pgn_text: document.querySelector("#pgn-text").value,
        played_pgn_text: pgnMoveListEl.value,
        count: Number(document.querySelector("#count").value),
        skill_level: Number(document.querySelector("#bot-difficulty").value),
        time_limit: Number(document.querySelector("#time-limit").value),
        engine_weight: Number(document.querySelector("#engine-weight").value),
        style_weight: Number(document.querySelector("#style-weight").value),
        random_weight: Number(document.querySelector("#random-weight").value)
      };
      const randomSeed = document.querySelector("#random-seed").value;
      if (randomSeed) {
        payload.random_seed = Number(randomSeed);
      }
      if (!pendingBotTurn) {
        pendingBotTurn = {payload, player: null};
      }
      const turnRequest = pendingBotTurn;

      try {
        const response = await fetch("/engine/bot-turn/from-pgn", {
          method: "POST",
          headers: {"Content-Type": "application/json"},
          body: JSON.stringify(turnRequest.payload)
        });
        const body = await response.json();
        if (!response.ok) {
          throw new Error(body.detail || "Bot opening move failed");
        }
        if (clocks.flagged) {
          handleClockFlag(clocks.flagged);
          return;
        }

        game = {
          fen: body.fen,
          turn: body.turn,
          legalMoves: body.legal_moves,
          isGameOver: body.is_game_over
        };
        playerMoveEl.textContent = turnRequest.player ? turnRequest.player.player_san : "-";
        botMoveEl.textContent = body.bot_san || "-";
        statusEl.textContent = body.status;
        logEl.innerHTML = turnRequest.player
          ? renderLog({...turnRequest.player, ...body})
          : `<div><strong>Bot:</strong> ${escapeHtml(body.bot_san || "-")} (${escapeHtml(body.bot_move || "-")})</div><div><strong>Next:</strong> ${title(body.turn)} to move.</div>`;
        appendBotOnlyPgnMove(body, botSideBeforeMove);
        appendBotFeatureLog({bot_san: body.bot_san, bot_move: body.bot_move, bot_candidates: body.bot_candidates});
        recordHumanMoveAnalysis(body);
        recordBestReplies(body);
        pendingBotTurn = null;
        if (body.bot_san) {
          finishMoveClock(botSideBeforeMove);
        } else {
          pauseClockWithoutElapsed();
        }
        if (body.is_game_over || clocks.flagged) {
          stopClock();
        } else {
          startTurnClock(body.turn);
        }
      } catch (error) {
        // The human move is already committed. Keep it and allow only the bot
        // request to be retried; don't refund thinking time or duplicate PGN.
        stopClock();
        botMoveEl.textContent = "回应失败 / Reply failed";
        statusEl.textContent = "机器人回应失败，可点击重试 / Bot reply failed; retry available.";
        logEl.innerHTML = `<span class="error">${escapeHtml(error.message)}</span>`;
      } finally {
        isBusy = false;
        render();
      }
    }

    function createClockState() {
      return {
        whiteMs: 15 * 60 * 1000,
        blackMs: 15 * 60 * 1000,
        incrementMs: 0,
        runningSide: null,
        lastTickAt: null,
        flagged: null
      };
    }

    function initializeClocksFromControls() {
      const minutes = clampNumber(Number(timeControlMinutesEl.value), 1, 180, 15);
      const increment = clampNumber(Number(incrementSecondsEl.value), 0, 180, 0);
      clocks = {
        whiteMs: minutes * 60 * 1000,
        blackMs: minutes * 60 * 1000,
        incrementMs: increment * 1000,
        runningSide: null,
        lastTickAt: null,
        flagged: null
      };
      renderClocks();
    }

    function snapshotClockState() {
      return {...clocks};
    }

    function restoreClockState(snapshot) {
      clocks = {...snapshot, lastTickAt: Date.now()};
      renderClocks();
    }

    function startTurnClock(side) {
      if (reportPaused) return;
      if (!gameStarted) {
        pauseClockWithoutElapsed();
        return;
      }
      if (game.isGameOver || clocks.flagged) {
        stopClock();
        return;
      }
      clocks.runningSide = side;
      clocks.lastTickAt = Date.now();
      ensureClockTimer();
      renderClocks();
    }

    function stopClock() {
      if (clocks.runningSide) {
        applyElapsedToRunningSide();
      }
      clocks.runningSide = null;
      clocks.lastTickAt = null;
      if (clockTimer) {
        clearInterval(clockTimer);
        clockTimer = null;
      }
      renderClocks();
    }

    function pauseClockWithoutElapsed() {
      clocks.runningSide = null;
      clocks.lastTickAt = null;
      if (clockTimer) {
        clearInterval(clockTimer);
        clockTimer = null;
      }
      renderClocks();
    }

    function ensureClockTimer() {
      if (clockTimer) {
        return;
      }
      clockTimer = setInterval(() => {
        const flagBefore = clocks.flagged;
        applyElapsedToRunningSide();
        renderClocks();
        if (!flagBefore && clocks.flagged) {
          handleClockFlag(clocks.flagged);
        }
      }, 250);
    }

    function finishMoveClock(side) {
      if (clocks.runningSide === side) {
        applyElapsedToRunningSide();
      }
      if (!clocks.flagged) {
        const key = `${side}Ms`;
        clocks[key] += clocks.incrementMs;
      }
      clocks.runningSide = null;
      clocks.lastTickAt = null;
      renderClocks();
    }

    function applyElapsedToRunningSide() {
      if (!clocks.runningSide || clocks.lastTickAt === null || clocks.flagged) {
        return;
      }
      const now = Date.now();
      const elapsed = Math.max(0, now - clocks.lastTickAt);
      const key = `${clocks.runningSide}Ms`;
      clocks[key] = Math.max(0, clocks[key] - elapsed);
      clocks.lastTickAt = now;
      if (clocks[key] <= 0) {
        clocks.flagged = clocks.runningSide;
      }
    }

    function handleClockFlag(side) {
      stopClock();
      game.isGameOver = true;
      selected = null;
      pendingPromotion = null;
      promotionEl.classList.remove("open");
      statusEl.textContent = `${title(side)} lost on time.`;
      logEl.innerHTML = `<strong>${title(side)}</strong> lost on time.`;
      render();
    }

    function renderClocks() {
      whiteClockEl.textContent = formatClock(clocks.whiteMs);
      blackClockEl.textContent = formatClock(clocks.blackMs);
      whiteClockEl.parentElement.classList.toggle("active-clock", clocks.runningSide === "white");
      blackClockEl.parentElement.classList.toggle("active-clock", clocks.runningSide === "black");
    }

    function formatClock(ms) {
      const totalSeconds = Math.ceil(Math.max(0, ms) / 1000);
      const minutes = Math.floor(totalSeconds / 60);
      const seconds = totalSeconds % 60;
      return `${minutes}:${String(seconds).padStart(2, "0")}`;
    }

    function clockSeconds(ms) {
      return Math.ceil(Math.max(0, ms) / 1000);
    }

    function oppositeSide(side) {
      return side === "white" ? "black" : "white";
    }

    function clampNumber(value, min, max, fallback) {
      if (!Number.isFinite(value)) {
        return fallback;
      }
      return Math.min(max, Math.max(min, value));
    }

    function formatWeightInput(value) {
      return String(Math.round(value * 100) / 100);
    }

    function syncEngineWeightFromStyle() {
      if (styleWeightEl.value === "") {
        return;
      }

      const randomWeight = clampNumber(Number(randomWeightEl.value), 0, 1, 0);
      const maxStyleWeight = Math.max(0, 1 - randomWeight);
      const styleWeight = clampNumber(Number(styleWeightEl.value), 0, maxStyleWeight, 0);
      const engineWeight = Math.max(0, 1 - styleWeight - randomWeight);

      styleWeightEl.value = formatWeightInput(styleWeight);
      engineWeightEl.value = formatWeightInput(engineWeight);
    }

    function appendBotOnlyPgnMove(body, botSide) {
      if (botSide === "white") {
        moveHistory.push({white: body.bot_san || "", black: ""});
      } else if (moveHistory.length === 0 || moveHistory[moveHistory.length - 1].black) {
        moveHistory.push({white: "...", black: body.bot_san || ""});
      } else {
        moveHistory[moveHistory.length - 1].black = body.bot_san || "";
      }
      pgnMoveListEl.value = moveHistory
        .map((pair, index) => `${index + 1}. ${pair.white || "..."} ${pair.black || ""}`.trim())
        .join("\\n");
      pgnMoveListEl.scrollTop = pgnMoveListEl.scrollHeight;
    }

    function appendPgnMove(body, playerSide) {
      const botSide = body.bot_san
        ? (playerSide === "white" ? "black" : "white")
        : null;

      if (playerSide === "white") {
        moveHistory.push({
          white: body.player_san,
          black: botSide === "black" ? body.bot_san : ""
        });
      } else {
        if (moveHistory.length === 0 || moveHistory[moveHistory.length - 1].black) {
          moveHistory.push({white: "...", black: body.player_san});
        } else {
          moveHistory[moveHistory.length - 1].black = body.player_san;
        }
        if (botSide === "white") {
          moveHistory.push({white: body.bot_san, black: ""});
        }
      }

      pgnMoveListEl.value = moveHistory
        .map((pair, index) => `${index + 1}. ${pair.white || "..."} ${pair.black || ""}`.trim())
        .join("\\n");
      pgnMoveListEl.scrollTop = pgnMoveListEl.scrollHeight;
    }

    function renderLog(body) {
      const botLine = body.bot_san
        ? `<div><strong>Bot:</strong> ${escapeHtml(body.bot_san)} (${escapeHtml(body.bot_move)})</div>`
        : "<div><strong>Bot:</strong> no reply because the game ended.</div>";
      const outcome = body.is_game_over
        ? `<div><strong>Result:</strong> ${escapeHtml(body.status)}</div>`
        : `<div><strong>Next:</strong> ${title(body.turn)} to move.</div>`;
      return `
        <div><strong>You:</strong> ${escapeHtml(body.player_san)} (${escapeHtml(body.player_move)})</div>
        ${botLine}
        ${outcome}
      `;
    }

    function appendBotFeatureLog(body) {
      if (!body.bot_san || !body.bot_candidates || body.bot_candidates.length === 0) {
        return;
      }

      const selectedCandidate = body.bot_candidates.find((candidate) => candidate.move === body.bot_move)
        || body.bot_candidates[0];
      const features = selectedCandidate.style_features || [];
      botFeatureMoveCount += 1;

      const lines = [
        `Bot 第 ${botFeatureMoveCount} 步 / Bot move ${botFeatureMoveCount}: ${body.bot_san} (${body.bot_move})`,
        `最终分 / Final score: ${formatFeatureValue(selectedCandidate.final_score)}`,
        `风格分 / Style score: ${formatFeatureValue(selectedCandidate.style_score)}`,
        `引擎分 / Engine score: ${formatFeatureValue(selectedCandidate.engine_score)}`,
        ""
      ];

      if (features.length === 0) {
        lines.push("没有返回特征字段 / No feature fields returned.");
      } else {
        for (const feature of features) {
          lines.push(`${featureLabel(feature.name)} [${feature.name}]`);
          for (const field of Object.keys(FEATURE_FIELD_LABELS)) {
            lines.push(`  ${FEATURE_FIELD_LABELS[field]}: ${formatFeatureValue(feature[field])}`);
          }
          lines.push("");
        }
      }

      botFeatureLogEl.value = lines.join("\\n").trimEnd();
      botFeatureLogEl.scrollTop = 0;
    }

    function recordBestReplies(body) {
      if (!body.opponent_best_replies || !body.opponent_best_replies.candidates) {
        return;
      }
      bestReplyHistory.push(body.opponent_best_replies);
    }

    function recordHumanMoveAnalysis(body) {
      if (!body.player_move_analysis || bestReplyHistory.length === 0) {
        return;
      }

      const record = bestReplyHistory[bestReplyHistory.length - 1];
      if (record.human_move && record.human_move !== body.player_move_analysis.move) {
        return;
      }

      const analysis = body.player_move_analysis;
      const matchingCandidate = (record.candidates || []).find((candidate) => candidate.move === analysis.move);
      record.human_move_number = analysis.move_number;
      record.human_move = analysis.move;
      record.human_san = analysis.san;
      record.human_score_cp = analysis.score_cp;
      record.human_mate_in = analysis.mate_in;
      record.human_pv = analysis.pv || [];
      record.human_rank = matchingCandidate ? matchingCandidate.rank : null;
    }

    function featureLabel(name) {
      return FEATURE_LABELS[name] || `${name} / ${name}`;
    }

    function formatFeatureValue(value) {
      if (typeof value === "number") {
        return Number.isInteger(value) ? String(value) : value.toFixed(4);
      }
      if (value === null || value === undefined || value === "") {
        return "-";
      }
      return String(value);
    }

    function parseFen(fen) {
      const placement = fen.split(" ")[0];
      const ranks = placement.split("/");
      const pieces = {};
      ranks.forEach((rankText, rankIndex) => {
        let fileIndex = 0;
        for (const char of rankText) {
          if (Number.isInteger(Number(char))) {
            fileIndex += Number(char);
          } else {
            const square = `${FILES[fileIndex]}${8 - rankIndex}`;
            pieces[square] = char;
            fileIndex += 1;
          }
        }
      });
      return pieces;
    }

    function colorOf(piece) {
      return piece === piece.toUpperCase() ? "white" : "black";
    }

    function needsPromotion(move, pieces) {
      const piece = pieces[move.slice(0, 2)];
      const targetRank = move[3];
      return piece && piece.toLowerCase() === "p" && (targetRank === "1" || targetRank === "8");
    }

    function title(value) {
      return value.charAt(0).toUpperCase() + value.slice(1);
    }

    function escapeHtml(value) {
      return String(value).replace(/[&<>"']/g, (char) => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#039;"
      }[char]));
    }

    async function parseJsonResponse(response) {
      const text = await response.text();
      if (!text) {
        return {};
      }
      try {
        return JSON.parse(text);
      } catch (error) {
        if (!response.ok) {
          return {detail: text};
        }
        throw new Error(`Expected JSON response but received: ${text.slice(0, 120)}`);
      }
    }
  </script>
</body>
</html>
    """


@app.get("/target-player-styles", response_class=HTMLResponse)
def target_player_styles_page() -> str:
    return """
<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Target Player Styles</title>
  <style>
    :root {
      color-scheme: light;
      --bg: #eef2f3;
      --panel: #ffffff;
      --ink: #172126;
      --muted: #647176;
      --line: #ced8dc;
      --accent: #0f7a70;
      --accent-dark: #0b5952;
      --danger: #a13d28;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      min-height: 100vh;
      background: var(--bg);
      color: var(--ink);
      font-family: "Segoe UI", Arial, sans-serif;
      letter-spacing: 0;
    }
    main {
      width: min(1180px, calc(100vw - 28px));
      margin: 0 auto;
      padding: 24px 0 38px;
    }
    header {
      display: flex;
      align-items: end;
      justify-content: space-between;
      gap: 18px;
      margin-bottom: 18px;
    }
    h1 { margin: 0; font-size: 28px; }
    a { color: var(--accent-dark); font-weight: 700; }
    .layout {
      display: grid;
      grid-template-columns: minmax(280px, 360px) minmax(0, 1fr);
      gap: 18px;
      align-items: start;
    }
    .panel {
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 16px;
      min-width: 0;
    }
    label {
      display: grid;
      gap: 7px;
      margin-bottom: 13px;
      font-size: 13px;
      font-weight: 650;
    }
    input, textarea, select {
      width: 100%;
      border: 1px solid var(--line);
      border-radius: 6px;
      padding: 8px 10px;
      font: inherit;
      color: var(--ink);
      background: #fff;
    }
    input, select { min-height: 38px; }
    textarea {
      min-height: 280px;
      resize: vertical;
      font-family: Consolas, "Courier New", monospace;
      line-height: 1.35;
    }
    .short-textarea { min-height: 150px; }
    .actions {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 10px;
      margin: 8px 0 14px;
    }
    button {
      min-height: 40px;
      border: 0;
      border-radius: 6px;
      background: var(--accent);
      color: #fff;
      font: inherit;
      font-weight: 750;
      cursor: pointer;
    }
    button.secondary { background: #425b63; }
    button:disabled { opacity: 0.58; cursor: wait; }
    .log {
      min-height: 60px;
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 10px;
      background: #f9fbfb;
      color: var(--muted);
      font-size: 13px;
      line-height: 1.45;
      overflow-wrap: anywhere;
    }
    .error { color: var(--danger); }
    .tabs {
      display: flex;
      gap: 8px;
      margin-bottom: 12px;
    }
    .tabs button {
      min-height: 34px;
      background: #d8e2e4;
      color: var(--ink);
    }
    .tabs button.active {
      background: var(--accent);
      color: #fff;
    }
    .mode { display: none; }
    .mode.active { display: block; }
    @media (max-width: 860px) {
      header, .layout { display: block; }
      .panel { margin-bottom: 16px; }
      .actions { grid-template-columns: 1fr; }
    }
  </style>
</head>
<body>
  <main>
    <header>
      <div>
        <h1>设定目标棋手风格</h1>
        <div>Configure target player style</div>
      </div>
      <a href="/">返回主界面 / Back to board</a>
    </header>

    <div class="layout">
      <section class="panel">
        <label>
          现有目标棋手 / Existing target player
          <select id="existing-player"></select>
        </label>
        <div class="actions">
          <button id="load-player" type="button">读取 / Load</button>
          <button id="activate-player" type="button" class="secondary">设为当前 / Activate</button>
        </div>
        <label>
          新增或保存为棋手名 / New or save-as player name
          <input id="new-player-name" type="text" placeholder="AidanBatyrbekov" pattern="[A-Za-z]+" title="English letters only.">
        </label>
        <div class="log">
          棋手名只能包含英文字母，不能有空格、数字或特殊字符。PGN AI 分析要求每局都有 [TargetSide "w"] 或 [TargetSide "b"]。
        </div>
      </section>

      <section class="panel">
        <div class="tabs">
          <button id="tab-json" type="button" class="active">JSON 编辑 / JSON edit</button>
          <button id="tab-manual" type="button">手动粘贴 / Manual paste</button>
          <button id="tab-ai" type="button">AI 分析 PGN / AI PGN analysis</button>
        </div>

        <div id="mode-json" class="mode active">
          <label>
            完整棋手风格 JSON / Full target player style JSON
            <textarea id="json-editor" placeholder="读取现有棋手，或粘贴 combined_profile/by_side JSON 后保存。"></textarea>
          </label>
          <div class="actions">
            <button id="overwrite-json" type="button">覆盖当前棋手 / Overwrite current</button>
            <button id="save-json-new" type="button">另存为新棋手 / Save as new</button>
            <button id="format-json" type="button" class="secondary">格式化 / Format</button>
          </div>
        </div>

        <div id="mode-manual" class="mode">
          <label>
            手动粘贴文本 / Manual profile text
            <textarea id="manual-text" class="short-textarea" placeholder="可粘贴 combined_profile JSON、by_side JSON，或当前格式化风格分析文本。"></textarea>
          </label>
          <div class="actions">
            <button id="overwrite-manual" type="button">覆盖当前棋手 / Overwrite current</button>
            <button id="save-manual-new" type="button">另存为新棋手 / Save as new</button>
          </div>
        </div>

        <div id="mode-ai" class="mode">
          <label>
            AI provider
            <select id="ai-provider">
              <option value="openai">OpenAI</option>
              <option value="gemini">Gemini</option>
            </select>
          </label>
          <label>
            PGN 文本 / PGN text
            <textarea id="ai-pgn" placeholder='[Event "Example"]&#10;[TargetSide "b"]&#10;[Result "*"]&#10;&#10;1. e4 e5 *'></textarea>
          </label>
          <div class="actions">
            <button id="analyze-ai-current" type="button">AI 分析并覆盖当前 / Analyze overwrite</button>
            <button id="analyze-ai-new" type="button">AI 分析为新棋手 / Analyze as new</button>
          </div>
        </div>

        <div id="result" class="log">Ready.</div>
      </section>
    </div>
  </main>

  <script>
    const existingPlayerEl = document.querySelector("#existing-player");
    const newPlayerNameEl = document.querySelector("#new-player-name");
    const jsonEditorEl = document.querySelector("#json-editor");
    const manualTextEl = document.querySelector("#manual-text");
    const aiProviderEl = document.querySelector("#ai-provider");
    const aiPgnEl = document.querySelector("#ai-pgn");
    const resultEl = document.querySelector("#result");
    const tabs = {
      json: [document.querySelector("#tab-json"), document.querySelector("#mode-json")],
      manual: [document.querySelector("#tab-manual"), document.querySelector("#mode-manual")],
      ai: [document.querySelector("#tab-ai"), document.querySelector("#mode-ai")]
    };

    document.querySelector("#load-player").addEventListener("click", loadSelectedPlayer);
    document.querySelector("#activate-player").addEventListener("click", activateSelectedPlayer);
    document.querySelector("#overwrite-json").addEventListener("click", () => saveProfileText(currentPlayerName(), jsonEditorEl.value));
    document.querySelector("#save-json-new").addEventListener("click", () => saveProfileText(newPlayerName(), jsonEditorEl.value));
    document.querySelector("#overwrite-manual").addEventListener("click", () => saveProfileText(currentPlayerName(), manualTextEl.value));
    document.querySelector("#save-manual-new").addEventListener("click", () => saveProfileText(newPlayerName(), manualTextEl.value));
    document.querySelector("#format-json").addEventListener("click", formatJson);
    document.querySelector("#analyze-ai-current").addEventListener("click", () => analyzeAiPgn(currentPlayerName()));
    document.querySelector("#analyze-ai-new").addEventListener("click", () => analyzeAiPgn(newPlayerName()));
    for (const [name, pair] of Object.entries(tabs)) {
      pair[0].addEventListener("click", () => setMode(name));
    }

    loadPlayers();

    function setMode(name) {
      for (const [candidate, pair] of Object.entries(tabs)) {
        pair[0].classList.toggle("active", candidate === name);
        pair[1].classList.toggle("active", candidate === name);
      }
    }

    async function loadPlayers() {
      try {
        const response = await fetch("/style-profile/target-players");
        const body = await parseJsonResponse(response);
        if (!response.ok) {
          throw new Error(body.detail || "Loading target players failed");
        }
        existingPlayerEl.innerHTML = "";
        for (const player of body.players || []) {
          const option = document.createElement("option");
          option.value = player.name;
          option.textContent = `${player.name} (W: ${player.has_white ? "yes" : "no"}, B: ${player.has_black ? "yes" : "no"})`;
          existingPlayerEl.appendChild(option);
        }
        if (existingPlayerEl.options.length === 0) {
          const option = document.createElement("option");
          option.value = "";
          option.textContent = "No target players found";
          existingPlayerEl.appendChild(option);
        } else {
          await loadSelectedPlayer();
        }
      } catch (error) {
        showError(error.message);
      }
    }

    async function loadSelectedPlayer() {
      const playerName = existingPlayerEl.value;
      if (!playerName) {
        return;
      }
      const response = await fetch(`/style-profile/target-players/${encodeURIComponent(playerName)}`);
      const body = await parseJsonResponse(response);
      if (!response.ok) {
        showError(body.detail || "Loading player failed");
        return;
      }
      jsonEditorEl.value = JSON.stringify({
        player_name: body.name,
        combined_profile: body.combined_profile
      }, null, 2);
      showResult(`Loaded ${body.name}. Overwrite buttons save back to the selected existing player; save-as buttons use the new player name field.`);
    }

    async function activateSelectedPlayer() {
      const playerName = currentPlayerName();
      if (!validatePlayerName(playerName)) {
        return;
      }
      const response = await fetch(`/style-profile/target-players/${encodeURIComponent(playerName)}/active`, {
        method: "POST"
      });
      const body = await parseJsonResponse(response);
      if (!response.ok) {
        showError(body.detail || "Activation failed");
        return;
      }
      showResult(`Activated ${body.name}. Saved active profile: ${body.saved_profile_path}`);
    }

    async function saveProfileText(playerName, profileText) {
      if (!validatePlayerName(playerName)) {
        return;
      }
      const response = await fetch(`/style-profile/target-players/${encodeURIComponent(playerName)}`, {
        method: "PUT",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({profile_text: profileText})
      });
      const body = await parseJsonResponse(response);
      if (!response.ok) {
        showError(body.detail || "Saving failed");
        return;
      }
      jsonEditorEl.value = JSON.stringify({
        player_name: body.name,
        combined_profile: body.combined_profile
      }, null, 2);
      showResult(`Saved ${body.name}.`);
      await loadPlayers();
      existingPlayerEl.value = body.name;
    }

    async function analyzeAiPgn(playerName) {
      if (!validatePlayerName(playerName)) {
        return;
      }
      showResult("Analyzing PGN...");
      const response = await fetch(`/style-profile/target-players/${encodeURIComponent(playerName)}/from-pgn/ai`, {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({
          provider: aiProviderEl.value,
          pgn_text: aiPgnEl.value
        })
      });
      const body = await parseJsonResponse(response);
      if (!response.ok) {
        showError(body.detail || "AI analysis failed");
        return;
      }
      jsonEditorEl.value = JSON.stringify({
        player_name: body.name,
        combined_profile: body.combined_profile
      }, null, 2);
      showResult(`AI profile saved for ${body.name}. Provider: ${body.provider}. Fallback: ${body.fallback_used ? "yes" : "no"}.`);
      await loadPlayers();
      existingPlayerEl.value = body.name;
    }

    function currentPlayerName() {
      return existingPlayerEl.value;
    }

    function newPlayerName() {
      return newPlayerNameEl.value.trim();
    }

    function formatJson() {
      try {
        jsonEditorEl.value = JSON.stringify(JSON.parse(jsonEditorEl.value), null, 2);
        showResult("JSON formatted.");
      } catch (error) {
        showError(error.message);
      }
    }

    function validatePlayerName(playerName) {
      if (!/^[A-Za-z]+$/.test(playerName)) {
        showError("Player name must contain English letters only.");
        return false;
      }
      return true;
    }

    function showResult(message) {
      resultEl.classList.remove("error");
      resultEl.textContent = message;
    }

    function showError(message) {
      resultEl.classList.add("error");
      resultEl.textContent = message;
    }

    async function parseJsonResponse(response) {
      const text = await response.text();
      if (!text) {
        return {};
      }
      try {
        return JSON.parse(text);
      } catch (error) {
        if (!response.ok) {
          return {detail: text};
        }
        throw new Error(`Expected JSON response but received: ${text.slice(0, 120)}`);
      }
    }
  </script>
</body>
</html>
    """


app.include_router(engine_router)
app.include_router(style_profile_router)
