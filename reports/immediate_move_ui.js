
    const START_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";
    const START_LEGAL_MOVES = [
      "a2a3","a2a4","b2b3","b2b4","c2c3","c2c4","d2d3","d2d4",
      "e2e3","e2e4","f2f3","f2f4","g2g3","g2g4","h2h3","h2h4",
      "b1a3","b1c3","g1f3","g1h3"
    ];
    const PIECES = {
      p: "♟", r: "♜", n: "♞", b: "♝", q: "♛", k: "♚",
      P: "♙", R: "♖", N: "♘", B: "♗", Q: "♕", K: "♔"
    };
    const FILES = ["a", "b", "c", "d", "e", "f", "g", "h"];

    const boardEl = document.querySelector("#board");
    const rankLabelsEl = document.querySelector("#rank-labels");
    const fileLabelsEl = document.querySelector("#file-labels");
    const statusEl = document.querySelector("#status");
    const turnEl = document.querySelector("#turn");
    const whiteClockEl = document.querySelector("#white-clock");
    const blackClockEl = document.querySelector("#black-clock");
    const playerMoveEl = document.querySelector("#player-move");
    const botMoveEl = document.querySelector("#bot-move");
    const fenEl = document.querySelector("#fen");
    const logEl = document.querySelector("#log");
    const botFeatureLogEl = document.querySelector("#bot-feature-log");
    const styleAnalysisResultEl = document.querySelector("#style-analysis-result");
    const pgnMoveListEl = document.querySelector("#pgn-move-list");
    const styleToolEl = document.querySelector("#style-tool");
    const manualStylePanelEl = document.querySelector("#manual-style-panel");
    const manualStyleJsonEl = document.querySelector("#manual-style-json");
    const playerSideEl = document.querySelector("#player-side");
    const timeControlMinutesEl = document.querySelector("#time-control-minutes");
    const incrementSecondsEl = document.querySelector("#increment-seconds");
    const engineWeightEl = document.querySelector("#engine-weight");
    const styleWeightEl = document.querySelector("#style-weight");
    const randomWeightEl = document.querySelector("#random-weight");
    const targetPlayerEl = document.querySelector("#target-player");
    const targetPlayerNoteEl = document.querySelector("#target-player-note");
    const promotionEl = document.querySelector("#promotion");
    const saveGameButton = document.querySelector("#save-game");

    let game = {
      fen: START_FEN,
      turn: "white",
      legalMoves: START_LEGAL_MOVES,
      isGameOver: false
    };
    let selected = null;
    let pendingPromotion = null;
    let isBusy = false;
    let pendingBotTurn = null;
    let isFlipped = false;
    let botFeatureMoveCount = 0;
    let moveHistory = [];
    let bestReplyHistory = [];
    let activeTargetPlayerProfile = null;
    let gameStarted = false;
    let gamePlayerSide = "white";
    let presetPgnText = "";
    let reportPaused = false;
    let reportResumeSide = null;
    let reportFen = null;
    let clockTimer = null;
    let clocks = createClockState();
    const openingPresetEl = document.querySelector("#opening-preset");
    const openingMovesEl = document.querySelector("#opening-moves");
    const openingPresetsNoteEl = document.querySelector("#opening-presets-note");
    let openingPresets = [];
    openingPresetEl.addEventListener("change", selectOpeningPreset);
    openingMovesEl.addEventListener("input", editOpeningMoves);
    document.querySelector("#preview-opening").addEventListener("click", previewOpening);

    async function previewOpening() {
      if (isBusy || gameStarted) return;
      isBusy = true;
      render();
      try {
        const body = await validateOpening();
        selected = null;
        pendingPromotion = null;
        promotionEl.classList.remove("open");
        isFlipped = playerSideEl.value === "black";
        if (document.querySelector("#opening-preview-mode").value === "step") {
          game = {fen: START_FEN, turn: "white", legalMoves: START_LEGAL_MOVES, isGameOver: false};
          render();
          statusEl.textContent = "正在播放指定开局…";
          for (let index = 0; index < body.frames.length; index++) {
            await new Promise(resolve => setTimeout(resolve, 2000));
            game = openingState(body.frames[index]);
            render();
            statusEl.textContent = `开局预览 ${index + 1}/${body.frames.length}：${body.moves[index].san}`;
          }
        }
        game = openingState(body);
        render();
        statusEl.textContent = body.status;
        logEl.textContent = "开局预览完成。点击新开局开始对弈。";
      } catch (error) {
        statusEl.textContent = "开局校验失败。";
        logEl.textContent = error.message;
      } finally { isBusy = false; render(); }
    }

    function selectOpeningPreset() {
      const preset = openingPresets.find(item => item.id === openingPresetEl.value);
      openingMovesEl.value = preset ? preset.moves : "";
    }

    function editOpeningMoves() {
      openingPresetEl.value = "";
    }

    async function loadOpeningPresets() {
      try {
        const response = await fetch("/engine/opening-presets", {cache: "no-store"});
        const body = await response.json();
        if (!response.ok) throw new Error(body.detail || "Loading openings failed");
        openingPresets = body.openings;
        for (const preset of openingPresets) {
          const option = document.createElement("option");
          option.value = preset.id;
          option.textContent = preset.name;
          openingPresetEl.appendChild(option);
        }
        openingPresetsNoteEl.classList.toggle("has-errors", body.warnings.length > 0);
        openingPresetsNoteEl.textContent = body.warnings.length
          ? body.warnings.join("\n")
          : `已加载 ${openingPresets.length} 个常见开局，可选择后继续编辑步骤。`;
      } catch (error) {
        openingPresetsNoteEl.classList.add("has-errors");
        openingPresetsNoteEl.textContent = `常见开局加载失败，仍可自定义输入。${error.message}`;
      }
    }

    function openingState(body) {
      return {fen: body.fen, turn: body.turn, legalMoves: body.legal_moves, isGameOver: body.is_game_over};
    }

    async function validateOpening() {
      const response = await fetch("/engine/opening", {
        method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify({moves_text: document.querySelector("#opening-moves").value, player_side: playerSideEl.value})
      });
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail || "Opening validation failed");
      return body;
    }

    const FEATURE_LABELS = {
      opening_first_move: "开局首着 / Opening first move",
      capture_when_available: "有吃子机会时吃子 / Capture when available",
      queen_trade: "换后 / Queen trade",
      castling: "易位 / Castling",
      simplification: "简化兑子 / Simplification",
      complexity: "复杂度 / Complexity",
      king_attack: "王翼攻击 / King attack",
      piece_activity: "子力活跃度 / Piece activity",
      material_risk: "物质风险 / Material risk",
      center_control: "中心控制 / Center control",
      checking_move: "将军步 / Checking move",
      threat_creation: "制造威胁 / Threat creation"
    };

    const FEATURE_FIELD_LABELS = {
      profile_value: "画像值 / Profile value",
      candidate_value: "候选步值 / Candidate value",
      weight: "权重 / Weight",
      profile_confidence: "画像置信度 / Profile confidence",
      candidate_confidence: "候选步置信度 / Candidate confidence",
      effective_weight: "有效权重 / Effective weight",
      match_score: "匹配分 / Match score",
      contribution: "贡献值 / Contribution",
      reason: "原因 / Reason"
    };

    document.querySelector("#new-game").addEventListener("click", resetGame);
    document.querySelector("#retry-bot").addEventListener("click", () => {
      if (!isBusy && pendingBotTurn && !game.isGameOver && !clocks.flagged) {
        startTurnClock(game.turn);
        playBotOpeningMove();
      }
    });
    document.querySelector("#reset-board").addEventListener("click", () => window.location.reload());
    document.querySelector("#opening-report").addEventListener("click", analyzeOpeningReport);
    document.querySelector("#resume-report").addEventListener("click", resumeAfterReport);
    saveGameButton.addEventListener("click", saveGame);
    document.querySelector("#analyze-style").addEventListener("click", analyzeStyleProfile);
    document.querySelector("#confirm-manual-style").addEventListener("click", confirmManualStyle);
    styleWeightEl.addEventListener("input", syncEngineWeightFromStyle);
    document.querySelector("#bot-difficulty").addEventListener("change", updateDifficultyControls);
    updateDifficultyControls();
    styleToolEl.addEventListener("change", () => {
      manualStylePanelEl.style.display = styleToolEl.value === "manual" ? "grid" : "none";
    });
    targetPlayerEl.addEventListener("change", () => {
      activateSelectedTargetPlayer();
    });
    playerSideEl.addEventListener("change", () => {
      updateTargetPlayerNote();
    });
    document.querySelector("#flip-board").addEventListener("click", () => {
      isFlipped = !isFlipped;
      selected = null;
      render();
    });
    promotionEl.addEventListener("click", (event) => {
      const button = event.target.closest("button[data-piece]");
      if (!button || !pendingPromotion) {
        return;
      }
      const move = pendingPromotion + button.dataset.piece;
      pendingPromotion = null;
      promotionEl.classList.remove("open");
      playMove(move);
    });

    initializeClocksFromControls();
    render();
    statusEl.textContent = "Press New game to start.";
    logEl.textContent = "Press New game to start the clock and begin play.";
    loadTargetPlayers();
    loadOpeningPresets();

    async function loadTargetPlayers() {
      try {
        const response = await fetch("/style-profile/target-players");
        const body = await parseJsonResponse(response);
        if (!response.ok) {
          throw new Error(body.detail || "Loading target players failed");
        }

        const players = body.players || [];
        targetPlayerEl.innerHTML = "";
        if (players.length === 0) {
          const option = document.createElement("option");
          option.value = "";
          option.textContent = "No target players found";
          targetPlayerEl.appendChild(option);
          targetPlayerEl.disabled = true;
          targetPlayerNoteEl.textContent = "No target player profiles were found under target_player_styles.";
          styleAnalysisResultEl.value = "No target player profiles found.";
          return;
        }

        for (const player of players) {
          const option = document.createElement("option");
          option.value = player.name;
          option.textContent = player.name;
          targetPlayerEl.appendChild(option);
        }
        targetPlayerEl.disabled = false;
        await activateSelectedTargetPlayer();
      } catch (error) {
        targetPlayerNoteEl.innerHTML = `<span class="error">${escapeHtml(error.message)}</span>`;
        styleAnalysisResultEl.value = `Target player loading failed
${error.message}`;
      }
    }

    async function activateSelectedTargetPlayer() {
      const playerName = targetPlayerEl.value;
      if (!playerName) {
        activeTargetPlayerProfile = null;
        updateTargetPlayerNote();
        return;
      }

      targetPlayerNoteEl.textContent = `Loading ${playerName}...`;
      try {
        const response = await fetch(`/style-profile/target-players/${encodeURIComponent(playerName)}/active`, {
          method: "POST"
        });
        const body = await parseJsonResponse(response);
        if (!response.ok) {
          throw new Error(body.detail || "Activating target player failed");
        }

        activeTargetPlayerProfile = body;
        styleAnalysisResultEl.value = formatTargetPlayerProfileResult(body);
        updateTargetPlayerNote();
        statusEl.textContent = "Target player style ready.";
      } catch (error) {
        activeTargetPlayerProfile = null;
        targetPlayerNoteEl.innerHTML = `<span class="error">${escapeHtml(error.message)}</span>`;
        styleAnalysisResultEl.value = `Target player activation failed
${error.message}`;
      }
    }

    function updateTargetPlayerNote() {
      if (!activeTargetPlayerProfile) {
        targetPlayerNoteEl.textContent = "No active target player style.";
        return;
      }
      const botSide = playerSideEl.value === "white" ? "black" : "white";
      const sideAvailable = botSide === "white"
        ? activeTargetPlayerProfile.has_white
        : activeTargetPlayerProfile.has_black;
      const availability = sideAvailable ? "available" : "missing or low confidence";
      targetPlayerNoteEl.textContent =
        `Bot will imitate ${activeTargetPlayerProfile.name}'s ${botSide} style (${availability}).`;
      styleAnalysisResultEl.value = formatTargetPlayerProfileResult(activeTargetPlayerProfile);
    }

    function clearOpeningReport() {
      reportPaused = false;
      reportResumeSide = null;
      reportFen = null;
      document.querySelector("#opening-report-panel").hidden = true;
      document.querySelector("#resume-report").hidden = true;
    }

    function resumeAfterReport() {
      if (isBusy || !reportPaused) return;
      reportPaused = false;
      if (reportResumeSide && !game.isGameOver && !clocks.flagged) startTurnClock(reportResumeSide);
      reportResumeSide = null;
      document.querySelector("#resume-report").hidden = true;
      render();
    }

    function formatOpeningReport(body) {
      const pair = (zh, en) => en ? `${zh}\n${en}` : zh;
      const side = body.player_side === "white" ? "White" : "Black";
      const loss = body.average_cp_loss === null ? null : (body.average_cp_loss / 100).toFixed(2);
      const rows = [
        `本次走子质量 / Move quality：${body.score === null ? "暂无评分 / Not scored" : body.score + "/100"}`,
        pair(`评估${body.player_side === "white" ? "白方" : "黑方"}实际走子 ${body.evaluated_moves} 步；排除预设 ${body.preset_plies} 步；截止第 ${body.total_plies} 个半回合。`,
          `Scored ${body.evaluated_moves} actual ${side} moves; excluded ${body.preset_plies} preset plies; snapshot after ply ${body.total_plies}.`),
        body.score === null ? pair("尚无你实际走出的步骤，暂不评分。", "No actual player moves to score yet.")
          : pair(`明显失误 ${body.mistake_count} 次；普通评价步骤的平均损失 ${loss === null ? "不适用" : loss + " 兵"}。`,
            `Significant mistakes: ${body.mistake_count}; average loss for ordinary evaluations: ${loss === null ? "not applicable" : loss + " pawns"}.`),
        body.score === null ? "" : pair(`评分 v2：平均单步分 ${body.mean_move_score} × 80% + 最差单步分 ${body.worst_move_score} × 20%。`,
          `Score v2: mean move score ${body.mean_move_score} × 80% + worst move score ${body.worst_move_score} × 20%.`),
        "", "单步评分 / Move-by-move scores：",
        ...body.moves.map(item => pair(`第 ${item.move_number} 回合 ${item.san}：${item.cp_loss === null ? "将杀情况单独评分" : "评价损失 " + (item.cp_loss / 100).toFixed(2) + " 兵"}，${item.quality}/100`,
          `Move ${item.move_number}, ${item.san}: ${item.cp_loss === null ? "mate scored separately" : "evaluation loss " + (item.cp_loss / 100).toFixed(2) + " pawns"}; ${item.quality}/100`)),
        "", "一、明显的失误步骤 / 1. Significant mistakes"
      ];
      if (!body.mistakes.length) rows.push(body.evaluated_moves
        ? pair("本次未发现达到报告标准的明显失误。", "No significant mistakes meeting this report's threshold were found.")
        : pair("暂无可分析的实际走子。", "No actual player moves to analyze yet."));
      for (const item of body.mistakes) {
        rows.push(pair(`第 ${item.move_number} 回合 ${item.san}：${item.reason}`,
          item.reason_en ? `Move ${item.move_number}, ${item.san}: ${item.reason_en}` : ""),
          `替代走法 / Alternative：${item.best_san}；参考变化 / Suggested line：${item.variation}`);
      }
      rows.push("", "二、当前局面评价 / 2. Current position",
        pair(`训练起点：${body.start_evaluation.text}`, body.start_evaluation.text_en ? `Starting position: ${body.start_evaluation.text_en}` : ""),
        pair(`当前局面：${body.current_evaluation.text}`, body.current_evaluation.text_en ? `Current position: ${body.current_evaluation.text_en}` : ""));
      for (const item of body.observations) rows.push("", pair(`${item.title}：${item.text}`, item.text_en ? `${item.title_en}: ${item.text_en}` : ""));
      rows.push("", "三、有限的提示 / 3. Focused tips",
        ...body.hints.map((hint, index) => pair(`${index + 1}. ${hint}`, (body.hints_en || [])[index])),
        "", "说明 / Notes", ...body.warnings.map((warning, index) => pair(warning, (body.warnings_en || [])[index])),
        "", "分析方法 / Analysis method：", pair(body.method, body.method_en));
      return rows.join("\n");
    }

    async function analyzeOpeningReport() {
      if (isBusy || !gameStarted) return;
      if (!reportPaused) {
        reportResumeSide = clocks.runningSide;
        stopClock();
        reportPaused = true;
        if (clocks.flagged) handleClockFlag(clocks.flagged);
      }
      selected = null;
      pendingPromotion = null;
      promotionEl.classList.remove("open");
      isBusy = true;
      const panel = document.querySelector("#opening-report-panel");
      const output = document.querySelector("#opening-report-output");
      panel.hidden = false;
      reportFen = null;
      output.value = "正在用本地 Stockfish 逐步分析，请稍候。棋钟已暂停；步骤较多时分析需要更长时间。\nAnalyzing with local Stockfish. Clocks are paused; longer games take more time.";
      render();
      try {
        const response = await fetch("/engine/opening-report", {
          method: "POST", headers: {"Content-Type": "application/json"},
          body: JSON.stringify({fen: game.fen, played_pgn_text: pgnMoveListEl.value,
            preset_pgn_text: presetPgnText, player_side: gamePlayerSide})
        });
        const body = await response.json();
        if (!response.ok) throw new Error(body.detail || "Report analysis failed");
        output.value = formatOpeningReport(body);
        reportFen = body.fen;
      } catch (error) {
        output.value = `报告生成失败 / Report failed：${error.message}。\n可重试，或点击继续对局。 / Retry or click Resume to continue playing.`;
      } finally {
        isBusy = false;
        document.querySelector("#resume-report").hidden = game.isGameOver || Boolean(clocks.flagged);
        render();
      }
    }

    async function resetGame() {
      if (isBusy) return;
      isBusy = true;
      let opening;
      try { opening = await validateOpening(); }
      catch (error) {
        statusEl.textContent = "开局校验失败。";
        logEl.textContent = error.message;
        isBusy = false;
        return;
      }
      stopClock();
      clearOpeningReport();
      gamePlayerSide = playerSideEl.value;
      pendingBotTurn = null;
      presetPgnText = opening.moves.map(move => move.san).join(" ");
      initializeClocksFromControls();
      gameStarted = true;
      game = {
        fen: START_FEN,
        turn: "white",
        legalMoves: START_LEGAL_MOVES,
        isGameOver: false
      };
      selected = null;
      pendingPromotion = null;
      playerMoveEl.textContent = "-";
      botMoveEl.textContent = "-";
      botFeatureMoveCount = 0;
      botFeatureLogEl.value = "";
      moveHistory = [];
      bestReplyHistory = [];
      pgnMoveListEl.value = "";
      logEl.textContent = "Select a white piece, then choose a destination square.";
      statusEl.textContent = "White to move.";
      promotionEl.classList.remove("open");
      isFlipped = playerSideEl.value === "black";
      for (const move of opening.moves) {
        appendBotOnlyPgnMove({bot_san: move.san}, move.side);
      }
      game = openingState(opening);
      isBusy = false;
      statusEl.textContent = opening.status;
      logEl.textContent = opening.is_game_over ? opening.status : "指定开局已就绪，按当前轮次继续对弈。";
      render();
      if (game.isGameOver) return;
      startTurnClock(game.turn);
      if (game.turn !== playerSideEl.value) {
        await playBotOpeningMove();
      }
    }

    function render() {
      const retryBot = document.querySelector("#retry-bot");
      retryBot.hidden = !pendingBotTurn || isBusy || reportPaused || game.isGameOver || !!clocks.flagged;
      retryBot.disabled = isBusy;
      document.querySelector("#new-game").disabled = isBusy;
      document.querySelector("#preview-opening").disabled = isBusy || gameStarted;
      document.querySelector("#opening-preview-mode").disabled = isBusy;
      openingPresetEl.disabled = isBusy;
      openingMovesEl.disabled = isBusy;
      document.querySelector("#opening-report").disabled = isBusy || !gameStarted;
      document.querySelector("#opening-report-note").textContent = reportFen
        ? (reportFen === game.fen
          ? (reportPaused && !game.isGameOver ? "当前局面报告；棋钟暂停，点击继续对局。 / Current report; clocks paused. Click Resume." : "报告对应当前局面。 / Report matches the current position.")
          : "棋局已更新，可重新分析。 / Position changed; analyze again to update the report.")
        : "";
      playerSideEl.disabled = isBusy;
      const pieces = parseFen(game.fen);
      const squares = boardSquares();
      renderBoardLabels();
      boardEl.innerHTML = "";

      for (const square of squares) {
        const button = document.createElement("button");
        const piece = pieces[square];
        button.type = "button";
        button.className = `square ${squareColor(square)}`;
        button.dataset.square = square;
        button.disabled = isBusy || reportPaused;
        button.textContent = piece ? PIECES[piece] : "";
        if (selected === square) {
          button.classList.add("selected");
        }
        if (selected && game.legalMoves.some((move) => move.slice(0, 2) === selected && move.slice(2, 4) === square)) {
          button.classList.add(piece ? "capture" : "target");
        }
        button.addEventListener("click", () => onSquareClick(square));
        boardEl.appendChild(button);
      }

      turnEl.textContent = title(game.turn);
      fenEl.textContent = game.fen;
      renderClocks();
    }

    function renderBoardLabels() {
      const ranks = isFlipped ? [1,2,3,4,5,6,7,8] : [8,7,6,5,4,3,2,1];
      const files = isFlipped ? [...FILES].reverse() : FILES;
      rankLabelsEl.innerHTML = ranks.map((rank) => `<span>${rank}</span>`).join("");
      fileLabelsEl.innerHTML = files.map((file) => `<span>${file}</span>`).join("");
    }

    function boardSquares() {
      const ranks = isFlipped ? [1,2,3,4,5,6,7,8] : [8,7,6,5,4,3,2,1];
      const files = isFlipped ? [...FILES].reverse() : FILES;
      const squares = [];
      for (const rank of ranks) {
        for (const file of files) {
          squares.push(`${file}${rank}`);
        }
      }
      return squares;
    }

    function squareColor(square) {
      const file = FILES.indexOf(square[0]);
      const rank = Number(square[1]);
      return (file + rank) % 2 === 0 ? "light" : "dark";
    }

    function onSquareClick(square) {
      if (!gameStarted) {
        logEl.textContent = "Press New game to start the clock and begin play.";
        return;
      }
      if (isBusy || pendingBotTurn || reportPaused || game.isGameOver || clocks.flagged) {
        return;
      }

      const pieces = parseFen(game.fen);
      const piece = pieces[square];
      if (!selected) {
        if (piece && colorOf(piece) === game.turn) {
          selected = square;
          render();
        }
        return;
      }

      if (selected === square) {
        selected = null;
        render();
        return;
      }

      if (piece && colorOf(piece) === game.turn) {
        selected = square;
        render();
        return;
      }

      const move = selected + square;
      selected = null;
      if (needsPromotion(move, pieces)) {
        pendingPromotion = move;
        promotionEl.classList.add("open");
        render();
        return;
      }
      playMove(move);
    }

    async function analyzeStyleProfile() {
      const analyzeButton = document.querySelector("#analyze-style");
      const pgnText = document.querySelector("#pgn-text").value;
      const selectedTool = styleToolEl.value;

      if (selectedTool === "manual") {
        await useManualStyleProfile();
        return;
      }

      analyzeButton.disabled = true;
      styleAnalysisResultEl.value = "正在分析 PGN 风格特征...\nAnalyzing PGN style features...";
      statusEl.textContent = "Analyzing style profile...";

      try {
        const response = await fetch("/style-profile/from-pgn/ai", {
          method: "POST",
          headers: {"Content-Type": "application/json"},
          body: JSON.stringify({
            pgn_text: pgnText,
            provider: selectedTool
          })
        });
        const body = await response.json();
        if (!response.ok) {
          throw new Error(body.detail || "Style analysis failed");
        }

        styleAnalysisResultEl.value = formatStyleAnalysisResult(body);
        await saveActiveStyleProfile(JSON.stringify(body.combined_profile));
        statusEl.textContent = "Style profile ready.";
        logEl.innerHTML = `风格分析已完成并保存，之后 Bot 会读取本地风格文件。<br>Style analysis is complete and saved. Later bot moves will read the local style file.<br><strong>${escapeHtml(body.saved_profile_path)}</strong>`;
      } catch (error) {
        styleAnalysisResultEl.value = `风格分析失败 / Style analysis failed
${error.message}`;
        statusEl.textContent = "Style analysis failed.";
        logEl.innerHTML = `<span class="error">${escapeHtml(error.message)}</span>`;
      } finally {
        analyzeButton.disabled = false;
      }
    }

    async function confirmManualStyle() {
      await useManualStyleProfile();
      manualStylePanelEl.style.display = "none";
    }

    async function useManualStyleProfile() {
      const body = await saveActiveStyleProfile(manualStyleJsonEl.value);
      styleAnalysisResultEl.value = formatCombinedProfileResult(body.combined_profile, body.saved_profile_path);
      statusEl.textContent = "Manual style profile saved.";
      logEl.innerHTML = `手动风格特征已保存，之后 Bot 会从本地文件读取它。<br>Manual style features saved. Later bot moves will read it from local file.<br><strong>${escapeHtml(body.saved_profile_path)}</strong>`;
    }

    async function saveGame() {
      if (moveHistory.length === 0) {
        logEl.innerHTML = `<span class="error">没有可保存的走棋记录。No moves to save.</span>`;
        return;
      }

      if (!game.isGameOver && !clocks.flagged) {
        const shouldSave = window.confirm("棋局尚未结束，是否仍然保存？\nThe game is not over. Save anyway?");
        if (!shouldSave) {
          return;
        }
      }

      saveGameButton.disabled = true;
      applyElapsedToRunningSide();
      renderClocks();
      const finalStatus = statusEl.textContent;
      const result = currentGameResult(finalStatus);
      statusEl.textContent = "Saving game...";
      try {
        const response = await fetch("/engine/games/save", {
          method: "POST",
          headers: {"Content-Type": "application/json"},
          body: JSON.stringify({
            moves_text: pgnMoveListEl.value,
            player_side: playerSideEl.value,
            target_player_name: targetPlayerEl.value || "Unknown",
            bot_difficulty: botDifficultyLabel(),
            is_game_over: game.isGameOver || Boolean(clocks.flagged),
            result: result,
            final_status: finalStatus,
            time_control_minutes: Math.round(clampNumber(Number(timeControlMinutesEl.value), 1, 180, 15)),
            increment_seconds: Math.round(clampNumber(Number(incrementSecondsEl.value), 0, 180, 0)),
            white_remaining_seconds: clockSeconds(clocks.whiteMs),
            black_remaining_seconds: clockSeconds(clocks.blackMs),
            best_reply_history: bestReplyHistory
          })
        });
        const body = await parseJsonResponse(response);
        if (!response.ok) {
          throw new Error(body.detail || "Saving game failed");
        }
        if (body.pgn_text) {
          pgnMoveListEl.value = body.pgn_text;
          pgnMoveListEl.scrollTop = 0;
        }
        statusEl.textContent = "Game saved.";
        logEl.innerHTML = `棋局已保存。<br>Game saved.<br><strong>${escapeHtml(body.saved_path)}</strong>`;
      } catch (error) {
        statusEl.textContent = "Saving game failed.";
        logEl.innerHTML = `<span class="error">${escapeHtml(error.message)}</span>`;
      } finally {
        saveGameButton.disabled = false;
      }
    }

    function updateDifficultyControls() {
      const limited = Number(document.querySelector("#bot-difficulty").value) < 20;
      for (const control of [engineWeightEl, styleWeightEl, randomWeightEl, document.querySelector("#count")]) {
        control.disabled = limited;
      }
    }

    function botDifficultyLabel() {
      const difficultyEl = document.querySelector("#bot-difficulty");
      const option = difficultyEl.options[difficultyEl.selectedIndex];
      const name = option.textContent.split("/")[0].trim();
      return `${name} - Stockfish level ${difficultyEl.value}`;
    }

    function currentGameResult(statusText = statusEl.textContent) {
      if (clocks.flagged === "white") {
        return "0-1";
      }
      if (clocks.flagged === "black") {
        return "1-0";
      }

      const normalizedStatus = statusText.toLowerCase();
      if (normalizedStatus.includes("white wins")) {
        return "1-0";
      }
      if (normalizedStatus.includes("black wins")) {
        return "0-1";
      }
      if (normalizedStatus.includes("draw") || normalizedStatus.includes("stalemate")) {
        return "1/2-1/2";
      }
      return "*";
    }

    async function saveActiveStyleProfile(profileText) {
      const response = await fetch("/style-profile/active", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({
          profile_text: profileText
        })
      });
      const body = await response.json();
      if (!response.ok) {
        throw new Error(body.detail || "Saving style profile failed");
      }
      return body;
    }

    function formatStyleAnalysisResult(body) {
      const aiProfile = body.ai_profile || {};
      const bySide = aiProfile.by_side || {};
      const lines = [
        "风格特征分析结果 / Style Feature Analysis Result",
        `Provider / 分析提供方: ${body.provider || "-"}`,
        `Model / 模型: ${body.model || "-"}`,
        `Fallback / 回退模式: ${body.fallback_used ? "是 / Yes" : "否 / No"}`,
        `Saved file / 本地保存文件: ${body.saved_profile_path || "-"}`,
        `Schema / 结构版本: ${aiProfile.schema_version || "-"}; Feature schema / 特征版本: ${aiProfile.feature_schema_version || "-"}`,
        ""
      ];

      const warnings = body.warnings || [];
      if (warnings.length > 0) {
        lines.push("Warnings / 警告:");
        warnings.forEach((warning) => lines.push(`- ${warning}`));
        lines.push("");
      }

      for (const [side, profile] of Object.entries(bySide)) {
        lines.push(`${sideLabel(side)} / ${side.toUpperCase()}`);
        lines.push(`Summary / 风格摘要: ${profile.style_summary || "-"}`);

        const plans = profile.preferred_plans || [];
        lines.push("Preferred plans / 偏好的典型计划:");
        if (plans.length === 0) {
          lines.push("- 无 / None");
        } else {
          plans.forEach((plan) => lines.push(`- ${plan}`));
        }

        const avoidances = profile.avoidances || [];
        lines.push("Avoidances / 避免倾向:");
        if (avoidances.length === 0) {
          lines.push("- 无 / None");
        } else {
          avoidances.forEach((avoidance) => lines.push(`- ${avoidance}`));
        }

        lines.push("Feature values / 风格特征数值:");
        const preferences = profile.feature_preferences || {};
        const weights = profile.feature_weights || {};
        for (const name of Object.keys(preferences)) {
          lines.push(
            `- ${analysisFeatureLabel(name)} [${name}]: ` +
            `Preference / 偏好值 ${formatFeatureValue(preferences[name])}; ` +
            `Weight / 权重 ${formatFeatureValue(weights[name])}`
          );
        }
        lines.push("");
      }

      lines.push("Usage / 使用方式:");
      lines.push("后续下棋请求会携带 combined_profile，Bot 会参考以上风格特征。");
      lines.push("Later move requests send combined_profile, so the bot uses the style features above.");

      return lines.join("\n");
    }

    function formatTargetPlayerProfileResult(body) {
      const profile = body.combined_profile || {};
      const lines = [
        "风格棋手 / Target Player Style",
        `Player / 棋手: ${body.name || "-"}`,
        `Saved active file / 当前启用文件: ${body.saved_profile_path || "-"}`,
        `Profile file / 棋手风格文件: ${body.profile_path || "-"}`,
        `White profile / 白方资料: ${body.has_white ? "available" : "missing or low confidence"}`,
        `Black profile / 黑方资料: ${body.has_black ? "available" : "missing or low confidence"}`,
        ""
      ];

      const botSide = playerSideEl.value === "white" ? "black" : "white";
      lines.push(`Current use / 当前使用: Bot imitates ${body.name || "-"} as ${botSide}.`);
      lines.push("");

      const bySide = profile.by_side || {};
      for (const [side, sideProfile] of Object.entries(bySide)) {
        lines.push(`${sideLabel(side)} / ${side.toUpperCase()}`);
        lines.push(`Games / 棋局数: ${sideProfile.games || 0}`);
        lines.push("Feature values / 风格特征数值:");
        const features = sideProfile.features || {};
        for (const [name, feature] of Object.entries(features)) {
          lines.push(
            `- ${analysisFeatureLabel(name)} [${name}]: ` +
            `Preference / 偏好值 ${formatFeatureValue(feature.profile_value)}; ` +
            `Weight / 权重 ${formatFeatureValue(feature.weight)}; ` +
            `Confidence / 置信度 ${formatFeatureValue(feature.confidence)}`
          );
        }
        lines.push("");
      }
      return lines.join("\n");
    }

    function formatCombinedProfileResult(profile, savedProfilePath) {
      const lines = [
        "风格特征分析结果 / Style Feature Analysis Result",
        "Provider / 分析提供方: manual",
        `Saved file / 本地保存文件: ${savedProfilePath || "-"}`,
        ""
      ];
      const bySide = profile.by_side || {};
      for (const [side, sideProfile] of Object.entries(bySide)) {
        lines.push(`${sideLabel(side)} / ${side.toUpperCase()}`);
        lines.push("Feature values / 风格特征数值:");
        const features = sideProfile.features || {};
        for (const [name, feature] of Object.entries(features)) {
          lines.push(
            `- ${analysisFeatureLabel(name)} [${name}]: ` +
            `Preference / 偏好值 ${formatFeatureValue(feature.profile_value)}; ` +
            `Weight / 权重 ${formatFeatureValue(feature.weight)}`
          );
        }
        lines.push("");
      }
      return lines.join("\n");
    }

    function sideLabel(side) {
      if (side === "white") {
        return "白方风格";
      }
      if (side === "black") {
        return "黑方风格";
      }
      return "风格方";
    }

    function analysisFeatureLabel(name) {
      return ({
        opening_first_move: "开局首着",
        capture_when_available: "有吃子机会时吃子",
        queen_trade: "换后",
        castling: "易位",
        simplification: "简化兑子",
        complexity: "复杂度",
        king_attack: "攻击敌王",
        piece_activity: "子力活跃",
        material_risk: "物质风险",
        center_control: "中心控制",
        checking_move: "将军步",
        threat_creation: "制造威胁"
      })[name] || `${name} / ${name}`;
    }

    async function playMove(move) {
      const playerSideBeforeMove = game.turn;
      const botSideBeforeMove = oppositeSide(playerSideBeforeMove);
      const clockSnapshot = snapshotClockState();
      finishMoveClock(playerSideBeforeMove);
      if (clocks.flagged) {
        handleClockFlag(clocks.flagged);
        return;
      }
      startTurnClock(botSideBeforeMove);
      isBusy = true;
      promotionEl.classList.remove("open");
      statusEl.textContent = "正在确认落子 / Confirming move...";
      logEl.textContent = "正在确认你的走法 / Confirming your move.";
      render();

      const payload = {
        fen: game.fen,
        player_move: move,
        pgn_text: document.querySelector("#pgn-text").value,
        played_pgn_text: pgnMoveListEl.value,
        count: Number(document.querySelector("#count").value),
        skill_level: Number(document.querySelector("#bot-difficulty").value),
        time_limit: Number(document.querySelector("#time-limit").value),
        engine_weight: Number(document.querySelector("#engine-weight").value),
        style_weight: Number(document.querySelector("#style-weight").value),
        random_weight: Number(document.querySelector("#random-weight").value)
      };
      const randomSeed = document.querySelector("#random-seed").value;
      if (randomSeed) {
        payload.random_seed = Number(randomSeed);
      }

      try {
        const response = await fetch("/engine/player-move", {
          method: "POST",
          headers: {"Content-Type": "application/json"},
          body: JSON.stringify(payload)
        });
        const body = await response.json();
        if (!response.ok) {
          throw new Error(body.detail || "Move failed");
        }
        game = {
          fen: body.fen,
          turn: body.turn,
          legalMoves: body.legal_moves,
          isGameOver: body.is_game_over
        };
        playerMoveEl.textContent = body.player_san;
        botMoveEl.textContent = "-";
        statusEl.textContent = body.status;
        appendPgnMove(body, playerSideBeforeMove);
        recordHumanMoveAnalysis({player_move_analysis: {
          move_number: body.player_move_number, move: body.player_move,
          san: body.player_san, score_cp: null, mate_in: null, pv: []
        }});
        selected = null;
        pendingPromotion = null;
        if (clocks.flagged) {
          handleClockFlag(clocks.flagged);
          return;
        }
        if (body.is_game_over) {
          logEl.innerHTML = renderLog(body);
          stopClock();
          return;
        }
        pendingBotTurn = {
          player: body,
          payload: {...payload, fen: body.fen, played_pgn_text: pgnMoveListEl.value,
            previous_fen: payload.fen, previous_move: move}
        };
        // Paint the confirmed human move before any Stockfish work starts.
        render();
        await playBotOpeningMove();
      } catch (error) {
        restoreClockState(clockSnapshot);
        startTurnClock(playerSideBeforeMove);
        statusEl.textContent = "Move was rejected.";
        logEl.innerHTML = `<span class="error">${escapeHtml(error.message)}</span>`;
      } finally {
        isBusy = false;
        render();
      }
    }

    async function playBotOpeningMove() {
      const botSideBeforeMove = game.turn;
      isBusy = true;
      statusEl.textContent = "机器人思考中 / Bot is thinking...";
      botMoveEl.textContent = "思考中 / Thinking...";
      logEl.textContent = "正在等待机器人回应。 / Waiting for the bot's reply.";
      render();

      const payload = {
        fen: game.fen,
        pgn_text: document.querySelector("#pgn-text").value,
        played_pgn_text: pgnMoveListEl.value,
        count: Number(document.querySelector("#count").value),
        skill_level: Number(document.querySelector("#bot-difficulty").value),
        time_limit: Number(document.querySelector("#time-limit").value),
        engine_weight: Number(document.querySelector("#engine-weight").value),
        style_weight: Number(document.querySelector("#style-weight").value),
        random_weight: Number(document.querySelector("#random-weight").value)
      };
      const randomSeed = document.querySelector("#random-seed").value;
      if (randomSeed) {
        payload.random_seed = Number(randomSeed);
      }
      if (!pendingBotTurn) {
        pendingBotTurn = {payload, player: null};
      }
      const turnRequest = pendingBotTurn;

      try {
        const response = await fetch("/engine/bot-turn/from-pgn", {
          method: "POST",
          headers: {"Content-Type": "application/json"},
          body: JSON.stringify(turnRequest.payload)
        });
        const body = await response.json();
        if (!response.ok) {
          throw new Error(body.detail || "Bot opening move failed");
        }
        if (clocks.flagged) {
          handleClockFlag(clocks.flagged);
          return;
        }

        game = {
          fen: body.fen,
          turn: body.turn,
          legalMoves: body.legal_moves,
          isGameOver: body.is_game_over
        };
        playerMoveEl.textContent = turnRequest.player ? turnRequest.player.player_san : "-";
        botMoveEl.textContent = body.bot_san || "-";
        statusEl.textContent = body.status;
        logEl.innerHTML = turnRequest.player
          ? renderLog({...turnRequest.player, ...body})
          : `<div><strong>Bot:</strong> ${escapeHtml(body.bot_san || "-")} (${escapeHtml(body.bot_move || "-")})</div><div><strong>Next:</strong> ${title(body.turn)} to move.</div>`;
        appendBotOnlyPgnMove(body, botSideBeforeMove);
        appendBotFeatureLog({bot_san: body.bot_san, bot_move: body.bot_move, bot_candidates: body.bot_candidates});
        recordHumanMoveAnalysis(body);
        recordBestReplies(body);
        pendingBotTurn = null;
        if (body.bot_san) {
          finishMoveClock(botSideBeforeMove);
        } else {
          pauseClockWithoutElapsed();
        }
        if (body.is_game_over || clocks.flagged) {
          stopClock();
        } else {
          startTurnClock(body.turn);
        }
      } catch (error) {
        // The human move is already committed. Keep it and allow only the bot
        // request to be retried; don't refund thinking time or duplicate PGN.
        stopClock();
        botMoveEl.textContent = "回应失败 / Reply failed";
        statusEl.textContent = "机器人回应失败，可点击重试 / Bot reply failed; retry available.";
        logEl.innerHTML = `<span class="error">${escapeHtml(error.message)}</span>`;
      } finally {
        isBusy = false;
        render();
      }
    }

    function createClockState() {
      return {
        whiteMs: 15 * 60 * 1000,
        blackMs: 15 * 60 * 1000,
        incrementMs: 0,
        runningSide: null,
        lastTickAt: null,
        flagged: null
      };
    }

    function initializeClocksFromControls() {
      const minutes = clampNumber(Number(timeControlMinutesEl.value), 1, 180, 15);
      const increment = clampNumber(Number(incrementSecondsEl.value), 0, 180, 0);
      clocks = {
        whiteMs: minutes * 60 * 1000,
        blackMs: minutes * 60 * 1000,
        incrementMs: increment * 1000,
        runningSide: null,
        lastTickAt: null,
        flagged: null
      };
      renderClocks();
    }

    function snapshotClockState() {
      return {...clocks};
    }

    function restoreClockState(snapshot) {
      clocks = {...snapshot, lastTickAt: Date.now()};
      renderClocks();
    }

    function startTurnClock(side) {
      if (reportPaused) return;
      if (!gameStarted) {
        pauseClockWithoutElapsed();
        return;
      }
      if (game.isGameOver || clocks.flagged) {
        stopClock();
        return;
      }
      clocks.runningSide = side;
      clocks.lastTickAt = Date.now();
      ensureClockTimer();
      renderClocks();
    }

    function stopClock() {
      if (clocks.runningSide) {
        applyElapsedToRunningSide();
      }
      clocks.runningSide = null;
      clocks.lastTickAt = null;
      if (clockTimer) {
        clearInterval(clockTimer);
        clockTimer = null;
      }
      renderClocks();
    }

    function pauseClockWithoutElapsed() {
      clocks.runningSide = null;
      clocks.lastTickAt = null;
      if (clockTimer) {
        clearInterval(clockTimer);
        clockTimer = null;
      }
      renderClocks();
    }

    function ensureClockTimer() {
      if (clockTimer) {
        return;
      }
      clockTimer = setInterval(() => {
        const flagBefore = clocks.flagged;
        applyElapsedToRunningSide();
        renderClocks();
        if (!flagBefore && clocks.flagged) {
          handleClockFlag(clocks.flagged);
        }
      }, 250);
    }

    function finishMoveClock(side) {
      if (clocks.runningSide === side) {
        applyElapsedToRunningSide();
      }
      if (!clocks.flagged) {
        const key = `${side}Ms`;
        clocks[key] += clocks.incrementMs;
      }
      clocks.runningSide = null;
      clocks.lastTickAt = null;
      renderClocks();
    }

    function applyElapsedToRunningSide() {
      if (!clocks.runningSide || clocks.lastTickAt === null || clocks.flagged) {
        return;
      }
      const now = Date.now();
      const elapsed = Math.max(0, now - clocks.lastTickAt);
      const key = `${clocks.runningSide}Ms`;
      clocks[key] = Math.max(0, clocks[key] - elapsed);
      clocks.lastTickAt = now;
      if (clocks[key] <= 0) {
        clocks.flagged = clocks.runningSide;
      }
    }

    function handleClockFlag(side) {
      stopClock();
      game.isGameOver = true;
      selected = null;
      pendingPromotion = null;
      promotionEl.classList.remove("open");
      statusEl.textContent = `${title(side)} lost on time.`;
      logEl.innerHTML = `<strong>${title(side)}</strong> lost on time.`;
      render();
    }

    function renderClocks() {
      whiteClockEl.textContent = formatClock(clocks.whiteMs);
      blackClockEl.textContent = formatClock(clocks.blackMs);
      whiteClockEl.parentElement.classList.toggle("active-clock", clocks.runningSide === "white");
      blackClockEl.parentElement.classList.toggle("active-clock", clocks.runningSide === "black");
    }

    function formatClock(ms) {
      const totalSeconds = Math.ceil(Math.max(0, ms) / 1000);
      const minutes = Math.floor(totalSeconds / 60);
      const seconds = totalSeconds % 60;
      return `${minutes}:${String(seconds).padStart(2, "0")}`;
    }

    function clockSeconds(ms) {
      return Math.ceil(Math.max(0, ms) / 1000);
    }

    function oppositeSide(side) {
      return side === "white" ? "black" : "white";
    }

    function clampNumber(value, min, max, fallback) {
      if (!Number.isFinite(value)) {
        return fallback;
      }
      return Math.min(max, Math.max(min, value));
    }

    function formatWeightInput(value) {
      return String(Math.round(value * 100) / 100);
    }

    function syncEngineWeightFromStyle() {
      if (styleWeightEl.value === "") {
        return;
      }

      const randomWeight = clampNumber(Number(randomWeightEl.value), 0, 1, 0);
      const maxStyleWeight = Math.max(0, 1 - randomWeight);
      const styleWeight = clampNumber(Number(styleWeightEl.value), 0, maxStyleWeight, 0);
      const engineWeight = Math.max(0, 1 - styleWeight - randomWeight);

      styleWeightEl.value = formatWeightInput(styleWeight);
      engineWeightEl.value = formatWeightInput(engineWeight);
    }

    function appendBotOnlyPgnMove(body, botSide) {
      if (botSide === "white") {
        moveHistory.push({white: body.bot_san || "", black: ""});
      } else if (moveHistory.length === 0 || moveHistory[moveHistory.length - 1].black) {
        moveHistory.push({white: "...", black: body.bot_san || ""});
      } else {
        moveHistory[moveHistory.length - 1].black = body.bot_san || "";
      }
      pgnMoveListEl.value = moveHistory
        .map((pair, index) => `${index + 1}. ${pair.white || "..."} ${pair.black || ""}`.trim())
        .join("\n");
      pgnMoveListEl.scrollTop = pgnMoveListEl.scrollHeight;
    }

    function appendPgnMove(body, playerSide) {
      const botSide = body.bot_san
        ? (playerSide === "white" ? "black" : "white")
        : null;

      if (playerSide === "white") {
        moveHistory.push({
          white: body.player_san,
          black: botSide === "black" ? body.bot_san : ""
        });
      } else {
        if (moveHistory.length === 0 || moveHistory[moveHistory.length - 1].black) {
          moveHistory.push({white: "...", black: body.player_san});
        } else {
          moveHistory[moveHistory.length - 1].black = body.player_san;
        }
        if (botSide === "white") {
          moveHistory.push({white: body.bot_san, black: ""});
        }
      }

      pgnMoveListEl.value = moveHistory
        .map((pair, index) => `${index + 1}. ${pair.white || "..."} ${pair.black || ""}`.trim())
        .join("\n");
      pgnMoveListEl.scrollTop = pgnMoveListEl.scrollHeight;
    }

    function renderLog(body) {
      const botLine = body.bot_san
        ? `<div><strong>Bot:</strong> ${escapeHtml(body.bot_san)} (${escapeHtml(body.bot_move)})</div>`
        : "<div><strong>Bot:</strong> no reply because the game ended.</div>";
      const outcome = body.is_game_over
        ? `<div><strong>Result:</strong> ${escapeHtml(body.status)}</div>`
        : `<div><strong>Next:</strong> ${title(body.turn)} to move.</div>`;
      return `
        <div><strong>You:</strong> ${escapeHtml(body.player_san)} (${escapeHtml(body.player_move)})</div>
        ${botLine}
        ${outcome}
      `;
    }

    function appendBotFeatureLog(body) {
      if (!body.bot_san || !body.bot_candidates || body.bot_candidates.length === 0) {
        return;
      }

      const selectedCandidate = body.bot_candidates.find((candidate) => candidate.move === body.bot_move)
        || body.bot_candidates[0];
      const features = selectedCandidate.style_features || [];
      botFeatureMoveCount += 1;

      const lines = [
        `Bot 第 ${botFeatureMoveCount} 步 / Bot move ${botFeatureMoveCount}: ${body.bot_san} (${body.bot_move})`,
        `最终分 / Final score: ${formatFeatureValue(selectedCandidate.final_score)}`,
        `风格分 / Style score: ${formatFeatureValue(selectedCandidate.style_score)}`,
        `引擎分 / Engine score: ${formatFeatureValue(selectedCandidate.engine_score)}`,
        ""
      ];

      if (features.length === 0) {
        lines.push("没有返回特征字段 / No feature fields returned.");
      } else {
        for (const feature of features) {
          lines.push(`${featureLabel(feature.name)} [${feature.name}]`);
          for (const field of Object.keys(FEATURE_FIELD_LABELS)) {
            lines.push(`  ${FEATURE_FIELD_LABELS[field]}: ${formatFeatureValue(feature[field])}`);
          }
          lines.push("");
        }
      }

      botFeatureLogEl.value = lines.join("\n").trimEnd();
      botFeatureLogEl.scrollTop = 0;
    }

    function recordBestReplies(body) {
      if (!body.opponent_best_replies || !body.opponent_best_replies.candidates) {
        return;
      }
      bestReplyHistory.push(body.opponent_best_replies);
    }

    function recordHumanMoveAnalysis(body) {
      if (!body.player_move_analysis || bestReplyHistory.length === 0) {
        return;
      }

      const record = bestReplyHistory[bestReplyHistory.length - 1];
      if (record.human_move && record.human_move !== body.player_move_analysis.move) {
        return;
      }

      const analysis = body.player_move_analysis;
      const matchingCandidate = (record.candidates || []).find((candidate) => candidate.move === analysis.move);
      record.human_move_number = analysis.move_number;
      record.human_move = analysis.move;
      record.human_san = analysis.san;
      record.human_score_cp = analysis.score_cp;
      record.human_mate_in = analysis.mate_in;
      record.human_pv = analysis.pv || [];
      record.human_rank = matchingCandidate ? matchingCandidate.rank : null;
    }

    function featureLabel(name) {
      return FEATURE_LABELS[name] || `${name} / ${name}`;
    }

    function formatFeatureValue(value) {
      if (typeof value === "number") {
        return Number.isInteger(value) ? String(value) : value.toFixed(4);
      }
      if (value === null || value === undefined || value === "") {
        return "-";
      }
      return String(value);
    }

    function parseFen(fen) {
      const placement = fen.split(" ")[0];
      const ranks = placement.split("/");
      const pieces = {};
      ranks.forEach((rankText, rankIndex) => {
        let fileIndex = 0;
        for (const char of rankText) {
          if (Number.isInteger(Number(char))) {
            fileIndex += Number(char);
          } else {
            const square = `${FILES[fileIndex]}${8 - rankIndex}`;
            pieces[square] = char;
            fileIndex += 1;
          }
        }
      });
      return pieces;
    }

    function colorOf(piece) {
      return piece === piece.toUpperCase() ? "white" : "black";
    }

    function needsPromotion(move, pieces) {
      const piece = pieces[move.slice(0, 2)];
      const targetRank = move[3];
      return piece && piece.toLowerCase() === "p" && (targetRank === "1" || targetRank === "8");
    }

    function title(value) {
      return value.charAt(0).toUpperCase() + value.slice(1);
    }

    function escapeHtml(value) {
      return String(value).replace(/[&<>"']/g, (char) => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#039;"
      }[char]));
    }

    async function parseJsonResponse(response) {
      const text = await response.text();
      if (!text) {
        return {};
      }
      try {
        return JSON.parse(text);
      } catch (error) {
        if (!response.ok) {
          return {detail: text};
        }
        throw new Error(`Expected JSON response but received: ${text.slice(0, 120)}`);
      }
    }
  