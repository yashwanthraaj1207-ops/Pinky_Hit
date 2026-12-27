/* Pinky Hit 2.0 - Dynamic Ball Direction + Sprite Animation Controller */
(() => {
  const ROOT = "assets/";
  const PINKY_IDLE = `${ROOT}characters/pinky/pinky_idle.png`;
  const PINKY_BOWLING_IDLE = `${ROOT}characters/pinky/pinky_bowling_idle.png`;
  const BULL_IDLE = `${ROOT}characters/bull/bull_idle.png`;
  const BULL_BATTING_IDLE = `${ROOT}characters/bull/bull_batting_idle.png`;

  const pinkyFrames = Array.from({ length: 8 }, (_, i) => `${ROOT}characters/pinky/pinky_frames/frame_${String(i + 1).padStart(2, "0")}.png`);
  const pinkyBowlingFrames = Array.from({ length: 8 }, (_, i) => `${ROOT}characters/pinky/pinky_bowling_frames/frame_${String(i + 1).padStart(2, "0")}.png`);
  const bullFrames = Array.from({ length: 8 }, (_, i) => `${ROOT}characters/bull/bull_frames/frame_${String(i + 1).padStart(2, "0")}.png`);
  const bullBattingFrames = Array.from({ length: 8 }, (_, i) => `${ROOT}characters/bull/bull_batting_frames/frame_${String(i + 1).padStart(2, "0")}.png`);

  // Left-to-right ball frames (trails on LEFT) & right-to-left reversed frames (trails on RIGHT)
  const ballFramesLTR = Array.from({ length: 8 }, (_, i) => `${ROOT}effects/ball/ball_frames/frame_${String(i + 1).padStart(2, "0")}.png`);
  const ballFramesRTL = Array.from({ length: 8 }, (_, i) => `${ROOT}effects/ball/ball_frames%20-%20reversed/frame_${String(i + 1).padStart(2, "0")}.png`);

  // Preload active ball & character sprites once so animations never flicker/blank on first frame.
  function preloadSprites() {
    if (typeof Image !== "function") return;
    [
      PINKY_IDLE, PINKY_BOWLING_IDLE, BULL_IDLE, BULL_BATTING_IDLE,
      ...pinkyFrames, ...pinkyBowlingFrames,
      ...bullFrames, ...bullBattingFrames,
      ...ballFramesLTR, ...ballFramesRTL
    ].forEach(src => {
      const img = new Image();
      img.src = src;
    });
  }
  preloadSprites();

  const POSE_CLASSES = [
    "character-bounce",
    "character-hit",
    "character-bat-swing",
    "character-bowl-action",
    "character-celebrate",
    "character-disappointed"
  ];

  const BALL_ANIM_CLASSES = [
    "ball-flight",
    "ball-result-hit",
    "ball-result-four",
    "ball-result-six",
    "ball-result-out",
    "ball-result-dot"
  ];

  const RELEASE_DELAY_MS = 220;
  const FLIGHT_DURATION_MS = 740;

  let timers = [];
  let sequenceId = 0;
  let charSequenceId = 0;
  let currentBattingTeam = "Human";
  let currentBowlingTeam = "AI";
  let currentBallDirection = "right-to-left";
  let ballState = "HIDDEN";
  let deliveryInProgress = false;
  let deliveryIsOut = false;
  let pendingRoleSwap = null;
  let lastDeliveryKey = null;
  let lastDeliveryAt = 0;

  const el = id => document.getElementById(id);
  const later = (fn, ms) => {
    const t = setTimeout(fn, ms);
    timers.push(t);
    return t;
  };
  const laterChar = (fn, ms) => {
    const myCharSeq = charSequenceId;
    return later(() => {
      if (myCharSeq !== charSequenceId) return;
      fn();
    }, ms);
  };

  function sfx(name) {
    if (window.PinkyAudio && typeof window.PinkyAudio.playSound === "function") {
      window.PinkyAudio.playSound(name);
    }
  }

  function clearTimers() {
    timers.forEach(clearTimeout);
    timers = [];
    sequenceId++;
    charSequenceId++;
    deliveryInProgress = false;
    deliveryIsOut = false;
    pendingRoleSwap = null;
  }

  function setBallState(nextState) {
    ballState = nextState;
    const node = el("stageBall");
    if (!node) return;
    if (typeof node.setAttribute === "function") {
      node.setAttribute("data-ball-state", nextState);
    }
    if (nextState === "HIDDEN") {
      node.classList.remove(...BALL_ANIM_CLASSES);
      node.hidden = true;
    } else {
      node.hidden = false;
    }
  }

  function getBallFramesForDirection(direction) {
    return direction === "left-to-right" ? ballFramesLTR : ballFramesRTL;
  }

  function getOppositeDirection(direction) {
    return direction === "left-to-right" ? "right-to-left" : "left-to-right";
  }

  // ============================================================
  // REUSABLE DYNAMIC BALL DIRECTION CONTROLLER
  // Computes bowler-hand release, pitch bounce, batter contact,
  // and result-exit vectors from real DOM rects (never hardcoded).
  // ============================================================
  const ballDirection = (() => {
    function normalizeTeam(team, fallback = "Human") {
      return String(team || fallback).toLowerCase() === "human" ? "Human" : "AI";
    }

    function compute(battingTeam = currentBattingTeam, bowlingTeam = currentBowlingTeam) {
      const normalizedBat = normalizeTeam(battingTeam, "Human");
      const normalizedBowl = bowlingTeam
        ? normalizeTeam(bowlingTeam, normalizedBat === "Human" ? "AI" : "Human")
        : (normalizedBat === "Human" ? "AI" : "Human");

      const isHumanBatting = normalizedBat === "Human";
      const batterEl = el("batterSlot") || el(isHumanBatting ? "pinkyStage" : "bullStage");
      const bowlerEl = el("bowlerSlot") || el(isHumanBatting ? "bullStage" : "pinkyStage");
      const pitchZone = document.querySelector
        ? document.querySelector(".stage-pitch-zone")
        : null;

      // Default logical vector (used before layout rects exist)
      let startX = isHumanBatting ? 155 : -155;
      let endX = isHumanBatting ? -155 : 155;
      let travelSign = endX >= startX ? 1 : -1;
      let direction = travelSign > 0 ? "left-to-right" : "right-to-left";

      if (
        batterEl && bowlerEl && pitchZone &&
        typeof batterEl.getBoundingClientRect === "function" &&
        typeof bowlerEl.getBoundingClientRect === "function" &&
        typeof pitchZone.getBoundingClientRect === "function"
      ) {
        const pitchRect = pitchZone.getBoundingClientRect();
        const batterRect = batterEl.getBoundingClientRect();
        const bowlerRect = bowlerEl.getBoundingClientRect();

        if (pitchRect.width > 0 && batterRect.width > 0 && bowlerRect.width > 0) {
          const pitchCenter = pitchRect.left + pitchRect.width / 2;
          const batterCenter = batterRect.left + batterRect.width / 2;
          const bowlerCenter = bowlerRect.left + bowlerRect.width / 2;
          travelSign = batterCenter >= bowlerCenter ? 1 : -1;

          // Spawn at bowler's throwing hand; arrive at batter's bat/crease.
          startX = Math.round((bowlerCenter - pitchCenter) + travelSign * (bowlerRect.width * 0.24));
          endX = Math.round((batterCenter - pitchCenter) - travelSign * (batterRect.width * 0.22));
          direction = travelSign > 0 ? "left-to-right" : "right-to-left";
        }
      }

      const q1X = Math.round(startX + (endX - startX) * 0.28);
      const midX = Math.round(startX + (endX - startX) * 0.56);
      const outX = Math.round(endX + travelSign * 85);
      const hitX = Math.round(startX - travelSign * 65);
      const boundaryX = Math.round(startX - travelSign * 240);

      return {
        battingTeam: normalizedBat,
        bowlingTeam: normalizedBowl,
        direction,
        travelSign,
        startX,
        q1X,
        midX,
        endX,
        outX,
        hitX,
        boundaryX
      };
    }

    function update(battingTeam = currentBattingTeam, bowlingTeam = currentBowlingTeam) {
      const info = compute(battingTeam, bowlingTeam);
      currentBallDirection = info.direction;

      const ball = el("stageBall");
      if (ball) {
        if (ball.style && typeof ball.style.setProperty === "function") {
          ball.style.setProperty("--ball-start-x", `${info.startX}px`);
          ball.style.setProperty("--ball-q1-x", `${info.q1X}px`);
          ball.style.setProperty("--ball-mid-x", `${info.midX}px`);
          ball.style.setProperty("--ball-end-x", `${info.endX}px`);
          ball.style.setProperty("--ball-out-x", `${info.outX}px`);
          ball.style.setProperty("--ball-hit-x", `${info.hitX}px`);
          ball.style.setProperty("--ball-boundary-x", `${info.boundaryX}px`);
        }
        if (typeof ball.setAttribute === "function") {
          ball.setAttribute("data-direction", info.direction);
          ball.setAttribute("data-batting-team", info.battingTeam);
          ball.setAttribute("data-bowling-team", info.bowlingTeam);
        }
      }
      return info;
    }

    function getDirection() {
      return currentBallDirection;
    }

    function reset(battingTeam = currentBattingTeam, bowlingTeam = currentBowlingTeam) {
      const info = update(battingTeam, bowlingTeam);
      const ball = el("stageBall");
      if (ball) {
        const frames = getBallFramesForDirection(info.direction);
        ball.src = frames[0];
      }
      setBallState("HIDDEN");
      return info;
    }

    return { compute, update, getDirection, reset };
  })();

  function setStageMessage(text, stateClass = "") {
    const node = el("stageMessage");
    if (!node) return;
    node.textContent = text;
    node.classList.remove("is-four", "is-six", "is-eight", "is-ten", "is-out", "is-dot");
    if (stateClass) {
      node.classList.add(stateClass);
    }
  }

  function clearPoseClasses(node) {
    if (!node) return;
    node.classList.remove(...POSE_CLASSES);
  }

  function applyIdleSprites(isHumanBatting) {
    const pinky = el("pinkyCharacter");
    const bull = el("bullCharacter");
    if (pinky) {
      pinky.src = isHumanBatting ? PINKY_IDLE : PINKY_BOWLING_IDLE;
    }
    if (bull) {
      bull.src = isHumanBatting ? BULL_IDLE : BULL_BATTING_IDLE;
    }
  }

  function executePendingRoleSwap() {
    if (!pendingRoleSwap) return;
    const swap = pendingRoleSwap;
    pendingRoleSwap = null;
    applyRoleSwapImmediate(swap.battingTeam, true, swap.bowlingTeam);
  }

  function placeCharactersByRole(isHumanBatting) {
    const batterSlot = el("batterSlot");
    const bowlerSlot = el("bowlerSlot");
    const pinkyStage = el("pinkyStage");
    const bullStage = el("bullStage");
    if (
      !batterSlot || !bowlerSlot || !pinkyStage || !bullStage ||
      typeof batterSlot.appendChild !== "function" ||
      typeof bowlerSlot.appendChild !== "function"
    ) {
      return;
    }

    const activeBatter = isHumanBatting ? pinkyStage : bullStage;
    const activeBowler = isHumanBatting ? bullStage : pinkyStage;

    // Only reparent when actually changing slots so animations never flicker on new balls/overs.
    if (batterSlot.firstElementChild !== activeBatter) {
      batterSlot.appendChild(activeBatter);
    }
    if (bowlerSlot.firstElementChild !== activeBowler) {
      bowlerSlot.appendChild(activeBowler);
    }
  }

  function applyRoleSwapImmediate(normalizedBat, announceSwap, normalizedBowl) {
    const isHumanBatting = normalizedBat === "Human";
    const changed = normalizedBat !== currentBattingTeam;
    currentBattingTeam = normalizedBat;
    currentBowlingTeam = normalizedBowl;

    const arena = el("stageArena");
    const pinkyStage = el("pinkyStage");
    const bullStage = el("bullStage");
    const pinkyRole = el("pinkyRole");
    const bullRole = el("bullRole");

    // Place characters into the fixed role containers (#batterSlot & #bowlerSlot).
    placeCharactersByRole(isHumanBatting);

    if (arena) {
      arena.classList.toggle("ai-batting", !isHumanBatting);
      if (typeof arena.setAttribute === "function") {
        arena.setAttribute("data-batting-team", normalizedBat);
        arena.setAttribute("data-bowling-team", normalizedBowl);
      }
      if (changed && announceSwap) {
        arena.classList.remove("innings-switched");
        void arena.offsetWidth;
        arena.classList.add("innings-switched");
        later(() => arena.classList.remove("innings-switched"), 460);
      }
    }

    if (pinkyStage) pinkyStage.classList.toggle("is-batter", isHumanBatting);
    if (bullStage) bullStage.classList.toggle("is-batter", !isHumanBatting);
    if (pinkyRole) pinkyRole.textContent = isHumanBatting ? "BATTER" : "BOWLER";
    if (bullRole) bullRole.textContent = isHumanBatting ? "BOWLER" : "BATTER";

    if (changed) {
      if (announceSwap) {
        charSequenceId++;
        clearPoseClasses(el("pinkyCharacter"));
        clearPoseClasses(el("bullCharacter"));
      }
      applyIdleSprites(isHumanBatting);
    }

    if (!deliveryInProgress) {
      ballDirection.reset(normalizedBat, normalizedBowl);
    }

    if (changed && announceSwap) {
      sfx("character_switch");
      setStageMessage(
        isHumanBatting ? "MS. PINKY BATTING!" : "MR. BULL BATTING!",
        "is-dot"
      );
    }
  }

  function setBattingTeam(battingTeam = "Human", announceSwap = false, bowlingTeam = null) {
    const isHumanBatting = String(battingTeam || "Human").toLowerCase() === "human";
    const normalizedBat = isHumanBatting ? "Human" : "AI";
    const normalizedBowl = bowlingTeam
      ? (String(bowlingTeam).toLowerCase() === "human" ? "Human" : "AI")
      : (isHumanBatting ? "AI" : "Human");

    const changed = normalizedBat !== currentBattingTeam;

    // Wait for the active OUT / delivery animation to finish before swapping players!
    if (deliveryInProgress && announceSwap && changed) {
      pendingRoleSwap = { battingTeam: normalizedBat, bowlingTeam: normalizedBowl };
      return;
    }

    applyRoleSwapImmediate(normalizedBat, announceSwap, normalizedBowl);
  }

  function setPose(id, src, className) {
    const node = el(id);
    if (!node) return;
    node.src = src;
    clearPoseClasses(node);
    if (className) {
      void node.offsetWidth;
      node.classList.add(className);
    }
  }

  function animateFrames(id, frames, interval = 105, done) {
    const mySequence = sequenceId;
    const isCharacter = id === "pinkyCharacter" || id === "bullCharacter";
    const myCharSeq = charSequenceId;
    const node = el(id);
    if (!node) return;
    let index = 0;
    node.src = frames[0];
    const tick = () => {
      if (mySequence !== sequenceId) return;
      if (isCharacter && myCharSeq !== charSequenceId) return;
      index++;
      if (index >= frames.length) {
        if (done) done();
        return;
      }
      node.src = frames[index];
      later(tick, interval);
    };
    later(tick, interval);
  }

  function showEffect(kind, duration = 1150) {
    const node = el("scoreEffect");
    if (!node) return;
    const paths = {
      four: `${ROOT}effects/scoring/individual/four.png`,
      six: `${ROOT}effects/scoring/individual/six.png`,
      eight: `${ROOT}effects/scoring/individual/eight.png`,
      ten: `${ROOT}effects/scoring/individual/ten.png`,
      out: `${ROOT}effects/scoring/individual/out.png`
    };
    if (!paths[kind]) return;
    node.src = paths[kind];
    node.classList.remove("effect-show");
    void node.offsetWidth;
    node.classList.add("effect-show");
    later(() => node.classList.remove("effect-show"), duration);
  }

  function showDotBall(duration = 1050) {
    const badge = el("dotBallBadge");
    if (!badge) return;
    badge.classList.remove("show");
    void badge.offsetWidth;
    badge.classList.add("show");
    later(() => badge.classList.remove("show"), duration);
  }

  function launchDeliveryBall(battingTeam, bowlingTeam, outcome) {
    const node = el("stageBall");
    if (!node) return;

    const info = ballDirection.update(battingTeam, bowlingTeam);
    const bowlFrames = getBallFramesForDirection(info.direction);
    const hitFrames = getBallFramesForDirection(getOppositeDirection(info.direction));

    // Start hidden during bowler wind-up so the ball never sits on the pitch early.
    setBallState("HIDDEN");
    node.src = bowlFrames[0];

    const isOut = Boolean(outcome.isOut);
    const runs = Number(outcome.runs || 0);

    // Phase 1: BOWLING — spawn right at bowler's hand on release frame
    later(() => {
      setBallState("BOWLING");
      node.classList.remove(...BALL_ANIM_CLASSES);
      node.src = bowlFrames[0];
      void node.offsetWidth;
      node.classList.add("ball-flight");
      animateFrames("stageBall", bowlFrames, 92);
      sfx("ball_release");
    }, RELEASE_DELAY_MS);

    later(() => sfx("ball_whoosh"), RELEASE_DELAY_MS + 180);
    later(() => sfx("ball_ground"), RELEASE_DELAY_MS + 430);

    // Phase 2: BATTER_INTERACTION -> Phase 3: RESULT_ANIMATION -> Phase 4: HIDDEN
    const contactMs = RELEASE_DELAY_MS + FLIGHT_DURATION_MS;
    later(() => {
      setBallState("BATTER_INTERACTION");
      node.classList.remove(...BALL_ANIM_CLASSES);
      void node.offsetWidth;

      let resultClass = "ball-result-dot";
      let resultFrames = bowlFrames;
      let resultDuration = 480;

      if (isOut) {
        resultClass = "ball-result-out";
        resultFrames = bowlFrames;
        resultDuration = 540;
        knockStumps();
        showEffect("out", 1450);
        sfx("stumps_hit");
        later(() => sfx("wicket"), 120);
      } else if (runs === 0) {
        resultClass = "ball-result-dot";
        resultFrames = bowlFrames;
        resultDuration = 480;
        showDotBall(1050);
        sfx("dot_ball");
      } else if (runs === 4) {
        resultClass = "ball-result-four";
        resultFrames = hitFrames;
        resultDuration = 600;
        showEffect("four");
        sfx("bat_hit");
        sfx(String(battingTeam).toLowerCase() === "human" ? "pinky_batting" : "bull_batting");
        later(() => sfx("ball_boundary"), 90);
        later(() => sfx("four_runs"), 180);
      } else if (runs === 6 || runs === 8 || runs === 10) {
        resultClass = "ball-result-six";
        resultFrames = hitFrames;
        resultDuration = 720;
        showEffect(runs === 6 ? "six" : runs === 8 ? "eight" : "ten", runs === 6 ? 1150 : runs === 8 ? 1300 : 1400);
        sfx("bat_hit");
        sfx(String(battingTeam).toLowerCase() === "human" ? "pinky_batting" : "bull_batting");
        later(() => sfx("ball_boundary"), 90);
        later(() => sfx(runs === 6 ? "six_runs" : runs === 8 ? "eight_runs" : "ten_runs"), 180);
      } else {
        resultClass = "ball-result-hit";
        resultFrames = hitFrames;
        resultDuration = 600;
        sfx("bat_hit");
        sfx(String(battingTeam).toLowerCase() === "human" ? "pinky_batting" : "bull_batting");
        later(() => sfx(runs === 1 ? "run_single" : runs === 2 ? "run_double" : "run_triple"), 140);
      }

      setBallState("RESULT_ANIMATION");
      node.src = resultFrames[0];
      node.classList.add(resultClass);
      animateFrames("stageBall", resultFrames, 76);

      // Phase 4: HIDDEN — clean exit; if an innings switch is queued, wait for OUT! / stumps to finish first
      later(() => {
        setBallState("HIDDEN");
        if (pendingRoleSwap) {
          const waitAfterBallMs = deliveryIsOut ? Math.max(0, 1450 - resultDuration) : 120;
          later(() => {
            deliveryInProgress = false;
            deliveryIsOut = false;
            executePendingRoleSwap();
          }, waitAfterBallMs);
        } else {
          deliveryInProgress = false;
          deliveryIsOut = false;
          ballDirection.reset(currentBattingTeam, currentBowlingTeam);
        }
      }, resultDuration);
    }, contactMs);
  }

  function knockStumps() {
    const stumps = el("stageStumps");
    if (!stumps) return;
    stumps.classList.remove("stumps-fall");
    void stumps.offsetWidth;
    stumps.classList.add("stumps-fall");
    later(() => stumps.classList.remove("stumps-fall"), 1200);
  }

  function playDelivery(result = {}) {
    const battingTeam = result.battingTeam || currentBattingTeam || "Human";
    const isHumanBatting = String(battingTeam).toLowerCase() === "human";
    const bowlingTeam = result.bowlingTeam || (isHumanBatting ? "AI" : "Human");
    const runs = Number(result.runsScored || 0);
    const isOut = Boolean(result.isOut);

    // Prevent duplicate ball animations for repeated identical delivery events.
    const deliveryKey = `${result.overs ?? ""}|${battingTeam}|${result.humanMove ?? ""}|${result.aiMove ?? ""}|${runs}|${isOut}`;
    const now = Date.now();
    if (deliveryKey === lastDeliveryKey && now - lastDeliveryAt < 400) {
      return false;
    }
    lastDeliveryKey = deliveryKey;
    lastDeliveryAt = now;

    // If a deferred innings swap is still waiting when the next delivery starts, apply it first.
    if (pendingRoleSwap) {
      const queuedSwap = pendingRoleSwap;
      pendingRoleSwap = null;
      clearTimers();
      applyRoleSwapImmediate(queuedSwap.battingTeam, true, queuedSwap.bowlingTeam);
    } else {
      clearTimers();
    }
    deliveryInProgress = true;
    deliveryIsOut = isOut;

    const pinky = el("pinkyCharacter");
    const bull = el("bullCharacter");
    const dotBadge = el("dotBallBadge");
    const effect = el("scoreEffect");

    const pinkyRoleIdle = isHumanBatting ? PINKY_IDLE : PINKY_BOWLING_IDLE;
    const bullRoleIdle = isHumanBatting ? BULL_IDLE : BULL_BATTING_IDLE;

    if (pinky) {
      pinky.src = pinkyRoleIdle;
      clearPoseClasses(pinky);
    }
    if (bull) {
      bull.src = bullRoleIdle;
      clearPoseClasses(bull);
    }
    if (dotBadge) dotBadge.classList.remove("show");
    if (effect) effect.classList.remove("effect-show");

    setBattingTeam(isHumanBatting ? "Human" : "AI", false, bowlingTeam);
    launchDeliveryBall(isHumanBatting ? "Human" : "AI", bowlingTeam, { runs, isOut });

    // Role-based bowling sound right as bowler starts wind-up
    sfx(isHumanBatting ? "bull_bowling" : "pinky_bowling");

    if (isOut) {
      setStageMessage("WICKET!", "is-out");
      if (isHumanBatting) {
        animateFrames("bullCharacter", bullFrames, 95, () => setPose("bullCharacter", BULL_IDLE, "character-celebrate"));
        laterChar(() => setPose("pinkyCharacter", PINKY_IDLE, "character-disappointed"), RELEASE_DELAY_MS + FLIGHT_DURATION_MS - 60);
      } else {
        animateFrames("pinkyCharacter", pinkyBowlingFrames, 95, () => setPose("pinkyCharacter", PINKY_BOWLING_IDLE, "character-celebrate"));
        laterChar(() => setPose("bullCharacter", BULL_BATTING_IDLE, "character-disappointed"), RELEASE_DELAY_MS + FLIGHT_DURATION_MS - 60);
      }
      return true;
    }

    if (runs === 0) {
      setStageMessage("DOT BALL!", "is-dot");
      if (isHumanBatting) {
        animateFrames("bullCharacter", bullFrames, 100, () => setPose("bullCharacter", BULL_IDLE));
        laterChar(() => {
          setPose("pinkyCharacter", pinkyFrames[3], "character-bounce");
          laterChar(() => setPose("pinkyCharacter", PINKY_IDLE), 520);
        }, RELEASE_DELAY_MS + FLIGHT_DURATION_MS - 120);
      } else {
        animateFrames("pinkyCharacter", pinkyBowlingFrames, 100, () => setPose("pinkyCharacter", PINKY_BOWLING_IDLE));
        laterChar(() => {
          setPose("bullCharacter", bullBattingFrames[3], "character-bounce");
          laterChar(() => setPose("bullCharacter", BULL_BATTING_IDLE), 520);
        }, RELEASE_DELAY_MS + FLIGHT_DURATION_MS - 120);
      }
      return true;
    }

    if (isHumanBatting) {
      animateFrames("bullCharacter", bullFrames, 90, () => {
        setPose("bullCharacter", BULL_IDLE, runs >= 4 ? "character-disappointed" : "");
      });
      laterChar(() => {
        animateFrames("pinkyCharacter", pinkyFrames, 95, () => {
          setPose("pinkyCharacter", PINKY_IDLE, runs >= 4 ? "character-celebrate" : "character-bounce");
        });
      }, 280);
    } else {
      animateFrames("pinkyCharacter", pinkyBowlingFrames, 90, () => {
        setPose("pinkyCharacter", PINKY_BOWLING_IDLE, runs >= 4 ? "character-disappointed" : "");
      });
      laterChar(() => {
        animateFrames("bullCharacter", bullBattingFrames, 95, () => {
          setPose("bullCharacter", BULL_BATTING_IDLE, runs >= 4 ? "character-celebrate" : "character-bounce");
        });
      }, 280);
    }

    if (runs === 4) {
      setStageMessage("FOUR! BOUNDARY!", "is-four");
    } else if (runs === 6) {
      setStageMessage("SIX! WHAT A HIT!", "is-six");
    } else if (runs === 8) {
      setStageMessage("EIGHT! HUGE HIT!", "is-eight");
    } else if (runs === 10) {
      setStageMessage("TEN! MEGA HIT!", "is-ten");
    } else {
      setStageMessage(`${runs} RUN${runs === 1 ? "" : "S"}!`);
    }
    return true;
  }

  function reset() {
    clearTimers();
    const pinky = el("pinkyCharacter");
    const bull = el("bullCharacter");
    const effect = el("scoreEffect");
    const dotBadge = el("dotBallBadge");
    const stumps = el("stageStumps");
    const arena = el("stageArena");

    if (pinky) {
      pinky.src = PINKY_IDLE;
      pinky.className = "";
    }
    if (bull) {
      bull.src = BULL_IDLE;
      bull.className = "";
    }
    if (effect) {
      effect.classList.remove("effect-show");
      effect.removeAttribute("src");
    }
    if (dotBadge) dotBadge.classList.remove("show");
    if (stumps) stumps.classList.remove("stumps-fall");
    if (arena) arena.classList.remove("innings-switched");

    lastDeliveryKey = null;
    lastDeliveryAt = 0;
    currentBattingTeam = "Human";
    currentBowlingTeam = "AI";
    setBattingTeam("Human", false, "AI");
    applyIdleSprites(true);
    ballDirection.reset("Human", "AI");
    setBallState("HIDDEN");
    setStageMessage("GET READY!");
  }

  // Ensure initial DOM state places characters in their role slots and keeps ball hidden.
  placeCharactersByRole(true);
  setBallState("HIDDEN");

  window.PinkyHitAnimations = {
    playDelivery,
    reset,
    setBattingTeam,
    ballDirection,
    getBallDirection: () => ballDirection.getDirection(),
    getBallState: () => ballState
  };
})();
