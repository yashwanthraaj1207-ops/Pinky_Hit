// ============================================
// PINKY HIT - GAME ENGINE
// Python Backend Integrated Version
// Result-Driven Animation & Character Switching
// ============================================

window.HandCricketGame = (() => {

    let state = null;

    const $ = id => document.getElementById(id);

    function formatMove(move, fallback = "—") {
        if (move === null || move === undefined) return fallback;
        return Number(move) === 11 ? "Dot" : move;
    }


    // ============================================
    // MATCH SETUP
    // ============================================

    function setup() {
        return {
            difficulty: $("difficulty").value,
            total_overs: Number($("totalOvers").value),
            max_wickets: Number($("maxWickets").value),
            toss_choice: $("tossChoice").value,
            decision: $("decision").value
        };
    }


    // ============================================
    // INITIALIZE MATCH
    // ============================================

    function initializeBackendMatch(config = {}) {
        state = {
            ...config,
            innings: 1,
            batting_team: "Human",
            bowling_team: "AI",
            runs: 0,
            wickets: 0,
            balls: 0,
            target: null,
            fours: 0,
            sixes: 0,
            eights: 0,
            tens: 0,
            best: 0,
            human_move: null,
            ai_move: null,
            toss_completed: false,
            is_completed: false
        };

        if ($("oversLimit")) {
            $("oversLimit").textContent = config.total_overs ?? "5";
        }
        if ($("targetScore")) {
            $("targetScore").textContent = "—";
        }
        if ($("aiDifficulty")) {
            $("aiDifficulty").textContent =
                (config.difficulty || "medium").toUpperCase() + " AI";
        }
        if ($("lastDelivery")) {
            $("lastDelivery").textContent = "—";
        }
        if ($("lastDeliveryDetail")) {
            $("lastDeliveryDetail").textContent = "Waiting for first delivery";
        }
        if ($("humanGesture")) {
            $("humanGesture").textContent = "WAITING";
        }
        if ($("aiGesture")) {
            $("aiGesture").textContent = "—";
        }
        if ($("gestureMessage")) {
            $("gestureMessage").textContent = "Waiting for camera";
        }
        if ($("aiStatus")) {
            $("aiStatus").textContent = "Opponent ready";
        }

        if (window.PinkyHitAnimations) {
            window.PinkyHitAnimations.reset();
        }

        render();
    }


    // ============================================
    // TOSS RESULT
    // ============================================

    function applyBackendToss(message) {
        if (state && state.toss_completed) return;

        const data = message.data || message;
        const toss = data.toss || data;
        const match = data.match || null;

        if (!toss) return;

        const humanMove = toss.human_move ?? "—";
        const aiMove = toss.ai_move ?? "—";
        const hasNumbers =
            typeof toss.human_move === "number" &&
            typeof toss.ai_move === "number";
        const total = toss.total ?? (hasNumbers ? toss.human_move + toss.ai_move : "—");
        const parity = toss.result ? ` (${String(toss.result).toUpperCase()})` : "";

        if ($("humanGesture")) {
            $("humanGesture").textContent = humanMove;
        }
        if ($("aiGesture")) {
            $("aiGesture").textContent = aiMove;
        }
        if ($("lastDelivery")) {
            $("lastDelivery").textContent = "TOSS";
        }
        if ($("lastDeliveryDetail")) {
            $("lastDeliveryDetail").textContent =
                `Human: ${humanMove} + AI: ${aiMove} = ${total}${parity} · Winner: ${toss.winner || "Unknown"}`;
        }
        if ($("gestureMessage") && toss.human_move !== undefined) {
            $("gestureMessage").textContent = "Toss gesture recognized";
        }

        if (state) {
            state.toss_completed = true;
            if (toss.winner) {
                state.toss_winner = toss.winner;
            }
            if (match && (match.batting_first || match.batting_team)) {
                state.batting_team = match.batting_first || match.batting_team;
                state.bowling_team =
                    match.bowling_first ||
                    match.bowling_team ||
                    (state.batting_team === "Human" ? "AI" : "Human");

                if (
                    window.PinkyHitAnimations &&
                    typeof window.PinkyHitAnimations.setBattingTeam === "function"
                ) {
                    window.PinkyHitAnimations.setBattingTeam(
                        state.batting_team,
                        true,
                        state.bowling_team
                    );
                }
            }
        }

        render();
    }


    // ============================================
    // UPDATE MATCH SCREEN
    // ============================================

    function render() {
        if (!state) return;

        const battingTeam = state.batting_team || "Human";
        const bowlingTeam =
            state.bowling_team ||
            (String(battingTeam).toLowerCase() === "human" ? "AI" : "Human");
        const isHumanBatting = String(battingTeam).toLowerCase() === "human";
        const isHumanBowling = String(bowlingTeam).toLowerCase() === "human";

        if ($("battingTeam")) {
            $("battingTeam").textContent = String(battingTeam).toUpperCase();
        }
        if ($("battingTeamIcon")) {
            $("battingTeamIcon").textContent = isHumanBatting ? "🐧" : "🐂";
        }
        if ($("bowlingTeam")) {
            $("bowlingTeam").textContent = String(bowlingTeam).toUpperCase();
        }
        if ($("bowlingTeamIcon")) {
            $("bowlingTeamIcon").textContent = isHumanBowling ? "🐧" : "🐂";
        }
        if ($("currentScore")) {
            $("currentScore").textContent = `${state.runs} / ${state.wickets}`;
        }
        if ($("currentOvers")) {
            $("currentOvers").textContent =
                `${Math.floor(state.balls / 6)}.${state.balls % 6} OVERS`;
        }
        if ($("runsNeeded")) {
            const chaser = isHumanBatting ? "PINKY" : "BULL";
            $("runsNeeded").textContent =
                state.target !== null && state.target !== undefined
                    ? `${chaser} NEED ${Math.max(0, state.target - state.runs)}`
                    : `INNINGS ${state.innings || 1}`;
        }
        if ($("humanGesture")) {
            $("humanGesture").textContent = formatMove(state.human_move, "WAITING");
        }
        if ($("aiGesture")) {
            $("aiGesture").textContent = formatMove(state.ai_move, "—");
        }
    }


    // ============================================
    // NORMALIZE BACKEND BALL RESULT
    // ============================================

    function normalizeBallResult(message) {
        const data = message.data || message;
        const nestedResult =
            data.result && typeof data.result === "object"
                ? data.result
                : {};

        return {
            ...data,
            ...nestedResult
        };
    }


    // ============================================
    // BACKEND BALL RESULT
    // ============================================

    function applyBackendBall(message) {
        if (!state || state.is_completed) return;

        const ball = normalizeBallResult(message);
        const runs = Number(ball.runs_scored ?? 0);
        const isOut = Boolean(ball.is_out);

        state.human_move = ball.human_move ?? state.human_move;
        state.ai_move = ball.ai_move ?? state.ai_move;

        if (ball.total_runs !== undefined) {
            state.runs = Number(ball.total_runs);
        }
        if (ball.wickets !== undefined) {
            state.wickets = Number(ball.wickets);
        }

        if (ball.overs !== undefined) {
            const parts = String(ball.overs).split(".");
            state.balls = Number(parts[0]) * 6 + Number(parts[1] || 0);
        } else if (ball.balls_bowled !== undefined) {
            state.balls = Number(ball.balls_bowled);
        }

        if (!isOut) {
            if (runs === 4) state.fours++;
            if (runs === 6) state.sixes++;
            if (runs === 8) state.eights++;
            if (runs === 10) state.tens++;
            state.best = Math.max(state.best, runs);
        }

        if ($("lastDelivery")) {
            $("lastDelivery").textContent = isOut
                ? "OUT!"
                : runs === 0
                    ? "DOT BALL"
                    : `${runs} RUN${runs === 1 ? "" : "S"}`;
        }
        if ($("lastDeliveryDetail")) {
            $("lastDeliveryDetail").textContent =
                `Human: ${formatMove(state.human_move)} · AI: ${formatMove(state.ai_move)}`;
        }
        if ($("gestureMessage")) {
            $("gestureMessage").textContent =
                state.human_move !== null && state.human_move !== undefined
                    ? "Gesture recognized"
                    : "Waiting for camera";
        }

        const battingTeam =
            ball.batting_team ||
            state.batting_team ||
            "Human";

        const bowlingTeam =
            ball.bowling_team ||
            state.bowling_team ||
            (String(battingTeam).toLowerCase() === "human" ? "AI" : "Human");

        if ($("aiStatus")) {
            const strategy =
                ball.ai_info && typeof ball.ai_info.strategy === "string"
                    ? ball.ai_info.strategy.replaceAll("_", " ")
                    : "";
            $("aiStatus").textContent = strategy
                ? strategy.charAt(0).toUpperCase() + strategy.slice(1)
                : String(battingTeam).toLowerCase() === "human"
                    ? "AI bowling"
                    : "AI batting";
        }

        // Trigger character position sync + dynamic ball direction using real backend teams.
        if (window.PinkyHitAnimations) {
            window.PinkyHitAnimations.playDelivery({
                battingTeam,
                bowlingTeam,
                runsScored: runs,
                isOut,
                overs: ball.overs ?? `${Math.floor(state.balls / 6)}.${state.balls % 6}`,
                humanMove: state.human_move,
                aiMove: state.ai_move
            });
        }

        render();

        if (window.ScoreboardUI) {
            window.ScoreboardUI.update({
                ...ball,
                batting_team: battingTeam,
                bowling_team: bowlingTeam,
                fours: state.fours,
                sixes: state.sixes,
                eights: state.eights,
                tens: state.tens
            });
        }
    }


    // ============================================
    // MATCH STATUS (HANDLES INNINGS SWITCHING)
    // ============================================

    function applyBackendStatus(status) {
        if (!state || !status || typeof status !== "object") return;

        const match = status.match_status || {};
        const prevBattingTeam = state.batting_team;

        if (match.current_innings !== undefined && match.current_innings !== null) {
            state.innings = Number(match.current_innings);
        }

        if (match.batting_team) {
            state.batting_team = match.batting_team;
            const isHumanBatting = String(match.batting_team).toLowerCase() === "human";
            const inningsSwitched =
                Boolean(prevBattingTeam) &&
                String(prevBattingTeam).toLowerCase() !== String(match.batting_team).toLowerCase();

            if (
                window.PinkyHitAnimations &&
                typeof window.PinkyHitAnimations.setBattingTeam === "function"
            ) {
                window.PinkyHitAnimations.setBattingTeam(
                    match.batting_team,
                    inningsSwitched,
                    match.bowling_team || state.bowling_team
                );
            }

            if ($("aiStatus")) {
                $("aiStatus").textContent = isHumanBatting ? "AI bowling" : "AI batting";
            }
        }

        if (match.bowling_team) {
            state.bowling_team = match.bowling_team;
        }

        if (match.target !== undefined) {
            state.target = match.target;
            if ($("targetScore")) {
                $("targetScore").textContent = match.target ?? "—";
            }
        }

        if (match.runs !== undefined && match.runs !== null) {
            state.runs = Number(match.runs);
        }
        if (match.wickets !== undefined && match.wickets !== null) {
            state.wickets = Number(match.wickets);
        }
        if (match.balls_bowled !== undefined && match.balls_bowled !== null) {
            state.balls = Number(match.balls_bowled);
        }

        render();
    }


    // ============================================
    // MATCH COMPLETED (NO DUPLICATE NAVIGATION)
    // ============================================

    function finishBackendMatch(message, matchId = null) {
        if (!state) return;

        state.is_completed = true;

        const data = message.data || message;
        const match = data.match || {};
        const summary =
            match.summary ||
            data.match_summary ||
            data.summary ||
            {};

        const firstInnings = summary.first_innings || null;
        const secondInnings = summary.second_innings || null;
        const finalInnings = secondInnings || firstInnings || null;

        const winner = summary.winner || data.winner || "MATCH COMPLETE";
        const winnerUpper = String(winner).toUpperCase();

        const winnerIcon = winnerUpper === "HUMAN"
            ? "🐧"
            : winnerUpper === "AI"
                ? "🐂"
                : "🤝";
        const winnerLabel = winnerUpper === "HUMAN"
            ? "MS. PINKY WINS!"
            : winnerUpper === "AI"
                ? "MR. BULL WINS!"
                : winnerUpper === "TIE"
                    ? "MATCH TIED!"
                    : winnerUpper;

        const finalRuns = Number(
            finalInnings
                ? (finalInnings.total_runs ?? finalInnings.runs ?? state.runs)
                : state.runs
        );
        const finalWickets = Number(
            finalInnings
                ? (finalInnings.wickets ?? state.wickets)
                : state.wickets
        );
        const finalOvers = finalInnings && finalInnings.overs !== undefined
            ? String(finalInnings.overs)
            : `${Math.floor(state.balls / 6)}.${state.balls % 6}`;

        if ($("winnerIcon")) {
            $("winnerIcon").textContent = winnerIcon;
        }
        if ($("winnerName")) {
            $("winnerName").textContent = winnerLabel;
        }
        if ($("winnerText")) {
            $("winnerText").textContent = "MATCH COMPLETED!";
        }
        if ($("resultScore")) {
            $("resultScore").textContent = `${finalRuns} / ${finalWickets}`;
        }
        if ($("resultOvers")) {
            $("resultOvers").textContent = finalOvers;
        }
        if ($("resultWickets")) {
            $("resultWickets").textContent = finalWickets;
        }
        if ($("resultSixes")) {
            $("resultSixes").textContent = state.sixes;
        }
        if ($("resultFours")) {
            $("resultFours").textContent = state.fours;
        }
        if ($("resultEights")) {
            $("resultEights").textContent = state.eights;
        }
        if ($("resultTens")) {
            $("resultTens").textContent = state.tens;
        }
        if ($("resultBest")) {
            $("resultBest").textContent = state.best ? `${state.best} RUNS` : "—";
        }

        // Persist match result to Scoreboard history (deduplicated by matchId).
        if (
            window.ScoreboardUI &&
            typeof window.ScoreboardUI.recordMatch === "function"
        ) {
            window.ScoreboardUI.recordMatch({
                id: matchId || `match_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`,
                winner,
                resultText: winnerLabel,
                firstInnings,
                secondInnings,
                finalScore: finalRuns,
                finalWickets,
                finalOvers,
                fours: state.fours,
                sixes: state.sixes,
                eights: state.eights,
                tens: state.tens,
                difficulty: state.difficulty || "medium",
                totalOvers: state.total_overs ?? null
            });
        }

        return {
            winner,
            winnerLabel,
            firstInnings,
            secondInnings,
            finalRuns,
            finalWickets,
            finalOvers,
            maxWickets: state.max_wickets || 10
        };
    }


    // ============================================
    // RESET MATCH
    // ============================================

    function reset() {
        state = null;

        if ($("aiStatus")) {
            $("aiStatus").textContent = "Opponent ready";
        }
        if ($("lastDelivery")) {
            $("lastDelivery").textContent = "—";
        }
        if ($("lastDeliveryDetail")) {
            $("lastDeliveryDetail").textContent = "Your match is ready";
        }
        if ($("humanGesture")) {
            $("humanGesture").textContent = "WAITING";
        }
        if ($("aiGesture")) {
            $("aiGesture").textContent = "—";
        }

        if (window.PinkyHitAnimations) {
            window.PinkyHitAnimations.reset();
        }
    }


    // ============================================
    // PUBLIC API
    // ============================================

    return {
        setup,
        initializeBackendMatch,
        applyBackendToss,
        applyBackendBall,
        applyBackendStatus,
        finishBackendMatch,
        reset,
        currentState() {
            return state;
        }
    };

})();
