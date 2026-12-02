from pathlib import Path
import sys,json,time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import chess
from app.services.stockfish_engine import StockfishEngine
from app.services.target_player_styles import load_target_player_style
from app.api.engine import _to_style_profile_from_dict
from app.services.style_selector import score_style_moves

def main():
    review=json.loads(Path('reports/latest_child_game_review.json').read_text(encoding='utf-8'))
    profile=_to_style_profile_from_dict(load_target_player_style('AidanBatyrbekov').combined_profile)
    rows=[]
    for row in review['moves']:
        if row['side']!='black' or row['number'] not in (6,13,16,20): continue
        board=chess.Board(row['fen_before'])
        service=StockfishEngine(Path(r'C:\stockfish\stockfish.exe'))
        start=time.perf_counter()
        samples=service.sampled_candidates(board,time_limit=.2,depth=12,skill_level=10)
        scored=score_style_moves(board,samples,profile,style_only=True)
        out={'move_number':row['number'],'historical_move':row['san'],'sampled_candidates':[c.san for c in samples],'style_selected_now':scored[0].candidate.san,'historical_move_sampled_now':any(c.san==row['san'] for c in samples),'seconds':time.perf_counter()-start,'note':'New random sampling run, not a reconstruction of historical execution'}
        rows.append(out)
        print(json.dumps(out),flush=True)
    Path('reports/latest_child_game_skill10_replay.json').write_text(json.dumps(rows,indent=2),encoding='utf-8')
if __name__=='__main__':main()
