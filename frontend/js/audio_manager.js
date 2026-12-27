// ============================================================
// PINKY HIT 2.0 — CENTRALIZED AUDIO MANAGER
// Verified manifest of all 63 synthesized & uploaded assets under assets/sound/.
// Handles autoplay unlocking, music fading, SFX polyphony, cooldowns,
// mute/toggles, localStorage persistence, and graceful error recovery.
// ============================================================

window.PinkyAudio = (() => {
    const STORAGE_KEY = "pinky_hit_audio_settings_v1";
    const ROOT = "assets/sound/";

    // Exact verified manifest matching files on disk under game_engine/assets/sound/.
    const MANIFEST = Object.freeze({
        // Music
        home_theme: `${ROOT}music/home_theme.mp3`,
        match_theme: `${ROOT}music/match_theme.mp3`,

        // Announcements
        match_intro: `${ROOT}announcements/match_intro.mp3`,
        countdown_3: `${ROOT}announcements/countdown_3.wav`,
        countdown_2: `${ROOT}announcements/countdown_2.wav`,
        countdown_1: `${ROOT}announcements/countdown_1.wav`,
        play_ball: `${ROOT}announcements/play_ball.wav`,
        innings_start: `${ROOT}announcements/innings_start.wav`,
        innings_complete: `${ROOT}announcements/innings_complete.wav`,
        target_chase: `${ROOT}announcements/target_chase.wav`,
        victory: `${ROOT}announcements/victory.wav`,
        ai_victory: `${ROOT}announcements/ai_victory.wav`,
        match_draw: `${ROOT}announcements/match_draw.wav`,
        trophy_celebration: `${ROOT}announcements/trophy_celebration.wav`,
        result_screen: `${ROOT}announcements/result_screen.wav`,

        // Characters
        pinky_batting: `${ROOT}characters/pinky_batting.wav`,
        pinky_bowling: `${ROOT}characters/pinky_bowling.wav`,
        bull_batting: `${ROOT}characters/bull_batting.wav`,
        bull_bowling: `${ROOT}characters/bull_bowling.wav`,
        character_switch: `${ROOT}characters/character_switch.wav`,

        // Gameplay
        ball_release: `${ROOT}gameplay/ball_release.wav`,
        ball_whoosh: `${ROOT}gameplay/ball_whoosh.wav`,
        bat_hit: `${ROOT}gameplay/bat_hit.wav`,
        ball_ground: `${ROOT}gameplay/ball_ground.wav`,
        ball_boundary: `${ROOT}gameplay/ball_boundary.wav`,
        stumps_hit: `${ROOT}gameplay/stumps_hit.wav`,
        dot_ball: `${ROOT}gameplay/dot_ball.wav`,
        run_single: `${ROOT}gameplay/run_single.wav`,
        run_double: `${ROOT}gameplay/run_double.wav`,
        run_triple: `${ROOT}gameplay/run_triple.wav`,

        // Scoring
        four_runs: `${ROOT}scoring/four_runs.wav`,
        six_runs: `${ROOT}scoring/six_runs.wav`,
        eight_runs: `${ROOT}scoring/eight_runs.wav`,
        ten_runs: `${ROOT}scoring/ten_runs.wav`,
        wicket: `${ROOT}scoring/wicket.wav`,

        // System
        camera_ready: `${ROOT}system/camera_ready.wav`,
        camera_error: `${ROOT}system/camera_error.wav`,
        gesture_detected: `${ROOT}system/gesture_detected.wav`,
        gesture_confirmed: `${ROOT}system/gesture_confirmed.wav`,
        gesture_invalid: `${ROOT}system/gesture_invalid.wav`,
        backend_connected: `${ROOT}system/backend_connected.wav`,
        backend_disconnected: `${ROOT}system/backend_disconnected.wav`,

        // Toss
        toss_start: `${ROOT}toss/toss_start.wav`,
        coin_flip: `${ROOT}toss/coin_flip.wav`,
        coin_land: `${ROOT}toss/coin_land.wav`,
        toss_result: `${ROOT}toss/toss_result.wav`,
        human_toss_win: `${ROOT}toss/human_toss_win.wav`,
        ai_toss_win: `${ROOT}toss/ai_toss_win.wav`,

        // Transitions
        crystal_appear: `${ROOT}transitions/crystal_appear.wav`,
        ice_sparkle: `${ROOT}transitions/ice_sparkle.wav`,
        snow_burst: `${ROOT}transitions/snow_burst.wav`,
        frost_freeze: `${ROOT}transitions/frost_freeze.wav`,
        crystal_dissolve: `${ROOT}transitions/crystal_dissolve.wav`,
        screen_reveal: `${ROOT}transitions/screen_reveal.wav`,

        // UI
        button_hover: `${ROOT}ui/button_hover.wav`,
        button_click: `${ROOT}ui/button_click.wav`,
        button_back: `${ROOT}ui/button_back.wav`,
        button_disabled: `${ROOT}ui/button_disabled.wav`,
        team_button: `${ROOT}ui/team_button.wav`,
        scoreboard_button: `${ROOT}ui/scoreboard_button.wav`,
        play_button: `${ROOT}ui/play_button.wav`,
        settings_button: `${ROOT}ui/settings_button.wav`,
        pinky_hit_voice: `${ROOT}ui/pinky_pinky_voice.wav`
    });

    const DEFAULT_SETTINGS = Object.freeze({
        masterVolume: 0.8,
        musicVolume: 0.52,
        sfxVolume: 0.85,
        muted: false,
        musicEnabled: true,
        sfxEnabled: true
    });

    // Sounds that should never overlap themselves.
    const SINGLE_INSTANCE_SOUNDS = new Set([
        "button_hover", "coin_flip", "toss_start", "toss_result",
        "human_toss_win", "ai_toss_win", "countdown_3", "countdown_2",
        "countdown_1", "play_ball", "innings_start", "innings_complete",
        "target_chase", "victory", "ai_victory", "match_draw",
        "trophy_celebration", "result_screen", "camera_ready", "camera_error",
        "backend_connected", "backend_disconnected", "gesture_invalid",
        "character_switch", "crystal_appear", "crystal_dissolve", "pinky_hit_voice"
    ]);

    const DEFAULT_COOLDOWNS = {
        button_hover: 90,
        button_click: 55,
        button_disabled: 140,
        pinky_hit_voice: 120,
        gesture_detected: 350,
        gesture_invalid: 400,
        camera_ready: 1000,
        camera_error: 1000,
        backend_connected: 800,
        backend_disconnected: 800
    };

    const PRELOAD_KEYS = [
        "button_hover", "button_click", "button_back", "button_disabled",
        "team_button", "scoreboard_button", "play_button", "settings_button",
        "pinky_hit_voice",
        "crystal_appear", "ice_sparkle", "snow_burst", "frost_freeze",
        "crystal_dissolve", "screen_reveal",
        "toss_start", "coin_flip", "coin_land", "toss_result",
        "human_toss_win", "ai_toss_win",
        "countdown_3", "countdown_2", "countdown_1", "play_ball",
        "ball_release", "ball_whoosh", "bat_hit", "ball_ground",
        "ball_boundary", "stumps_hit", "dot_ball",
        "run_single", "run_double", "run_triple",
        "four_runs", "six_runs", "eight_runs", "ten_runs", "wicket",
        "pinky_batting", "pinky_bowling", "bull_batting", "bull_bowling",
        "character_switch", "innings_start", "innings_complete", "target_chase",
        "victory", "ai_victory", "match_draw", "trophy_celebration", "result_screen",
        "camera_ready", "camera_error", "gesture_detected",
        "gesture_confirmed", "gesture_invalid",
        "backend_connected", "backend_disconnected"
    ];

    let settings = loadSettings();
    let unlocked = false;
    let preloaded = false;
    let unlockBound = false;

    const sfxCache = new Map();
    const activeSingle = new Map();
    const playingSfx = new Set();
    const lastPlayedAt = new Map();
    const brokenKeys = new Set();

    let musicEl = null;
    let activeMusicName = null;
    let desiredMusic = null; // { name, loop }
    let musicFadeTimer = null;

    let ambientEl = null;
    let activeAmbientName = null;
    let desiredAmbient = null; // { name, loop }
    let ambientFadeTimer = null;

    const hasAudioAPI = () => typeof Audio === "function";

    function clamp01(value, fallback = 0.8) {
        const num = Number(value);
        if (!Number.isFinite(num)) return fallback;
        return Math.max(0, Math.min(1, num));
    }

    function loadSettings() {
        try {
            const raw = window.localStorage.getItem(STORAGE_KEY);
            if (!raw) return { ...DEFAULT_SETTINGS };
            const parsed = JSON.parse(raw);
            if (!parsed || typeof parsed !== "object") return { ...DEFAULT_SETTINGS };
            return {
                masterVolume: clamp01(parsed.masterVolume, DEFAULT_SETTINGS.masterVolume),
                musicVolume: clamp01(parsed.musicVolume, DEFAULT_SETTINGS.musicVolume),
                sfxVolume: clamp01(parsed.sfxVolume, DEFAULT_SETTINGS.sfxVolume),
                muted: Boolean(parsed.muted),
                musicEnabled: parsed.musicEnabled !== undefined ? Boolean(parsed.musicEnabled) : true,
                sfxEnabled: parsed.sfxEnabled !== undefined ? Boolean(parsed.sfxEnabled) : true
            };
        } catch {
            return { ...DEFAULT_SETTINGS };
        }
    }

    function saveSettings() {
        try {
            window.localStorage.setItem(STORAGE_KEY, JSON.stringify(settings));
        } catch {
            // Ignore storage quota/privacy errors gracefully.
        }
    }

    function effectiveMusicVolume(mult = 1) {
        if (settings.muted || !settings.musicEnabled) return 0;
        return clamp01(settings.masterVolume * settings.musicVolume * mult, 0);
    }

    function effectiveSfxVolume(mult = 1) {
        if (settings.muted || !settings.sfxEnabled) return 0;
        return clamp01(settings.masterVolume * settings.sfxVolume * mult, 0);
    }

    function createAudioElement(key, loop = false) {
        if (!hasAudioAPI() || brokenKeys.has(key)) return null;
        const src = MANIFEST[key];
        if (!src) {
            console.warn(`PinkyAudio: unknown sound key "${key}".`);
            return null;
        }
        try {
            const el = new Audio();
            el.src = src;
            el.preload = "auto";
            el.loop = Boolean(loop);
            el.addEventListener("error", () => {
                brokenKeys.add(key);
            }, { once: true });
            return el;
        } catch {
            brokenKeys.add(key);
            return null;
        }
    }

    function preload() {
        if (preloaded || !hasAudioAPI()) return;
        preloaded = true;
        PRELOAD_KEYS.forEach(key => {
            if (!sfxCache.has(key) && MANIFEST[key]) {
                const el = createAudioElement(key, false);
                if (el) sfxCache.set(key, el);
            }
        });
    }

    function clearFade(channel) {
        if (channel === "music" && musicFadeTimer !== null) {
            clearInterval(musicFadeTimer);
            musicFadeTimer = null;
        }
        if (channel === "ambient" && ambientFadeTimer !== null) {
            clearInterval(ambientFadeTimer);
            ambientFadeTimer = null;
        }
    }

    function fadeVolume(el, target, durationMs, channel, onDone) {
        if (!el) {
            if (onDone) onDone();
            return;
        }
        clearFade(channel);
        const start = Number.isFinite(el.volume) ? el.volume : 0;
        const ms = Math.max(0, Number(durationMs) || 0);
        if (ms === 0 || Math.abs(target - start) < 0.01) {
            el.volume = clamp01(target, 0);
            if (onDone) onDone();
            return;
        }
        const steps = Math.max(4, Math.round(ms / 30));
        let step = 0;
        let timer = null;
        timer = setInterval(() => {
            step++;
            const t = Math.min(1, step / steps);
            el.volume = clamp01(start + (target - start) * t, 0);
            if (t >= 1) {
                if (timer !== null) clearInterval(timer);
                if (channel === "music") musicFadeTimer = null;
                if (channel === "ambient") ambientFadeTimer = null;
                if (onDone) onDone();
            }
        }, 30);
        if (channel === "music") musicFadeTimer = timer;
        if (channel === "ambient") ambientFadeTimer = timer;
    }

    function safePlay(el) {
        if (!el || typeof el.play !== "function") return;
        try {
            const p = el.play();
            if (p && typeof p.catch === "function") {
                p.catch(() => {
                    // Browser autoplay policy blocked playback until next gesture.
                });
            }
        } catch {
            // Swallow playback errors to keep gameplay uninterrupted.
        }
    }

    function unlock() {
        if (unlocked) return;
        unlocked = true;
        preload();
        if (desiredMusic && !settings.muted && settings.musicEnabled) {
            startMusicNow(desiredMusic.name, desiredMusic.loop, 500, desiredMusic.rate);
        }
        if (desiredAmbient && !settings.muted && settings.musicEnabled) {
            startAmbientNow(desiredAmbient.name, desiredAmbient.loop, 600);
        }
    }

    function bindUnlockListeners() {
        if (unlockBound || typeof document === "undefined" || !document.addEventListener) return;
        unlockBound = true;
        const onFirstGesture = () => {
            unlock();
            document.removeEventListener("pointerdown", onFirstGesture, true);
            document.removeEventListener("keydown", onFirstGesture, true);
            document.removeEventListener("touchstart", onFirstGesture, true);
        };
        document.addEventListener("pointerdown", onFirstGesture, { capture: true, passive: true });
        document.addEventListener("keydown", onFirstGesture, { capture: true, passive: true });
        document.addEventListener("touchstart", onFirstGesture, { capture: true, passive: true });
    }

    function applyPlaybackRate(el, rate = 1) {
        if (!el) return;
        const safeRate = Number.isFinite(Number(rate)) && Number(rate) > 0 ? Number(rate) : 1;
        el.playbackRate = safeRate;
        if ("preservesPitch" in el) el.preservesPitch = true;
        if ("mozPreservesPitch" in el) el.mozPreservesPitch = true;
        if ("webkitPreservesPitch" in el) el.webkitPreservesPitch = true;
    }

    function startMusicNow(name, loop = true, fadeInMs = 550, rate = 1) {
        if (!MANIFEST[name] || brokenKeys.has(name)) return;
        if (settings.muted || !settings.musicEnabled) return;

        // Strictly prevent restarting duplicate background music already playing.
        if (activeMusicName === name && musicEl && !musicEl.paused && musicEl.loop === Boolean(loop)) {
            applyPlaybackRate(musicEl, rate);
            fadeVolume(musicEl, effectiveMusicVolume(1), 220, "music");
            return;
        }

        const prevEl = musicEl;
        const nextEl = createAudioElement(name, loop);
        if (!nextEl) return;

        activeMusicName = name;
        musicEl = nextEl;
        nextEl.volume = 0;
        applyPlaybackRate(nextEl, rate);

        if (prevEl && prevEl !== nextEl) {
            try {
                prevEl.pause();
                prevEl.currentTime = 0;
            } catch {
                // Ignore.
            }
        }

        safePlay(nextEl);
        fadeVolume(nextEl, effectiveMusicVolume(1), fadeInMs, "music");
    }

    function playMusic(name, loop = true, fadeMs = 550, rate = 1) {
        if (!name || !MANIFEST[name]) return false;
        const safeRate = Number.isFinite(Number(rate)) && Number(rate) > 0 ? Number(rate) : 1;
        desiredMusic = { name, loop: Boolean(loop), rate: safeRate };
        if (!unlocked || settings.muted || !settings.musicEnabled) {
            return true;
        }

        // Prevent duplicate music overlap
        if (activeMusicName === name && musicEl && !musicEl.paused) {
            musicEl.loop = Boolean(loop);
            applyPlaybackRate(musicEl, safeRate);
            return true;
        }

        if (musicEl && !musicEl.paused) {
            const targetName = name;
            const targetLoop = Boolean(loop);
            const targetRate = safeRate;
            fadeVolume(musicEl, 0, Math.min(350, fadeMs), "music", () => {
                if (!desiredMusic || desiredMusic.name !== targetName) return;
                startMusicNow(targetName, targetLoop, fadeMs, targetRate);
            });
        } else {
            startMusicNow(name, loop, fadeMs, safeRate);
        }
        return true;
    }

    function stopMusic(fadeMs = 420) {
        desiredMusic = null;
        if (!musicEl) {
            activeMusicName = null;
            return;
        }
        const elToStop = musicEl;
        activeMusicName = null;
        fadeVolume(elToStop, 0, fadeMs, "music", () => {
            try {
                elToStop.pause();
                elToStop.currentTime = 0;
            } catch {
                // Ignore.
            }
            if (musicEl === elToStop) {
                musicEl = null;
            }
        });
    }

    function startAmbientNow(name, loop = true, fadeInMs = 650) {
        if (!MANIFEST[name] || brokenKeys.has(name)) return;
        if (settings.muted || !settings.musicEnabled) return;
        if (activeAmbientName === name && ambientEl && !ambientEl.paused) {
            fadeVolume(ambientEl, effectiveMusicVolume(0.45), 250, "ambient");
            return;
        }

        const prevEl = ambientEl;
        const nextEl = createAudioElement(name, loop);
        if (!nextEl) return;

        activeAmbientName = name;
        ambientEl = nextEl;
        nextEl.volume = 0;

        if (prevEl && prevEl !== nextEl) {
            try {
                prevEl.pause();
                prevEl.currentTime = 0;
            } catch {
                // Ignore.
            }
        }

        safePlay(nextEl);
        fadeVolume(nextEl, effectiveMusicVolume(0.45), fadeInMs, "ambient");
    }

    function playAmbient(name = "snow_ambient", loop = true, fadeMs = 650) {
        if (!MANIFEST[name]) return false;
        desiredAmbient = { name, loop: Boolean(loop) };
        if (!unlocked || settings.muted || !settings.musicEnabled) return true;
        startAmbientNow(name, loop, fadeMs);
        return true;
    }

    function stopAmbient(fadeMs = 450) {
        desiredAmbient = null;
        if (!ambientEl) {
            activeAmbientName = null;
            return;
        }
        const elToStop = ambientEl;
        activeAmbientName = null;
        fadeVolume(elToStop, 0, fadeMs, "ambient", () => {
            try {
                elToStop.pause();
                elToStop.currentTime = 0;
            } catch {
                // Ignore.
            }
            if (ambientEl === elToStop) {
                ambientEl = null;
            }
        });
    }

    function playSound(name, options = {}) {
        if (!name || !MANIFEST[name] || brokenKeys.has(name)) return false;
        if (!unlocked || settings.muted || !settings.sfxEnabled) return false;
        if (!hasAudioAPI()) return false;

        const now = Date.now();
        const cooldown = options.cooldownMs !== undefined
            ? Number(options.cooldownMs)
            : (DEFAULT_COOLDOWNS[name] || 0);
        if (cooldown > 0) {
            const prev = lastPlayedAt.get(name) || 0;
            if (now - prev < cooldown) return false;
        }
        lastPlayedAt.set(name, now);

        const single = options.singleInstance !== undefined
            ? Boolean(options.singleInstance)
            : SINGLE_INSTANCE_SOUNDS.has(name);

        if (single) {
            const existing = activeSingle.get(name);
            if (existing) {
                try {
                    existing.pause();
                    existing.currentTime = 0;
                } catch {
                    // Ignore.
                }
            }
        }

        const base = sfxCache.get(name);
        let player = null;
        if (base && typeof base.cloneNode === "function") {
            player = base.cloneNode();
        } else {
            player = createAudioElement(name, false);
        }
        if (!player) return false;

        const volMult = options.volume !== undefined ? clamp01(options.volume, 1) : 1;
        player.volume = effectiveSfxVolume(volMult);
        if (options.rate && Number.isFinite(Number(options.rate))) {
            player.playbackRate = Number(options.rate);
        }

        playingSfx.add(player);
        if (single) {
            activeSingle.set(name, player);
        }

        const cleanup = () => {
            playingSfx.delete(player);
            if (single && activeSingle.get(name) === player) {
                activeSingle.delete(name);
            }
        };

        if (typeof player.addEventListener === "function") {
            player.addEventListener("ended", cleanup, { once: true });
            player.addEventListener("error", () => {
                brokenKeys.add(name);
                cleanup();
            }, { once: true });
        }

        safePlay(player);
        return true;
    }

    function stopSound(name) {
        const existing = activeSingle.get(name);
        if (existing) {
            try {
                existing.pause();
                existing.currentTime = 0;
            } catch {
                // Ignore.
            }
            playingSfx.delete(existing);
            activeSingle.delete(name);
            return true;
        }
        return false;
    }

    function stopAll() {
        stopMusic(0);
        stopAmbient(0);
        playingSfx.forEach(p => {
            try {
                p.pause();
                p.currentTime = 0;
            } catch {
                // Ignore.
            }
        });
        playingSfx.clear();
        activeSingle.clear();
    }

    function applyChannelVolumes() {
        clearFade("music");
        clearFade("ambient");
        if (musicEl) {
            musicEl.volume = effectiveMusicVolume(1);
            if ((settings.muted || !settings.musicEnabled) && !musicEl.paused) {
                try { musicEl.pause(); } catch {}
            } else if (unlocked && desiredMusic && musicEl.paused && !settings.muted && settings.musicEnabled) {
                safePlay(musicEl);
            }
        } else if (unlocked && desiredMusic && !settings.muted && settings.musicEnabled) {
            startMusicNow(desiredMusic.name, desiredMusic.loop, 350, desiredMusic.rate);
        }

        if (ambientEl) {
            ambientEl.volume = effectiveMusicVolume(0.45);
            if ((settings.muted || !settings.musicEnabled) && !ambientEl.paused) {
                try { ambientEl.pause(); } catch {}
            } else if (unlocked && desiredAmbient && ambientEl.paused && !settings.muted && settings.musicEnabled) {
                safePlay(ambientEl);
            }
        } else if (unlocked && desiredAmbient && !settings.muted && settings.musicEnabled) {
            startAmbientNow(desiredAmbient.name, desiredAmbient.loop, 400);
        }
    }

    function setMasterVolume(value) {
        settings.masterVolume = clamp01(value, settings.masterVolume);
        saveSettings();
        applyChannelVolumes();
        return settings.masterVolume;
    }

    function setMusicVolume(value) {
        settings.musicVolume = clamp01(value, settings.musicVolume);
        saveSettings();
        applyChannelVolumes();
        return settings.musicVolume;
    }

    function setSFXVolume(value) {
        settings.sfxVolume = clamp01(value, settings.sfxVolume);
        saveSettings();
        return settings.sfxVolume;
    }

    function setMusicEnabled(enabled) {
        settings.musicEnabled = Boolean(enabled);
        saveSettings();
        applyChannelVolumes();
        return settings.musicEnabled;
    }

    function setSFXEnabled(enabled) {
        settings.sfxEnabled = Boolean(enabled);
        saveSettings();
        return settings.sfxEnabled;
    }

    function muteAll() {
        settings.muted = true;
        saveSettings();
        applyChannelVolumes();
        return true;
    }

    function unmuteAll() {
        settings.muted = false;
        saveSettings();
        applyChannelVolumes();
        return false;
    }

    function toggleMute() {
        return settings.muted ? unmuteAll() : muteAll();
    }

    bindUnlockListeners();

    return {
        playSound,
        stopSound,
        playMusic,
        stopMusic,
        playAmbient,
        stopAmbient,
        stopAll,
        setMasterVolume,
        setMusicVolume,
        setSFXVolume,
        setMusicEnabled,
        setSFXEnabled,
        muteAll,
        unmuteAll,
        toggleMute,
        unlock,
        preload,
        getSettings: () => ({ ...settings }),
        getManifest: () => ({ ...MANIFEST }),
        getActiveMusic: () => activeMusicName,
        isMuted: () => settings.muted,
        isUnlocked: () => unlocked
    };
})();
