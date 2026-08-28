import os
import shutil
import sys
import threading
import time
import webbrowser
from pathlib import Path

import uvicorn
from app.main import app


def app_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def bundled_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent


def prepare_runtime_files() -> None:
    target_dir = app_dir() / "target_player_styles"
    source_dir = bundled_dir() / "target_player_styles"
    if not target_dir.exists() and source_dir.exists():
        shutil.copytree(source_dir, target_dir)


def open_browser() -> None:
    time.sleep(1.5)
    webbrowser.open("http://127.0.0.1:8000/")


if __name__ == "__main__":
    work_dir = app_dir()
    os.chdir(work_dir)
    prepare_runtime_files()

    threading.Thread(target=open_browser, daemon=True).start()
    uvicorn.run(
        app,
        host="127.0.0.1",
        port=8000,
        log_level="info",
    )
