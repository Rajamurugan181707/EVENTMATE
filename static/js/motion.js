// EVENTMATE v2 motion layer: pointer glow, hero partition field, count-ups, magnetic buttons.
(() => {
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;

  // pointer glow (CSS reads --mx/--my on body::before)
  addEventListener("pointermove", (e) => {
    document.body.style.setProperty("--mx", e.clientX + "px");
    document.body.style.setProperty("--my", e.clientY + "px");
  }, { passive: true });

  document.addEventListener("DOMContentLoaded", () => {
    // count-up on KPI values that are plain numbers
    document.querySelectorAll(".em-kpi-value").forEach((el) => {
      const target = parseInt(el.textContent.replace(/[^\d]/g, ""), 10);
      if (still || !Number.isFinite(target) || !/^\s*[\d,]+\s*$/.test(el.textContent)) return;
      const t0 = performance.now(), dur = 1200;
      const tick = (t) => {
        const k = Math.min(1, (t - t0) / dur), e = 1 - Math.pow(1 - k, 4);
        el.textContent = Math.round(target * e).toLocaleString();
        if (k < 1) requestAnimationFrame(tick);
      };
      requestAnimationFrame(tick);
    });

    // live countdown chips: data-at / data-end are "YYYY-MM-DDTHH:MM" in local time
    const chips = document.querySelectorAll(".em-countdown[data-at]");
    const pad = (n) => String(n).padStart(2, "0");
    const paint = () => chips.forEach((el) => {
      const at = new Date(el.dataset.at), end = new Date(el.dataset.end || el.dataset.at), now = Date.now();
      if (isNaN(at)) return;
      let ms = at - now, txt, cls = "";
      if (ms > 0) {
        const d = Math.floor(ms / 864e5), h = Math.floor(ms / 36e5) % 24, m = Math.floor(ms / 6e4) % 60, s = Math.floor(ms / 1e3) % 60;
        txt = d > 0 ? `Starts in ${d}d ${pad(h)}h ${pad(m)}m` : `Starts in ${pad(h)}:${pad(m)}:${pad(s)}`;
        if (d === 0) cls = "is-soon";
      } else if (now < end) { txt = "Live now"; cls = "is-live"; }
      else { txt = "Ended"; cls = "is-past"; }
      el.textContent = txt;
      el.className = el.className.replace(/\bis-\w+/g, "").trim() + (cls ? " " + cls : "");
    });
    if (chips.length) { paint(); setInterval(paint, 1000); }

    // chart skeletons: shimmer until Chart.js has drawn into the canvas (gives up after 8s)
    document.querySelectorAll("canvas[id]").forEach((cv) => {
      const box = cv.parentElement; box.classList.add("em-skel");
      const t0 = performance.now();
      const check = () => {
        const drawn = window.Chart && Chart.getChart && Chart.getChart(cv);
        if (drawn || performance.now() - t0 > 8000) { box.classList.remove("em-skel"); box.classList.add("em-skel-done"); }
        else setTimeout(check, 120);
      };
      setTimeout(check, still ? 0 : 350);
    });

    if (still) return;

    // magnetic pull on large buttons
    document.querySelectorAll(".em-hero .btn, .em-magnetic").forEach((b) => {
      b.addEventListener("pointermove", (e) => {
        const r = b.getBoundingClientRect();
        b.style.translate = `${(e.clientX - r.left - r.width / 2) * 0.18}px ${(e.clientY - r.top - r.height / 2) * 0.25}px`;
      });
      b.addEventListener("pointerleave", () => (b.style.translate = ""));
    });

    // hero: drifting Ferrers dots that bunch toward the pointer
    const cv = document.querySelector("canvas.em-hero-dots");
    if (!cv) return;
    const ctx = cv.getContext("2d"), dpr = Math.min(devicePixelRatio, 2);
    let W, H, dots = [], px = -999, py = -999, run = true;
    const size = () => {
      W = cv.clientWidth; H = cv.clientHeight;
      cv.width = W * dpr; cv.height = H * dpr; ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      dots = [];
      for (let x = 14; x < W; x += 28) for (let y = 14; y < H; y += 28)
        dots.push({ x, y, ox: x, oy: y, lime: Math.random() < 0.03 });
    };
    size(); addEventListener("resize", size);
    cv.parentElement.addEventListener("pointermove", (e) => { const r = cv.getBoundingClientRect(); px = e.clientX - r.left; py = e.clientY - r.top; });
    cv.parentElement.addEventListener("pointerleave", () => { px = py = -999; });
    new IntersectionObserver(([en]) => { run = en.isIntersecting; if (run) requestAnimationFrame(draw); }).observe(cv);
    function draw(t) {
      ctx.clearRect(0, 0, W, H);
      for (const d of dots) {
        const dx = px - d.ox, dy = py - d.oy, dist = Math.hypot(dx, dy), pull = Math.max(0, 1 - dist / 180);
        const wave = Math.sin(t / 1400 + d.ox / 90 + d.oy / 120) * 2;
        d.x += (d.ox + dx * pull * 0.25 - d.x) * 0.12;
        d.y += (d.oy + dy * pull * 0.25 + wave - d.y) * 0.12;
        ctx.fillStyle = d.lime ? "#c6f432" : `rgba(255,255,255,${0.07 + pull * 0.5})`;
        ctx.beginPath(); ctx.arc(d.x, d.y, d.lime ? 2.6 : 1.4 + pull * 1.8, 0, 6.283); ctx.fill();
      }
      if (run) requestAnimationFrame(draw);
    }
    requestAnimationFrame(draw);
  });
})();
