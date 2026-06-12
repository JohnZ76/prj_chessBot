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
  <title>ChessBot Style Move</title>
  <style>
    :root {
      color-scheme: light;
      --bg: #f6f3ed;
      --panel: #ffffff;
      --ink: #1d2527;
      --muted: #687275;
      --line: #d8dedc;
      --accent: #13766e;
      --accent-ink: #ffffff;
      --warn: #a3441d;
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
      width: min(1120px, calc(100vw - 32px));
      margin: 0 auto;
      padding: 28px 0 40px;
    }
    header {
      display: flex;
      align-items: end;
      justify-content: space-between;
      gap: 20px;
      margin-bottom: 22px;
    }
    h1 {
      margin: 0;
      font-size: 30px;
      font-weight: 750;
    }
    .status {
      min-height: 24px;
      color: var(--muted);
      text-align: right;
    }
    .layout {
      display: grid;
      grid-template-columns: minmax(320px, 460px) 1fr;
      gap: 18px;
      align-items: start;
    }
    form, .results {
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 18px;
    }
    label {
      display: grid;
      gap: 7px;
      margin-bottom: 14px;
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
    input, select { min-height: 40px; }
    textarea {
      min-height: 220px;
      resize: vertical;
      font-family: Consolas, "Courier New", monospace;
      line-height: 1.35;
    }
    .grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 12px;
    }
    button {
      width: 100%;
      min-height: 44px;
      border: 0;
      border-radius: 6px;
      background: var(--accent);
      color: var(--accent-ink);
      font: inherit;
      font-weight: 750;
      cursor: pointer;
    }
    button:disabled {
      opacity: 0.55;
      cursor: wait;
    }
    h2 {
      margin: 0 0 14px;
      font-size: 20px;
    }
    .selected {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 10px;
      margin-bottom: 16px;
    }
    .metric {
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 12px;
      min-width: 0;
    }
    .metric span {
      display: block;
      color: var(--muted);
      font-size: 12px;
      margin-bottom: 4px;
    }
    .metric strong {
      display: block;
      font-size: 20px;
      overflow-wrap: anywhere;
    }
    table {
      width: 100%;
      border-collapse: collapse;
      font-size: 13px;
    }
    th, td {
      border-bottom: 1px solid var(--line);
      padding: 9px 7px;
      text-align: left;
      white-space: nowrap;
    }
    th {
      color: var(--muted);
      font-weight: 700;
    }
    .error { color: var(--warn); }
    .empty {
      color: var(--muted);
      padding: 24px 0;
    }
    @media (max-width: 820px) {
      header, .layout { display: block; }
      .status { text-align: left; margin-top: 8px; }
      form { margin-bottom: 16px; }
      .selected, .grid { grid-template-columns: 1fr; }
      table { display: block; overflow-x: auto; }
    }
  </style>
</head>
<body>
  <main>
    <header>
      <h1>ChessBot Style Move</h1>
      <div id="status" class="status">Paste PGN, enter a position, then choose a bot move.</div>
    </header>
    <div class="layout">
      <form id="style-form">
        <label>
          PGN text
          <textarea id="pgn-text" name="pgn_text" required placeholder='[Event "Example"]
[Result "*"]

1. e4 e5 2. Nf3 Nc6 *'></textarea>
        </label>
        <label>
          FEN
          <input name="fen" value="startpos">
        </label>
        <label>
          Style side
          <select name="style_side">
            <option value="auto" selected>Auto: match side to move</option>
            <option value="white">White style from PGN</option>
            <option value="black">Black style from PGN</option>
          </select>
        </label>
        <div class="grid">
          <label>
            Candidate count
            <input name="count" type="number" min="5" max="10" value="5">
          </label>
          <label>
            Time limit
            <input name="time_limit" type="number" min="0.01" max="10" step="0.01" value="0.2">
          </label>
        </div>
        <div class="grid">
          <label>
            Engine weight
            <input name="engine_weight" type="number" min="0" max="1" step="0.01" value="0.65">
          </label>
          <label>
            Style weight
            <input name="style_weight" type="number" min="0" max="1" step="0.01" value="0.30">
          </label>
        </div>
        <div class="grid">
          <label>
            Random weight
            <input name="random_weight" type="number" min="0" max="1" step="0.01" value="0.05">
          </label>
          <label>
            Random seed
            <input name="random_seed" type="number" placeholder="optional">
          </label>
        </div>
        <button id="submit-button" type="submit">Choose move</button>
      </form>
      <section class="results" aria-live="polite">
        <h2>Result</h2>
        <div id="result" class="empty">No result yet.</div>
      </section>
    </div>
  </main>
  <script>
    const form = document.querySelector("#style-form");
    const button = document.querySelector("#submit-button");
    const statusBox = document.querySelector("#status");
    const resultBox = document.querySelector("#result");

    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const data = new FormData(form);
      if (!data.get("random_seed")) {
        data.delete("random_seed");
      }

      button.disabled = true;
      statusBox.textContent = "Parsing PGN and calling the engine...";
      resultBox.className = "empty";
      resultBox.textContent = "Calculating.";

      try {
        const response = await fetch("/engine/style-move/from-pgn", {
          method: "POST",
          body: data
        });
        const body = await response.json();
        if (!response.ok) {
          throw new Error(body.detail || "Request failed");
        }
        renderResult(body);
        statusBox.textContent = `Analyzed ${body.style_profile.games} games and ${body.style_profile.positions} positions.`;
      } catch (error) {
        resultBox.className = "error";
        resultBox.textContent = error.message;
        statusBox.textContent = "Move selection did not finish.";
      } finally {
        button.disabled = false;
      }
    });

    function renderResult(body) {
      const rows = body.candidates.map((candidate) => `
        <tr>
          <td>${candidate.rank}</td>
          <td>${candidate.move}</td>
          <td>${candidate.san}</td>
          <td>${format(candidate.score_cp)}</td>
          <td>${score(candidate.engine_score)}</td>
          <td>${score(candidate.style_score)}</td>
          <td>${score(candidate.random_score)}</td>
          <td>${score(candidate.final_score)}</td>
        </tr>
      `).join("");

      resultBox.className = "";
      resultBox.innerHTML = `
        <div class="selected">
          <div class="metric"><span>Selected</span><strong>${body.selected_move}</strong></div>
          <div class="metric"><span>SAN</span><strong>${body.selected_san}</strong></div>
          <div class="metric"><span>Style side</span><strong>${body.style_side}</strong></div>
        </div>
        <table>
          <thead>
            <tr>
              <th>Rank</th>
              <th>Move</th>
              <th>SAN</th>
              <th>CP</th>
              <th>Engine</th>
              <th>Style</th>
              <th>Random</th>
              <th>Final</th>
            </tr>
          </thead>
          <tbody>${rows}</tbody>
        </table>
      `;
    }

    function score(value) {
      return Number(value).toFixed(3);
    }

    function format(value) {
      return value === null || value === undefined ? "" : value;
    }
  </script>
</body>
</html>
    """


app.include_router(engine_router)
