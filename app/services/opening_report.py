"""Local, snapshot-based training analysis. No language model is involved."""
import math
from pathlib import Path

import chess
import chess.engine

from app.services.stockfish_engine import StockfishUnavailableError

VALUES = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9}
LIMIT = chess.engine.Limit(nodes=50000, depth=18, time=0.4)


def move_quality(best: chess.engine.Score, actual: chess.engine.Score) -> tuple[float, int | None]:
    """Training score v2: equal pawn losses cost equally in winning/losing positions."""
    best_cp, actual_cp = best.score(), actual.score()
    if best_cp is not None and actual_cp is not None:
        loss = max(0, best_cp - actual_cp)
        return 100 * math.exp(-loss / 100), loss
    best_value = best.score(mate_score=100000)
    actual_value = actual.score(mate_score=100000)
    if actual.is_mate() and actual_value < 0:
        # A non-mating loss may already be severe, but allowing a new forced mate is zero.
        if not (best.is_mate() and best_value < 0):
            return 0, None
    if best.is_mate() and best_value > 0 and not (actual.is_mate() and actual_value > 0):
        return 40, None  # Missed forced win; ordinary evaluation is not convertible to mate CP.
    return 100, None  # Kept own mate, improved evaluation, or mate was already unavoidable.


def aggregate_quality(qualities: list[float]) -> tuple[int | None, float | None, float | None]:
    if not qualities:
        return None, None, None
    mean, worst = sum(qualities) / len(qualities), min(qualities)
    return round(0.8 * mean + 0.2 * worst), round(mean, 1), round(worst, 1)


def score_details(score: chess.engine.Score) -> dict:
    cp, mate = score.score(), score.mate()
    if mate is not None:
        label = f"引擎发现{'你方' if score.score(mate_score=100000) > 0 else '对方'}将杀，距离约 {abs(mate)} 步"
        label_en = f"The engine finds forced mate for {'you' if score.score(mate_score=100000) > 0 else 'your opponent'}, in approximately {abs(mate)} moves."
    else:
        label = "接近均势" if abs(cp) < 50 else ("你方" if cp > 0 else "对方") + ("稍好" if abs(cp) < 150 else "明显占优")
        label += f"（你方视角 {cp / 100:+.2f}）"
        label_en = "Approximately equal" if abs(cp) < 50 else (
            ("You are" if cp > 0 else "Your opponent is") + (" slightly better" if abs(cp) < 150 else " clearly better"))
        label_en += f" (your perspective: {cp / 100:+.2f})."
    return {"cp": cp, "mate": mate, "text": label, "text_en": label_en}


def san_line(board: chess.Board, pv: list[chess.Move], length: int = 5) -> str:
    copy = board.copy()
    parts = []
    for move in pv[:length]:
        if move not in copy.legal_moves:
            break
        prefix = f"{copy.fullmove_number}." if copy.turn else f"{copy.fullmove_number}..."
        parts.append(prefix + copy.san(move))
        copy.push(move)
    return " ".join(parts)


def observations(board: chess.Board, player: chess.Color) -> tuple[list[dict], list[str]]:
    own = sum(len(board.pieces(piece, player)) * value for piece, value in VALUES.items())
    other = sum(len(board.pieces(piece, not player)) * value for piece, value in VALUES.items())
    attacked = [chess.square_name(sq) for sq in board.piece_map()
                if board.color_at(sq) == player and board.piece_type_at(sq) != chess.KING
                and board.is_attacked_by(not player, sq)]
    history = board.root()
    rank = 0 if player else 7
    original = {chess.square(file, rank): [chess.square(file, rank), 0] for file in (1, 2, 5, 6)}
    castled, repeats, queen_early = False, 0, 0
    for move in board.move_stack:
        moving = history.turn == player
        if moving:
            unfinished = any(pos is not None and count == 0 for pos, count in original.values())
            castled |= history.is_castling(move)
            if history.piece_type_at(move.from_square) == chess.QUEEN and unfinished:
                queen_early += 1
            for record in original.values():
                if record[0] == move.from_square:
                    if unfinished and record[1] > 0:
                        repeats += 1
                    record[0], record[1] = move.to_square, record[1] + 1
                    break
        else:
            for record in original.values():
                if record[0] == move.to_square:
                    record[0] = None
        history.push(move)
    undeveloped = [chess.square_name(pos) for pos, count in original.values() if pos is not None and count == 0]
    developed = sum(count > 0 for _, count in original.values())
    king = board.king(player)
    ring = list(chess.SquareSet(chess.BB_KING_ATTACKS[king])) if king is not None else []
    pressure = sum(board.is_attacked_by(not player, sq) for sq in ring)
    center = (chess.D4, chess.E4, chess.D5, chess.E5)
    control = lambda color: sum(board.is_attacked_by(color, sq) for sq in center)
    pawns = list(board.pieces(chess.PAWN, player))
    files = [chess.square_file(sq) for sq in pawns]
    isolated = [chess.square_name(sq) for sq in pawns
                if chess.square_file(sq) - 1 not in files and chess.square_file(sq) + 1 not in files]
    doubled = [chess.FILE_NAMES[file] for file in sorted(set(files)) if files.count(file) > 1]
    rows = [
        {"title": "子力与物质", "text": f"你方物质 {own}，对方 {other}，差值 {own - other:+}（兵=1，马/象=3，车=5，后=9）。受到攻击的子：{'、'.join(attacked) or '无'}；受攻击不等于可以被免费吃掉。"},
        {"title": "子力发展与活跃度", "text": f"原始四个轻子中，曾出动 {developed} 个；仍在原位未出动：{'、'.join(undeveloped) or '无'}。发展未完成前重复移动轻子 {repeats} 次、走后 {queen_early} 次；这些行为不直接扣分，也未必是错误。"},
        {"title": "王的安全", "text": f"{'已完成过易位' if castled else '尚未易位'}；{'仍有易位权' if board.has_castling_rights(player) else '无易位权'}。王周围 {pressure} 个格子受对方攻击，这只是压力观察，不代表必然有战术威胁。"},
        {"title": "中心与兵形", "text": f"中心四格受控数量：你方 {control(player)}，对方 {control(not player)}。孤兵：{'、'.join(isolated) or '无'}；叠兵所在列：{'、'.join(doubled) or '无'}。这些结构需结合局面判断，不直接扣分。"},
    ]
    english = [
        ("Pieces and material", f"Your material: {own}; opponent: {other}; difference: {own - other:+} (pawn=1, knight/bishop=3, rook=5, queen=9). Attacked pieces: {', '.join(attacked) or 'none'}. Being attacked does not mean a piece can be taken for free."),
        ("Development and activity", f"Of your four original minor pieces, {developed} have moved. Still on their starting squares without having moved: {', '.join(undeveloped) or 'none'}. Before development was complete, minor pieces moved again {repeats} times and the queen moved {queen_early} times. These actions are not automatically mistakes and do not directly reduce the score."),
        ("King safety", f"{'You have castled' if castled else 'You have not castled'}; castling rights {'remain' if board.has_castling_rights(player) else 'are lost'}. Your opponent attacks {pressure} squares next to your king. This measures pressure and does not establish a tactical threat."),
        ("Center and pawn structure", f"Central squares controlled: you {control(player)}, opponent {control(not player)}. Isolated pawns: {', '.join(isolated) or 'none'}; files with doubled pawns: {', '.join(doubled) or 'none'}. These structures require context and do not directly reduce the score."),
    ]
    for row, (title_en, text_en) in zip(rows, english):
        row.update(title_en=title_en, text_en=text_en)
    return rows, undeveloped


def generate_report(board: chess.Board, preset_plies: int, player: chess.Color, path: Path | None) -> dict:
    if not path or not path.exists():
        raise StockfishUnavailableError("Stockfish 不可用，无法生成报告。")
    start = board.root()
    for move in board.move_stack[:preset_plies]:
        start.push(move)
    records = []
    warnings = []
    warnings_en = []
    try:
        with chess.engine.SimpleEngine.popen_uci(str(path)) as engine:
            engine.configure({"Threads": 1, "Hash": 32, "Skill Level": 20, "UCI_LimitStrength": False})

            def analyse(position, root_move=None):
                outcome = position.outcome(claim_draw=False)
                if outcome is not None or position.is_repetition(3):
                    value = chess.engine.Cp(0) if outcome is None or outcome.winner is None else (
                        chess.engine.Mate(0) if outcome.winner != player else -chess.engine.Mate(0))
                    return value, []
                kwargs = {"root_moves": [root_move]} if root_move else {}
                info = engine.analyse(position, LIMIT, **kwargs)
                if info.get("score") is None:
                    raise StockfishUnavailableError("引擎未返回评价，报告未完成，请重试。")
                return info["score"].pov(player), info.get("pv", [])

            starting_score, _ = analyse(start)
            position = board.root()
            for ply, move in enumerate(board.move_stack):
                if ply >= preset_plies and position.turn == player:
                    best, pv = analyse(position)
                    if not pv:
                        raise ValueError("终局后仍存在走子，无法评分。")
                    actual, _ = (best, pv) if move == pv[0] else analyse(position, move)
                    quality, cp_loss = move_quality(best, actual)
                    lost_mate = actual.is_mate() and actual.score(mate_score=100000) < 0 and not (best.is_mate() and best.score(mate_score=100000) < 0)
                    missed_mate = best.is_mate() and best.score(mate_score=100000) > 0 and not (actual.is_mate() and actual.score(mate_score=100000) > 0)
                    significant = (cp_loss is not None and cp_loss >= 100) or lost_mate or missed_mate
                    reason = "这一步允许对手进入引擎发现的强制将杀路线。" if lost_mate else (
                        "未保持引擎找到的将杀路线；不代表一定失去优势。" if missed_mate else
                        f"相对最佳走法损失约 {(cp_loss or 0) / 100:.2f} 兵的局面评价；不等于实际丢失这些棋子。")
                    reason_en = "This move allows an engine-detected forced mate for your opponent." if lost_mate else (
                        "This move does not retain the engine's forced mating line; you may still have an advantage." if missed_mate else
                        f"This move loses approximately {(cp_loss or 0) / 100:.2f} pawns of evaluation relative to the best move; this is not necessarily material actually lost.")
                    records.append({"ply": ply + 1, "move_number": position.fullmove_number,
                        "san": position.san(move), "best_san": position.san(pv[0]),
                        "variation": san_line(position, pv), "quality": round(quality, 1),
                        "cp_loss": cp_loss, "best_evaluation": score_details(best),
                        "actual_evaluation": score_details(actual),
                        "significant": significant, "reason": reason, "reason_en": reason_en})
                position.push(move)
            current_score, current_pv = analyse(board)
    except (OSError, chess.engine.EngineError, TimeoutError) as exc:
        raise StockfishUnavailableError(f"Stockfish 分析失败：{exc}") from exc
    rows, undeveloped = observations(board, player)
    count = len(records)
    if count < 5:
        warnings.append("实际评分不足 5 步，样本较少，请勿据此判断开局能力。")
        warnings_en.append("Fewer than five player moves were scored. This sample is too small to judge opening ability.")
    if board.fullmove_number > 12:
        warnings.append("分析范围已超过第 12 回合，包含开局后的续弈；本版不会自动判定开局结束。")
        warnings_en.append("The analysis extends beyond move 12 and includes later play. This version does not automatically identify the end of the opening.")
    warnings.append("分数衡量本次决策表现，不是棋力等级。固定预算引擎分析可能有误差，复杂局面可重试复核。")
    warnings_en.append("The score measures decisions in this session, not playing strength. Fixed-budget engine analysis can be imperfect; complex positions may need further review.")
    mistakes = sorted((r for r in records if r["significant"]), key=lambda r: (r["quality"], -(r["cp_loss"] or 0)))
    finished = board.is_game_over() or board.is_repetition(3)
    hints = []
    hints_en = []
    if finished:
        hints.append("棋局已结束，建议回看报告中的关键步骤。")
        hints_en.append("The game is over. Review the key moves in this report.")
    elif board.turn == player and board.is_check():
        hints.append("你方正在被将军，先检查挡将、吃掉将军子或移动王的合法应对。")
        hints_en.append("You are in check. First examine legal ways to block, capture the checking piece, or move your king.")
    elif board.turn == player and current_pv:
        best = current_pv[0]
        if board.is_castling(best):
            hints.append("引擎认可易位方案，可以先考虑把王安置好。")
            hints_en.append("The engine supports castling. Consider securing your king.")
        elif chess.square_name(best.from_square) in undeveloped:
            hints.append("引擎认可发展尚未出动轻子的方案，可以先检查这类走法。")
            hints_en.append("The engine supports developing an unmoved minor piece. Examine such moves first.")
    if mistakes and len(hints) < 2:
        hints.append(f"先回看第 {mistakes[0]['move_number']} 回合的 {mistakes[0]['san']}，比较替代走法后的变化。")
        hints_en.append(f"Review {mistakes[0]['san']} on move {mistakes[0]['move_number']} first, and compare the suggested alternative line.")
    if not hints:
        hints.append("落子前先检查对手的将军、吃子和你的无保护棋子；本次未识别到适合自动解释的具体计划。")
        hints_en.append("Before moving, check your opponent's checks and captures, and your undefended pieces. No specific plan suitable for automatic explanation was identified.")
    cp_values = [r["cp_loss"] for r in records if r["cp_loss"] is not None]
    score, mean_score, worst_score = aggregate_quality([r["quality"] for r in records])
    return {"score": score, "score_version": "training-v2", "mean_move_score": mean_score,
        "worst_move_score": worst_score,
        "evaluated_moves": count, "preset_plies": preset_plies, "total_plies": len(board.move_stack),
        "player_side": "white" if player else "black", "fen": board.fen(),
        "start_evaluation": score_details(starting_score), "current_evaluation": score_details(current_score),
        "average_cp_loss": round(sum(cp_values) / len(cp_values)) if cp_values else None,
        "mistake_count": len(mistakes), "mistakes": mistakes[:3], "moves": records,
        "observations": rows, "hints": hints[:2], "hints_en": hints_en[:2],
        "warnings": warnings, "warnings_en": warnings_en,
        "method_en": "Training score v2 (custom and not yet calibrated): ordinary move score = 100 * exp(-pawn loss), where pawn loss = max(0, best-move evaluation - actual-move evaluation) / 100. The same loss costs the same in better or worse positions. Total = 80% mean move score + 20% worst move score, rounded. Allowing avoidable forced mate scores 0; missing your own forced mate without allowing an opponent's forced mate scores 40. Retaining your own mate, or being mated when mate was already unavoidable, incurs no extra deduction for changes in mate distance. Mate cases are excluded from average ordinary evaluation loss. Significant mistakes mean losing at least one pawn of evaluation, missing your own mate, or allowing forced mate. At most three are shown, ordered by lowest move score. Local Stockfish runs at full strength with one thread; each search stops at 50,000 nodes, depth 18, or 0.4 seconds, whichever comes first. This score is not accuracy, a win probability, or a rating.",
        "method": "训练评分 v2（自定义、尚未校准）：普通评价单步分=100×exp(-损失兵值)，损失兵值=max(0,最佳走法评价-实际走法评价)/100；同样损失在优势/劣势局面扣分相同。总分=平均单步分×80%+最差单步分×20%，四舍五入。允许原本可避免的强制将杀记0分；漏掉己方强制将杀但未允许对手强制将杀记40分；保持己方将杀或原本已无法避免被将杀，不因将杀距离变化额外扣分。将杀步骤不混入普通兵值平均损失。明显失误以损失至少1兵评价、漏掉己方将杀或允许对手强制将杀为标准，最多列出3步，按单步分由低到高排列。本地 Stockfish 满强度单线程，每次分析上限50000节点/深度18/0.4秒，先达到者为准。该分数不是准确率、胜率或棋力等级。"}
