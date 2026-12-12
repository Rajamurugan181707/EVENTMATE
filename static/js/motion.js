// EVENTMATE v2 motion layer: pointer glow, count-ups, magnetic buttons.
(() => {
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;

  // pointer glow (CSS reads --mx/--my on body::before)
  addEventListener("pointermove", (e) => {
    document.body.style.setProperty("--mx", e.clientX + "px");
    document.body.style.setProperty("--my", e.clientY + "px");
  }, { passive: true });
  // switch the light off when the pointer leaves the window
  document.documentElement.addEventListener("pointerleave", () => {
    document.body.style.removeProperty("--mx");
    document.body.style.removeProperty("--my");
  });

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

    // liquid glass logo leans toward the pointer
    const logo = document.querySelector(".em-glass-logo");
    if (logo) addEventListener("pointermove", (e) => {
      const r = logo.getBoundingClientRect();
      const lean = (d) => Math.max(-1, Math.min(1, d / 400)) * 22;
      logo.style.setProperty("--ry", lean(e.clientX - r.left - r.width / 2) + "deg");
      logo.style.setProperty("--rx", -lean(e.clientY - r.top - r.height / 2) + "deg");
    }, { passive: true });

    // magnetic pull on large buttons
    document.querySelectorAll(".em-hero .btn, .em-magnetic").forEach((b) => {
      b.addEventListener("pointermove", (e) => {
        const r = b.getBoundingClientRect();
        b.style.translate = `${(e.clientX - r.left - r.width / 2) * 0.18}px ${(e.clientY - r.top - r.height / 2) * 0.25}px`;
      });
      b.addEventListener("pointerleave", () => (b.style.translate = ""));
    });
  });
})();
