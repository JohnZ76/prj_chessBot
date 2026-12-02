from pathlib import Path
import sys,json,time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import chess,chess.pgn,chess.engine
PATH=Path('game_history/20261121/AidanBatyrbekov_white_20261121_164346.pgn')
def main():
    with PATH.open(encoding='utf-8-sig') as f: game=chess.pgn.read_game(f)
    assert not game.errors
    results=[]
    with chess.engine.SimpleEngine.popen_uci(r'C:\stockfish\stockfish.exe',timeout=15) as engine:
        engine.configure({'Skill Level':20,'UCI_LimitStrength':False,'Threads':1,'Hash':16})
        board=game.board()
        for move in game.mainline_moves():
            side=board.turn
            def analyse(roots=None):
                engine.configure({'Clear Hash':None})
                return engine.analyse(board,chess.engine.Limit(nodes=100000,depth=18,time=0.4),root_moves=roots)
            best=analyse()
            played=best if best['pv'][0]==move else analyse([move])
            a=best['score'].pov(side); b=played['score'].pov(side)
            row={'number':board.fullmove_number,'side':'white' if side else 'black','move':move.uci(),'san':board.san(move),'best_san':board.san(best['pv'][0]),'best_cp':a.score(),'best_mate':a.mate(),'played_cp':b.score(),'played_mate':b.mate(),'loss_cp':max(0,a.score()-b.score()) if a.score() is not None and b.score() is not None else None,'played_pv':[m.uci() for m in played['pv']],'fen_before':board.fen()}
            results.append(row)
            board.push(move)
    doc={'source':str(PATH),'headers':dict(game.headers),'analysis':'Stockfish 17.1 skill20 threads1 hash16; each search fresh hash, <=100000 nodes/depth18/0.4s; full search vs root-restricted actual move; approximate tactical evaluation, not skill-level identification','moves':results}
    Path('reports/latest_child_game_review.json').write_text(json.dumps(doc,ensure_ascii=False,indent=2),encoding='utf-8')
    for side in ('black','white'):
        rows=[r for r in results if r['side']==side]
        print(side,'moves',len(rows),'exact_best',sum(r['san']==r['best_san'] for r in rows),'loss50',sum(r['loss_cp'] is not None and r['loss_cp']>=50 for r in rows),flush=True)
        for r in rows:
            print(json.dumps({k:r[k] for k in ('number','san','best_san','best_cp','played_cp','loss_cp','best_mate','played_mate')}),flush=True)
if __name__=='__main__': main()
