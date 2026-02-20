/* ============================================================
   DeepShield – script.js
   Login · Dashboard · Image+Voice Detection · Waveform · AG
   ============================================================ */
(() => {
    "use strict";
    const $ = (s, p) => (p || document).querySelector(s);
    const $$ = (s, p) => [...(p || document).querySelectorAll(s)];

    /* ──────────────────────────────────────────────────────────
       1. LOGIN SYSTEM
    ────────────────────────────────────────────────────────── */
    const loginPage = $("#login-page");
    const dashboard = $("#dashboard");
    const authTabs = $$(".auth-tab");
    const loginForm = $("#login-form");
    const authSubmit = $("#auth-submit");
    const guestBtn = $("#guest-btn");
    const regNameGrp = $("#reg-name-group");
    const regPw2Grp = $("#reg-pw2-group");
    const emailInput = $("#auth-email");
    const pwInput = $("#auth-pw");
    const pw2Input = $("#auth-pw2");
    const nameInput = $("#reg-name");
    const hdrUname = $("#hdr-uname");
    const hdrAvatar = $("#hdr-avatar");

    let authMode = "login";

    // Tab switch
    authTabs.forEach(tab => tab.addEventListener("click", () => {
        authMode = tab.dataset.auth;
        authTabs.forEach(t => t.classList.toggle("active", t === tab));
        const isReg = authMode === "register";
        regNameGrp.style.display = isReg ? "block" : "none";
        regPw2Grp.style.display = isReg ? "block" : "none";
        authSubmit.textContent = isReg ? "Create Account" : "Login";
        clearErrors();
    }));

    // Password toggle
    $("#pw-toggle-1").addEventListener("click", () => {
        const t = pwInput.type === "password" ? "text" : "password";
        pwInput.type = t;
        $("#pw-toggle-1").textContent = t === "password" ? "👁" : "🙈";
    });
    $("#pw-toggle-2").addEventListener("click", () => {
        const t = pw2Input.type === "password" ? "text" : "password";
        pw2Input.type = t;
        $("#pw-toggle-2").textContent = t === "password" ? "👁" : "🙈";
    });

    function clearErrors() {
        $$(".form-error").forEach(e => e.classList.remove("show"));
        $$(".form-input").forEach(i => i.classList.remove("error"));
    }

    function showErr(inputId, errId) {
        $(inputId).classList.add("error");
        $(errId).classList.add("show");
    }

    function enterDashboard(name, profileImg) {
        const displayName = name || "Guest";
        const initial = displayName.charAt(0).toUpperCase();
        hdrUname.textContent = displayName;

        if (profileImg) {
            hdrAvatar.innerHTML = `<img src="${profileImg}" style="width:100%;height:100%;border-radius:50%;object-fit:cover;">`;
        } else {
            hdrAvatar.textContent = initial;
        }

        updateIdView(profileImg);

        loginPage.classList.add("hidden");
        setTimeout(() => {
            dashboard.classList.add("active");
            triggerStagger();
        }, 350);
    }

    // API CONFIGURATION
    const API_BASE_URL = window.location.hostname === "127.0.0.1" || window.location.hostname === "localhost"
        ? "http://127.0.0.1:8000"
        : "";

    async function apiFetch(endpoint, options = {}) {
        const token = localStorage.getItem("ds_token");
        const headers = options.headers || {};
        if (token) headers["Authorization"] = `Bearer ${token}`;

        console.log(`[API] Fetching ${endpoint}...`);
        try {
            const res = await fetch(`${API_BASE_URL}${endpoint}`, { ...options, headers });
            if (!res.ok) {
                console.error(`[API] Error: ${res.status} ${res.statusText}`);
                throw new Error(`HTTP ${res.status}`);
            }
            const data = await res.json();
            console.log(`[API] Success from ${endpoint}:`, data);
            return data;
        } catch (err) {
            console.error(`[API] Request failed for ${endpoint}:`, err);
            return null;
        }
    }

    // 1. Initial check for existing session
    const savedToken = localStorage.getItem("ds_token");
    const savedUser = localStorage.getItem("ds_user");
    const savedProfile = localStorage.getItem("ds_profile");
    if (savedToken && savedUser) {
        fetchDashboardStats(savedUser);
        enterDashboard(savedUser, savedProfile);
    }

    async function fetchDashboardStats(userId) {
        const data = await apiFetch(`/dashboard/${userId}`);
        if (data && data.stats) {
            $("#scan-ct").textContent = data.stats.scans_today;
            const counters = $$("[data-count]");
            if (counters.length >= 3) {
                counters[0].dataset.count = data.stats.dataset_size * 2 + data.stats.scans_today;
                counters[1].dataset.count = data.stats.total_alerts;
            }
        }
    }

    // Form submit
    loginForm.addEventListener("submit", async e => {
        e.preventDefault();
        clearErrors();
        let valid = true;
        const email = emailInput.value.trim();
        const pw = pwInput.value;
        const name = nameInput.value.trim();

        if (!email || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
            showErr("#auth-email", "#email-err"); valid = false;
        }
        if (pw.length < 6) {
            showErr("#auth-pw", "#pw-err"); valid = false;
        }
        if (authMode === "register") {
            if (!name) { showErr("#reg-name", "#reg-name-err"); valid = false; }
            if (pw2Input.value !== pw) { showErr("#auth-pw2", "#pw2-err"); valid = false; }
        }
        if (!valid) return;

        authSubmit.disabled = true;
        authSubmit.textContent = "Connecting...";

        try {
            const endpoint = authMode === "register" ? "/register" : "/login";
            const body = { email, password: pw };
            if (authMode === "register") body.name = name;

            const res = await fetch(`${API_BASE_URL}${endpoint}`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(body)
            });

            if (res.ok) {
                const data = await res.json();
                localStorage.setItem("ds_token", data.access_token);
                localStorage.setItem("ds_user", data.user.name);
                if (data.user.profile_image) localStorage.setItem("ds_profile", data.user.profile_image);

                fetchDashboardStats(data.user.name);
                enterDashboard(data.user.name, data.user.profile_image);
            } else {
                const errData = await res.json();
                showErr("#auth-pw", "#pw-err");
                $$("#pw-err")[0].textContent = errData.detail || "Authentication failed.";
            }
        } catch (err) {
            showErr("#auth-email", "#email-err");
            $$("#email-err")[0].textContent = "Network error connecting to backend.";
        }
        authSubmit.disabled = false;
        authSubmit.textContent = authMode === "register" ? "Create Account" : "Login";
    });

    // Guest
    guestBtn.addEventListener("click", async () => {
        guestBtn.textContent = "Connecting...";
        try {
            const res = await fetch(`${API_BASE_URL}/login`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ email: "guest@deepshield.ai", password: "password123" })
            });
            if (res.ok) {
                const data = await res.json();
                localStorage.setItem("ds_token", data.access_token);
                localStorage.setItem("ds_user", data.user.name);
                if (data.user.profile_image) localStorage.setItem("ds_profile", data.user.profile_image);

                fetchDashboardStats("Guest");
                enterDashboard("Guest");
            } else enterDashboard("Guest");
        } catch (e) { enterDashboard("Guest"); }
        guestBtn.textContent = "Enter as Guest →";
    });

    // Logout
    $("#logout-btn").addEventListener("click", () => {
        localStorage.removeItem("ds_token");
        localStorage.removeItem("ds_user");
        location.reload();
    });

    /* ──────────────────────────────────────────────────────────
       2. STAGGER ENTRANCE
    ────────────────────────────────────────────────────────── */
    function triggerStagger() {
        const els = $$(".stagger");
        els.forEach((el, i) => {
            setTimeout(() => el.classList.add("vis"), 120 * i);
        });
    }

    /* ──────────────────────────────────────────────────────────
       3. MOBILE NAV + SCROLL HIGHLIGHT
    ────────────────────────────────────────────────────────── */
    const navTog = $("#nav-tog");
    const mainNav = $("#main-nav");
    navTog.addEventListener("click", () => mainNav.classList.toggle("open"));
    $$("a", mainNav).forEach(a => a.addEventListener("click", () => mainNav.classList.remove("open")));

    const secs = $$("section[id]");
    const navLinks = $$(".nav a");
    function hlNav() {
        const y = scrollY + 120;
        secs.forEach(s => {
            const l = $(`.nav a[href="#${s.id}"]`);
            if (l) l.classList.toggle("active", y >= s.offsetTop && y < s.offsetTop + s.offsetHeight);
        });
    }
    addEventListener("scroll", hlNav, { passive: true });

    // Voice AI nav shortcut
    const voiceLink = $('[data-tab="voice"]', mainNav);
    if (voiceLink) voiceLink.addEventListener("click", e => {
        e.preventDefault();
        $("#hero").scrollIntoView({ behavior: "smooth" });
        setTimeout(() => switchTab("voice"), 400);
    });

    /* ──────────────────────────────────────────────────────────
       4. PARTICLES
    ────────────────────────────────────────────────────────── */
    const canvas = $("#particle-canvas");
    const ctx = canvas.getContext("2d");
    let particles = [];
    const PC = 45;
    function rCanvas() { canvas.width = innerWidth; canvas.height = innerHeight; }
    function initP() { particles = []; for (let i = 0; i < PC; i++) particles.push({ x: Math.random() * canvas.width, y: Math.random() * canvas.height, r: Math.random() * 1.1 + .35, dx: (Math.random() - .5) * .28, dy: (Math.random() - .5) * .28, o: Math.random() * .28 + .05 }); }
    function drawP() {
        ctx.clearRect(0, 0, canvas.width, canvas.height);
        particles.forEach(p => { p.x += p.dx; p.y += p.dy; if (p.x < 0) p.x = canvas.width; if (p.x > canvas.width) p.x = 0; if (p.y < 0) p.y = canvas.height; if (p.y > canvas.height) p.y = 0; ctx.beginPath(); ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2); ctx.fillStyle = `rgba(37,99,235,${p.o})`; ctx.fill(); });
        for (let i = 0; i < particles.length; i++) for (let j = i + 1; j < particles.length; j++) { const dx = particles[i].x - particles[j].x, dy = particles[i].y - particles[j].y, d = Math.sqrt(dx * dx + dy * dy); if (d < 110) { ctx.beginPath(); ctx.moveTo(particles[i].x, particles[i].y); ctx.lineTo(particles[j].x, particles[j].y); ctx.strokeStyle = `rgba(37,99,235,${.045 * (1 - d / 110)})`; ctx.lineWidth = .5; ctx.stroke(); } }
        requestAnimationFrame(drawP);
    }
    addEventListener("resize", rCanvas); rCanvas(); initP(); drawP();

    /* ──────────────────────────────────────────────────────────
       5. STATUS BAR
    ────────────────────────────────────────────────────────── */
    const scanCt = $("#scan-ct");
    const threatEl = $("#threat");
    let scans = 4829;
    setInterval(() => { scans += Math.floor(Math.random() * 3); scanCt.textContent = scans.toLocaleString(); }, 2800);
    scanCt.textContent = scans.toLocaleString();

    const threats = [{ l: "Low", c: "var(--ok)" }, { l: "Low", c: "var(--ok)" }, { l: "Moderate", c: "var(--warn)" }, { l: "Low", c: "var(--ok)" }];
    let tI = 0;
    setInterval(() => { const t = threats[tI++ % threats.length]; threatEl.textContent = t.l; threatEl.style.color = t.c; }, 6000);

    // Counter animation
    const cObs = new IntersectionObserver(entries => entries.forEach(e => {
        if (!e.isIntersecting) return; const el = e.target; const tgt = parseInt(el.dataset.count); if (isNaN(tgt)) return;
        const suf = el.innerHTML.includes("%") ? "%" : ""; let cur = 0; const step = Math.ceil(tgt / 50);
        const iv = setInterval(() => { cur = Math.min(cur + step, tgt); el.textContent = cur.toLocaleString() + suf; if (cur >= tgt) clearInterval(iv); }, 28);
        cObs.unobserve(el);
    }), { threshold: .3 });
    $$("[data-count]").forEach(el => cObs.observe(el));

    /* ──────────────────────────────────────────────────────────
       6. TAB SWITCHER
    ────────────────────────────────────────────────────────── */
    const tabs = $$(".panel__tab");
    const panes = $$(".panel__pane");
    function switchTab(name) {
        tabs.forEach(t => t.classList.toggle("active", t.dataset.tab === name));
        panes.forEach(p => p.classList.toggle("active", p.id === `pane-${name}`));
    }
    tabs.forEach(t => t.addEventListener("click", () => switchTab(t.dataset.tab)));

    /* ──────────────────────────────────────────────────────────
       7. IMAGE DETECTION
    ────────────────────────────────────────────────────────── */
    const imgForm = $("#img-form"), imgDz = $("#img-dz"), imgIn = $("#img-in"), imgPrev = $("#img-prev"), imgThumb = $("#img-thumb"), imgFname = $("#img-fname"), imgRm = $("#img-rm"), imgBtn = $("#img-btn"), imgSpin = $("#img-spin"), imgRes = $("#img-res"), imgVerd = $("#img-verd"), imgMval = $("#img-mval"), imgMfill = $("#img-mfill"), imgExp = $("#img-exp"), imgIco = $("#img-ico");
    let imgFile = null;

    function imgShowPrev(f) { const r = new FileReader(); r.onload = e => { imgThumb.src = e.target.result; imgFname.textContent = f.name; imgPrev.classList.add("show"); imgBtn.disabled = false; }; r.readAsDataURL(f); }
    function imgClear() { imgFile = null; imgIn.value = ""; imgPrev.classList.remove("show"); imgThumb.src = ""; imgFname.textContent = ""; imgBtn.disabled = true; }

    ["dragenter", "dragover"].forEach(ev => imgDz.addEventListener(ev, e => { e.preventDefault(); imgDz.classList.add("dz--active"); }));
    ["dragleave", "drop"].forEach(ev => imgDz.addEventListener(ev, e => { e.preventDefault(); imgDz.classList.remove("dz--active"); }));
    imgDz.addEventListener("drop", e => { const f = e.dataTransfer.files[0]; if (f?.type.startsWith("image/")) { imgFile = f; imgShowPrev(f); } });
    imgIn.addEventListener("change", () => { const f = imgIn.files[0]; if (f) { imgFile = f; imgShowPrev(f); } });
    imgRm.addEventListener("click", e => { e.stopPropagation(); imgClear(); imgRes.classList.remove("show"); });
    imgDz.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); imgIn.click(); } });

    const imgMocks = [
        { verdict: "fake", confidence: 88, message: "Artificial artifacts detected in facial contours. Jaw line exhibits pixel-level inconsistencies common in GAN imagery." },
        { verdict: "real", confidence: 95, message: "No synthetic artifacts found. Image passes all lighting, texture, and geometric consistency checks." },
        { verdict: "uncertain", confidence: 54, message: "Inconclusive. Minor compression artifacts make it difficult to determine authenticity with high confidence." },
        { verdict: "fake", confidence: 92, message: "Background warping near hairline. Texture gradients inconsistent with natural photography." },
        { verdict: "real", confidence: 97, message: "Verified authentic. Facial landmarks, shadow mapping, and lighting all pass neural verification." },
    ];

    imgForm.addEventListener("submit", async e => {
        e.preventDefault(); if (!imgFile) return;
        imgRes.classList.remove("show"); imgSpin.classList.add("show"); imgBtn.disabled = true;

        const formData = new FormData();
        formData.append("file", imgFile);

        const data = await apiFetch("/upload-media", { method: "POST", body: formData });

        imgSpin.classList.remove("show"); imgBtn.disabled = false;

        let resultData = { verdict: "uncertain", confidence: 50, message: "Analysis failed or inconclusive." };
        if (data) {
            let score = data.deepfake_score || data.average_deepfake_score || 0;
            let v = "real";
            if (score > 0.6) v = "fake";
            else if (score > 0.4) v = "uncertain";

            resultData = {
                verdict: v,
                confidence: Math.round(score * 100),
                message: data.deepfake_label || data.verdict || "Analysis complete."
            };
        }

        renderResult(resultData, imgRes, imgVerd, imgMval, imgMfill, imgExp, imgIco);
    });

    /* ──────────────────────────────────────────────────────────
       8. VOICE DETECTION + WAVEFORM
    ────────────────────────────────────────────────────────── */
    const voxForm = $("#vox-form"), voxDz = $("#vox-dz"), voxIn = $("#vox-in"), voxPrev = $("#vox-prev"), voxFname = $("#vox-fname"), voxRm = $("#vox-rm"), voxBtn = $("#vox-btn"), voxSpin = $("#vox-spin"), voxRes = $("#vox-res"), voxVerd = $("#vox-verd"), voxMval = $("#vox-mval"), voxMfill = $("#vox-mfill"), voxExp = $("#vox-exp"), voxIco = $("#vox-ico");
    const micBtn = $("#btn-mic"), waveform = $("#waveform"), wvBars = $("#wv-bars"), wvLabel = $("#wv-label");
    let voxFile = null, wvAnim = null;

    // Create waveform bars
    for (let i = 0; i < 32; i++) { const bar = document.createElement("div"); bar.className = "waveform__bar"; bar.style.height = "4px"; wvBars.appendChild(bar); }
    const bars = $$(".waveform__bar");

    function animateWaveform() {
        bars.forEach(bar => { bar.style.height = `${Math.random() * 28 + 4}px`; });
        wvAnim = requestAnimationFrame(() => setTimeout(animateWaveform, 100));
    }
    function stopWaveform() { if (wvAnim) cancelAnimationFrame(wvAnim); bars.forEach(b => b.style.height = "4px"); }

    function voxShowPrev(f) { voxFname.textContent = f.name; voxPrev.classList.add("show"); voxBtn.disabled = false; wvLabel.textContent = "AUDIO LOADED"; }
    function voxClear() { voxFile = null; voxIn.value = ""; voxPrev.classList.remove("show"); voxFname.textContent = ""; voxBtn.disabled = true; wvLabel.textContent = "WAVEFORM PREVIEW"; stopWaveform(); waveform.classList.remove("active"); }

    ["dragenter", "dragover"].forEach(ev => voxDz.addEventListener(ev, e => { e.preventDefault(); voxDz.classList.add("dz--active"); }));
    ["dragleave", "drop"].forEach(ev => voxDz.addEventListener(ev, e => { e.preventDefault(); voxDz.classList.remove("dz--active"); }));
    voxDz.addEventListener("drop", e => { const f = e.dataTransfer.files[0]; if (f?.type.startsWith("audio/")) { voxFile = f; voxShowPrev(f); } });
    voxIn.addEventListener("change", () => { const f = voxIn.files[0]; if (f) { voxFile = f; voxShowPrev(f); } });
    voxRm.addEventListener("click", e => { e.stopPropagation(); voxClear(); voxRes.classList.remove("show"); });

    // Mic recording simulation
    micBtn.addEventListener("click", () => {
        micBtn.classList.add("recording");
        waveform.classList.add("active");
        wvLabel.textContent = "RECORDING…";
        wvLabel.style.color = "var(--err)";
        animateWaveform();
        setTimeout(() => {
            micBtn.classList.remove("recording");
            stopWaveform();
            // Freeze bars at random heights for "recorded" look
            bars.forEach(b => b.style.height = `${Math.random() * 24 + 4}px`);
            wvLabel.textContent = "RECORDED — 3.2s";
            wvLabel.style.color = "var(--ok)";
            voxBtn.disabled = false;
            voxFile = new Blob(["audio"], { type: "audio/wav" });
        }, 2500);
    });

    const voxMocks = [
        { verdict: "fake", confidence: 85, message: "Spectral anomalies in formant transitions. Pitch envelope shows unnatural uniformity consistent with TTS synthesis." },
        { verdict: "real", confidence: 93, message: "Authentic voice signature. Natural breath patterns, micro-pauses, and harmonic overtones all consistent." },
        { verdict: "uncertain", confidence: 61, message: "Partial spectral irregularities. Background noise and compression may affect analysis accuracy." },
    ];

    voxForm.addEventListener("submit", async e => {
        e.preventDefault(); if (!voxFile) return;
        voxRes.classList.remove("show"); voxSpin.classList.add("show"); voxBtn.disabled = true;

        const formData = new FormData();
        formData.append("file", voxFile);

        const data = await apiFetch("/upload-audio", { method: "POST", body: formData });

        voxSpin.classList.remove("show"); voxBtn.disabled = false;

        let resultData = { verdict: "uncertain", confidence: 50, message: "Audio analysis failed or inconclusive." };
        if (data && data.result) {
            let score = data.result.confidence_score || 0;
            let v = "real";
            if (data.result.result === "Clone") v = "fake";
            else if (score > 0.4) v = "uncertain";

            resultData = {
                verdict: v,
                confidence: Math.round(score * 100),
                message: data.result.result === "Clone" ? "Synthetic anomalies detected in voice patterns." : "Authentic voice signature verified."
            };
        }

        renderResult(resultData, voxRes, voxVerd, voxMval, voxMfill, voxExp, voxIco);
    });

    /* ──────────────────────────────────────────────────────────
       9. IDENTITY SCAN (NEW)
    ────────────────────────────────────────────────────────── */
    const regForm = $("#reg-face-form"), regDz = $("#reg-dz"), regIn = $("#reg-in"), regPrev = $("#reg-prev"), regThumb = $("#reg-thumb"), regFname = $("#reg-fname"), regRm = $("#reg-rm"), regBtn = $("#reg-btn"), regSpin = $("#reg-spin");
    const idLoggedOut = $("#id-scan-logged-out"), idLoggedIn = $("#id-scan-logged-in");
    const idRegisteredView = $("#id-registered-view"), idRegisterView = $("#id-register-view");
    const idProfileImg = $("#id-profile-img"), idProfileName = $("#id-profile-name"), reRegBtn = $("#re-register-btn");

    let regFile = null;

    function updateIdView(profileImg) {
        const user = localStorage.getItem("ds_user");
        if (!user || user === "Guest") {
            idLoggedOut.classList.remove("hidden");
            idLoggedIn.classList.add("hidden");
            return;
        }

        idLoggedOut.classList.add("hidden");
        idLoggedIn.classList.remove("hidden");

        if (profileImg) {
            idRegisteredView.classList.remove("hidden");
            idRegisterView.classList.add("hidden");
            idProfileImg.src = profileImg;
            idProfileName.textContent = user;
        } else {
            idRegisteredView.classList.add("hidden");
            idRegisterView.classList.remove("hidden");
        }
    }

    function regShowPrev(f) { const r = new FileReader(); r.onload = e => { regThumb.src = e.target.result; regFname.textContent = f.name; regPrev.classList.add("show"); regBtn.disabled = false; }; r.readAsDataURL(f); }
    function regClear() { regFile = null; regIn.value = ""; regPrev.classList.remove("show"); regThumb.src = ""; regFname.textContent = ""; regBtn.disabled = true; }

    regDz.addEventListener("click", () => regIn.click());
    regIn.addEventListener("change", () => { const f = regIn.files[0]; if (f) { regFile = f; regShowPrev(f); } });
    regRm.addEventListener("click", e => { e.stopPropagation(); regClear(); });
    reRegBtn.addEventListener("click", () => { idRegisteredView.classList.add("hidden"); idRegisterView.classList.remove("hidden"); });

    regForm.addEventListener("submit", async e => {
        e.preventDefault(); if (!regFile) return;
        regSpin.classList.add("show"); regBtn.disabled = true;

        const formData = new FormData();
        formData.append("file", regFile);

        const data = await apiFetch("/api/register-face", { method: "POST", body: formData });
        regSpin.classList.remove("show"); regBtn.disabled = false;

        if (data && data.status === "success") {
            localStorage.setItem("ds_profile", data.profile_image);
            enterDashboard(localStorage.getItem("ds_user"), data.profile_image);
            updateIdView(data.profile_image);
            alert("Identity registered successfully!");
        } else {
            alert("Identity registration failed. Please try a clearer photo.");
        }
    });

    /* ──────────────────────────────────────────────────────────
       10. SHARED RESULT RENDERER
    ────────────────────────────────────────────────────────── */
    function renderResult(data, card, verdEl, mvalEl, mfillEl, expEl, icoEl) {
        card.classList.remove("result--real", "result--fake", "result--uncertain", "shake");
        let theme, label, icon;
        switch (data.verdict) {
            case "real": theme = "result--real"; label = "✅  Authentic"; icon = "🛡️"; break;
            case "fake": theme = "result--fake"; label = "🚨  Synthetic Detected"; icon = "⚠️"; break;
            default: theme = "result--uncertain"; label = "⚠️  Uncertain"; icon = "❓";
        }
        card.classList.add(theme);
        if (data.verdict === "fake") setTimeout(() => card.classList.add("shake"), 50);
        verdEl.textContent = label;
        icoEl.textContent = icon;
        mvalEl.textContent = `${data.confidence}%`;
        expEl.textContent = data.message;
        mfillEl.style.width = "0%";
        requestAnimationFrame(() => requestAnimationFrame(() => mfillEl.style.width = `${data.confidence}%`));
        card.classList.add("show");
        card.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }

    /* ── Reverse Search ──────────────────────────────────── */
    $("#rev-btn").addEventListener("click", () => {
        const u = $("#rev-url").value.trim();
        if (!u) return alert("Please paste an image URL first.");
        alert(`Reverse search backend not connected.\n\nURL: ${u}`);
    });

    /* ── Gallery glow ────────────────────────────────────── */
    $$(".gal-item").forEach(it => {
        const map = { real: "rgba(34,197,94,.06)", fake: "rgba(239,68,68,.06)", uncertain: "rgba(245,158,11,.06)" };
        it.addEventListener("mouseenter", () => it.style.background = map[it.dataset.v] || "var(--card)");
        it.addEventListener("mouseleave", () => it.style.background = "var(--card)");
    });

    /* ──────────────────────────────────────────────────────────
       10. ANTI-GRAVITY (hidden, console only)
           DeepShield.gravity() / DeepShield.restore()
    ────────────────────────────────────────────────────────── */
    const overlay = $("#ag-ov"), restoreBtn = $("#ag-restore");
    let agActive = false, agBodies = [], agRAF = null, dragT = null, dOX = 0, dOY = 0;
    const GRV = .42, BNC = .5, FRC = .99, RD = .97, FP = 60;

    function mkBody(el) { const r = el.getBoundingClientRect(); return { el, x: r.left, y: r.top, w: r.width, h: r.height, vx: (Math.random() - .5) * 5, vy: -(Math.random() * 3 + 2), rot: 0, vr: (Math.random() - .5) * 2.5, oR: r }; }
    function tick() {
        const vw = innerWidth, fl = innerHeight - FP;
        agBodies.forEach(b => {
            if (b === dragT) return; b.vy += GRV; b.vx *= FRC; b.vr *= RD; b.x += b.vx; b.y += b.vy; b.rot += b.vr;
            if (b.y + b.h > fl) { b.y = fl - b.h; b.vy *= -BNC; b.vr *= .7; if (Math.abs(b.vy) < .8) b.vy = 0; }
            if (b.x < 0) { b.x = 0; b.vx *= -BNC; } if (b.x + b.w > vw) { b.x = vw - b.w; b.vx *= -BNC; } if (b.y < 0) { b.y = 0; b.vy *= -BNC; }
            b.el.style.left = `${b.x}px`; b.el.style.top = `${b.y}px`; b.el.style.width = `${b.w}px`; b.el.style.transform = `rotate(${b.rot}deg)`;
        });
        agRAF = requestAnimationFrame(tick);
    }
    function activateGravity() {
        if (agActive) return; agActive = true; agBodies = [];
        $$(".ag-sec").forEach(el => { const b = mkBody(el); agBodies.push(b); el.classList.add("ag-el"); el.style.left = `${b.x}px`; el.style.top = `${b.y}px`; el.style.width = `${b.w}px`; el.style.margin = "0"; el.style.transform = "rotate(0deg)"; });
        overlay.classList.add("show"); restoreBtn.classList.add("show"); tick();
    }
    function restoreInterface() {
        if (!agActive) return; cancelAnimationFrame(agRAF);
        agBodies.forEach(b => { b.el.style.transition = "all .65s cubic-bezier(.34,1.56,.64,1)"; b.el.style.left = `${b.oR.left}px`; b.el.style.top = `${b.oR.top}px`; b.el.style.transform = "rotate(0deg)"; });
        setTimeout(() => { agBodies.forEach(b => { b.el.classList.remove("ag-el"); b.el.style.left = ""; b.el.style.top = ""; b.el.style.width = ""; b.el.style.margin = ""; b.el.style.transform = ""; b.el.style.transition = ""; }); agBodies = []; agActive = false; overlay.classList.remove("show"); restoreBtn.classList.remove("show"); }, 700);
    }
    addEventListener("pointerdown", e => { if (!agActive) return; const t = agBodies.find(b => b.el.contains(e.target)); if (!t) return; dragT = t; dOX = e.clientX - t.x; dOY = e.clientY - t.y; t.vx = 0; t.vy = 0; t.vr = 0; });
    addEventListener("pointermove", e => { if (!dragT) return; dragT.x = e.clientX - dOX; dragT.y = e.clientY - dOY; dragT.el.style.left = `${dragT.x}px`; dragT.el.style.top = `${dragT.y}px`; });
    addEventListener("pointerup", () => { if (!dragT) return; dragT.vx = (Math.random() - .5) * 3; dragT.vy = -2; dragT = null; });
    restoreBtn.addEventListener("click", restoreInterface);
    window.DeepShield = { gravity: activateGravity, restore: restoreInterface };
})();
