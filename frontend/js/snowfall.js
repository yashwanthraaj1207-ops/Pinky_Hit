// ============================================================
// PINKY HIT 2.0 — HOME SCREEN SNOWFALL CONTROLLER
// Lightweight CSS-driven animated snowfall exclusively for #homeScreen.
// Pauses automatically on other screens; never duplicates particles.
// ============================================================

window.PinkySnowfall = (() => {
    const CONTAINER_ID = "homeSnowfall";
    const FLAKE_COUNT = 30;
    const CRYSTAL_COUNT = 6;

    let container = null;
    let built = false;
    let active = false;

    function prefersReducedMotion() {
        return Boolean(
            window.matchMedia &&
            window.matchMedia("(prefers-reduced-motion: reduce)").matches
        );
    }

    // Deterministic pseudo-random helper for balanced, pleasant distribution.
    function seeded(seed) {
        const x = Math.sin(seed * 9301 + 49297) * 233280;
        return x - Math.floor(x);
    }

    function buildParticles() {
        if (!container || built || container.childElementCount > 0) return;

        const frag = document.createDocumentFragment
            ? document.createDocumentFragment()
            : container;

        // 30 layered snow flakes (background slow, midground sway, foreground fast)
        for (let i = 0; i < FLAKE_COUNT; i++) {
            const flake = document.createElement("span");
            const r1 = seeded(i + 1);
            const r2 = seeded(i + 101);
            const r3 = seeded(i + 211);
            const r4 = seeded(i + 307);

            const tier = i < 14 ? "is-far" : (i < 24 ? "is-mid" : "is-near");
            const size = tier === "is-far"
                ? (2 + r1 * 1.8).toFixed(1)
                : tier === "is-mid"
                    ? (3.4 + r1 * 2).toFixed(1)
                    : (5 + r1 * 2.4).toFixed(1);
            const duration = tier === "is-far"
                ? (12 + r2 * 6).toFixed(2)
                : tier === "is-mid"
                    ? (8.5 + r2 * 4).toFixed(2)
                    : (6 + r2 * 3).toFixed(2);
            const sway = ((r3 > 0.5 ? 1 : -1) * (14 + r3 * 24)).toFixed(0);
            const left = (2 + r4 * 96).toFixed(2);
            const delay = (-(r2 * Number(duration))).toFixed(2);
            const opacity = tier === "is-far"
                ? (0.34 + r1 * 0.2).toFixed(2)
                : tier === "is-mid"
                    ? (0.48 + r1 * 0.22).toFixed(2)
                    : (0.62 + r1 * 0.22).toFixed(2);

            flake.className = `home-flake ${tier}`;
            flake.style.left = `${left}%`;
            flake.style.setProperty("--flake-size", `${size}px`);
            flake.style.setProperty("--fall-duration", `${duration}s`);
            flake.style.setProperty("--fall-delay", `${delay}s`);
            flake.style.setProperty("--sway-x", `${sway}px`);
            flake.style.setProperty("--flake-opacity", opacity);

            frag.appendChild(flake);
        }

        // 6 occasional glowing cyan/white pixel ice crystals
        for (let i = 0; i < CRYSTAL_COUNT; i++) {
            const crystal = document.createElement("span");
            const r1 = seeded(i + 501);
            const r2 = seeded(i + 613);
            const left = (8 + (i * 16.5) + (r1 - 0.5) * 6).toFixed(1);
            const size = (8 + r2 * 4).toFixed(1);
            const duration = (11 + r1 * 5).toFixed(2);
            const delay = (-(i * 2.1)).toFixed(2);

            crystal.className = "home-flake is-crystal";
            crystal.style.left = `${left}%`;
            crystal.style.setProperty("--flake-size", `${size}px`);
            crystal.style.setProperty("--fall-duration", `${duration}s`);
            crystal.style.setProperty("--fall-delay", `${delay}s`);
            crystal.style.setProperty("--sway-x", `${(i % 2 === 0 ? 1 : -1) * 20}px`);
            crystal.style.setProperty("--flake-opacity", "0.78");

            frag.appendChild(crystal);
        }

        if (frag !== container) {
            container.appendChild(frag);
        }
        built = true;
    }

    function init() {
        const home = document.getElementById("homeScreen");
        if (!home) return;

        container = document.getElementById(CONTAINER_ID);
        if (!container) {
            container = document.createElement("div");
            container.id = CONTAINER_ID;
            container.className = "home-snowfall";
            container.setAttribute("aria-hidden", "true");
            home.insertBefore(container, home.firstChild);
        }

        buildParticles();

        if (home.classList.contains("active")) {
            start();
        } else {
            pause();
        }
    }

    function start() {
        if (!container) {
            init();
            return;
        }
        active = true;
        container.classList.remove("is-paused");
        if (prefersReducedMotion()) {
            container.classList.add("is-static");
        } else {
            container.classList.remove("is-static");
        }
    }

    function pause() {
        active = false;
        if (container) {
            container.classList.add("is-paused");
        }
    }

    return {
        init,
        start,
        pause,
        isActive: () => active
    };
})();

document.addEventListener("DOMContentLoaded", () => {
    if (window.PinkySnowfall) {
        window.PinkySnowfall.init();
    }
});
