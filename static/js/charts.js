/* EVENTMATE Chart.js helpers: Campus Night theme (ink / lime / coral), light + dark aware. */

window.EMCharts = (function () {
  const instances = {};
  const isDark = () => document.documentElement.getAttribute("data-theme") === "dark";
  // ink flips to bone in dark mode so the first series never vanishes on the dark card
  const ink = () => (isDark() ? "#EEECE5" : "#0F1115");
  const pal = () => [ink(), "#FF4D2E", "#C6F432", "#13804F", "#F2B705", "#6B5BFF", "#00A3B4", "#E0457B", "#8A8F9C", "#FF9A3D"];
  const text = () => (isDark() ? "#9BA0AB" : "#5F6370");
  const grid = () => (isDark() ? "rgba(255,255,255,.07)" : "rgba(15,17,21,.07)");

  function base() {
    if (typeof Chart === "undefined") return;
    Chart.defaults.font.family = "'Geist', system-ui, sans-serif";
    Chart.defaults.font.size = 12;
    Chart.defaults.color = text();
    Chart.defaults.animation = { duration: 900, easing: "easeOutQuart" };
    Chart.defaults.plugins.legend.labels.usePointStyle = true;
    Chart.defaults.plugins.legend.labels.pointStyle = "rectRounded";
    Chart.defaults.plugins.legend.labels.boxWidth = 10;
    Chart.defaults.plugins.legend.labels.padding = 16;
    Object.assign(Chart.defaults.plugins.tooltip, {
      backgroundColor: "#0F1115", titleColor: "#C6F432", bodyColor: "#F3F1EA",
      padding: 12, cornerRadius: 12, displayColors: true, boxPadding: 4,
      titleFont: { family: "'Unbounded', sans-serif", weight: "600", size: 12 },
    });
  }

  const scales = (extra = {}) => ({
    x: { grid: { display: false }, border: { display: false }, ticks: { color: text() } },
    y: { beginAtZero: true, grid: { color: grid() }, border: { display: false }, ticks: { color: text(), padding: 8 }, ...extra },
  });

  function destroyIfExists(id) {
    if (instances[id]) { instances[id].destroy(); delete instances[id]; }
  }
  function make(id, config) {
    const el = document.getElementById(id);
    if (!el || typeof Chart === "undefined") return null;
    base(); destroyIfExists(id);
    instances[id] = new Chart(el, config);
    return instances[id];
  }

  function renderBarChart(id, labels, datasets, options = {}) {
    datasets = datasets.map((d, i) => Object.assign({ borderRadius: 10, borderSkipped: false, maxBarThickness: 38,
      backgroundColor: pal()[i % pal().length] }, d));
    return make(id, {
      type: "bar", data: { labels, datasets },
      options: Object.assign({
        responsive: true, maintainAspectRatio: false,
        plugins: { legend: { position: "bottom" } }, scales: scales(),
        animation: { delay: (c) => (c.type === "data" ? c.dataIndex * 70 + c.datasetIndex * 120 : 0) },
      }, options),
    });
  }

  function renderLineChart(id, labels, data, label = "p(n)", color = "#FF4D2E") {
    return make(id, {
      type: "line",
      data: { labels, datasets: [{
        label, data, borderColor: color, borderWidth: 3, fill: true, tension: 0.35,
        pointRadius: 0, pointHoverRadius: 7, pointHoverBackgroundColor: "#C6F432", pointHoverBorderColor: "#0F1115", pointHoverBorderWidth: 2,
        backgroundColor: (c) => {
          const { ctx, chartArea } = c.chart; if (!chartArea) return "rgba(255,77,46,.15)";
          const g = ctx.createLinearGradient(0, chartArea.top, 0, chartArea.bottom);
          g.addColorStop(0, "rgba(255,77,46,.34)"); g.addColorStop(1, "rgba(255,77,46,0)"); return g;
        },
      }] },
      options: { responsive: true, maintainAspectRatio: false, interaction: { mode: "index", intersect: false },
        plugins: { legend: { display: true, position: "bottom" } }, scales: scales() },
    });
  }

  function renderDoughnutChart(id, labels, data) {
    return make(id, {
      type: "doughnut",
      data: { labels, datasets: [{ data, backgroundColor: labels.map((_, i) => pal()[(i + 1) % pal().length]),
        borderWidth: 0, spacing: 4, borderRadius: 10, hoverOffset: 10 }] },
      options: { responsive: true, maintainAspectRatio: false, cutout: "68%",
        plugins: { legend: { position: "bottom" } },
        animation: { animateRotate: true, animateScale: true, duration: 1100 } },
    });
  }

  // theme toggle: re-tint axes/legend and swap the ink/bone series colour in place
  new MutationObserver(() => {
    const prev = isDark() ? "#0F1115" : "#EEECE5", next = ink();
    base();
    Object.values(instances).forEach((c) => {
      c.data.datasets.forEach((d) => {
        if (d.backgroundColor === prev) d.backgroundColor = next;
        else if (Array.isArray(d.backgroundColor)) d.backgroundColor = d.backgroundColor.map((x) => (x === prev ? next : x));
      });
      Object.values(c.options.scales || {}).forEach((s) => {
        if (s.ticks) s.ticks.color = text();
        if (s.grid && s.grid.display !== false) s.grid.color = grid();
      });
      c.options.plugins.legend.labels.color = text();
      c.update("none");
    });
  }).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });

  return {
    get PALETTE() { return pal(); },
    renderBarChart, renderLineChart, renderDoughnutChart,
  };
})();
