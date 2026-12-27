// ============================================================
// PINKY HIT 2.0 — ANNOUNCEMENT ENGINE
// Distinct cinematic overlays for:
//   1. Toss Coin Flip & Winner Announcement
//   2. Match Start Entrance & 3-2-1-PLAY BALL! Countdown
//   3. Final Match Winner Celebration (Pinky Wins / AI Wins / Tie)
// Never touches camera, WebSocket, or backend scoring logic.
// ============================================================

window.PinkyAnnouncements = (() => {
    const COIN_EVEN = [1, 2, 3, 4].map(i => `assets/effects/announcements/coin/even_0${i}.png`);
    const COIN_ODD = [1, 2, 3, 4].map(i => `assets/effects/announcements/coin/odd_0${i}.png`);
    const BANNER_MATCH_BEGINS = "assets/effects/announcements/match_begins.png";
    const BANNER_PINKY_WINS = "assets/effects/announcements/pinky_wins.png";
    const BANNER_AI_WINS = "assets/effects/announcements/ai_wins.png";

    let overlay = null;
    let card = null;
    let timers = [];
    let coinInterval = null;
    let isOpenFlag = false;
    let activeRunId = 0;

    function sfx(name) {
        if (window.PinkyAudio && typeof window.PinkyAudio.playSound === "function") {
            window.PinkyAudio.playSound(name);
        }
    }

    function stopSfx(name) {
        if (window.PinkyAudio && typeof window.PinkyAudio.stopSound === "function") {
            window.PinkyAudio.stopSound(name);
        }
    }

    function clearTimers() {
        timers.forEach(clearTimeout);
        timers = [];
        if (coinInterval !== null) {
            clearInterval(coinInterval);
            coinInterval = null;
        }
        activeRunId++;
    }

    function later(fn, ms, runId) {
        const id = setTimeout(() => {
            if (runId === activeRunId) fn();
        }, ms);
        timers.push(id);
        return id;
    }

    function el(tag, className, text) {
        const node = document.createElement(tag);
        if (className) node.className = className;
        if (text !== undefined && text !== null) node.textContent = String(text);
        return node;
    }

    function ensureOverlay() {
        if (overlay) return overlay;
        overlay = document.getElementById("announcementOverlay");
        if (!overlay) {
            overlay = el("div", "announcement-overlay");
            overlay.id = "announcementOverlay";
            overlay.setAttribute("aria-live", "polite");
            overlay.setAttribute("aria-hidden", "true");

            const backdrop = el("div", "announcement-backdrop");
            card = el("div", "announcement-card");
            card.id = "announcementCard";

            overlay.appendChild(backdrop);
            overlay.appendChild(card);
            document.body.appendChild(overlay);
        } else {
            card = overlay.querySelector(".announcement-card") || overlay;
        }
        return overlay;
    }

    function openCard(themeClass) {
        const node = ensureOverlay();
        card.className = `announcement-card ${themeClass || ""}`.trim();
        card.textContent = "";
        node.classList.add("is-open");
        node.setAttribute("aria-hidden", "false");
        isOpenFlag = true;
        return card;
    }

    function hide() {
        clearTimers();
        stopSfx("coin_flip");
        isOpenFlag = false;
        if (overlay) {
            overlay.classList.remove("is-open");
            overlay.setAttribute("aria-hidden", "true");
        }
    }

    // ------------------------------------------------------------
    // 1. TOSS COIN FLIP & WINNER ANNOUNCEMENT
    // ------------------------------------------------------------
    function playTossSequence({ toss = {}, match = {}, onPhase, onComplete } = {}) {
        clearTimers();
        const runId = activeRunId;
        const container = openCard("theme-toss");

        const humanMove = toss.human_move ?? "—";
        const aiMove = toss.ai_move ?? "—";
        const hasNums = typeof toss.human_move === "number" && typeof toss.ai_move === "number";
        const total = toss.total ?? (hasNums ? toss.human_move + toss.ai_move : "—");
        const resultParity = String(toss.result || "").toUpperCase();
        const winner = String(toss.winner || "");
        const humanWon = winner.toLowerCase() === "human";
        const decision = String(match.decision || "").toLowerCase();
        const decisionText = humanWon
            ? (decision === "bowl" ? "YOU CHOSE TO BOWL FIRST!" : "YOU CHOSE TO BAT FIRST!")
            : (decision === "bowl" ? "MR. BULL CHOSE TO BOWL FIRST!" : "MR. BULL CHOSE TO BAT FIRST!");

        const kicker = el("p", "announcement-kicker", "TOSS IN PROGRESS");
        const title = el("h2", "announcement-title", "FLIPPING THE COIN...");
        const coinStage = el("div", "toss-coin-stage");
        const coinImg = el("img", "toss-coin-img is-spinning");
        coinImg.src = COIN_EVEN[0];
        coinImg.alt = "Toss coin";
        coinStage.appendChild(coinImg);

        // Toss calculation breakdown (revealed after coin flip)
        const mathRow = el("div", "toss-math-row");
        const mkChip = (lbl, val, cls = "") => {
            const c = el("div", `toss-chip ${cls}`.trim());
            c.appendChild(el("small", "", lbl));
            c.appendChild(el("b", "", val));
            return c;
        };
        mathRow.appendChild(mkChip("HUMAN", humanMove));
        mathRow.appendChild(el("span", "toss-operator", "+"));
        mathRow.appendChild(mkChip("AI", aiMove));
        mathRow.appendChild(el("span", "toss-operator", "="));
        mathRow.appendChild(mkChip("TOTAL", total, "is-total"));
        mathRow.appendChild(mkChip("RESULT", resultParity || "—", "is-parity"));

        const decisionBanner = el("div", "toss-decision-banner", decisionText);

        let finished = false;
        const finish = () => {
            if (finished || runId !== activeRunId) return;
            finished = true;
            if (coinInterval !== null) {
                clearInterval(coinInterval);
                coinInterval = null;
            }
            stopSfx("coin_flip");
            if (typeof onComplete === "function") onComplete();
        };

        const skipBtn = el("button", "pixel-btn blue announcement-skip-btn", "CONTINUE ▶");
        skipBtn.addEventListener("click", finish);

        container.appendChild(kicker);
        container.appendChild(title);
        container.appendChild(coinStage);
        container.appendChild(mathRow);
        container.appendChild(decisionBanner);
        container.appendChild(skipBtn);

        if (typeof onPhase === "function") onPhase("TOSS_ANIMATION");
        sfx("coin_flip");

        // Rapid alternating pixel-art coin spin (EVEN + ODD frames)
        const spinSeq = [
            COIN_EVEN[0], COIN_EVEN[1], COIN_EVEN[2], COIN_ODD[3],
            COIN_ODD[0], COIN_ODD[1], COIN_ODD[2], COIN_EVEN[3]
        ];
        let idx = 0;
        coinInterval = setInterval(() => {
            if (runId !== activeRunId) return;
            idx = (idx + 1) % spinSeq.length;
            coinImg.src = spinSeq[idx];
        }, 90);

        // Land on the actual EVEN or ODD face from backend result
        later(() => {
            if (coinInterval !== null) {
                clearInterval(coinInterval);
                coinInterval = null;
            }
            stopSfx("coin_flip");
            sfx("coin_land");
            coinImg.classList.remove("is-spinning");
            coinImg.classList.add("is-landed");
            coinImg.src = resultParity === "ODD" ? COIN_ODD[0] : COIN_EVEN[0];
            mathRow.classList.add("is-visible");
        }, 1250, runId);

        // Reveal winner & bat/bowl decision
        later(() => {
            if (typeof onPhase === "function") onPhase("TOSS_RESULT");
            sfx("toss_result");
            kicker.textContent = humanWon ? "CONGRATULATIONS!" : "TOSS RESULT";
            title.textContent = humanWon ? "YOU WON THE TOSS!" : "MR. BULL WON THE TOSS!";
            decisionBanner.classList.add("is-visible");
            later(() => sfx(humanWon ? "human_toss_win" : "ai_toss_win"), 260, runId);
        }, 1750, runId);

        // Advance smoothly into Match Intro
        later(finish, 3750, runId);
    }

    // ------------------------------------------------------------
    // 2. MATCH START ANNOUNCEMENT & 3-2-1-PLAY BALL! COUNTDOWN
    // ------------------------------------------------------------
    function playMatchIntro({
        battingTeam = "Human",
        bowlingTeam = "AI",
        totalOvers = 5,
        maxWickets = 10,
        difficulty = "medium",
        onComplete
    } = {}) {
        clearTimers();
        const runId = activeRunId;
        const container = openCard("theme-intro");

        const isHumanBatting = String(battingTeam).toLowerCase() === "human";
        const battingLabel = isHumanBatting ? "MS. PINKY IS BATTING!" : "MR. BULL IS BATTING!";
        const bowlingLabel = String(bowlingTeam).toLowerCase() === "human" ? "MS. PINKY BOWLING" : "MR. BULL BOWLING";

        container.appendChild(el("p", "announcement-kicker", "THE MATCH IS ABOUT TO BEGIN!"));

        const banner = el("img", "announcement-banner-img");
        banner.src = BANNER_MATCH_BEGINS;
        banner.alt = "Match Begins!";
        container.appendChild(banner);

        const vsRow = el("div", "intro-versus-row");
        const leftF = el("div", "intro-fighter is-left");
        const pImg = el("img");
        pImg.src = "assets/characters/pinky/pinky_idle.png";
        pImg.alt = "Ms. Pinky";
        leftF.appendChild(pImg);
        leftF.appendChild(el("span", "", "MS. PINKY"));

        const vs = el("div", "intro-vs-badge", "VS");

        const rightF = el("div", "intro-fighter is-right");
        const bImg = el("img");
        bImg.src = "assets/characters/bull/bull_idle.png";
        bImg.alt = "Mr. Bull";
        rightF.appendChild(bImg);
        rightF.appendChild(el("span", "", "MR. BULL"));

        vsRow.appendChild(leftF);
        vsRow.appendChild(vs);
        vsRow.appendChild(rightF);
        container.appendChild(vsRow);

        container.appendChild(el("p", "announcement-subtitle", battingLabel));

        const meta = el("div", "intro-meta-pills");
        meta.appendChild(el("span", "", `🎳 ${bowlingLabel}`));
        meta.appendChild(el("span", "", `◷ ${totalOvers} OVERS`));
        meta.appendChild(el("span", "", `🎯 ${maxWickets} WICKETS`));
        meta.appendChild(el("span", "", `🤖 ${String(difficulty).toUpperCase()} AI`));
        container.appendChild(meta);

        const countdown = el("div", "intro-countdown", "3");
        container.appendChild(countdown);

        let finished = false;
        const finish = () => {
            if (finished || runId !== activeRunId) return;
            finished = true;
            hide();
            if (typeof onComplete === "function") onComplete();
        };

        if (window.PinkyAudio) {
            if (typeof window.PinkyAudio.stopAmbient === "function") {
                window.PinkyAudio.stopAmbient(300);
            }
            if (typeof window.PinkyAudio.playMusic === "function") {
                window.PinkyAudio.playMusic("match_intro", false, 300);
            }
        }

        const steps = [
            { text: "3", ms: 0, isPlay: false, sound: "countdown_3" },
            { text: "2", ms: 620, isPlay: false, sound: "countdown_2" },
            { text: "1", ms: 1240, isPlay: false, sound: "countdown_1" },
            { text: "PLAY BALL!", ms: 1860, isPlay: true, sound: "play_ball" }
        ];

        steps.forEach(step => {
            later(() => {
                countdown.textContent = step.text;
                countdown.classList.remove("is-pop", "is-play");
                void countdown.offsetWidth;
                countdown.classList.add("is-pop");
                if (step.isPlay) countdown.classList.add("is-play");
                sfx(step.sound);
            }, step.ms, runId);
        });

        later(finish, 2650, runId);
    }

    // ------------------------------------------------------------
    // 3. FINAL MATCH WINNER CELEBRATION
    // ------------------------------------------------------------
    function computeWinningMargin(firstInnings, secondInnings, winner, maxWickets = 10) {
        if (!firstInnings || !secondInnings) return "MATCH COMPLETED";
        const firstRuns = Number(firstInnings.total_runs ?? firstInnings.runs ?? 0);
        const secondRuns = Number(secondInnings.total_runs ?? secondInnings.runs ?? 0);
        const secondWkts = Number(secondInnings.wickets ?? 0);
        const wUpper = String(winner || "").toUpperCase();

        if (wUpper === "TIE" || firstRuns === secondRuns) {
            return "SCORES LEVEL — IT'S A TIE!";
        }
        if (secondRuns > firstRuns) {
            const wktsLeft = Math.max(1, Number(maxWickets || 10) - secondWkts);
            return `WON BY ${wktsLeft} WICKET${wktsLeft === 1 ? "" : "S"}`;
        }
        const runDiff = Math.max(1, firstRuns - secondRuns);
        return `WON BY ${runDiff} RUN${runDiff === 1 ? "" : "S"}`;
    }

    function playWinnerAnnouncement({
        winner = "TIE",
        firstInnings = null,
        secondInnings = null,
        maxWickets = 10,
        fallbackRuns = 0,
        fallbackWickets = 0,
        fallbackOvers = "0.0",
        onComplete
    } = {}) {
        clearTimers();
        const runId = activeRunId;
        const wUpper = String(winner || "TIE").toUpperCase();
        const isHumanWin = wUpper === "HUMAN";
        const isAiWin = wUpper === "AI";
        const theme = isHumanWin ? "theme-victory" : isAiWin ? "theme-loss" : "theme-tie";
        const container = openCard(theme);

        if (window.PinkyAudio) {
            if (typeof window.PinkyAudio.stopMusic === "function") {
                window.PinkyAudio.stopMusic(300);
            }
            if (typeof window.PinkyAudio.stopAmbient === "function") {
                window.PinkyAudio.stopAmbient(250);
            }
        }
        if (isHumanWin) {
            sfx("victory");
            later(() => sfx("trophy_celebration"), 480, runId);
        } else if (isAiWin) {
            sfx("ai_victory");
        } else {
            sfx("match_draw");
        }

        // Celebration confetti sparkles on Human victory
        if (isHumanWin) {
            const confetti = el("div", "celebration-confetti");
            const colors = ["#ffe066", "#65e8ff", "#ff9fb3", "#ffffff", "#7dffb8"];
            for (let i = 0; i < 20; i++) {
                const spark = el("span", "confetti-spark");
                spark.style.left = `${(i * 5 + 3) % 98}%`;
                spark.style.background = colors[i % colors.length];
                spark.style.setProperty("--delay", `${(i % 7) * 0.24}s`);
                confetti.appendChild(spark);
            }
            container.appendChild(confetti);
        }

        const kickerText = isHumanWin
            ? "VICTORY!"
            : isAiWin
                ? "BETTER LUCK NEXT TIME!"
                : "WHAT A THRILLER!";
        container.appendChild(el("p", "announcement-kicker", kickerText));

        if (isHumanWin || isAiWin) {
            const banner = el("img", "announcement-banner-img");
            banner.src = isHumanWin ? BANNER_PINKY_WINS : BANNER_AI_WINS;
            banner.alt = isHumanWin ? "Pinky Wins!" : "AI Wins!";
            container.appendChild(banner);
        } else {
            container.appendChild(el("div", "winner-tie-emblem", "🏆🤝❄️"));
            container.appendChild(el("h2", "announcement-title", "IT'S A TIE!"));
        }

        const marginText = computeWinningMargin(firstInnings, secondInnings, winner, maxWickets);
        container.appendChild(el("div", "winner-margin-pill", marginText));

        const scoresGrid = el("div", "winner-scores-grid");
        const addScoreBox = (innings) => {
            if (!innings) return;
            const team = String(innings.batting_team || innings.team || "TEAM").toUpperCase();
            const runs = Number(innings.total_runs ?? innings.runs ?? 0);
            const wkts = Number(innings.wickets ?? 0);
            const ov = innings.overs ?? "0.0";
            const box = el("div", "winner-score-box");
            box.appendChild(el("small", "", `${team} INNINGS`));
            box.appendChild(el("b", "", `${runs} / ${wkts} (${ov})`));
            scoresGrid.appendChild(box);
        };
        if (firstInnings || secondInnings) {
            addScoreBox(firstInnings);
            addScoreBox(secondInnings);
        } else {
            const box = el("div", "winner-score-box");
            box.appendChild(el("small", "", "FINAL SCORE"));
            box.appendChild(el("b", "", `${fallbackRuns} / ${fallbackWickets} (${fallbackOvers})`));
            scoresGrid.appendChild(box);
        }
        container.appendChild(scoresGrid);

        let finished = false;
        const finish = () => {
            if (finished || runId !== activeRunId) return;
            finished = true;
            hide();
            if (typeof onComplete === "function") onComplete();
        };

        const viewBtn = el("button", "pixel-btn gold announcement-skip-btn", "VIEW SCOREBOARD ▶");
        viewBtn.addEventListener("click", finish);
        container.appendChild(viewBtn);

        later(finish, 3000, runId);
    }

    return {
        playTossSequence,
        playMatchIntro,
        playWinnerAnnouncement,
        computeWinningMargin,
        hide,
        isRunning: () => isOpenFlag
    };
})();
