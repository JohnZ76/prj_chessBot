import shutil
import subprocess
from unittest.mock import patch

import chess
import pytest

from app.api import engine
from app.core.config import Settings
from app.main import home
from app.services.stockfish_engine import CandidateMove
from app.services.style_selector import StyleWeights


def test_defaults_and_page_syntax():
    page = home()
    assert '<option value="20" selected>' in page
    assert '<option value="">引擎风格 / Engine Style</option>' in page
    assert 'id="random-weight"' not in page
    assert 'id="random-seed"' not in page
    assert 'step="0.01" value="0.5"' in page
    assert Settings(_env_file=None).stockfish_time_limit == 0.5
    if shutil.which("node"):
        script = page.split('<script>')[1].split('</script>')[0]
        result = subprocess.run([shutil.which("node"), "--check"], input=script, capture_output=True, text=True, encoding="utf-8")
        assert result.returncode == 0, result.stderr


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js required")
def test_weight_events_and_player_transitions():
    page = home()
    weights = page[page.index('    function clampNumber('):page.index('    function appendBotOnlyPgnMove(')]
    events = page[page.index('    targetPlayerEl.addEventListener("change"'):page.index('    playerSideEl.addEventListener("change"')]
    script = '''
const assert = require('node:assert/strict');
const engineWeightEl = {value: '1'}, styleWeightEl = {value: '0'};
let change, activated = 0;
const targetPlayerEl = {value: '', addEventListener(event, fn) {change = fn;}};
function activateSelectedTargetPlayer() {activated++;}
''' + weights + events + '''
for (const v of ['0', '0.3', '1', '1.9', '-2', '', 'oops', '0.333']) {
  engineWeightEl.value = v; syncStyleWeightFromEngine();
  assert.equal(Number(engineWeightEl.value) + Number(styleWeightEl.value), 1);
  styleWeightEl.value = v; syncEngineWeightFromStyle();
  assert.equal(Number(engineWeightEl.value) + Number(styleWeightEl.value), 1);
}
targetPlayerEl.value = ''; change();
assert.deepEqual([engineWeightEl.value, styleWeightEl.value], ['1', '0']);
targetPlayerEl.value = 'Player A'; change();
assert.deepEqual([engineWeightEl.value, styleWeightEl.value], ['0.6', '0.4']);
engineWeightEl.value = '0.27'; syncStyleWeightFromEngine();
targetPlayerEl.value = 'Player B'; change();
assert.deepEqual([engineWeightEl.value, styleWeightEl.value], ['0.27', '0.73']);
targetPlayerEl.value = ''; change();
assert.deepEqual([engineWeightEl.value, styleWeightEl.value], ['1', '0']);
assert.equal(activated, 4);
'''
    result = subprocess.run([shutil.which("node"), "-e", script], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_engine_style_ignores_persisted_player():
    with patch.object(engine, 'load_active_style_profile', side_effect=AssertionError('stale player')):
        profile, side = engine._profile_for_request('invalid PGN', engine_style=True)
    assert profile.games == 0
    assert set(profile.by_side) == {'white', 'black'}
    assert side is None


@pytest.mark.parametrize('level', [5, 20])
def test_engine_style_selection(level):
    board = chess.Board()
    def candidate(uci, score, rank):
        move = chess.Move.from_uci(uci)
        return CandidateMove(move, board.san(move), score, None, (move,), rank)
    items = (candidate('d2d4', -100, 1), candidate('e2e4', 100, 2))
    profile, _ = engine._profile_for_request('', engine_style=True)
    with patch.object(engine.StockfishEngine, 'sampled_candidates', return_value=items), patch.object(engine, '_engine_candidate_moves', return_value=items):
        response = engine._score_style_move(board, profile, count=5, time_limit=0.5,
            depth=20, skill_level=level, engine_style=True, weights=StyleWeights(1, 0, 0),
            style_side='auto', random_seed=None)
    assert response.selected_move == ('d2d4' if level < 20 else 'e2e4')
