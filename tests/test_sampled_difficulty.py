from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import chess
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.stockfish_engine import CandidateMove, StockfishEngine, StockfishUnavailableError
from app.services.style_analyzer import StyleProfile, SideStyleProfile, OpeningProfile, CastlingProfile, MoveTendencyProfile
from app.services.style_selector import StyleWeights, score_style_moves


def candidate(uci, score=0, mate=None, rank=1, board=None):
    board = board or chess.Board()
    move = chess.Move.from_uci(uci)
    return CandidateMove(move, board.san(move), score, mate, (move,), rank)


@pytest.mark.parametrize('sequence,expected_calls,expected_moves', [
    (['e2e4'] * 10, 5, ['e2e4']),
    (['d2d4'] * 2 + ['e2e4'] * 8, 7, ['d2d4', 'e2e4']),
    (['e2e4', 'd2d4'] * 5, 10, ['e2e4', 'd2d4']),
    (['e2e4'] * 4 + ['d2d4'] + ['e2e4'] * 5, 10, ['e2e4', 'd2d4']),
    (['e2e4'] * 4 + ['d2d4'] * 4 + ['e2e4'] * 2, 10, ['e2e4', 'd2d4']),
])
def test_sampling_stops_only_after_five_consecutive_equal_moves(sequence, expected_calls, expected_moves):
    service = StockfishEngine(Path('unused'))
    board = chess.Board()
    fen = board.fen()
    with patch.object(service, 'best_move', side_effect=[SimpleNamespace(move=chess.Move.from_uci(m)) for m in sequence]) as play, patch.object(service, 'analyze_move', side_effect=lambda b, m, **kw: candidate(m.uci())) as analyse:
        result = service.sampled_candidates(board, time_limit=0.2, depth=12, skill_level=10)
    assert play.call_count == expected_calls
    assert [c.move.uci() for c in result] == expected_moves
    assert [c.rank for c in result] == list(range(1, len(result)+1))
    assert analyse.call_count == len(expected_moves)
    assert all(c.kwargs == {'time_limit':0.2,'depth':12,'skill_level':10} for c in play.call_args_list)
    assert all(c.kwargs['skill_level'] == 20 for c in analyse.call_args_list)
    assert board.fen() == fen


@pytest.mark.parametrize('uci', [None, 'e2e5'])
def test_sampling_rejects_missing_or_illegal_move_without_analysis_fallback(uci):
    service=StockfishEngine(Path('unused'))
    with patch.object(service, 'best_move', return_value=SimpleNamespace(move=chess.Move.from_uci(uci) if uci else None)), patch.object(service, 'analyze_move') as analyse:
        with pytest.raises(StockfishUnavailableError):
            service.sampled_candidates(chess.Board(), time_limit=0.2, depth=12, skill_level=10)
        analyse.assert_not_called()


def profile(first_moves):
    side=SideStyleProfile(10, OpeningProfile(first_moves=first_moves), CastlingProfile(), MoveTendencyProfile())
    return StyleProfile(10, 20, {'white':side, 'black':side})


@pytest.mark.parametrize('mate', [None, 2, -2])
def test_style_only_does_not_override_style_with_strength_randomness_or_mate_filter(mate):
    items=(candidate('d2d4', 1000, mate=mate), candidate('e2e4', -1000))
    result=score_style_moves(chess.Board(), items, profile({'e4':10}), weights=StyleWeights(1,0,1), random_seed=42, style_only=True)
    assert len(result)==2
    assert result[0].candidate.move.uci()=='e2e4'
    assert all(c.final_score == c.style_score and c.random_score == 0 for c in result)


def test_style_only_ties_keep_sampling_order_instead_of_stronger_move():
    result=score_style_moves(chess.Board(), (candidate('d2d4', -500),candidate('e2e4', 500)), profile({'e4':5,'d4':5}), style_only=True)
    assert result[0].candidate.move.uci()=='d2d4'


@pytest.mark.parametrize('level', [0,5,10,12,15,20,None])
def test_api_routes_limited_style_moves_to_sampling_only(level):
    items=(candidate('d2d4', 1000),candidate('e2e4', -1000,rank=2))
    request={'fen':'startpos','style_profile':profile({'e4':10}).to_dict(), 'engine_weight':1,'style_weight':0,'random_weight':0}
    if level is not None:
        request['skill_level']=level
    with patch.object(StockfishEngine,'sampled_candidates',return_value=items) as sampled, patch.object(StockfishEngine,'candidate_moves',return_value=items) as analysed:
        response=TestClient(app).post('/engine/style-move',json=request)
    assert response.status_code==200, response.text
    limited=level is not None and level <20
    assert sampled.call_count == int(limited)
    assert analysed.call_count == int(not limited)
    assert response.json()['selected_move']==('e2e4' if limited else 'd2d4')
    if limited:
        assert sampled.call_args.kwargs['skill_level']==level


def test_sampled_candidate_black_score_and_pv_are_preserved():
    board=chess.Board()
    board.push_uci('e2e4')
    service=StockfishEngine(Path('unused'))
    move=chess.Move.from_uci('c7c5')
    detail=candidate('c7c5', -25, board=board)
    with patch.object(service,'best_move',return_value=SimpleNamespace(move=move)), patch.object(service,'analyze_move',return_value=detail):
        result=service.sampled_candidates(board,time_limit=0.2,depth=12,skill_level=10)
    assert result==(detail,)


def test_sampling_engine_error_remains_api_error():
    with patch.object(StockfishEngine,'sampled_candidates',side_effect=StockfishUnavailableError('sample failed')):
        response=TestClient(app).post('/engine/style-move',json={'fen':'startpos','skill_level':10,'style_profile':profile({'e4':10}).to_dict()})
    assert response.status_code==503
