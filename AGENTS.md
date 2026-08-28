# AI Agent Instructions

Read this file before making any change to this repository.

Also read:

- `HANDOFF.md`
- `PROJECT_PROGRESS.md`
- `README.md`

## Project Summary

ChessBot is a Python/FastAPI chess bot that uses `python-chess` and Stockfish. Normal gameplay is local and does not use OpenAI, Gemini, or another LLM to choose moves.

Core gameplay:

```text
Stockfish candidates -> local candidate feature analysis -> local style scoring -> selected bot move
```

The optional OpenAI/Gemini/mock providers are only for generating or enriching style profiles from PGN. They are not part of the normal move loop.

## Required Commands

Run tests before finalizing code changes:

```powershell
.\.venv\Scripts\python.exe -m pytest
```

Run the app locally:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Run the desktop entry point:

```powershell
.\.venv\Scripts\python.exe run_chessbot.py
```

Build the Windows exe:

```powershell
.\build_chessbot.ps1
```

Expected Stockfish path on this machine:

```text
C:\stockfish\stockfish.exe
```

## Git Rules

- Keep `main` synchronized with `origin/main`.
- Use a short task branch for non-trivial work.
- Review `git status` and `git diff` before committing.
- Do not commit `.env`, API keys, local secrets, `build/`, `dist/`, or `game_history/`.
- Do not force-push.
- Do not discard user changes unless the user explicitly asks.

## Design Rules

- Do not replace Stockfish as the source of legal/tactically sound moves.
- Do not make OpenAI, Gemini, or any LLM directly choose gameplay moves without a deliberate design change and tests.
- Keep style features deterministic, explainable, and covered by tests where practical.
- Preserve existing API behavior unless the task explicitly changes it.
- Preserve target-player profile compatibility in `target_player_styles/`.
- Keep the app runnable without online AI APIs.

## Safe First Step For Any Agent

Before editing, summarize:

- current branch and Git status,
- latest commit,
- files you expect to touch,
- tests you will run,
- any risk to gameplay, packaging, or target-player style data.

Then proceed with small, reviewable changes.
