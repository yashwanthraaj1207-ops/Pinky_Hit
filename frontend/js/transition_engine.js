// ============================================================
// PINKY HIT 2.0 — WINTER CRYSTAL TRANSITION ENGINE
// Dedicated ~880ms ice crystal + snow burst screen transition.
// Never touches camera, WebSocket, or match session state.
// ============================================================

window.PinkyTransitions = (() => {
    const TOTAL_DURATION = 880;
    const SWAP_AT_MS = 380;
    const PARTICLE_COUNT = 16;
    const SPARKLE_COUNT = 8;

    let overlay = null;
    let crystalCore = null;
    let crystalImage = null;
    let particleLayer = null;
    let isRunningFlag = false;
    let swapTimer = null;
    let endTimer = null;
    let audioTimers = [];

    function sfx(name) {
        if (window.PinkyAudio && typeof window.PinkyAudio.playSound === "function") {
            window.PinkyAudio.playSound(name);
        }
    }

    function clearAudioTimers() {
        audioTimers.forEach(clearTimeout);
        audioTimers = [];
    }

    function prefersReducedMotion() {
        return Boolean(
            window.matchMedia &&
            window.matchMedia("(prefers-reduced-motion: reduce)").matches
        );
    }

    function buildParticles() {
        if (!particleLayer || particleLayer.childElementCount > 0) return;

        // 16 outward snow burst pixel flakes
        for (let i = 0; i < PARTICLE_COUNT; i++) {
            const angle = (Math.PI * 2 * i) / PARTICLE_COUNT + ((i % 2) * 0.14);
            const distance = 120 + (i % 3) * 58;
            const tx = Math.round(Math.cos(angle) * distance);
            const ty = Math.round(Math.sin(angle) * distance);
            const size = 6 + (i % 3) * 3;
            const delay = (0.12 + (i % 4) * 0.035).toFixed(3);
            const rot = (i % 2 === 0 ? 1 : -1) * (120 + (i % 3) * 60);

            const dot = document.createElement("span");
            dot.className = "snow-burst-particle";
            dot.style.setProperty("--tx", `${tx}px`);
            dot.style.setProperty("--ty", `${ty}px`);
            dot.style.setProperty("--size", `${size}px`);
            dot.style.setProperty("--delay", `${delay}s`);
            dot.style.setProperty("--rot", `${rot}deg`);
            particleLayer.appendChild(dot);
        }

        // 8 bright four-point sparkles
        for (let i = 0; i < SPARKLE_COUNT; i++) {
            const angle = (Math.PI * 2 * i) / SPARKLE_COUNT + Math.PI / SPARKLE_COUNT;
            const distance = 88 + (i % 2) * 76;
            const tx = Math.round(Math.cos(angle) * distance);
            const ty = Math.round(Math.sin(angle) * distance);
            const size = 12 + (i % 2) * 6;
            const delay = (0.18 + (i % 3) * 0.05).toFixed(3);

            const star = document.createElement("span");
            star.className = "snow-burst-particle is-sparkle";
            star.style.setProperty("--tx", `${tx}px`);
            star.style.setProperty("--ty", `${ty}px`);
            star.style.setProperty("--size", `${size}px`);
            star.style.setProperty("--delay", `${delay}s`);
            star.style.setProperty("--rot", "90deg");
            particleLayer.appendChild(star);
        }
    }

    function ensureOverlay() {
        if (overlay) return overlay;

        overlay = document.getElementById("crystalTransition");
        if (!overlay) {
            overlay = document.createElement("div");
            overlay.id = "crystalTransition";
            overlay.className = "crystal-transition";
            overlay.setAttribute("aria-hidden", "true");

            const backdrop = document.createElement("div");
            backdrop.className = "crystal-backdrop";

            const glow = document.createElement("div");
            glow.className = "crystal-glow";

            const ring = document.createElement("div");
            ring.className = "crystal-frost-ring";

            crystalCore = document.createElement("div");
            crystalCore.className = "crystal-core";

            crystalImage = document.createElement("img");
            crystalImage.id = "transitionCrystalImg";
            crystalImage.className = "crystal-image";
            crystalImage.src = "assets/effects/transitions/ice_crystal.png";
            crystalImage.alt = "";
            crystalImage.addEventListener("error", () => {
                if (crystalCore) crystalCore.classList.add("use-fallback");
            });

            const fallback = document.createElement("div");
            fallback.className = "crystal-fallback";

            crystalCore.appendChild(crystalImage);
            crystalCore.appendChild(fallback);

            particleLayer = document.createElement("div");
            particleLayer.className = "crystal-particles";

            overlay.appendChild(backdrop);
            overlay.appendChild(glow);
            overlay.appendChild(ring);
            overlay.appendChild(crystalCore);
            overlay.appendChild(particleLayer);
            document.body.appendChild(overlay);
        } else {
            crystalCore = overlay.querySelector(".crystal-core");
            crystalImage = overlay.querySelector("#transitionCrystalImg");
            particleLayer = overlay.querySelector(".crystal-particles");
            if (crystalImage) {
                crystalImage.addEventListener("error", () => {
                    if (crystalCore) crystalCore.classList.add("use-fallback");
                });
            }
        }

        buildParticles();
        return overlay;
    }

    function play(onSwap) {
        if (isRunningFlag) {
            return false;
        }

        if (prefersReducedMotion()) {
            sfx("screen_reveal");
            if (typeof onSwap === "function") onSwap();
            return true;
        }

        const node = ensureOverlay();
        isRunningFlag = true;

        node.classList.remove("is-active");
        // Force reflow so consecutive transitions restart cleanly from frame 0.
        void node.offsetWidth;
        node.classList.add("is-active");

        if (swapTimer !== null) clearTimeout(swapTimer);
        if (endTimer !== null) clearTimeout(endTimer);
        clearAudioTimers();

        // Synchronized winter crystal transition audio sequence
        sfx("crystal_appear");
        audioTimers.push(setTimeout(() => sfx("ice_sparkle"), 60));
        audioTimers.push(setTimeout(() => sfx("snow_burst"), 140));
        audioTimers.push(setTimeout(() => sfx("frost_freeze"), 230));
        audioTimers.push(setTimeout(() => sfx("crystal_dissolve"), 500));

        swapTimer = setTimeout(() => {
            swapTimer = null;
            sfx("screen_reveal");
            if (typeof onSwap === "function") {
                onSwap();
            }
        }, SWAP_AT_MS);

        endTimer = setTimeout(() => {
            endTimer = null;
            clearAudioTimers();
            node.classList.remove("is-active");
            isRunningFlag = false;
        }, TOTAL_DURATION);

        return true;
    }

    function isRunning() {
        return isRunningFlag;
    }

    return { play, isRunning };
})();
