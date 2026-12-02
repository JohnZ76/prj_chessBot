import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services import opening_presets as library

client = TestClient(app)


def entry(key="italian", moves="1. e4 e5 2. Nf3 Nc6 3. Bc4"):
    return {"id": key, "name": "意大利 / Italian", "moves": moves}


def use_library(monkeypatch, tmp_path, data):
    path = tmp_path / "opening_presets.json"
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(library, "opening_presets_path", lambda: path)
    return path


def test_bundled_openings():
    body = client.get("/engine/opening-presets").json()
    assert len(body["openings"]) == 17
    assert body["warnings"] == []
    assert {
        "sicilian_delayed_alapin_d6", "sicilian_bowdler_attack",
        "yugoslav_attack_simplified", "grand_prix_attack", "closed_sicilian",
        "jobava_london_system", "english_reversed_dragon", "english_four_knights",
        "albin_countergambit", "budapest_gambit",
    } <= {
        item["id"] for item in body["openings"]
    }


@pytest.mark.parametrize("bad", [
    None, {}, {"id": 3, "name": "name", "moves": "e4"},
    {"id": " ", "name": "name", "moves": "e4"},
    entry("illegal", "1. e4 e5 2. Bh6"), entry("empty", "*"),
    entry("too_long", "e4 " * 7000),
])
def test_bad_entries_are_skipped_without_losing_valid_ones(monkeypatch, tmp_path, bad):
    use_library(monkeypatch, tmp_path, {
        "schema_version": 1, "openings": [entry("first"), bad, entry("last")]
    })
    response = client.get("/engine/opening-presets")
    assert response.status_code == 200
    body = response.json()
    assert [item["id"] for item in body["openings"]] == ["first", "last"]
    assert len(body["warnings"]) == 1


def test_duplicates_and_reload(monkeypatch, tmp_path):
    path = use_library(monkeypatch, tmp_path, {"schema_version": 1, "openings": [entry(), entry()]})
    body = client.get("/engine/opening-presets").json()
    assert len(body["openings"]) == 1
    assert "重复" in body["warnings"][0]
    path.write_text(json.dumps({"schema_version": 1, "openings": [entry("changed")]}), encoding="utf-8")
    assert client.get("/engine/opening-presets").json()["openings"][0]["id"] == "changed"


@pytest.mark.parametrize("data", [[], {}, {"schema_version": 2, "openings": []},
    {"schema_version": True, "openings": []}, {"schema_version": 1, "openings": {}}])
def test_bad_structure_returns_custom_fallback(monkeypatch, tmp_path, data):
    use_library(monkeypatch, tmp_path, data)
    body = client.get("/engine/opening-presets").json()
    assert body["openings"] == []
    assert body["warnings"]


@pytest.mark.parametrize("content", [None, b"{bad json", b"\xff"])
def test_unreadable_library_returns_custom_fallback(monkeypatch, tmp_path, content):
    path = tmp_path / "opening_presets.json"
    if content is not None:
        path.write_bytes(content)
    monkeypatch.setattr(library, "opening_presets_path", lambda: path)
    response = client.get("/engine/opening-presets")
    assert response.status_code == 200
    assert response.json()["openings"] == []
    assert response.json()["warnings"]
    assert client.post("/engine/opening", json={"moves_text": "1. e4"}).status_code == 200


def test_packaged_library_path(monkeypatch, tmp_path):
    executable_dir = tmp_path / "distribution"
    executable_dir.mkdir()
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(executable_dir / "ChessBot.exe"))
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path / "unpacked"), raising=False)
    monkeypatch.chdir(tmp_path)
    assert library.opening_presets_path() == executable_dir / "opening_presets.json"
    path = executable_dir / "opening_presets.json"
    path.write_text(json.dumps({"schema_version": 1, "openings": [entry()]}), encoding="utf-8")
    assert client.get("/engine/opening-presets").json()["openings"] == [entry()]
    path.write_text(json.dumps({"schema_version": 1, "openings": [entry("edited")]}), encoding="utf-8")
    assert client.get("/engine/opening-presets").json()["openings"][0]["id"] == "edited"
    path.unlink()
    body = client.get("/engine/opening-presets").json()
    assert body["openings"] == []
    assert body["warnings"]


def test_source_path_is_independent_of_working_directory(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    assert library.opening_presets_path() == Path(__file__).resolve().parents[1] / "opening_presets.json"
