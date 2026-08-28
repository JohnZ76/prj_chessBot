# ChessBot Handoff

Last updated: 2026-08-28

This document is the handoff guide for any period when the usual AI coding platform is unavailable. It also defines the return path when the primary AI assistant resumes work on this project.

## Temporary AI Coding Tool Requirements

Use any temporary AI coding tool that can safely work with this repository.

Minimum requirements:

- It can access this project either as the existing local Windows folder or as a fresh GitHub clone.
- It can read files before editing and make small, reviewable changes.
- It can run terminal commands or clearly hand terminal commands back to the user.
- It can show diffs before changes are committed.
- It can work with Git branches, commits, and pushes.
- It can respect ignored files, local secrets, and user-owned changes.

Prefer a local workflow for this ChessBot project unless there is a clear reason to move to a cloud environment. If a cloud environment is used, first prove that Stockfish, Python dependencies, and the test suite work there.

## Repository Snapshot

- Remote: `https://github.com/Zhiyong11/prj_chessBot.git`
- Main branch: `main`
- Handoff baseline commit: `58e5eda`
- Current project type: Python FastAPI backend with a built-in browser UI, `python-chess`, and Stockfish.
- Do not treat `game_history/` as a Git project asset.
- `build/`, `dist/`, and `game_history/` are intentionally ignored.
- `.env` is intentionally ignored because it may contain API keys or local paths.

## What The Program Does Now

ChessBot is a local chess bot application. It uses Stockfish to produce candidate moves, then applies local style-scoring logic to choose a move that better matches a selected target player's style.

Normal gameplay does **not** use any online large language model provider to choose moves.

Current move flow:

```text
Current board/FEN
  -> Stockfish MultiPV candidate moves
  -> local CandidateFeatureAnalyzer
  -> local StyleScorer using target_player_styles/*.json
  -> bot move
```

Optional online and mock providers still exist only for the PGN-to-style-profile generation API. If a real provider fails or is missing a key, the app falls back to mock.

## Local Environment

Expected Windows path for Stockfish:

```text
C:\stockfish\stockfish.exe
```

The packaged executable path is handled separately: when running as a PyInstaller exe, the app looks for bundled `stockfish.exe` inside the PyInstaller runtime directory.

Python requirement:

```text
Python >= 3.11
```

Project setup:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
Copy-Item .env.example .env
```

Do not rename the `httpx2` dev dependency without first verifying a fresh install and the full test suite. The current environment and tests are using the repository as-is.

## Run Commands

Run the development server:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Open the app:

```text
http://127.0.0.1:8000/
```

Run the desktop-style source entry point:

```powershell
.\.venv\Scripts\python.exe run_chessbot.py
```

Build the Windows executable:

```powershell
.\build_chessbot.ps1
```

Generated output:

```text
dist\ChessBot.exe
```

Do not commit `build/` or `dist/`.

## Test Commands

Run all tests:

```powershell
.\.venv\Scripts\python.exe -m pytest
```

Expected current result:

```text
58 passed
```

For API smoke checks after starting the server:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod http://127.0.0.1:8000/engine/status
```

## Current Version Goals

Current stable goal:

- Keep ChessBot locally playable on Windows.
- Keep Stockfish as the source of legal and tactically sound chess moves.
- Keep target-player style selection working from `target_player_styles/`.
- Keep the app usable without online AI APIs.
- Keep the PyInstaller packaging path working for a one-file Windows executable.

Near-term improvement goals:

- Fix any remaining Chinese text encoding problems in the embedded HTML UI.
- Make target-player profile management clearer in the UI.
- Optionally add a reachable OpenAI-compatible style provider later, but only for PGN style-profile generation, not direct gameplay.

Separate future goal:

- SGLang work should be planned as a separate Linux/CUDA/GPU environment. Do not merge SGLang setup into this Windows ChessBot project without a deliberate design step.

## Design Principles Not To Break

- Stockfish must remain the move generator for gameplay.
- AI providers must not directly play legal moves in the normal game loop.
- Style scoring should remain explainable and testable.
- Prefer deterministic local feature analysis before adding LLM judgment.
- Preserve backward compatibility for existing target-player JSON files when possible.
- Do not commit `.env`, API keys, local secrets, `build/`, `dist/`, or `game_history/`.
- Do not discard or rewrite user changes without explicit approval.
- Every behavior change should have a focused test or a clear manual verification note.

## Temporary AI Tool Working Procedure

When any temporary AI coding tool takes over, start with this prompt:

```text
Read AGENTS.md, HANDOFF.md, PROJECT_PROGRESS.md, and README.md first. Summarize the current project state, the startup/test commands, the Git rules, and the design principles. Do not edit files until after that summary.
```

For normal development:

1. Pull the latest `main` from GitHub.
2. Create a task branch for non-trivial work, for example `handoff/fix-ui-encoding`.
3. Inspect the relevant files before editing.
4. Make small changes.
5. Run `.\.venv\Scripts\python.exe -m pytest`.
6. Review `git diff` and `git status`.
7. Commit with a clear message.
8. Push the branch or `main` only after tests pass and the diff has been reviewed.

Avoid force-push, broad refactors, dependency swaps, and file deletion unless the user explicitly asks for them.

## Return-To-Primary-Assistant Procedure

When the primary AI assistant becomes available again:

1. Make sure all temporary-tool changes are committed and pushed to GitHub.
2. Start the primary assistant from the latest repo state.
3. Tell the primary assistant the handoff baseline was `58e5eda`.
4. Ask the primary assistant to read `AGENTS.md`, `HANDOFF.md`, `PROJECT_PROGRESS.md`, and `README.md`.
5. Ask the primary assistant to inspect:

```powershell
git status --short --branch
git log --oneline 58e5eda..HEAD
git diff --stat 58e5eda..HEAD
.\.venv\Scripts\python.exe -m pytest
```

6. The primary assistant should summarize what changed since `58e5eda`, call out any test failures or risky areas, then continue from the current state.

Do not rely on another AI tool's chat history as the only project record. The Git history plus these handoff files should be the source of truth.
