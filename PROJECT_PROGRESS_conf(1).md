# ChessBot Project Progress

Last updated: 2026-08-28

This document is the working progress record for future development. It should be read before planning or implementing later versions so the project state, version goals, and design decisions remain clear.

## Handoff Index

Temporary AI coding tool: not selected yet. Any tool used during handoff must follow the generic workflow in `HANDOFF.md` and the agent rules in `AGENTS.md`.

Before any AI tool changes the project, it should read:

- `AGENTS.md`
- `HANDOFF.md`
- `PROJECT_PROGRESS.md`
- `README.md`

The handoff baseline commit is `58e5eda`. Normal gameplay is local: Stockfish generates candidate moves, local code scores style, and target-player JSON profiles guide selection. Online/mock providers are optional PGN-to-style-profile tools only; they are not part of the normal move loop.

## Difficulty correction (2026-09-07)

- Limited style gameplay now uses Stockfish `play()` as its strength anchor;
  reading MultiPV analysis alone bypassed Skill Level's actual move choice.
- Style alternatives cannot exceed the anchor evaluation and may be at most
  20 cp weaker. Missing top-N anchors, mate anchors and unscored anchors are
  retained rather than replaced with a stronger move.
- Expert, unspecified-skill API calls and analysis endpoints retain their
  previous behavior. Target-player profile formats are unchanged.
- One engine process shares the search budget across play/analysis/fallback.
- Regression suite: 72 passed, including difficulty selection through the API,
  black-side evaluations, missing anchors, mate scores and search time allocation.
- Stockfish randomness is independent of the local `random_seed`; ratings have
  not been calibrated against chess.com or human players.
- Local smoke comparison: six positions, eight repetitions per level, 0.2 s
  search budget, depth cap 16, UI weights 0.35/0.60/0.05. Of 48 moves per level,
  40 had centipawn reference scores (mate scores excluded). Average loss against
  a separate 1 s all-legal-moves analysis: levels 5/10/12/15/20 yielded
  18.0/12.9/6.0/5.5/1.9 cp respectively. Limited engine calls averaged 0.31 s
  including startup; Expert averaged 0.35 s. This is a small stochastic smoke
  sample, not an Elo calibration or match-strength result.

## Current Status

Version 1.0 MVP is complete and locally runnable. Version 1.1 expanded the rule-based style feature system. Version 1.2 is now finalized as the AI-assisted style profile milestone: AI reads PGN evidence before the game, enriches the source player's Style Profile v2, and the bot still plays through Stockfish candidates plus deterministic style scoring.

Verification history:

- Test suite passed for Version 1.0 MVP baseline: 19 tests passed.
- Test suite passed after Version 1.1 core implementation: 27 tests passed.
- Stockfish configured at `C:\stockfish\stockfish.exe`.
- Stockfish availability check returned `True`.
- FastAPI backend, PGN import, style analysis, style move selection, and web board are present.
- Version 1.1 feature schema, candidate feature analyzer, style scorer, selector integration, API explanation fields, web feature display, and tests are present.
- Version 1.2 final behavior is present: AI-assisted profile APIs, OpenAI/Gemini/mock providers, fallback behavior, active profile saving, and web UI controls.

Known non-blocking issue:

- Some Chinese text in the embedded HTML page appears garbled because of an encoding issue. This does not block the MVP behavior, but should be fixed before broader user testing.

## Version 1.0: MVP / Rule-Based Style Bot

Status: complete.

Purpose:

Version 1.0 proves that a user can paste PGN source games, play against a bot, and have the bot choose from Stockfish candidate moves with a small rule-based style bias derived from the PGN.

Main characteristics:

- FastAPI backend exposes health, engine status, best move, candidate moves, style move, style move from PGN, and play-turn-from-PGN endpoints.
- Stockfish generates the candidate moves through MultiPV.
- `python-chess` handles board state, legal move validation, PGN parsing, FEN parsing, SAN/UCI conversion, captures, castling, game-over checks, and UCI engine integration.
- PGN importer records source games and move-level positions.
- Rule-based style analyzer extracts basic style statistics from PGN.
- Style selector reranks Stockfish candidates using engine score, style score, and randomness.
- Built-in web page supports a clickable chess board, PGN text input, style side selection, and bot replies.

Current candidate move flow:

```text
Current FEN
  -> python-chess Board
  -> Stockfish analyse(..., multipv=count)
  -> CandidateMove list
  -> Style selector reranking
  -> Bot move
```

Current final score:

```text
final_score =
  engine_weight * engine_score
+ style_weight * style_score
+ random_weight * random_score
```

Default weights:

```text
engine_weight = 0.65
style_weight = 0.30
random_weight = 0.05
```

Current style score dimensions:

- Opening first-move preference.
- Capture tendency when a capture is available.
- Queen trade tendency.
- Castling tendency.

Current limitation:

- Opening first-move preference only matters on the first move for each side.
- Capture tendency is the most commonly active style signal.
- Queen trade tendency has weak differentiation in most positions because most candidate moves are not direct queen trades.
- Castling tendency only matters while castling is legally available; otherwise it returns a neutral score.
- In many middlegame positions, the bot is still mostly Stockfish-driven.
- No AI engine is connected in Version 1.0.

## Version 1.1: Expanded Rule-Based Style Features

Status: complete.

Purpose:

Version 1.1 expands the style system beyond the current four MVP dimensions. It makes style scoring more meaningful in normal middlegame positions without adding AI.

Key design decision:

Version 1.1 introduced a shared feature schema used by both the PGN-side style profile and the candidate-move analyzer. The profile describes the source player's long-term preferences. The candidate analyzer describes what each current candidate move does.

Implemented modules:

- `StyleProfileAnalyzer` or upgraded `style_analyzer`: analyzes PGN source games and creates richer rule-based profile values.
- `CandidateFeatureAnalyzer`: analyzes each Stockfish candidate move and its resulting position/PV.
- `StyleScorer` or upgraded `style_selector`: compares profile features against candidate features and produces a style score.
- `app/services/style_features.py`: shared Version 1.1 feature schema and feature data objects.
- `app/services/candidate_feature_analyzer.py`: deterministic candidate feature measurement.
- `app/services/style_scorer.py`: feature matching with `1 - abs(profile_value - candidate_value)` and effective weights.
- `app/services/style_selector.py`: integrated Version 1.1 feature scoring into final move selection while preserving engine/style/random weighting.
- `app/api/engine.py`: returns per-candidate `style_features` explanation fields and accepts Version 1.1 feature profile payloads.
- `app/main.py`: web board displays the current bot move's feature values in a read-only text area.

Candidate move flow:

```text
Human move
  -> Current board
  -> Stockfish generates 5-10 candidate moves
  -> CandidateFeatureAnalyzer computes features for each candidate
  -> StyleScorer compares candidate features with source style profile
  -> Final selector combines engine score, style score, and randomness
  -> Bot move
```

Important responsibility split:

- Stockfish finds strong candidate moves.
- `CandidateFeatureAnalyzer` does not choose the best move.
- `CandidateFeatureAnalyzer` only measures candidate features.
- `StyleScorer` decides which candidate best matches the style profile.
- Final selector balances style against engine strength.

Implemented expanded feature schema:

- `opening_first_move`: first-move preference by SAN frequency for opening positions.
- `capture_when_available`: tendency to capture when a capture exists.
- `queen_trade`: tendency to directly or indirectly enter queen trades.
- `castling`: tendency to castle when castling is meaningful.
- `simplification`: tendency to reduce total material or trade pieces.
- `complexity`: tendency to keep many legal choices, unresolved tension, or tactical contact.
- `king_attack`: tendency to create checks, threats, or pressure near the enemy king.
- `piece_activity`: tendency to improve active squares, mobility, and attacking influence.
- `material_risk`: tolerance for temporary material loss when engine evaluation stays acceptable.
- `center_control`: tendency to occupy or attack central squares.
- `checking_move`: tendency to choose forcing checks.
- `threat_creation`: tendency to create immediate threats.

Later candidate features still worth adding:

- `pawn_sacrifice`: tolerance for giving up pawns for compensation.
- `center_pawn_expansion`: tendency to push central pawns.
- `kingside_activity`: tendency to move pieces or pawns toward the kingside.
- `queenside_activity`: tendency to move pieces or pawns toward the queenside.
- `endgame_transition`: tendency to enter lower-material or endgame-like positions.
- `pawn_structure_change`: tendency to accept or create structural changes such as isolated, doubled, passed, or hanging pawns.
- `pv_trade_trend`: whether the Stockfish PV after the candidate leads to trades.
- `pv_queen_trade_trend`: whether the Stockfish PV after the candidate leads to queen trade.

Scoring model:

Each feature should produce:

```text
profile_value: source player's preference, 0.0 to 1.0
candidate_value: what the candidate move expresses, 0.0 to 1.0
weight: how important this feature is for this profile
confidence: how meaningful this feature is in the current position
```

Feature match:

```text
match_score = 1 - abs(profile_value - candidate_value)
```

Overall style score:

```text
style_score =
  sum(match_score * weight * confidence)
  / sum(weight * confidence)
```

This avoids the Version 1.0 problem where inactive or irrelevant dimensions still participate as neutral averages.

Implementation notes:

- Continue using `python-chess` as the rules and board-measurement layer.
- Continue using Stockfish MultiPV as the candidate source.
- Use Stockfish PV data where helpful, especially for simplification, queen-trade trend, material risk, and complexity.
- Keep feature calculations deterministic and testable.
- Tests cover the candidate feature analyzer, style scorer, selector integration, API responses, and home page feature display.

Current implementation notes:

- Version 1.0 profile fields remain available for backward compatibility.
- Profiles without explicit Version 1.1 `features` are upgraded inside the selector from the legacy opening/castling/tendency fields.
- Inactive candidate features use zero candidate confidence so they do not dilute the total style score.
- If no effective feature is available, `StyleScorer` returns neutral style score `0.5`.
- API responses expose per-feature scoring breakdowns for future UI explanations.

Version 1.1 should not add AI.

Completion notes:

- Full test suite passed with 27 tests.
- `http://127.0.0.1:8000/health` returned `ok` after the latest refresh.
- A real `/engine/play-turn/from-pgn` request returned 12 feature fields for the selected bot move.
- Version 1.1 remains fully rule-based and does not connect an AI engine.

## Version 1.2: AI-Assisted Style Profile v2

Status: complete; this is the final Version 1.2 shape.

Purpose:

Version 1.2 adds AI as a pre-game style analyst. It reads the source PGN and the Version 1.1 rule-based profile, then produces a richer Style Profile v2 for move selection. AI improves the profile; it does not directly play moves.

Key design decision:

AI is allowed to interpret style, adjust feature preferences and feature weights, summarize plans and avoidances, and prepare an active profile. Stockfish remains the source of legal and tactically sound candidate moves during the game.

Final 1.2 flow:

```text
PGN source games
  -> Version 1.1 rule-based feature profile
  -> AI style analysis using controlled feature schema
  -> Style Profile v2
  -> active style profile
  -> Current board
  -> Stockfish candidates
  -> CandidateFeatureAnalyzer
  -> StyleScorer using Style Profile v2
  -> Final selector
  -> Bot move
```

Final 1.2 improvements:

- Structured Style Profile v2 output with `style_summary`, `feature_preferences`, `feature_weights`, `preferred_plans`, and `avoidances`.
- Shared Version 1.1 feature schema remains controlled by the application; AI cannot invent new feature keys.
- `POST /style-profile/from-pgn/ai` generates rule-based, AI-assisted, and combined profiles from PGN.
- `POST /style-profile/active` saves a generated or manually supplied active profile for later move selection.
- Provider support includes `mock`, `openai`, and `gemini`.
- If OpenAI or Gemini is missing, unavailable, timed out, or out of quota, the system falls back to the mock provider and reports warnings.
- The web page can select No AI, OpenAI, Gemini, or Manual analysis, then display and save the resulting profile.
- The in-game bot can reuse a precomputed active profile instead of re-analyzing PGN on every move.

Why AI should not play directly in Version 1.2:

- Avoid illegal or weak moves.
- Keep latency and API cost low.
- Keep behavior testable and comparable with Version 1.1.
- Preserve Stockfish as the source of tactical soundness.
- Make the value of AI measurable as an improvement to profile quality, move selection, and explanation quality.

Implemented modules and behavior:

- `app/services/style_profile_v2.py`: provider abstraction, mock provider, OpenAI provider, Gemini provider, validation, fallback merging, and structured profile schema handling.
- `app/api/style_profile.py`: `POST /style-profile/from-pgn/ai` and `POST /style-profile/active`.
- The web page can generate, display, and save an active style profile.
- If OpenAI or Gemini is unavailable or not configured, the API falls back to the mock provider and reports the fallback.
- AI output remains constrained to the same Version 1.1 feature schema used by the candidate feature analyzer.

Version 1.2 final evaluation target:

- Version 1.1 pure rule-based profile.
- Version 1.2 AI-assisted profile.
- Same PGN, same positions, same Stockfish candidates.
- Differences in selected moves, feature weights, profile summaries, and explanation quality.

## Version 1.3: Multi-PGN Analysis

Status: defined on existing modules.

Purpose:

Version 1.3 names and records the current multi-PGN style analysis capability. A user can provide PGN text containing multiple games, and the importer/style analyzer aggregate those games into one style profile for later move selection.

Key design decision:

Version 1.3 remains a pre-game analysis milestone. It does not change the in-game move source: Stockfish still generates candidate moves, and the style system reranks them.

Current multi-PGN flow:

```text
One PGN text block containing multiple games
  -> `import_pgn_stream`
  -> `PgnImportResult.games` and `PgnImportResult.moves`
  -> `analyze_style`
  -> aggregate `StyleProfile.by_side.white` and `StyleProfile.by_side.black`
  -> optional AI-assisted Style Profile v2 generation
  -> active style profile used by move selection
```

Implemented behavior:

- The PGN importer reads games sequentially until end-of-file.
- Import statistics aggregate game count, positions, results, failed games, and average plies.
- Each `GameRecord` keeps its own event, players, result, target side, and move records.
- The style analyzer aggregates opening choices, castling behavior, captures, queen trades, and Version 1.1 feature values across all imported games.
- The AI-assisted profile API can accept a multi-game PGN text block and produce one combined style profile.
- Existing tests cover multiple result counting, PGN parse failure handling, style profile generation, AI profile generation, active profile saving, and move selection with generated profiles.

Known limitations:

- `TargetSide` metadata is already parsed, but current aggregate rule-based analysis still builds both white-side and black-side profiles from each game rather than filtering every game to only the target player side.
- The next target-player profile library should store both the target player's white profile and black profile in a named player JSON file.
- When playing against a selected target player, the bot should automatically use the target player's black profile when the user plays White, and the target player's white profile when the user plays Black.

## Later Version Ideas

These are not committed yet.

Possible Version 1.4:

- Target player style profile library under `target_player_styles/`.
- Named player selection in the web UI.
- Automatic profile-side selection based on the bot's color.

Possible Version 1.5:

- AI candidate reranker as an optional mode.
- AI reviews Stockfish candidates in real time and adds semantic style scores.
- Should only be used when latency and cost are acceptable.

Possible Version 2.0:

- Saved style profiles.
- Multiple named PGN sources.
- User accounts or local profile persistence.
- Evaluation suite for style similarity.
- Better front-end profile management and move explanations.

## Development Principles

- Do not let AI replace Stockfish as the source of legal, tactically sound candidate moves.
- Keep all style features explainable where possible.
- Prefer deterministic rule features before AI judgment.
- Use AI to enrich profile interpretation, feature weights, summaries, and later optional semantic reranking.
- Keep version changes measurable so regressions are visible.
- Preserve the ability to run without AI for local/offline use.
