// EVENTMATE wow layer: page curtain, cover art, tilt, ring cursor, reveals, Ctrl+K palette, calendar, ticket pass.
(() => {
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const fine = matchMedia("(hover: hover) and (pointer: fine)").matches;
  const root = document.documentElement;
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];

  /* ---------- Page curtain: arrive (the page starts covered, bars slide away) ---------- */
  if (root.classList.contains("em-arrive")) {
    try { sessionStorage.removeItem("emCurtain"); } catch (e) {}
    if (still) root.classList.remove("em-arrive");
    else {
      const go = () => setTimeout(() => root.classList.add("em-curtain-out"), 120);
      document.readyState === "loading" ? document.addEventListener("DOMContentLoaded", go) : go();
    }
  }
  addEventListener("pageshow", (e) => {
    if (!e.persisted) return;
    root.classList.remove("em-curtain-go");
    try { sessionStorage.removeItem("emCurtain"); } catch (err) {}
  });

  /* ---------- Page curtain: leave (internal link click) ---------- */
  const skip = /^\/(reports|static|api)\b|\.(csv|pdf|png|jpe?g|svg|zip)$/i;
  const guessLabel = (path) => {
    const seg = path.split("/").filter(Boolean);
    const numeric = /^\d+$/.test(seg[seg.length - 1] || "");
    const name = seg.filter((x) => !/^\d+$/.test(x)).pop() || "Home";
    const t = name.replace(/[-_]/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
    return numeric && t.endsWith("s") ? t.slice(0, -1) : t;
  };
  addEventListener("click", (e) => {
    if (still || e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    const a = e.target.closest && e.target.closest("a[href]");
    if (!a || (a.target && a.target !== "_self") || a.hasAttribute("download") || a.dataset.bsToggle) return;
    const u = new URL(a.href, location.href);
    if (u.origin !== location.origin || !/^https?:$/.test(u.protocol)) return;
    if (u.pathname === location.pathname && u.search === location.search) return;
    if (skip.test(u.pathname)) return;
    e.preventDefault();
    let label = (a.dataset.label || a.textContent).replace(/\s+/g, " ").trim().replace(/\bP\d$/, "").trim();
    if (!label || label.length > 34) label = guessLabel(u.pathname);
    try { sessionStorage.setItem("emCurtain", JSON.stringify({ t: Date.now(), label })); } catch (err) {}
    const el = $("#emCurtainLabel"); if (el) el.textContent = label;
    root.classList.remove("em-arrive", "em-curtain-out");
    root.classList.add("em-curtain-go");
    setTimeout(() => { location.href = u.href; }, 380);
    setTimeout(() => root.classList.remove("em-curtain-go"), 5000); // safety if the navigation never happens
  });

  document.addEventListener("DOMContentLoaded", () => {
    /* ---------- Event cover art: seeded partition bars, one look per event ---------- */
    const COMBOS = [["#0F1115", "#C6F432", "#F3F1EA"], ["#FF4D2E", "#0F1115", "#F3F1EA"], ["#C6F432", "#0F1115", "#FF4D2E"],
      ["#13804F", "#C6F432", "#F3F1EA"], ["#1B1E25", "#FF4D2E", "#C6F432"], ["#F2B705", "#0F1115", "#FFFFFF"]];
    const hash = (s) => [...s].reduce((h, c) => (Math.imul(h, 31) + c.charCodeAt(0)) >>> 0, 7);
    const rng = (seed) => { let a = seed >>> 0; return () => { a = (a + 0x6D2B79F5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; };
    $$(".em-cover").forEach((el) => {
      const seed = hash((el.dataset.cat || "") + ":" + (el.dataset.seed || "0")), r = rng(seed);
      const [bg, a, b] = COMBOS[seed % COMBOS.length];
      const W = el.clientWidth || 400, H = el.clientHeight || 92;
      const n = 3 + Math.floor(r() * 2), bh = Math.min(22, H / (n * 1.8)), gap = (H - n * bh) / (n + 1);
      let svg = `<svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMinYMid slice" aria-hidden="true">`;
      for (let i = 0; i < n; i++) {
        const w = W * (0.22 + r() * 0.5), x = 20 + r() * 40, y = gap * (i + 1) + bh * i, fill = i === 1 ? a : b;
        svg += `<rect class="bar" style="--i:${i}" x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${w.toFixed(1)}" height="${bh.toFixed(1)}" rx="${bh / 2}" fill="${fill}"/>`;
        if (i === 1) svg += `<circle cx="${(x + w + bh * 1.2).toFixed(1)}" cy="${(y + bh / 2).toFixed(1)}" r="${(bh * 0.55).toFixed(1)}" fill="${a}"/>`;
      }
      el.innerHTML = svg + "</svg>"; el.style.setProperty("--c1", bg);
    });

    /* ---------- 3D tilt on hover cards + ring cursor ---------- */
    if (!still && fine) {
      $$(".em-card-hover, .em-event-tile").forEach((c) => {
        c.addEventListener("pointermove", (e) => {
          const r = c.getBoundingClientRect(), x = (e.clientX - r.left) / r.width - 0.5, y = (e.clientY - r.top) / r.height - 0.5;
          c.classList.add("is-tilting");
          c.style.setProperty("--ry", (x * 8).toFixed(2) + "deg"); c.style.setProperty("--rx", (-y * 8).toFixed(2) + "deg");
        });
        c.addEventListener("pointerleave", () => { c.classList.remove("is-tilting"); c.style.setProperty("--rx", "0deg"); c.style.setProperty("--ry", "0deg"); });
      });
      const ring = document.createElement("div");
      ring.className = "em-ring"; ring.setAttribute("aria-hidden", "true"); document.body.appendChild(ring);
      let tx = 0, ty = 0, x = 0, y = 0, raf = 0;
      const step = () => { x += (tx - x) * 0.2; y += (ty - y) * 0.2; ring.style.transform = `translate(${x}px,${y}px)`; raf = Math.abs(tx - x) + Math.abs(ty - y) > 0.3 ? requestAnimationFrame(step) : 0; };
      addEventListener("pointermove", (e) => {
        tx = e.clientX; ty = e.clientY; ring.classList.add("on");
        ring.classList.toggle("hot", !!(e.target.closest && e.target.closest("a,button,.btn,input,select,textarea,label,[role=button],.em-card-hover")));
        if (!raf) raf = requestAnimationFrame(step);
      }, { passive: true });
      root.addEventListener("mouseleave", () => ring.classList.remove("on"));
    }

    /* ---------- Scroll reveal for cards below the fold ---------- */
    if (!still && "IntersectionObserver" in window) {
      const io = new IntersectionObserver((ents) => ents.forEach((en) => {
        if (!en.isIntersecting) return;
        const t = en.target; io.unobserve(t); t.classList.add("em-in");
        setTimeout(() => t.classList.remove("em-pre", "em-in"), 1300); // hand transitions back to the card's own hover styles
      }), { threshold: 0.08, rootMargin: "0px 0px -6% 0px" });
      $$(".em-content .em-card, .em-content .em-kpi-card, .em-content .em-event-tile")
        .filter((el) => el.getBoundingClientRect().top > innerHeight * 0.92)
        .forEach((el, i) => { el.classList.add("em-pre"); el.style.setProperty("--rd", (i % 3) * 80 + "ms"); io.observe(el); });
    }

    /* ---------- Ctrl+K command palette ---------- */
    const pal = $("#emPalette"), inp = $("#emPaletteInput"), list = $("#emPaletteList");
    if (pal) {
      let events = null, flat = [], sel = 0, opener = null;
      // extra words people may type for a page, keyed by path (matched, never shown)
      const ALIASES = { "/partition-calculator": "calculator calc constrained compare comparison", "/partition-visualizer": "visualizer visualiser ferrers diagram graph chart",
        "/budget": "budget money cost expense spending finance", "/volunteers": "volunteer team squad group helpers", "/tasks": "task todo assignment work",
        "/venues": "venue hall room location place", "/events": "event calendar schedule browse", "/dashboard": "home overview stats analytics",
        "/ramanujan": "learn math maths history discover", "/notifications": "alerts inbox bell messages", "/profile": "account me profile",
        "/events/create": "new add event create", "/admin": "admin users approvals manage", "/register": "sign up signup account" };
      const pages = () => $$(".em-sidebar .em-nav-link").map((a) => ({ kind: "Page", icon: (a.querySelector("i") || {}).className || "bi bi-arrow-right",
        title: a.textContent.replace(/\s+/g, " ").trim().replace(/\bP\d$/, "").trim(), href: a.href, kw: ALIASES[new URL(a.href).pathname] || "" }));
      const actions = () => [{ kind: "Action", icon: "bi bi-moon-stars-fill", title: "Toggle dark mode", run: () => { const b = $("#themeToggleBtn"); if (b) b.click(); } }];
      const loadEvents = async () => {
        if (events) return; events = [];
        try {
          const r = await fetch("/api/palette", { headers: { Accept: "application/json" } });
          if ((r.headers.get("content-type") || "").includes("json")) events = (await r.json()).map((e) => ({ kind: "Event", icon: "bi bi-calendar-event-fill", title: e.title, sub: e.date, href: "/events/" + e.id }));
        } catch (err) {}
        render();
      };
      const render = () => {
        const q = inp.value.trim().toLowerCase(), toks = q.split(/\s+/).filter(Boolean);
        const match = (it) => toks.every((t) => (it.title + " " + it.kind + " " + (it.sub || "") + " " + (it.kw || "")).toLowerCase().includes(t));
        const all = [...pages(), ...(events || []), ...actions()].filter(match)
          .sort((a, b) => (b.title.toLowerCase().startsWith(q) ? 1 : 0) - (a.title.toLowerCase().startsWith(q) ? 1 : 0));
        flat = []; list.textContent = "";
        ["Page", "Event", "Action"].forEach((kind) => {
          const rows = all.filter((x) => x.kind === kind).slice(0, 8); if (!rows.length) return;
          const h = document.createElement("li"); h.className = "em-palette-group"; h.setAttribute("role", "presentation"); h.textContent = kind + "s"; list.appendChild(h);
          rows.forEach((it) => {
            const li = document.createElement("li"); li.id = "emp-" + flat.length; li.setAttribute("role", "option");
            li.innerHTML = '<span class="em-pi"><i></i></span><span class="em-pt"></span><small></small>';
            li.querySelector("i").className = it.icon; li.querySelector(".em-pt").textContent = it.title; li.querySelector("small").textContent = it.sub || it.kind;
            const idx = flat.length; li.addEventListener("click", () => run(it)); li.addEventListener("mousemove", () => mark(idx));
            flat.push(it); list.appendChild(li);
          });
        });
        if (!flat.length) { const e = document.createElement("li"); e.className = "em-palette-empty"; e.setAttribute("role", "presentation"); e.textContent = "Nothing matches that."; list.appendChild(e); }
        sel = Math.min(sel, Math.max(flat.length - 1, 0)); mark(sel);
      };
      const mark = (i) => {
        sel = i;
        $$("li[role=option]", list).forEach((li, k) => li.setAttribute("aria-selected", String(k === i)));
        const cur = $("#emp-" + i); if (cur) { inp.setAttribute("aria-activedescendant", cur.id); cur.scrollIntoView({ block: "nearest" }); }
      };
      const run = (it) => {
        close();
        if (it.run) return it.run();
        const a = document.createElement("a"); a.href = it.href; a.dataset.label = it.title; document.body.appendChild(a); a.click(); a.remove();
      };
      const open = () => { opener = document.activeElement; pal.hidden = false; inp.value = ""; sel = 0; render(); loadEvents(); inp.focus(); };
      const close = () => { pal.hidden = true; if (opener && opener.focus) opener.focus(); };
      const btn = $("#emPaletteBtn"); if (btn) btn.addEventListener("click", open);
      pal.addEventListener("mousedown", (e) => { if (e.target === pal) close(); });
      inp.addEventListener("input", () => { sel = 0; render(); });
      // capture phase so no other handler on the page can swallow the shortcut
      addEventListener("keydown", (e) => {
        if (!e.key) return;
        const typing = /^(INPUT|TEXTAREA|SELECT)$/.test((e.target.tagName || "")) || e.target.isContentEditable;
        if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); pal.hidden ? open() : close(); return; }
        if (pal.hidden) { if (e.key === "/" && !typing && !e.ctrlKey && !e.metaKey && !e.altKey) { e.preventDefault(); open(); } return; }
        if (e.key === "Escape") { e.preventDefault(); close(); }
        else if (e.key === "ArrowDown") { e.preventDefault(); if (flat.length) mark((sel + 1) % flat.length); }
        else if (e.key === "ArrowUp") { e.preventDefault(); if (flat.length) mark((sel - 1 + flat.length) % flat.length); }
        else if (e.key === "Enter") { e.preventDefault(); if (flat[sel]) run(flat[sel]); }
        else if (e.key === "Tab") e.preventDefault(); // keep focus inside the dialog
      }, true);
    }

    /* ---------- Events page: cards / calendar toggle ---------- */
    const grid = $("#emEventGrid"), cal = $("#emCalendar");
    if (grid && cal) {
      const evs = $$("[data-ev]", grid).map((c) => ({ d: c.dataset.date, t: c.dataset.title, h: c.dataset.href, s: c.dataset.status }));
      const today = new Date(), iso = (y, m, d) => `${y}-${String(m + 1).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
      const next = evs.map((e) => new Date(e.d + "T00:00")).filter((d) => d >= new Date(today.getFullYear(), today.getMonth(), today.getDate())).sort((a, b) => a - b)[0] || today;
      let cur = new Date(next.getFullYear(), next.getMonth(), 1);
      const el = (tag, cls, txt) => { const n = document.createElement(tag); if (cls) n.className = cls; if (txt != null) n.textContent = txt; return n; };
      const draw = () => {
        const y = cur.getFullYear(), m = cur.getMonth(); cal.textContent = "";
        const head = el("div", "em-cal-head"); head.appendChild(el("h2", "", cur.toLocaleString("en", { month: "long", year: "numeric" })));
        const nav = el("div", "em-cal-nav");
        [["prev", "bi-chevron-left", -1], ["next", "bi-chevron-right", 1]].forEach(([n, ic, d]) => {
          const b = el("button", "btn btn-outline-secondary btn-sm"); b.type = "button"; b.setAttribute("aria-label", n + " month"); b.innerHTML = `<i class="bi ${ic}"></i>`;
          b.addEventListener("click", () => { cur = new Date(y, m + d, 1); draw(); }); nav.appendChild(b);
        });
        head.appendChild(nav); cal.appendChild(head);
        const g = el("div", "em-cal-grid");
        ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].forEach((d) => g.appendChild(el("div", "em-cal-dow", d)));
        const lead = (new Date(y, m, 1).getDay() + 6) % 7, dim = new Date(y, m + 1, 0).getDate(), cells = Math.ceil((lead + dim) / 7) * 7;
        for (let i = 0; i < cells; i++) {
          const dt = new Date(y, m, 1 - lead + i), out = dt.getMonth() !== m, key = iso(dt.getFullYear(), dt.getMonth(), dt.getDate());
          const cell = el("div", "em-cal-day" + (out ? " is-out" : "") + (key === iso(today.getFullYear(), today.getMonth(), today.getDate()) ? " is-today" : ""));
          cell.appendChild(el("span", "em-cal-n", dt.getDate()));
          evs.filter((e) => e.d === key).forEach((e) => { const a = el("a", "em-cal-chip st-" + e.s, e.t); a.href = e.h; a.title = e.t; cell.appendChild(a); });
          g.appendChild(cell);
        }
        cal.appendChild(g);
        const ag = el("div", "em-cal-agenda"), inMonth = evs.filter((e) => e.d.startsWith(iso(y, m, 1).slice(0, 7))).sort((a, b) => a.d.localeCompare(b.d));
        if (!inMonth.length) ag.appendChild(el("p", "em-empty", "No events this month."));
        inMonth.forEach((e) => {
          const a = el("a"); a.href = e.h;
          const d = el("div", "em-d", e.d.slice(8)); d.appendChild(el("small", "", cur.toLocaleString("en", { month: "short" }).toUpperCase()));
          a.appendChild(d); a.appendChild(el("span", "fw-semibold", e.t)); ag.appendChild(a);
        });
        cal.appendChild(ag);
      };
      const setView = (v) => {
        grid.hidden = v === "calendar"; cal.hidden = v !== "calendar";
        $$(".em-seg button").forEach((b) => { const on = b.dataset.view === v; b.classList.toggle("is-on", on); b.setAttribute("aria-pressed", String(on)); });
        try { localStorage.setItem("eventmate_events_view", v); } catch (err) {}
        if (v === "calendar") draw();
      };
      $$(".em-seg button").forEach((b) => b.addEventListener("click", () => setView(b.dataset.view)));
      let saved = "cards"; try { saved = localStorage.getItem("eventmate_events_view") || "cards"; } catch (err) {}
      if (saved === "calendar") setView("calendar");
    }

    /* ---------- Ticket pass: QR, save as image, confetti ---------- */
    const tk = $("#emTicket");
    if (tk) {
      const url = tk.dataset.url + "?ticket=" + encodeURIComponent(tk.dataset.code);
      let qr = null;
      if (typeof qrcode === "function") {
        qr = qrcode(0, "M"); qr.addData(url); qr.make();
        $("#emQr").innerHTML = qr.createSvgTag({ cellSize: 4, margin: 0, scalable: true });
      }
      const roundRect = (g, x, y, w, h, r) => { g.beginPath(); g.moveTo(x + r, y); g.arcTo(x + w, y, x + w, y + h, r); g.arcTo(x + w, y + h, x, y + h, r); g.arcTo(x, y + h, x, y, r); g.arcTo(x, y, x + w, y, r); g.closePath(); };
      const drawTicket = async () => {
        if (document.fonts && document.fonts.ready) await document.fonts.ready;
        const W = 1200, H = 520, c = document.createElement("canvas"); c.width = W; c.height = H; const g = c.getContext("2d");
        g.fillStyle = "#0F1115"; roundRect(g, 0, 0, W, H, 44); g.fill();
        const glow = g.createRadialGradient(W * 0.7, 0, 0, W * 0.7, 0, 460); glow.addColorStop(0, "rgba(198,244,50,.22)"); glow.addColorStop(1, "rgba(198,244,50,0)");
        g.fillStyle = glow; g.fillRect(0, 0, W, H);
        g.fillStyle = "#C6F432"; g.font = "700 22px 'Geist Mono', monospace"; g.fillText("ADMIT ONE  ·  EVENTMATE", 64, 82);
        g.fillStyle = "#fff"; g.font = "800 46px Unbounded, sans-serif";
        let line = "", y = 148; const words = tk.dataset.event.split(" ");
        words.forEach((w) => { const t = line ? line + " " + w : w; if (g.measureText(t).width > 760 && line) { g.fillText(line, 64, y); y += 58; line = w; } else line = t; });
        g.fillText(line, 64, y);
        const meta = [["DATE", tk.dataset.date], ["TIME", tk.dataset.time], ["VENUE", tk.dataset.venue], ["ATTENDEE", tk.dataset.name]];
        meta.forEach(([k, v], i) => {
          const mx = 64 + (i % 2) * 400, my = 300 + Math.floor(i / 2) * 100;
          g.fillStyle = "#8d93a1"; g.font = "600 17px 'Geist Mono', monospace"; g.fillText(k, mx, my);
          g.fillStyle = "#fff"; g.font = "600 28px Geist, sans-serif"; g.fillText(v.length > 24 ? v.slice(0, 23) + "…" : v, mx, my + 38);
        });
        g.strokeStyle = "rgba(255,255,255,.25)"; g.setLineDash([10, 10]); g.lineWidth = 2; g.beginPath(); g.moveTo(900, 40); g.lineTo(900, H - 40); g.stroke(); g.setLineDash([]);
        g.fillStyle = "#fff"; roundRect(g, 940, 110, 220, 220, 22); g.fill();
        if (qr) { const n = qr.getModuleCount(), cs = Math.floor(190 / n), off = 955 + (190 - cs * n) / 2; g.fillStyle = "#0F1115";
          for (let r = 0; r < n; r++) for (let k = 0; k < n; k++) if (qr.isDark(r, k)) g.fillRect(off + k * cs, 125 + (190 - cs * n) / 2 + r * cs, cs, cs); }
        g.fillStyle = "#C6F432"; g.font = "700 26px 'Geist Mono', monospace"; g.textAlign = "center"; g.fillText(tk.dataset.code, 1050, 380);
        return c;
      };
      tk.drawTicket = drawTicket; // also lets tests render the picture without downloading
      $("#emTicketDl").addEventListener("click", async () => {
        (await drawTicket()).toBlob((b) => { const a = document.createElement("a"); a.href = URL.createObjectURL(b); a.download = "eventmate-ticket-" + tk.dataset.code + ".png"; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1500); }, "image/png");
      });

      if (tk.hasAttribute("data-confetti") && !still) {
        tk.scrollIntoView({ behavior: "smooth", block: "center" });
        setTimeout(() => {
          const r = tk.getBoundingClientRect(), cv = document.createElement("canvas"); cv.id = "emConfetti"; document.body.appendChild(cv);
          const dpr = Math.min(devicePixelRatio, 2); cv.width = innerWidth * dpr; cv.height = innerHeight * dpr;
          const g = cv.getContext("2d"); g.scale(dpr, dpr);
          const cols = ["#C6F432", "#FF4D2E", "#F3F1EA", "#F2B705", "#13804F"];
          const ps = Array.from({ length: 140 }, () => { const a = -Math.PI / 2 + (Math.random() - 0.5) * 2.4, v = 6 + Math.random() * 11;
            return { x: r.left + r.width / 2, y: r.top + r.height / 2, vx: Math.cos(a) * v, vy: Math.sin(a) * v, w: 6 + Math.random() * 7, h: 3 + Math.random() * 5, rot: Math.random() * 6, vr: (Math.random() - 0.5) * 0.4, c: cols[(Math.random() * cols.length) | 0] }; });
          const t0 = performance.now();
          const tick = (t) => {
            g.clearRect(0, 0, innerWidth, innerHeight); const k = (t - t0) / 2600;
            ps.forEach((p) => { p.vy += 0.34; p.vx *= 0.992; p.x += p.vx; p.y += p.vy; p.rot += p.vr;
              g.save(); g.translate(p.x, p.y); g.rotate(p.rot); g.globalAlpha = Math.max(0, 1 - k * k); g.fillStyle = p.c; g.fillRect(-p.w / 2, -p.h / 2, p.w, p.h); g.restore(); });
            k < 1 ? requestAnimationFrame(tick) : cv.remove();
          };
          requestAnimationFrame(tick);
        }, 700);
      }
    }
  });
})();
