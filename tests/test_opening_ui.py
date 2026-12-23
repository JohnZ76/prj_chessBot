"""Exercise the browser's actual reset/history code without requiring a browser."""
import json
import shutil
import subprocess

import pytest

from app.api.engine import OpeningRequest, prepare_opening
from app.main import home


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js required for UI logic check")
@pytest.mark.parametrize("text,side", [
    ("1. e4 e5 2. Nf3", "white"),
    ("1. e4 e5 2. Nf3", "black"),
    ("1. e4 e5", "white"),
    ("1. e4 e5", "black"),
    ("1. f3 e5 2. g4 Qh4#", "white"),
    ("", "black"),
])
def test_reset_replays_history_and_resumes_correct_side(text, side):
    opening = prepare_opening(OpeningRequest(moves_text=text, player_side=side))
    source = home()
    reset = source[source.index("    async function resetGame()"):source.index("    function render()")]
    append = source[source.index("    function appendBotOnlyPgnMove("):source.index("    function appendPgnMove(")]
    state = source[source.index("    function openingState("):source.index("    async function validateOpening(")]
    script = f"""
const assert = require('node:assert/strict');
const opening = {json.dumps(opening)};
let isBusy = false, gameStarted = false, game, selected, pendingPromotion,
    botFeatureMoveCount, moveHistory = [], bestReplyHistory, isFlipped;
const START_FEN = '', START_LEGAL_MOVES = [];
const playerSideEl = {{value: {json.dumps(side)}}};
let gamePlayerSide, presetPgnText;
function clearOpeningReport() {{}}
const playerMoveEl = {{}}, botMoveEl = {{}}, botFeatureLogEl = {{}},
    pgnMoveListEl = {{}}, logEl = {{}}, statusEl = {{}};
const promotionEl = {{classList: {{remove() {{}}}}}};
let clocksStarted = [], botTurns = [];
function stopClock() {{}}
function initializeClocksFromControls() {{}}
function render() {{}}
function startTurnClock(side) {{ clocksStarted.push(side); }}
async function validateOpening() {{return opening;}}
async function playBotOpeningMove() {{
  botTurns.push(game.turn);
  appendBotOnlyPgnMove({{bot_san: 'reply'}}, game.turn);
}}
{state}
{append}
{reset}
(async () => {{
  await resetGame();
  assert.equal(game.fen, opening.fen);
  assert.equal(isBusy, false);
  assert.deepEqual(botTurns, opening.next_actor === 'bot' ? [opening.turn] : []);
  assert.deepEqual(clocksStarted, opening.is_game_over ? [] : [opening.turn]);
  const sans = moveHistory.flatMap(pair => [pair.white, pair.black]).filter(Boolean);
  assert.deepEqual(sans, [...opening.moves.map(move => move.san), ...botTurns.map(() => 'reply')]);
}})().catch(error => {{console.error(error); process.exitCode = 1;}});
"""
    page = home()
    script = page[page.index("    function newGameId()"):page.index("    let decisionGameId = newGameId();") + len("    let decisionGameId = newGameId();")] + script
    result = subprocess.run([shutil.which("node"), "-e", script], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js required for UI logic check")
@pytest.mark.parametrize("mode", ["normal", "warnings", "failure"])
def test_preset_loading_selection_and_editing(mode):
    source = home()
    handlers = source[source.index("    function selectOpeningPreset()"):source.index("    function openingState(")]
    script = f"""
const assert = require('node:assert/strict');
let openingPresets = [];
const openingPresetEl = {{value: '', options: [{{value: ''}}], appendChild(option) {{this.options.push(option);}}}};
const classes = new Set();
const openingMovesEl = {{value: ''}}, openingPresetsNoteEl = {{classList: {{
  toggle(name, enabled) {{enabled ? classes.add(name) : classes.delete(name);}},
  add(name) {{classes.add(name);}}
}}}};
const note = {{}};
const document = {{querySelector: () => note, createElement: () => ({{}})}};
let calls = 0;
async function fetch(url) {{
  assert.equal(url, '/engine/opening-presets');
  calls++;
  if ({json.dumps(mode)} === 'failure') throw new Error('offline');
  return {{ok: true, json: async () => ({{
    openings: [{{id: 'one', name: '开局 / Opening', moves: '1. e4 c5'}},
               {{id: 'two', name: '开局二 / Second', moves: '1. d4 d5'}}],
    warnings: {json.dumps(['已跳过坏条目'] if mode == 'warnings' else [])}
  }})}};
}}
{handlers}
(async () => {{
  openingMovesEl.value = 'typed while loading';
  await loadOpeningPresets();
  assert.equal(openingMovesEl.value, 'typed while loading');
  assert.equal(openingPresetEl.options[0].value, '');
  if ({json.dumps(mode)} !== 'failure') {{
    assert.equal(openingPresetEl.options.length, 3);
    openingPresetEl.value = 'one'; selectOpeningPreset();
    assert.equal(openingMovesEl.value, '1. e4 c5');
    openingPresetEl.value = 'two'; selectOpeningPreset();
    assert.equal(openingMovesEl.value, '1. d4 d5');
    openingMovesEl.value += ' 2. c4'; editOpeningMoves();
    assert.equal(openingPresetEl.value, '');
    assert.equal(openingMovesEl.value, '1. d4 d5 2. c4');
    openingPresetEl.value = 'one'; selectOpeningPreset();
  }}
  openingPresetEl.value = ''; selectOpeningPreset();
  assert.equal(openingMovesEl.value, '');
  assert.equal(calls, 1);
  assert.ok(openingPresetsNoteEl.textContent);
  assert.equal(classes.has('has-errors'), {json.dumps(mode)} !== 'normal');
  if ({json.dumps(mode)} === 'warnings') assert.ok(openingPresetsNoteEl.textContent.includes('坏条目'));
  if ({json.dumps(mode)} === 'failure') assert.ok(openingPresetsNoteEl.textContent.includes('仍可自定义'));
}})().catch(error => {{console.error(error); process.exitCode = 1;}});
"""
    page = home()
    script = page[page.index("    function newGameId()"):page.index("    let decisionGameId = newGameId();") + len("    let decisionGameId = newGameId();")] + script
    result = subprocess.run([shutil.which("node"), "-e", script], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js required for UI logic check")
@pytest.mark.parametrize("mode,text,invalid", [
    ("instant", "1. e4 c5 2. Nf3", False),
    ("step", "1. e4 c5 2. Nf3", False),
    ("step", "", False),
    ("step", "1. f3 e5 2. g4 Qh4#", False),
    ("step", "1. e4", True),
])
def test_preview_timing_locking_and_no_game_start(mode, text, invalid):
    opening = prepare_opening(OpeningRequest(moves_text=text))
    source = home()
    preview = source[source.index("    async function previewOpening()"):source.index("    function selectOpeningPreset()")]
    state = source[source.index("    function openingState("):source.index("    async function validateOpening(")]
    locks = source[source.index("    function render()"):source.index("      const pieces = parseFen(game.fen);")] + "}\n"
    script = f"""
const assert = require('node:assert/strict');
const opening = {json.dumps(opening)};
const START_FEN = 'initial', START_LEGAL_MOVES = [];
let game = {{fen: START_FEN}}, isBusy = false, gameStarted = false, reportFen = null,
    selected = 'e2', pendingPromotion = 'a7a8', pendingBotTurn = null, isFlipped = false;
const playerSideEl = {{value: 'black'}}, openingPresetEl = {{}}, openingMovesEl = {{}};
const statusEl = {{}}, logEl = {{}}, promotionEl = {{classList: {{remove() {{}}}}}};
const controls = {{'#retry-bot': {{}}, '#new-game': {{}}, '#preview-opening': {{}}, '#opening-preview-mode': {{value: {json.dumps(mode)}}}, '#opening-report': {{}}, '#opening-report-note': {{}}}};
const document = {{querySelector: key => controls[key]}};
let calls = 0, delays = [], frames = [];
async function validateOpening() {{
  calls++;
  assert.equal(controls['#new-game'].disabled, true);
  assert.equal(controls['#preview-opening'].disabled, true);
  assert.equal(openingPresetEl.disabled, true);
  assert.equal(openingMovesEl.disabled, true);
  if ({json.dumps(invalid)}) throw new Error('invalid SAN');
  return opening;
}}
function setTimeout(callback, delay) {{
  assert.equal(isBusy, true);
  assert.equal(gameStarted, false);
  assert.equal(delay, 2000);
  assert.equal(game.fen, delays.length ? opening.frames[delays.length - 1].fen : START_FEN);
  delays.push(delay);
  callback();
}}
{state}
{locks}
const originalRender = render;
render = () => {{originalRender(); frames.push(game.fen);}};
{preview}
(async () => {{
  const task = previewOpening();
  await previewOpening(); // Ignore repeated clicks while validation/playback is busy.
  await task;
  assert.equal(calls, 1);
  assert.equal(delays.length, {json.dumps(mode)} === 'step' && !{json.dumps(invalid)} ? opening.frames.length : 0);
  assert.equal(game.fen, {json.dumps(invalid)} ? START_FEN : opening.fen);
  if (delays.length) assert.deepEqual(frames.slice(1, 2 + delays.length), [START_FEN, ...opening.frames.map(item => item.fen)]);
  assert.equal(isBusy, false);
  assert.equal(gameStarted, false);
  assert.equal(openingPresetEl.disabled, false);
  assert.equal(openingMovesEl.disabled, false);
  assert.equal(controls['#new-game'].disabled, false);
  assert.equal(controls['#preview-opening'].disabled, false);
  assert.equal(controls['#opening-preview-mode'].disabled, false);
  if ({json.dumps(invalid)}) assert.equal(logEl.textContent, 'invalid SAN');
}})().catch(error => {{console.error(error); process.exitCode = 1;}});
"""
    page = home()
    script = page[page.index("    function newGameId()"):page.index("    let decisionGameId = newGameId();") + len("    let decisionGameId = newGameId();")] + script
    result = subprocess.run([shutil.which("node"), "-e", script], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js required for UI logic check")
@pytest.mark.parametrize("mode", ["success", "failure", "finished"])
def test_report_pauses_clocks_until_explicit_resume_and_keeps_session_snapshot(mode):
    source = home()
    functions = source[source.index("    function clearOpeningReport()"):source.index("    async function resetGame()")]
    script = f"""
const assert = require('node:assert/strict');
let game = {{fen: 'snapshot', isGameOver: {json.dumps(mode == 'finished')}}}, gameStarted = true,
    isBusy = false, reportPaused = false, reportResumeSide = null, reportFen = null,
    selected = 'e2', pendingPromotion = 'a7a8';
const clocks = {{runningSide: 'white', flagged: null}};
const presetPgnText = 'e4 c5', gamePlayerSide = 'white';
const pgnMoveListEl = {{value: '1. e4 c5 2. Nf3'}};
const playerSideEl = {{value: 'black'}}; // Settings may differ from the game snapshot.
const promotionEl = {{classList: {{remove() {{}}}}}};
const elements = {{'#opening-report-panel': {{}}, '#opening-report-output': {{}}, '#resume-report': {{}}}};
const document = {{querySelector: key => elements[key]}};
let stopped = 0, started = [], calls = 0;
function render() {{}}
function stopClock() {{stopped++; clocks.runningSide = null;}}
function startTurnClock(side) {{started.push(side); clocks.runningSide = side;}}
function handleClockFlag() {{throw new Error('unexpected clock flag');}}
async function fetch(url, options) {{
  calls++;
  assert.equal(url, '/engine/opening-report');
  assert.equal(clocks.runningSide, null);
  const payload = JSON.parse(options.body);
  assert.equal(payload.player_side, 'white');
  assert.equal(payload.preset_pgn_text, 'e4 c5');
  assert.equal(payload.fen, 'snapshot');
  if ({json.dumps(mode)} === 'failure') throw new Error('offline');
  return {{ok: true, json: async () => ({{fen: 'snapshot', score: 85}})}};
}}
{functions}
formatOpeningReport = body => JSON.stringify(body);
(async () => {{
  const task = analyzeOpeningReport();
  await analyzeOpeningReport();
  await task;
  assert.equal(calls, 1);
  assert.equal(stopped, 1);
  assert.deepEqual(started, []);
  assert.equal(reportPaused, true);
  assert.equal(isBusy, false);
  assert.equal(elements['#opening-report-panel'].hidden, false);
  assert.equal(elements['#resume-report'].hidden, game.isGameOver);
  if ({json.dumps(mode)} === 'failure') assert.ok(elements['#opening-report-output'].value.includes('offline'));
  else assert.equal(reportFen, 'snapshot');
  if (!game.isGameOver) {{
    resumeAfterReport();
    assert.deepEqual(started, ['white']);
    assert.equal(reportPaused, false);
  }}
  clearOpeningReport();
  assert.equal(reportFen, null);
  assert.equal(elements['#opening-report-panel'].hidden, true);
}})().catch(error => {{console.error(error); process.exitCode = 1;}});
"""
    page = home()
    script = page[page.index("    function newGameId()"):page.index("    let decisionGameId = newGameId();") + len("    let decisionGameId = newGameId();")] + script
    result = subprocess.run([shutil.which("node"), "-e", script], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
