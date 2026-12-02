"""Read the editable opening library, keeping usable entries when others fail."""
import json
import sys
from collections.abc import Callable
from pathlib import Path


def opening_presets_path() -> Path:
    root = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[2]
    return root / "opening_presets.json"


def load_opening_presets(validate_moves: Callable[[str], object]) -> dict:
    try:
        data = json.loads(opening_presets_path().read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, ValueError):
        return {"openings": [], "warnings": ["常见开局文件缺失、无法读取或 JSON 格式错误；仍可自定义输入。"]}
    if (not isinstance(data, dict) or type(data.get("schema_version")) is not int
            or data["schema_version"] != 1 or not isinstance(data.get("openings"), list)):
        return {"openings": [], "warnings": ["常见开局文件结构或版本不受支持；仍可自定义输入。"]}

    openings, warnings = [], []
    seen = set()
    for index, item in enumerate(data["openings"], start=1):
        label = f"第 {index} 项"
        if not isinstance(item, dict) or any(
            not isinstance(item.get(key), str) or not item[key].strip()
            for key in ("id", "name", "moves")
        ):
            warnings.append(f"已跳过{label}：id、name、moves 必须为非空字符串。")
            continue
        entry = {key: item[key].strip() for key in ("id", "name", "moves")}
        if entry["id"] in seen:
            warnings.append(f"已跳过{label}（{entry['name']}）：id 重复。")
            continue
        seen.add(entry["id"])
        try:
            validate_moves(entry["moves"])
        except ValueError as exc:
            warnings.append(f"已跳过{label}（{entry['name']}）：{exc}")
            continue
        openings.append(entry)
    return {"openings": openings, "warnings": warnings}
