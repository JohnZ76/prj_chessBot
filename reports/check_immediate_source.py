from pathlib import Path
import json,sys,time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
from app.main import app
with TestClient(app) as client:
    start=time.perf_counter()
    human=client.post('/engine/player-move',json={'fen':'startpos','player_move':'e2e4'})
    human_ms=(time.perf_counter()-start)*1000
    assert human.status_code==200,human.text
    accepted=human.json()
    start=time.perf_counter()
    bot=client.post('/engine/bot-turn/from-pgn',json={'fen':accepted['fen'],'played_pgn_text':'1. e4','pgn_text':'1. e4 e5 *','previous_fen':'startpos','previous_move':'e2e4','skill_level':10,'time_limit':0.2,'depth':12})
    bot_ms=(time.perf_counter()-start)*1000
    assert bot.status_code==200,bot.text
    result={'human_ack_ms':human_ms,'bot_reply_ms':bot_ms,'human_san':accepted['player_san'],'bot_san':bot.json()['bot_san'],'mode':'source TestClient + real Stockfish; packaged endpoint code verified; packaged startup not attempted because port 8000 is occupied'}
    Path('reports/immediate_source_smoke.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result),flush=True)
