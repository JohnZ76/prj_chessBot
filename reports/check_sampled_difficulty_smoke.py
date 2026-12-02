import sys, json, time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from unittest.mock import patch
import chess
from fastapi.testclient import TestClient
from app.main import app
from app.services.stockfish_engine import StockfishEngine
from app.services.target_player_styles import load_target_player_style
profile=load_target_player_style('AidenFan').combined_profile
results=[]
original_play=StockfishEngine.best_move
original_analysis=StockfishEngine.analyze_move
for name,fen in [('initial',chess.STARTING_FEN),('rook_endgame','8/5pk1/6p1/7p/7P/5KP1/5P2/R6r w - - 0 40')]:
    samples=[]
    analyses=[]
    def record_play(self,board,**kwargs):
        result=original_play(self,board,**kwargs)
        samples.append(result.move.uci())
        return result
    def record_analysis(self,board,move,**kwargs):
        analyses.append(move.uci())
        return original_analysis(self,board,move,**kwargs)
    start=time.perf_counter()
    with patch.object(StockfishEngine,'best_move',record_play),patch.object(StockfishEngine,'analyze_move',record_analysis):
        response=TestClient(app).post('/engine/style-move',json={'fen':fen,'skill_level':10,'style_profile':profile,'time_limit':0.2,'depth':12})
    assert response.status_code==200,response.text
    data=response.json()
    assert 5<=len(samples)<=10
    assert set(analyses)==set(samples) and len(analyses)==len(set(samples))
    assert {c['move'] for c in data['candidates']}==set(samples)
    assert data['selected_move'] in samples
    assert all(c['final_score']==c['style_score'] for c in data['candidates'])
    if len(samples)<10: assert len(set(samples[-5:]))==1
    if name=='rook_endgame': assert len(samples)==5
    row={'name':name,'samples':samples,'analysis_moves':analyses,'selected':data['selected_move'],'seconds':time.perf_counter()-start}
    results.append(row)
    print(json.dumps(row),flush=True)
Path('reports/sampled_difficulty_smoke.json').write_text(json.dumps(results,indent=2),encoding='utf-8')

