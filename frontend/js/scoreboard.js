// ============================================
// PINKY HIT - SCOREBOARD & PERSISTENT HISTORY
// Python Backend Integrated Version
// ============================================

window.ScoreboardUI = (() => {

    const STORAGE_KEY = "pinky_hit_match_history_v1";
    const MAX_HISTORY_ITEMS = 50;

    let scoreboardState = {
        batting_team: "HUMAN",
        bowling_team: "AI",
        total_runs: 0,
        wickets: 0,
        overs: "0.0",
        target: null,
        runs_needed: null,
        fours: 0,
        sixes: 0,
        eights: 0,
        tens: 0
    };


    // ========================================
    // DOM HELPER
    // ========================================

    function set(id, value) {
        const element = document.getElementById(id);
        if (element && value !== undefined && value !== null) {
            element.textContent = value;
        }
    }

    function createEl(tag, className, text) {
        const node = document.createElement(tag);
        if (className) node.className = className;
        if (text !== undefined && text !== null) node.textContent = String(text);
        return node;
    }


    // ========================================
    // LOCALSTORAGE MATCH HISTORY
    // ========================================

    function loadHistory() {
        try {
            const raw = window.localStorage.getItem(STORAGE_KEY);
            if (!raw) return [];
            const parsed = JSON.parse(raw);
            return Array.isArray(parsed) ? parsed : [];
        } catch (error) {
            console.warn("Unable to read saved match history:", error);
            return [];
        }
    }

    function saveHistory(list) {
        try {
            window.localStorage.setItem(
                STORAGE_KEY,
                JSON.stringify(list.slice(0, MAX_HISTORY_ITEMS))
            );
            return true;
        } catch (error) {
            console.warn("Unable to save match history:", error);
            return false;
        }
    }

    function formatInnings(innings) {
        if (!innings || typeof innings !== "object") return null;
        const team = String(innings.batting_team || innings.team || "TEAM").toUpperCase();
        const runs = Number(innings.total_runs ?? innings.runs ?? 0);
        const wickets = Number(innings.wickets ?? 0);
        const overs = innings.overs ?? "0.0";
        return { team, runs, wickets, overs };
    }

    function recordMatch(record) {
        if (!record || typeof record !== "object") return false;

        const id = record.id || `match_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`;
        const history = loadHistory();

        // Prevent duplicate entries if match completion fires more than once.
        if (history.some(item => item && item.id === id)) {
            return false;
        }

        const now = record.timestamp ? new Date(record.timestamp) : new Date();
        const entry = {
            id,
            timestamp: now.toISOString(),
            dateLabel: now.toLocaleString(),
            winner: String(record.winner || "MATCH COMPLETE"),
            resultText: String(record.resultText || "MATCH COMPLETE"),
            firstInnings: formatInnings(record.firstInnings),
            secondInnings: formatInnings(record.secondInnings),
            finalScore: Number(record.finalScore ?? 0),
            finalWickets: Number(record.finalWickets ?? 0),
            finalOvers: String(record.finalOvers ?? "0.0"),
            fours: Number(record.fours ?? 0),
            sixes: Number(record.sixes ?? 0),
            eights: Number(record.eights ?? 0),
            tens: Number(record.tens ?? 0),
            difficulty: String(record.difficulty || "medium").toUpperCase(),
            totalOvers: record.totalOvers ?? null
        };

        history.unshift(entry);
        saveHistory(history);
        renderHistory();
        return true;
    }

    function clearHistory() {
        try {
            window.localStorage.removeItem(STORAGE_KEY);
        } catch (error) {
            console.warn("Unable to clear match history:", error);
        }
        renderHistory();
    }

    function renderHistory() {
        const container = document.getElementById("savedScoreList");
        if (!container) return;

        const history = loadHistory();
        container.textContent = "";

        if (history.length === 0) {
            container.appendChild(
                createEl(
                    "div",
                    "history-empty",
                    "No completed matches yet. Play a match to save your history!"
                )
            );
            return;
        }

        history.forEach(item => {
            const winnerUpper = String(item.winner || "").toUpperCase();
            const statusClass = winnerUpper === "HUMAN"
                ? "is-win"
                : winnerUpper === "AI"
                    ? "is-loss"
                    : "is-tie";

            const card = createEl("article", `history-card ${statusClass}`);

            const top = createEl("div", "history-top");
            const badgeText = winnerUpper === "HUMAN"
                ? "🏆 MS. PINKY WON"
                : winnerUpper === "AI"
                    ? "🐂 MR. BULL WON"
                    : winnerUpper === "TIE"
                        ? "🤝 MATCH TIED"
                        : item.resultText || winnerUpper || "MATCH COMPLETE";
            top.appendChild(createEl("span", "history-winner", badgeText));
            top.appendChild(createEl("span", "history-date", item.dateLabel || item.timestamp || ""));
            card.appendChild(top);

            const scoresRow = createEl("div", "history-scores");
            if (item.firstInnings) {
                scoresRow.appendChild(
                    createEl(
                        "div",
                        "history-inning",
                        `${item.firstInnings.team}: ${item.firstInnings.runs}/${item.firstInnings.wickets} (${item.firstInnings.overs} ov)`
                    )
                );
            }
            if (item.secondInnings) {
                scoresRow.appendChild(
                    createEl(
                        "div",
                        "history-inning",
                        `${item.secondInnings.team}: ${item.secondInnings.runs}/${item.secondInnings.wickets} (${item.secondInnings.overs} ov)`
                    )
                );
            }
            if (!item.firstInnings && !item.secondInnings) {
                scoresRow.appendChild(
                    createEl(
                        "div",
                        "history-inning",
                        `Final: ${item.finalScore ?? 0}/${item.finalWickets ?? 0} (${item.finalOvers ?? "0.0"} ov)`
                    )
                );
            }
            card.appendChild(scoresRow);

            const meta = createEl("div", "history-meta");
            meta.appendChild(createEl("span", "", `4 Runs: ${item.fours ?? 0}`));
            meta.appendChild(createEl("span", "", `6 Runs: ${item.sixes ?? 0}`));
            meta.appendChild(createEl("span", "", `8 Runs: ${item.eights ?? 0}`));
            meta.appendChild(createEl("span", "", `10 Runs: ${item.tens ?? 0}`));
            meta.appendChild(createEl("span", "", `Wkts: ${item.finalWickets ?? 0}`));
            if (item.totalOvers) {
                meta.appendChild(createEl("span", "", `${item.totalOvers} ov match`));
            }
            if (item.difficulty) {
                meta.appendChild(createEl("span", "", `${item.difficulty} AI`));
            }
            card.appendChild(meta);

            container.appendChild(card);
        });
    }


    // ========================================
    // UPDATE LIVE SCOREBOARD
    // ========================================

    function update(data) {
        if (!data) return;

        const source = data.data || data;
        const scoreData = source.summary || source;

        if (scoreData.batting_team || scoreData.team) {
            scoreboardState.batting_team = scoreData.batting_team || scoreData.team;
        }
        if (scoreData.bowling_team) {
            scoreboardState.bowling_team = scoreData.bowling_team;
        }
        if (scoreData.total_runs !== undefined || scoreData.runs !== undefined) {
            scoreboardState.total_runs = Number(scoreData.total_runs ?? scoreData.runs);
        }
        if (scoreData.wickets !== undefined) {
            scoreboardState.wickets = Number(scoreData.wickets);
        }
        if (scoreData.overs !== undefined) {
            scoreboardState.overs = scoreData.overs;
        }
        if (scoreData.target !== undefined) {
            scoreboardState.target = scoreData.target;
        }
        if (scoreData.runs_needed !== undefined) {
            scoreboardState.runs_needed = scoreData.runs_needed;
        }
        if (scoreData.fours !== undefined) {
            scoreboardState.fours = Number(scoreData.fours);
        }
        if (scoreData.sixes !== undefined) {
            scoreboardState.sixes = Number(scoreData.sixes);
        }
        if (scoreData.eights !== undefined) {
            scoreboardState.eights = Number(scoreData.eights);
        }
        if (scoreData.tens !== undefined) {
            scoreboardState.tens = Number(scoreData.tens);
        }

        render();
    }


    // ========================================
    // RENDER LIVE SCOREBOARD
    // ========================================

    function render() {
        const isHumanBatting = String(scoreboardState.batting_team).toLowerCase() === "human";
        const isHumanBowling = String(scoreboardState.bowling_team).toLowerCase() === "human";
        const chaser = isHumanBatting ? "PINKY" : "BULL";

        set("battingTeam", String(scoreboardState.batting_team).toUpperCase());
        set("battingTeamIcon", isHumanBatting ? "🐧" : "🐂");
        set("bowlingTeam", String(scoreboardState.bowling_team).toUpperCase());
        set("bowlingTeamIcon", isHumanBowling ? "🐧" : "🐂");
        set("currentScore", `${scoreboardState.total_runs} / ${scoreboardState.wickets}`);
        set("currentOvers", `${scoreboardState.overs} OVERS`);

        if (scoreboardState.target !== null) {
            set("targetScore", scoreboardState.target);
        }
        if (scoreboardState.runs_needed !== null) {
            set("runsNeeded", `${chaser} NEED ${scoreboardState.runs_needed}`);
        }

        set("resultFours", scoreboardState.fours);
        set("resultSixes", scoreboardState.sixes);
        set("resultEights", scoreboardState.eights);
        set("resultTens", scoreboardState.tens);
    }


    // ========================================
    // RESET LIVE MATCH STATE (PRESERVES SAVED HISTORY)
    // ========================================

    function reset() {
        scoreboardState = {
            batting_team: "HUMAN",
            bowling_team: "AI",
            total_runs: 0,
            wickets: 0,
            overs: "0.0",
            target: null,
            runs_needed: null,
            fours: 0,
            sixes: 0,
            eights: 0,
            tens: 0
        };

        render();
    }


    // ========================================
    // GET CURRENT SCORE
    // ========================================

    function getState() {
        return { ...scoreboardState };
    }

    document.addEventListener("DOMContentLoaded", renderHistory);


    // ========================================
    // PUBLIC API
    // ========================================

    return {
        update,
        render,
        reset,
        getState,
        recordMatch,
        loadHistory,
        clearHistory,
        renderHistory
    };

})();
