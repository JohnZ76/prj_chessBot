from fastapi import FastAPI
from fastapi.responses import HTMLResponse

from app.api.engine import router as engine_router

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
      grid-template-columns: repeat(3, minmax(0, 1fr));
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
      <div id="status" class="status">White to move.</div>
    </header>

    <div class="layout">
      <section class="board-shell">
        <div class="board-wrap">
          <div class="ranks">
            <span>8</span><span>7</span><span>6</span><span>5</span>
            <span>4</span><span>3</span><span>2</span><span>1</span>
          </div>
          <div id="board" class="board" aria-label="Chess board"></div>
          <div class="files">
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
          <div class="metric"><span>Player</span><strong id="player-move">-</strong></div>
          <div class="metric"><span>Bot</span><strong id="bot-move">-</strong></div>
        </div>
        <div id="fen" class="position"></div>
      </section>

      <aside class="controls">
        <div class="actions">
          <button id="new-game" type="button" class="command" title="重新开始一盘棋。Start a new game from the initial position.">新开局 / New game</button>
          <button id="flip-board" type="button" class="command secondary" title="翻转棋盘视角，不改变当前局面。Flip the board view without changing the position.">翻转棋盘 / Flip board</button>
        </div>
        <label title="范围：至少 1 个字符。粘贴用于分析和模仿风格的 PGN 棋局文本。Range: at least 1 character. Paste PGN games used to analyze and imitate playing style.">
          PGN 风格来源 / PGN style source (至少 1 个字符 / min 1 char)
          <textarea id="pgn-text" name="pgn_text" required placeholder="粘贴 PGN 棋局文本 / Paste PGN game text" title="粘贴用于分析和模仿风格的 PGN 棋局文本。Paste PGN games used to analyze and imitate playing style.">[Event "Example"]
[Result "*"]

1. e4 e5 2. Nf3 Nc6 *</textarea>
        </label>
        <label title="范围：auto、white、black。选择机器人模仿 PGN 中哪一方的风格。Range: auto, white, or black. Choose which PGN side the bot imitates.">
          机器人风格方 / Bot style side (auto / white / black)
          <select id="style-side" name="style_side" title="选择机器人模仿 PGN 中哪一方的风格。Choose which PGN side the bot imitates.">
            <option value="auto">自动匹配当前方 / Auto: match side to move</option>
            <option value="white">模仿白方 / White style from PGN</option>
            <option value="black" selected>模仿黑方 / Black style from PGN</option>
          </select>
        </label>
        <div class="grid">
          <label title="范围：5 到 10。候选步数越多，机器人会比较更多可能走法，但耗时略高。Range: 5 to 10. More candidates means the bot compares more possible moves, with slightly more cost.">
            候选步数 / Candidate count (5 ~ 10)
            <input id="count" type="number" min="5" max="10" value="5" placeholder="5 ~ 10" title="候选步数越多，机器人会比较更多可能走法，但耗时略高。More candidates means the bot compares more possible moves, with slightly more cost.">
          </label>
          <label title="范围：0.01 到 10 秒。每步给 Stockfish 的思考时间；越大通常越强但等待更久。Range: 0.01 to 10 seconds. Thinking time per move for Stockfish; higher is usually stronger but slower.">
            思考时间 / Time limit (0.01 ~ 10 秒 / sec)
            <input id="time-limit" type="number" min="0.01" max="10" step="0.01" value="0.2" placeholder="0.01 ~ 10" title="每步给 Stockfish 的思考时间；越大通常越强但等待更久。Thinking time per move for Stockfish; higher is usually stronger but slower.">
          </label>
        </div>
        <div class="grid">
          <label title="范围：0 到 1。引擎强度权重；越接近 1，越偏向 Stockfish 推荐。Range: 0 to 1. Engine strength weight; closer to 1 favors Stockfish recommendations more.">
            引擎权重 / Engine weight (0 ~ 1)
            <input id="engine-weight" type="number" min="0" max="1" step="0.01" value="0.65" placeholder="0 ~ 1" title="引擎强度权重；越接近 1，越偏向 Stockfish 推荐。Engine strength weight; closer to 1 favors Stockfish recommendations more.">
          </label>
          <label title="范围：0 到 1。风格模仿权重；越接近 1，越偏向 PGN 中的走棋习惯。Range: 0 to 1. Style imitation weight; closer to 1 favors the PGN player's habits more.">
            风格权重 / Style weight (0 ~ 1)
            <input id="style-weight" type="number" min="0" max="1" step="0.01" value="0.30" placeholder="0 ~ 1" title="风格模仿权重；越接近 1，越偏向 PGN 中的走棋习惯。Style imitation weight; closer to 1 favors the PGN player's habits more.">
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
    const statusEl = document.querySelector("#status");
    const turnEl = document.querySelector("#turn");
    const playerMoveEl = document.querySelector("#player-move");
    const botMoveEl = document.querySelector("#bot-move");
    const fenEl = document.querySelector("#fen");
    const logEl = document.querySelector("#log");
    const botFeatureLogEl = document.querySelector("#bot-feature-log");
    const promotionEl = document.querySelector("#promotion");

    let game = {
      fen: START_FEN,
      turn: "white",
      legalMoves: START_LEGAL_MOVES,
      isGameOver: false
    };
    let selected = null;
    let pendingPromotion = null;
    let isBusy = false;
    let isFlipped = false;
    let botFeatureMoveCount = 0;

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

    render();

    function resetGame() {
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
      logEl.textContent = "Select a white piece, then choose a destination square.";
      statusEl.textContent = "White to move.";
      promotionEl.classList.remove("open");
      render();
    }

    function render() {
      const pieces = parseFen(game.fen);
      const squares = boardSquares();
      boardEl.innerHTML = "";

      for (const square of squares) {
        const button = document.createElement("button");
        const file = FILES.indexOf(square[0]);
        const rank = Number(square[1]);
        const piece = pieces[square];
        button.type = "button";
        button.className = `square ${(file + rank) % 2 === 0 ? "dark" : "light"}`;
        button.dataset.square = square;
        button.disabled = isBusy;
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

    function onSquareClick(square) {
      if (isBusy || game.isGameOver) {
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

    async function playMove(move) {
      isBusy = true;
      promotionEl.classList.remove("open");
      statusEl.textContent = "Validating move and waiting for the bot...";
      logEl.textContent = "Thinking.";
      render();

      const payload = {
        fen: game.fen,
        player_move: move,
        pgn_text: document.querySelector("#pgn-text").value,
        style_side: document.querySelector("#style-side").value,
        count: Number(document.querySelector("#count").value),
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
        const response = await fetch("/engine/play-turn/from-pgn", {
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
        botMoveEl.textContent = body.bot_san || "-";
        statusEl.textContent = body.status;
        logEl.innerHTML = renderLog(body);
        appendBotFeatureLog(body);
      } catch (error) {
        statusEl.textContent = "Move was rejected.";
        logEl.innerHTML = `<span class="error">${escapeHtml(error.message)}</span>`;
      } finally {
        isBusy = false;
        render();
      }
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
  </script>
</body>
</html>
    """


app.include_router(engine_router)
