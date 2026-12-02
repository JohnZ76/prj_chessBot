import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import json, time, itertools
from collections import Counter
import chess, chess.engine
from app.services.target_player_styles import list_target_player_styles
from app.api.engine import _to_style_profile_from_dict
from app.services.style_selector import _with_feature_profile
from app.services.candidate_feature_analyzer import CandidateFeatureAnalyzer
from app.services.style_scorer import StyleScorer
from app.services.stockfish_engine import CandidateMove

ROOT=Path(__file__).resolve().parents[1]
ENGINE=r'C:\stockfish\stockfish.exe'
OUT=ROOT/'reports/play10_sampling_round1.json'

def profile_distance(a,b):
    return sum((a.by_side[s].features[k].profile_value-b.by_side[s].features[k].profile_value)**2 for s in ('white','black') for k in a.by_side[s].features.keys() & b.by_side[s].features.keys())

def main():
    profiles={p.name:_to_style_profile_from_dict(p.combined_profile) for p in list_target_player_styles(ROOT/'target_player_styles')}
    pair=max(itertools.combinations(sorted(profiles),2),key=lambda ab:profile_distance(profiles[ab[0]],profiles[ab[1]]))
    print('Profiles selected before sampling by maximum preference distance:', pair, flush=True)
    cases=json.loads((ROOT/'reports/skill_level_10_vs_20_10_positions.json').read_text(encoding='utf-8-sig'))['results']
    doc={'engine':None,'skill_level':10,'samples_per_position':10,'search':{'time_seconds':0.2,'depth':12,'threads':1,'hash_mb':16,'multipv':'native play default 1; Stockfish internally uses at least 4 for skill'},'profiles':pair,'profile_selection':'maximum summed squared preference distance across both sides, selected before sampling; not proof of recognizably different human styles','method':'Actual python-chess play(), fresh engine process each call. Deduplicate moves; analyse each unique move at full strength with root_moves solely for candidate features; rank by existing StyleScorer only, no tactical filter, no engine score tie-break. Record all equal best style choices.','results':[]}
    for case in cases:
        position=case['position']
        if position.startswith('fen '): board=chess.Board(position[4:])
        else:
            board=chess.Board()
            if ' moves ' in position:
                for m in position.split(' moves ')[1].split(): board.push_uci(m)
        assert board.is_valid() and not board.is_game_over(), case['name']
        samples=[]
        for i in range(10):
            start=time.perf_counter()
            with chess.engine.SimpleEngine.popen_uci(ENGINE,timeout=10) as e:
                doc['engine']=e.id
                e.configure({'Skill Level':10,'UCI_LimitStrength':False,'Threads':1,'Hash':16})
                search_start=time.perf_counter()
                result=e.play(board,chess.engine.Limit(time=0.2,depth=12))
                search_ms=(time.perf_counter()-search_start)*1000
                assert result.move in board.legal_moves
            samples.append({'move':result.move.uci(),'san':board.san(result.move),'search_ms':search_ms,'total_ms':(time.perf_counter()-start)*1000})
        counts=Counter(s['move'] for s in samples)
        analysis_start=time.perf_counter()
        candidates=[]
        for uci in sorted(counts):
            move=chess.Move.from_uci(uci)
            with chess.engine.SimpleEngine.popen_uci(ENGINE,timeout=10) as e:
                e.configure({'Skill Level':20,'UCI_LimitStrength':False,'Threads':1,'Hash':16})
                info=e.analyse(board,chess.engine.Limit(time=0.2,depth=12),root_moves=[move])
            score=info['score'].pov(board.turn)
            c=CandidateMove(move,board.san(move),score.score(),score.mate(),tuple(info['pv']),len(candidates)+1)
            features=CandidateFeatureAnalyzer().analyze(board,c)
            side='white' if board.turn else 'black'
            scores={name:StyleScorer().score(_with_feature_profile(profiles[name].by_side[side]),features).to_dict() for name in pair}
            candidates.append({'move':uci,'san':c.san,'times_selected':counts[uci],'score_cp':c.score_cp,'mate_in':c.mate_in,'pv':[m.uci() for m in c.pv],'style_scores':scores})
        winners={}
        for name in pair:
            best=max(c['style_scores'][name]['style_score'] for c in candidates)
            winners[name]=[c['san'] for c in candidates if abs(c['style_scores'][name]['style_score']-best)<1e-12]
        row={'name':case['name'],'fen':board.fen(),'position':position,'samples':samples,'unique_count':len(counts),'sampling_total_ms':sum(s['total_ms'] for s in samples),'sampling_search_ms':sum(s['search_ms'] for s in samples),'analysis_and_style_ms':(time.perf_counter()-analysis_start)*1000,'candidates':candidates,'style_best_moves':winners,'different_best_sets':winners[pair[0]]!=winners[pair[1]],'disjoint_best_sets':not bool(set(winners[pair[0]]) & set(winners[pair[1]]))}
        doc['results'].append(row)
        OUT.write_text(json.dumps(doc,ensure_ascii=False,indent=2),encoding='utf-8')
        print(case['name'], 'unique=',len(counts), 'sampling_sec=',round(row['sampling_total_ms']/1000,2),'moves=',{board.san(chess.Move.from_uci(k)):v for k,v in counts.items()},'style=',winners,flush=True)
    assert len(doc['results'])==10 and sum(len(r['samples']) for r in doc['results'])==100
    print('COMPLETE',OUT,flush=True)
if __name__=='__main__': main()
