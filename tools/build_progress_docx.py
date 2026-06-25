from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "ChessBot_Project_Progress_Bilingual.docx"

BLUE = RGBColor(46, 116, 181)
DARK_BLUE = RGBColor(31, 77, 120)
NAVY = RGBColor(11, 37, 69)
MUTED = RGBColor(90, 98, 110)
LIGHT_GRAY = "F2F4F7"
BLUE_GRAY = "E8EEF5"
CALLOUT = "F4F6F9"
WHITE = "FFFFFF"


def set_cell_shading(cell, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tc_pr.append(shd)
    shd.set(qn("w:fill"), fill)


def set_cell_margins(cell, top=80, start=120, bottom=80, end=120) -> None:
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    tc_mar = tc_pr.first_child_found_in("w:tcMar")
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for m, v in {"top": top, "start": start, "bottom": bottom, "end": end}.items():
        node = tc_mar.find(qn(f"w:{m}"))
        if node is None:
            node = OxmlElement(f"w:{m}")
            tc_mar.append(node)
        node.set(qn("w:w"), str(v))
        node.set(qn("w:type"), "dxa")


def set_table_geometry(table, widths: list[int], indent: int = 120) -> None:
    tbl = table._tbl
    tbl_pr = tbl.tblPr
    tbl_w = tbl_pr.find(qn("w:tblW"))
    if tbl_w is None:
        tbl_w = OxmlElement("w:tblW")
        tbl_pr.append(tbl_w)
    tbl_w.set(qn("w:w"), str(sum(widths)))
    tbl_w.set(qn("w:type"), "dxa")

    tbl_ind = tbl_pr.find(qn("w:tblInd"))
    if tbl_ind is None:
        tbl_ind = OxmlElement("w:tblInd")
        tbl_pr.append(tbl_ind)
    tbl_ind.set(qn("w:w"), str(indent))
    tbl_ind.set(qn("w:type"), "dxa")

    tbl_layout = tbl_pr.find(qn("w:tblLayout"))
    if tbl_layout is None:
        tbl_layout = OxmlElement("w:tblLayout")
        tbl_pr.append(tbl_layout)
    tbl_layout.set(qn("w:type"), "fixed")

    old_grid = tbl.find(qn("w:tblGrid"))
    if old_grid is not None:
        tbl.remove(old_grid)
    grid = OxmlElement("w:tblGrid")
    for width in widths:
        col = OxmlElement("w:gridCol")
        col.set(qn("w:w"), str(width))
        grid.append(col)
    tbl.insert(1, grid)

    for row in table.rows:
        for idx, cell in enumerate(row.cells):
            cell.width = Pt(widths[idx] / 20)
            tc_pr = cell._tc.get_or_add_tcPr()
            tc_w = tc_pr.find(qn("w:tcW"))
            if tc_w is None:
                tc_w = OxmlElement("w:tcW")
                tc_pr.append(tc_w)
            tc_w.set(qn("w:w"), str(widths[idx]))
            tc_w.set(qn("w:type"), "dxa")
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            set_cell_margins(cell)


def set_repeat_table_header(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    tbl_header = OxmlElement("w:tblHeader")
    tbl_header.set(qn("w:val"), "true")
    tr_pr.append(tbl_header)


def set_run(run, *, size=None, bold=None, color=None, italic=None) -> None:
    run.font.name = "Calibri"
    run._element.rPr.rFonts.set(qn("w:ascii"), "Calibri")
    run._element.rPr.rFonts.set(qn("w:hAnsi"), "Calibri")
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic
    if color is not None:
        run.font.color.rgb = color


def set_para(paragraph, *, before=0, after=6, line=1.10, align=None) -> None:
    pf = paragraph.paragraph_format
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    pf.line_spacing = line
    if align is not None:
        paragraph.alignment = align


def add_para(doc, text: str = "", *, style=None, size=11, bold=False, color=None, italic=False, before=0, after=6, line=1.10, align=None):
    p = doc.add_paragraph(style=style)
    set_para(p, before=before, after=after, line=line, align=align)
    if text:
        r = p.add_run(text)
        set_run(r, size=size, bold=bold, color=color, italic=italic)
    return p


def add_cn_en(doc, cn: str, en: str, *, after=8) -> None:
    p_cn = add_para(doc, cn, size=10.8, color=None, after=2, line=1.15)
    p_en = add_para(doc, en, size=10.2, color=MUTED, italic=True, after=after, line=1.12)
    p_cn.paragraph_format.keep_with_next = True
    p_en.paragraph_format.left_indent = Inches(0.12)


def add_heading(doc, text: str, level: int) -> None:
    style = f"Heading {level}"
    p = doc.add_paragraph(style=style)
    if level == 1:
        set_para(p, before=16, after=8, line=1.10)
    elif level == 2:
        set_para(p, before=12, after=6, line=1.10)
    else:
        set_para(p, before=8, after=4, line=1.10)
    p.paragraph_format.keep_with_next = True
    if p.runs:
        set_run(p.runs[0], bold=True)
    return p


def add_callout(doc, title: str, cn: str, en: str) -> None:
    table = doc.add_table(rows=1, cols=1)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_geometry(table, [9360])
    cell = table.cell(0, 0)
    set_cell_shading(cell, CALLOUT)
    p = cell.paragraphs[0]
    set_para(p, before=0, after=4, line=1.10)
    r = p.add_run(title)
    set_run(r, size=11.5, bold=True, color=NAVY)
    p2 = cell.add_paragraph()
    set_para(p2, before=0, after=3, line=1.12)
    set_run(p2.add_run(cn), size=10.5)
    p3 = cell.add_paragraph()
    set_para(p3, before=0, after=0, line=1.10)
    set_run(p3.add_run(en), size=10, color=MUTED, italic=True)


def add_status_table(doc) -> None:
    table = doc.add_table(rows=1, cols=4)
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    headers = ["Version", "Status", "CN Summary", "EN Summary"]
    for idx, text in enumerate(headers):
        cell = table.cell(0, idx)
        set_cell_shading(cell, LIGHT_GRAY)
        p = cell.paragraphs[0]
        set_para(p, after=0)
        set_run(p.add_run(text), size=9.5, bold=True, color=NAVY)
    set_repeat_table_header(table.rows[0])

    rows = [
        (
            "1.0",
            "Complete",
            "当前可运行 MVP：Stockfish 生成候选步，规则型风格模块根据 PGN 基础统计重排候选步。",
            "Runnable MVP: Stockfish generates candidates; rule-based style scoring reranks them from PGN statistics.",
        ),
        (
            "1.1",
            "Planned",
            "扩展风格维度，引入统一特征 schema 和 CandidateFeatureAnalyzer，暂不接入 AI。",
            "Expand rule-based style dimensions with a shared feature schema and CandidateFeatureAnalyzer; no AI yet.",
        ),
        (
            "1.2",
            "Planned",
            "加入 AI 作为赛前风格分析器，生成 Style Profile v2；AI 不直接下棋。",
            "Add AI as a pre-game style analyst that produces Style Profile v2; AI does not play moves directly.",
        ),
    ]
    for row in rows:
        cells = table.add_row().cells
        for idx, text in enumerate(row):
            p = cells[idx].paragraphs[0]
            set_para(p, after=0, line=1.12)
            set_run(p.add_run(text), size=9.2 if idx >= 2 else 9.5, bold=(idx == 0))
    set_table_geometry(table, [900, 1050, 3705, 3705])


def add_feature_table(doc) -> None:
    table = doc.add_table(rows=1, cols=3)
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    headers = ["Feature", "中文说明", "English Description"]
    for idx, text in enumerate(headers):
        cell = table.cell(0, idx)
        set_cell_shading(cell, BLUE_GRAY)
        p = cell.paragraphs[0]
        set_para(p, after=0)
        set_run(p.add_run(text), size=9.5, bold=True, color=NAVY)
    set_repeat_table_header(table.rows[0])

    rows = [
        ("capture_when_available", "有吃子机会时是否倾向吃子。", "Preference to capture when a legal capture exists."),
        ("queen_trade", "是否倾向直接或间接进入换后。", "Preference to enter direct or indirect queen trades."),
        ("simplification", "是否倾向兑子、减少总子力。", "Preference to simplify by reducing material."),
        ("complexity", "是否倾向保留张力、战术接触和多选择局面。", "Preference for tension, tactical contact, and many viable choices."),
        ("king_attack", "是否倾向制造将军、威胁或敌王附近压力。", "Preference for checks, threats, and pressure near the enemy king."),
        ("piece_activity", "是否倾向提升子力活跃度、机动性和攻击影响。", "Preference for active squares, mobility, and attacking influence."),
        ("material_risk", "是否能接受短期物质损失换取补偿。", "Tolerance for temporary material loss when compensation exists."),
        ("center_control", "是否倾向占据或攻击中心。", "Preference to occupy or attack central squares."),
        ("center_pawn_expansion", "是否倾向推进中心兵。", "Preference to push central pawns."),
        ("kingside_activity", "是否倾向在王翼活动子力或推进兵。", "Preference to move pieces or pawns toward the kingside."),
        ("queenside_activity", "是否倾向在后翼活动子力或推进兵。", "Preference to move pieces or pawns toward the queenside."),
        ("endgame_transition", "是否倾向进入低子力或残局型局面。", "Preference to enter lower-material or endgame-like positions."),
        ("pawn_structure_change", "是否愿意接受孤兵、叠兵、通路兵等结构变化。", "Preference or tolerance for structural pawn changes."),
        ("checking_move", "是否倾向选择带将军的强迫步。", "Preference for forcing checks."),
        ("threat_creation", "是否倾向制造直接威胁。", "Preference to create immediate threats."),
        ("pv_trade_trend", "候选步后的 Stockfish PV 是否导向兑子。", "Whether the Stockfish PV after the candidate leads to trades."),
        ("pv_queen_trade_trend", "候选步后的 Stockfish PV 是否导向换后。", "Whether the Stockfish PV after the candidate leads to queen trades."),
    ]
    for row in rows:
        cells = table.add_row().cells
        for idx, text in enumerate(row):
            p = cells[idx].paragraphs[0]
            set_para(p, after=0, line=1.10)
            set_run(p.add_run(text), size=8.8 if idx == 0 else 9.2, bold=(idx == 0), color=NAVY if idx == 0 else None)
    set_table_geometry(table, [2250, 3300, 3810])


def add_flow_table(doc, title: str, rows: list[tuple[str, str]]) -> None:
    add_heading(doc, title, 3)
    table = doc.add_table(rows=1, cols=2)
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for idx, header in enumerate(["Step / 步骤", "Responsibility / 职责"]):
        cell = table.cell(0, idx)
        set_cell_shading(cell, LIGHT_GRAY)
        p = cell.paragraphs[0]
        set_para(p, after=0)
        set_run(p.add_run(header), size=9.5, bold=True, color=NAVY)
    set_repeat_table_header(table.rows[0])
    for step, responsibility in rows:
        cells = table.add_row().cells
        p0 = cells[0].paragraphs[0]
        p1 = cells[1].paragraphs[0]
        set_para(p0, after=0, line=1.10)
        set_para(p1, after=0, line=1.10)
        set_run(p0.add_run(step), size=9.2, bold=True, color=NAVY)
        set_run(p1.add_run(responsibility), size=9.2)
    set_table_geometry(table, [2700, 6660])


def configure_styles(doc: Document) -> None:
    section = doc.sections[0]
    section.page_width = Inches(8.5)
    section.page_height = Inches(11)
    section.top_margin = Inches(1)
    section.bottom_margin = Inches(1)
    section.left_margin = Inches(1)
    section.right_margin = Inches(1)
    section.header_distance = Inches(0.492)
    section.footer_distance = Inches(0.492)

    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
    normal.font.size = Pt(11)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.10

    for style_name, size, color, before, after in [
        ("Heading 1", 16, BLUE, 16, 8),
        ("Heading 2", 13, BLUE, 12, 6),
        ("Heading 3", 12, DARK_BLUE, 8, 4),
    ]:
        style = doc.styles[style_name]
        style.font.name = "Calibri"
        style._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = color
        style.paragraph_format.space_before = Pt(before)
        style.paragraph_format.space_after = Pt(after)
        style.paragraph_format.line_spacing = 1.10


def add_header_footer(doc: Document) -> None:
    section = doc.sections[0]
    header = section.header
    p = header.paragraphs[0]
    set_para(p, after=0, line=1.0)
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    set_run(p.add_run("ChessBot Project Progress / 项目进度文档"), size=9, color=MUTED)

    footer = section.footer
    p = footer.paragraphs[0]
    set_para(p, after=0, line=1.0)
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    set_run(p.add_run("Generated 2026-06-13"), size=9, color=MUTED)


def build() -> None:
    doc = Document()
    configure_styles(doc)
    add_header_footer(doc)

    # First-page memo masthead.
    add_para(doc, "PROJECT PROGRESS BRIEF", size=10.5, bold=True, color=MUTED, after=4)
    title = add_para(doc, "ChessBot Project Progress", size=24, bold=True, color=NAVY, after=2)
    title.paragraph_format.keep_with_next = True
    add_para(doc, "项目进度与版本路线图", size=15, bold=False, color=DARK_BLUE, after=12)
    meta = [
        ("Version", "1.0 complete; 1.1 and 1.2 planned"),
        ("Last updated", "2026-06-13"),
        ("Source", "PROJECT_PROGRESS.md"),
        ("Purpose", "Human-readable bilingual progress document for future development planning"),
    ]
    for label, value in meta:
        p = add_para(doc, after=2)
        set_run(p.add_run(f"{label}: "), size=10.5, bold=True, color=NAVY)
        set_run(p.add_run(value), size=10.5)

    add_callout(
        doc,
        "Executive Summary / 摘要",
        "Version 1.0 已完成并可本地运行。下一步建议先做 Version 1.1，扩展规则型风格维度；随后在 Version 1.2 中加入 AI，作为赛前风格画像分析器。",
        "Version 1.0 is complete and locally runnable. The recommended next step is Version 1.1, expanding the rule-based style feature system, followed by Version 1.2, where AI acts as a pre-game style profile analyst.",
    )

    add_heading(doc, "1. Version Roadmap / 版本路线图", 1)
    add_status_table(doc)

    add_heading(doc, "2. Version 1.0 - MVP / 规则型风格 BOT", 1)
    add_cn_en(
        doc,
        "状态：已完成。Version 1.0 证明了核心链路可行：用户粘贴 PGN 来源棋局后，可以在网页棋盘上与 BOT 对弈；BOT 先由 Stockfish 生成候选步，再由规则型风格模块根据 PGN 基础统计进行重排。",
        "Status: complete. Version 1.0 proves the core loop: a user can paste PGN source games, play on the web board, and the bot selects from Stockfish candidates reranked by a small rule-based style bias.",
    )
    add_cn_en(
        doc,
        "当前四个风格维度是：开局首着偏好、有吃子机会时的吃子倾向、换后倾向、易位倾向。这些维度可解释、成本低、容易测试，但在大量中盘局面中区分度有限。",
        "The current four style dimensions are opening first-move preference, capture tendency when a capture exists, queen trade tendency, and castling tendency. They are explainable, cheap, and testable, but have limited differentiation in many middlegame positions.",
    )
    add_cn_en(
        doc,
        "已知非阻塞问题：嵌入式 HTML 页面中部分中文文案存在编码乱码。它不影响 MVP 核心功能，但在更广泛试用前应修复。",
        "Known non-blocking issue: some Chinese text in the embedded HTML page appears garbled because of encoding. It does not block MVP behavior, but should be fixed before broader user testing.",
    )
    add_flow_table(
        doc,
        "Current 1.0 Flow / 当前 1.0 流程",
        [
            ("Current FEN / 当前局面", "python-chess builds and validates the board state / 解析并验证棋盘状态"),
            ("Stockfish MultiPV", "Generates 5-10 candidate moves / 生成 5-10 个候选步"),
            ("Style Selector", "Reranks candidates by engine, style, and random scores / 根据引擎分、风格分、随机分重排"),
            ("Bot move", "Highest final score is selected / 选择最终分最高的步骤"),
        ],
    )

    add_heading(doc, "3. Version 1.1 - Expanded Rule-Based Features / 扩展规则型风格维度", 1)
    add_cn_en(
        doc,
        "状态：计划中。Version 1.1 的目标是不接入 AI，先把风格评分系统本身做扎实。它会引入统一的 Feature Schema，让 PGN 来源棋手画像和候选步特征使用同一套坐标系。",
        "Status: planned. Version 1.1 should not add AI. Its goal is to make the style scoring system stronger first, using a shared Feature Schema for both the PGN source profile and candidate-move features.",
    )
    add_cn_en(
        doc,
        "核心新增模块是 CandidateFeatureAnalyzer。它不负责选择最佳步骤，只负责测量每个 Stockfish 候选步体现出的风格特征，例如复杂度、兑子趋势、王翼攻击、子力活跃度和物质风险。",
        "The core new module is CandidateFeatureAnalyzer. It does not choose the best move; it measures what style features each Stockfish candidate expresses, such as complexity, simplification, king attack, piece activity, and material risk.",
    )
    add_feature_table(doc)
    add_flow_table(
        doc,
        "Planned 1.1 Flow / 计划中的 1.1 流程",
        [
            ("PGN profile / PGN 画像", "Rule analyzer creates richer source-player preferences / 规则模块生成更丰富的来源棋手偏好"),
            ("Candidate features / 候选步特征", "CandidateFeatureAnalyzer computes the same feature schema for each move / 对每个候选步计算同一套特征"),
            ("StyleScorer", "Compares profile values with candidate values / 比较来源偏好与候选步表现"),
            ("Final selector", "Balances Stockfish strength, style match, and randomness / 平衡棋力、风格匹配和随机性"),
        ],
    )

    add_heading(doc, "4. Version 1.2 - AI-Assisted Style Profile v2 / AI 辅助风格画像", 1)
    add_cn_en(
        doc,
        "状态：计划中。Version 1.2 会加入 AI，但 AI 的第一职责不是下棋，而是在对局开始前读取 PGN 和规则统计，生成 Style Profile v2。",
        "Status: planned. Version 1.2 adds AI, but AI's first responsibility is not to play moves. It reads PGN and rule-based statistics before the game and produces Style Profile v2.",
    )
    add_cn_en(
        doc,
        "Style Profile v2 应输出结构化 JSON，包括风格摘要、feature_preferences、feature_weights、典型计划和避免倾向。它必须继续使用 Version 1.1 定义的同一套 Feature Schema。",
        "Style Profile v2 should be structured JSON containing a style summary, feature_preferences, feature_weights, preferred plans, and avoidances. It must continue using the same Feature Schema defined in Version 1.1.",
    )
    add_flow_table(
        doc,
        "Planned 1.2 Flow / 计划中的 1.2 流程",
        [
            ("PGN + rule profile", "Input to AI before the game / 赛前输入给 AI"),
            ("AI style analysis", "Produces Style Profile v2 / 生成 Style Profile v2"),
            ("In-game scoring", "Still uses Stockfish and CandidateFeatureAnalyzer / 对局中仍使用 Stockfish 和候选步特征分析"),
            ("No direct AI moves", "AI does not replace Stockfish as move source / AI 不替代 Stockfish 生成走法"),
        ],
    )

    add_heading(doc, "5. Development Principles / 开发原则", 1)
    principles = [
        (
            "Stockfish remains the source of legal and tactically sound candidate moves.",
            "Stockfish 继续负责提供合法且战术上可靠的候选步。",
        ),
        (
            "AI should enrich style interpretation before it is allowed to rerank moves in real time.",
            "AI 应先用于增强风格理解，再考虑实时重排候选步。",
        ),
        (
            "Rule features should stay deterministic, explainable, and testable.",
            "规则型特征应保持确定性、可解释、可测试。",
        ),
        (
            "Version changes should be measurable so 1.1 and 1.2 can be compared on the same PGN and positions.",
            "版本变化应可衡量，方便用同一 PGN 和局面比较 1.1 与 1.2。",
        ),
    ]
    for en, cn in principles:
        add_cn_en(doc, cn, en, after=5)

    add_heading(doc, "6. Later Version Ideas / 后续版本设想", 1)
    add_cn_en(
        doc,
        "可能的 Version 1.3：加入可选 AI candidate reranker，让 AI 在实时对局中评审 Stockfish 候选步并提供语义风格分。该模式应仅在可接受延迟和 API 成本时启用。",
        "Possible Version 1.3: add an optional AI candidate reranker that reviews Stockfish candidates during play and adds semantic style scores. This mode should only be enabled when latency and API cost are acceptable.",
    )
    add_cn_en(
        doc,
        "可能的 Version 2.0：保存多个风格画像、支持多个命名 PGN 来源、本地或用户级 profile 持久化、风格相似度评估套件，以及更完整的前端画像管理和走法解释。",
        "Possible Version 2.0: saved style profiles, multiple named PGN sources, local or user-level profile persistence, a style-similarity evaluation suite, and richer front-end profile management and move explanations.",
    )

    add_heading(doc, "7. Next Decision / 下一步决策", 1)
    add_callout(
        doc,
        "Recommended Next Step / 建议下一步",
        "优先启动 Version 1.1：先定义 Feature Schema，再实现 CandidateFeatureAnalyzer 和新的加权 StyleScorer。AI 接入应放到 Version 1.2，避免一次性引入过多不确定性。",
        "Start with Version 1.1: define the Feature Schema, then implement CandidateFeatureAnalyzer and the weighted StyleScorer. AI integration should remain in Version 1.2 to avoid adding too much uncertainty at once.",
    )

    doc.save(OUTPUT)
    print(OUTPUT)


if __name__ == "__main__":
    build()
