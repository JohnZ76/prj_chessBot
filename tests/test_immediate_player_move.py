import json
import shutil
import subprocess
from unittest.mock import patch

import chess
import pytest
from fastapi.testclient import TestClient
from app.main import app, home
from app.services.stockfish_engine import StockfishEngine

client=TestClient(app)


@pytest.mark.parametrize('fen,move,san', [
    (chess.STARTING_FEN,'e2e4','e4'),
    ('r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1','e1g1','O-O'),
    ('7k/P7/8/8/8/8/8/7K w - - 0 1','a7a8q','a8=Q+'),
    ('4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 2','e5d6','exd6'),
    ('rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR w KQkq - 1 3','a2a3',None),
])
def test_human_acknowledgement_does_no_engine_work(fen,move,san):
    with patch.object(StockfishEngine,'best_move',side_effect=AssertionError('engine called')), patch.object(StockfishEngine,'candidate_moves',side_effect=AssertionError('engine called')), patch.object(StockfishEngine,'analyze_move',side_effect=AssertionError('engine called')):
        response=client.post('/engine/player-move',json={'fen':fen,'player_move':move})
    if san is None:
        assert response.status_code in (409,422)
        return
    assert response.status_code==200,response.text
    board=chess.Board(fen)
    number=board.fullmove_number
    board.push_uci(move)
    assert response.json()['fen']==board.fen()
    assert response.json()['player_san']==san
    assert response.json()['player_move_number']==number


def test_fast_move_rejects_illegal_move_and_mismatched_history():
    assert client.post('/engine/player-move',json={'player_move':'e2e5'}).status_code==422
    assert client.post('/engine/player-move',json={'player_move':'e2e4','played_pgn_text':'1. e4 e5'}).status_code==422


@pytest.mark.parametrize('previous', [
    {'previous_fen':'startpos'},
    {'previous_move':'e2e4'},
    {'previous_fen':'startpos','previous_move':'d2d4'},
    {'previous_fen':'startpos','previous_move':'e2e5'},
])
def test_deferred_analysis_must_match_acknowledged_position(previous):
    board=chess.Board(); board.push_uci('e2e4')
    with patch('app.api.engine._player_move_analysis',side_effect=AssertionError('analysis called before validation')),patch('app.api.engine._score_style_move',side_effect=AssertionError('bot called before validation')):
        result=client.post('/engine/bot-turn/from-pgn',json={'fen':board.fen(),'pgn_text':'1. e4 e5 *',**previous})
    assert result.status_code==422


@pytest.mark.skipif(shutil.which('node') is None,reason='Node required')
@pytest.mark.parametrize('side,mode', [('white','normal'),('black','normal'),('white','retry'),('white','illegal'),('white','terminal'),('white','timeout')])
def test_ui_displays_human_move_before_bot_and_preserves_it_on_retry(side,mode):
    board=chess.Board()
    if side=='black': board.push_uci('e2e4')
    initial=board.fen()
    human='e2e4' if side=='white' else 'e7e5'
    player=client.post('/engine/player-move',json={'fen':initial,'player_move':human}).json()
    board.push_uci(human)
    bot='e7e5' if side=='white' else 'g1f3'
    bot_san=board.san(chess.Move.from_uci(bot)); board.push_uci(bot)
    reply={'fen':board.fen(),'turn':'white' if board.turn else 'black','legal_moves':[],'is_game_over':False,'status':'ready','bot_move':bot,'bot_san':bot_san,'bot_candidates':[], 'player_move_analysis':{'move_number':1,'move':human,'san':player['player_san'],'score_cp':25,'pv':[]}}
    source=home()
    functions=source[source.index('    async function playMove('):source.index('    function createClockState(')]
    append=source[source.index('    function appendBotOnlyPgnMove('):source.index('    function renderLog(')]
    records=source[source.index('    function recordBestReplies('):source.index('    function featureLabel(')]
    script='''
const assert=require('node:assert/strict');
const side=SIDE, mode=MODE, player=PLAYER, reply=REPLY;
let game={fen:INITIAL,turn:side,isGameOver:false,legalMoves:[]};
let isBusy=false,pendingBotTurn=null,selected='e2',pendingPromotion=null;
let clocks={flagged:null,runningSide:side}, events=[], snapshots=[], restored=0;
let moveHistory=side==='black'?[{white:'e4',black:''}]:[];
let bestReplyHistory=[{candidates:[]}];
const playerMoveEl={},botMoveEl={},statusEl={},logEl={},pgnMoveListEl={value:side==='black'?'1. e4':''};
const promotionEl={classList:{remove(){}}};
const values={'#pgn-text':'1. e4 e5 *','#count':'5','#bot-difficulty':'10','#time-limit':'0.2','#engine-weight':'1','#style-weight':'0','#random-weight':'0','#random-seed':''};
const document={querySelector:id=>({value:values[id]})};
function oppositeSide(s){return s==='white'?'black':'white';}
function snapshotClockState(){return {...clocks};}
function restoreClockState(s){clocks={...s};restored++;}
function finishMoveClock(s){events.push('finish:'+s);clocks.runningSide=null;}
function startTurnClock(s){events.push('start:'+s);clocks.runningSide=s;}
function stopClock(){events.push('stop');clocks.runningSide=null;}
function pauseClockWithoutElapsed(){clocks.runningSide=null;}
function handleClockFlag(s){game.isGameOver=true;stopClock();}
function render(){snapshots.push({fen:game.fen,busy:isBusy,clock:clocks.runningSide});}
function escapeHtml(s){return s;}
function title(s){return s;}
function renderLog(b){return b.player_san;}
function appendBotFeatureLog(){}
let resolveBot, botRequests=[], playerRequests=0, failOnce=mode==='retry';
async function fetch(url,options){
 const data=JSON.parse(options.body);
 if(url==='/engine/player-move'){
   playerRequests++;
   if(mode==='illegal')return {ok:false,json:async()=>({detail:'illegal'})};
   return {ok:true,json:async()=>({...player,is_game_over:mode==='terminal'})};
 }
 assert.equal(url,'/engine/bot-turn/from-pgn');botRequests.push(data);
 return new Promise(resolve=>{resolveBot=resolve;});
}
FUNCTIONS
APPEND
RECORDS
(async()=>{
 const waiting=playMove(HUMAN);
 await new Promise(resolve=>setImmediate(resolve));
 if(mode==='illegal'){
   await waiting;assert.equal(game.fen,INITIAL);assert.equal(botRequests.length,0);assert.equal(restored,1);return;
 }
 assert.equal(game.fen,player.fen);
 assert.equal(playerMoveEl.textContent,player.player_san);
 assert.equal(bestReplyHistory[0].human_move,HUMAN);
 assert.equal(moveHistory.flatMap(p=>[p.white,p.black]).filter(Boolean).length,side==='black'?2:1);
 if(mode==='terminal'){
   await waiting;assert.equal(botRequests.length,0);assert.equal(clocks.runningSide,null);return;
 }
 assert.equal(isBusy,true);
 assert.equal(clocks.runningSide,oppositeSide(side));
 assert.match(botMoveEl.textContent,/Thinking/);
 assert.equal(botRequests[0].game_id,decisionGameId);
 assert.equal(botRequests[0].fen,player.fen);
 assert.equal(botRequests[0].previous_fen,INITIAL);
 assert.equal(botRequests[0].previous_move,HUMAN);
 assert(snapshots.some(s=>s.fen===player.fen && s.busy));
 if(mode==='timeout')clocks.flagged=oppositeSide(side);
 if(failOnce){
   resolveBot({ok:false,json:async()=>({detail:'offline'})});await waiting;
   assert.equal(game.fen,player.fen);assert.equal(restored,0);assert(pendingBotTurn);
   assert.equal(clocks.runningSide,null);
   startTurnClock(game.turn);
   const retry=playBotOpeningMove();await new Promise(resolve=>setImmediate(resolve));
   assert.deepEqual(botRequests[1],botRequests[0]);
   resolveBot({ok:true,json:async()=>reply});await retry;
 }else{resolveBot({ok:true,json:async()=>reply});await waiting;}
 if(mode==='timeout'){
   assert.equal(game.fen,player.fen);assert.equal(game.isGameOver,true);return;
 }
 assert.equal(game.fen,reply.fen);assert.equal(clocks.runningSide,side);
 assert.equal(pendingBotTurn,null);assert.equal(restored,0);assert.equal(playerRequests,1);
 assert.equal(moveHistory.flatMap(p=>[p.white,p.black]).filter(Boolean).length,side==='black'?3:2);
 assert.equal(bestReplyHistory[0].human_score_cp,25);
 assert.deepEqual(events.filter(e=>e.startsWith('finish:')),['finish:'+side,'finish:'+oppositeSide(side)]);
})().catch(e=>{console.error(e);process.exitCode=1;});
'''
    for key,value in [('FUNCTIONS',functions),('APPEND',append),('RECORDS',records),('SIDE',json.dumps(side)),('MODE',json.dumps(mode)),('PLAYER',json.dumps(player)),('REPLY',json.dumps(reply)),('INITIAL',json.dumps(initial)),('HUMAN',json.dumps(human))]: script=script.replace(key,value)
    page = home()
    script = page[page.index("    function newGameId()"):page.index("    let decisionGameId = newGameId();") + len("    let decisionGameId = newGameId();")] + script
    result=subprocess.run([shutil.which('node'),'-e',script],capture_output=True,text=True)
    assert result.returncode==0,result.stderr

@pytest.mark.parametrize('side', ['white','black'])
def test_deferred_bot_request_preserves_human_analysis_and_history(side):
    from app.api.engine import PlayerMoveAnalysisResponse
    from types import SimpleNamespace
    board=chess.Board()
    if side=='black': board.push_uci('e2e4')
    before=board.fen()
    human='e2e4' if side=='white' else 'e7e5'
    accepted=client.post('/engine/player-move',json={'fen':before,'player_move':human}).json()
    board.push_uci(human)
    bot='e7e5' if side=='white' else 'g1f3'
    style=SimpleNamespace(selected_move=bot,selected_san=board.san(chess.Move.from_uci(bot)),candidates=[])
    analysis=PlayerMoveAnalysisResponse(move_number=1,move=human,san=accepted['player_san'],score_cp=30,pv=[human])
    history='1. e4' if side=='white' else '1. e4 e5'
    with patch('app.api.engine._player_move_analysis',return_value=analysis) as analyse,patch('app.api.engine._score_style_move',return_value=style) as choose,patch('app.api.engine._best_reply_record',return_value=None):
        response=client.post('/engine/bot-turn/from-pgn',json={'fen':accepted['fen'],'played_pgn_text':history,'pgn_text':'1. e4 e5 *','previous_fen':before,'previous_move':human,'skill_level':10})
    assert response.status_code==200,response.text
    assert analyse.call_args.args[0].fen()==before
    # The selector receives the human-updated board. The route subsequently
    # pushes the bot move onto that same object.
    board.push_uci(bot)
    assert response.json()['fen']==board.fen()
    assert response.json()['player_move_analysis']['move']==human
    assert choose.call_args.kwargs['skill_level']==10


def test_player_can_finish_game_without_waiting_for_engine():
    board=chess.Board()
    for move in ['f2f3','e7e5','g2g4']: board.push_uci(move)
    with patch.object(StockfishEngine,'analyze_move',side_effect=AssertionError('engine called')):
        response=client.post('/engine/player-move',json={'fen':board.fen(),'player_move':'d8h4'})
    assert response.status_code==200
    assert response.json()['is_game_over'] is True
    assert response.json()['player_san']=='Qh4#'
