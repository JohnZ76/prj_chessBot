from pathlib import Path
import json, time
from collections import Counter
import chess, chess.engine
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'reports/play20_sampling.json'

def main():
    cases = json.loads((ROOT/'reports/skill_level_10_vs_20_10_positions.json').read_text(encoding='utf-8-sig'))['results']
    doc = {'engine':None,'skill_level':10,'samples_per_position':20,'time_limit_seconds':0.2,'depth':12,'threads':1,'hash_mb':16,'method':'Actual python-chess play(); fresh engine process each call; native MultiPV default; independent new run, not appended to previous samples','results':[]}
    for case in cases:
        position=case['position']
        board=chess.Board(position[4:]) if position.startswith('fen ') else chess.Board()
        if ' moves ' in position:
            for move in position.split(' moves ')[1].split(): board.push_uci(move)
        assert board.is_valid() and not board.is_game_over()
        samples=[]
        for i in range(20):
            start=time.perf_counter()
            with chess.engine.SimpleEngine.popen_uci(r'C:\stockfish\stockfish.exe',timeout=10) as engine:
                doc['engine']=engine.id
                engine.configure({'Skill Level':10,'UCI_LimitStrength':False,'Threads':1,'Hash':16})
                search_start=time.perf_counter()
                result=engine.play(board,chess.engine.Limit(time=0.2,depth=12))
                search_ms=1000*(time.perf_counter()-search_start)
                assert result.move in board.legal_moves
            samples.append({'call':i+1,'move':result.move.uci(),'san':board.san(result.move),'search_ms':search_ms,'total_ms':1000*(time.perf_counter()-start)})
        counts=Counter(s['move'] for s in samples)
        row={'name':case['name'],'fen':board.fen(),'samples':samples,'unique_counts':{str(n):len({s['move'] for s in samples[:n]}) for n in (5,10,15,20)},'moves':[{'move':move,'san':board.san(chess.Move.from_uci(move)),'count':count,'first_call':next(s['call'] for s in samples if s['move']==move)} for move,count in counts.items()],'total_ms':sum(s['total_ms'] for s in samples)}
        assert sum(m['count'] for m in row['moves'])==20
        doc['results'].append(row)
        OUT.write_text(json.dumps(doc,ensure_ascii=False,indent=2),encoding='utf-8')
        print(case['name'],row['unique_counts'],{m['san']:m['count'] for m in row['moves']},'seconds',round(row['total_ms']/1000,2),flush=True)
    assert len(doc['results'])==10 and sum(len(r['samples']) for r in doc['results'])==200
    print('COMPLETE 200 legal moves',flush=True)

if __name__=='__main__': main()
