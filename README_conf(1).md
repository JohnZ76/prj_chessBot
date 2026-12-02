# ChessBot MVP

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

## Bot difficulty

The UI uses Stockfish Skill Levels 5 / 10 / 12 / 15 / 20 for Easy through
Expert. For levels below 20, style gameplay first calls Stockfish `play()` to
obtain its actual strength-limited move. Full-strength analysis then allows
style alternatives with the same evaluation or up to 20 centipawns less, from
the bot's perspective. Stronger alternatives are excluded so style reranking
cannot undo the difficulty choice. Mate or unknown-score anchors are kept
exactly. If the move is outside the analysed top candidates, it is evaluated
separately and retained as the sole candidate.

Expert and API requests omitting `skill_level` retain the original unrestricted
candidate/style pipeline. `/engine/candidates` remains an analysis endpoint.
The style response's candidate list contains only eligible moves, retaining
their original analysis ranks (an outside-list anchor uses `count + 1`).

Limited gameplay reuses one engine process and splits the search budget
40% for play, 40% for candidate analysis and up to 20% for a missing anchor.
Process startup and style scoring add overhead. Skill selection is stochastic;
`random_seed` controls only local style randomness, not Stockfish's choice.
Levels are not calibrated chess.com or human Elo ratings.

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
