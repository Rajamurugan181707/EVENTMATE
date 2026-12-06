/* EVENTMATE Chart.js Visualization Helpers */

window.EMCharts = (function () {
  const PALETTE = [
    "#7C3AED",
    "#2563EB",
    "#10B981",
    "#F59E0B",
    "#EC4899",
    "#06B6D4",
    "#8B5CF6",
    "#14B8A6",
    "#F97316",
    "#6366F1",
  ];

  const instances = {};

  function destroyIfExists(id) {
    if (instances[id]) {
      instances[id].destroy();
      delete instances[id];
    }
  }

  function renderBarChart(canvasId, labels, datasets, options = {}) {
    const ctx = document.getElementById(canvasId);
    if (!ctx || typeof Chart === "undefined") return null;
    destroyIfExists(canvasId);
    instances[canvasId] = new Chart(ctx, {
      type: "bar",
      data: { labels, datasets },
      options: Object.assign(
        {
          responsive: true,
          maintainAspectRatio: false,
          plugins: {
            legend: { position: "bottom" },
          },
          scales: {
            y: { beginAtZero: true },
          },
        },
        options
      ),
    });
    return instances[canvasId];
  }

  function renderLineChart(canvasId, labels, data, label = "p(n)", color = "#7C3AED") {
    const ctx = document.getElementById(canvasId);
    if (!ctx || typeof Chart === "undefined") return null;
    destroyIfExists(canvasId);
    instances[canvasId] = new Chart(ctx, {
      type: "line",
      data: {
        labels,
        datasets: [
          {
            label,
            data,
            borderColor: color,
            backgroundColor: "rgba(124, 58, 237, 0.14)",
            borderWidth: 2.6,
            fill: true,
            tension: 0.32,
            pointRadius: 3.5,
            pointHoverRadius: 6,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: true, position: "bottom" } },
        scales: { y: { beginAtZero: true } },
      },
    });
    return instances[canvasId];
  }

  function renderDoughnutChart(canvasId, labels, data) {
    const ctx = document.getElementById(canvasId);
    if (!ctx || typeof Chart === "undefined") return null;
    destroyIfExists(canvasId);
    instances[canvasId] = new Chart(ctx, {
      type: "doughnut",
      data: {
        labels,
        datasets: [
          {
            data,
            backgroundColor: labels.map((_, i) => PALETTE[i % PALETTE.length]),
            borderWidth: 2,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutout: "62%",
        plugins: { legend: { position: "bottom" } },
      },
    });
    return instances[canvasId];
  }

  return {
    PALETTE,
    renderBarChart,
    renderLineChart,
    renderDoughnutChart,
  };
})();
