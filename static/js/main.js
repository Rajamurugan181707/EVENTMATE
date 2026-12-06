/* EVENTMATE Core UI & Mathematical API Helper */

(function () {
  // 1. Dark Mode Persistence
  const htmlEl = document.documentElement;
  const savedTheme = localStorage.getItem("eventmate_theme") || "light";
  htmlEl.setAttribute("data-theme", savedTheme);

  function updateThemeIcon(theme) {
    const icon = document.getElementById("themeToggleIcon");
    if (!icon) return;
    icon.className = theme === "dark" ? "bi bi-sun-fill text-warning" : "bi bi-moon-stars-fill";
  }

  document.addEventListener("DOMContentLoaded", () => {
    updateThemeIcon(savedTheme);

    const toggleBtn = document.getElementById("themeToggleBtn");
    if (toggleBtn) {
      toggleBtn.addEventListener("click", () => {
        const next = htmlEl.getAttribute("data-theme") === "dark" ? "light" : "dark";
        htmlEl.setAttribute("data-theme", next);
        localStorage.setItem("eventmate_theme", next);
        updateThemeIcon(next);
      });
    }

    // 2. Mobile Sidebar Drawer
    const sidebar = document.getElementById("emSidebar");
    const backdrop = document.getElementById("emSidebarBackdrop");
    const menuBtn = document.getElementById("mobileMenuBtn");

    function closeSidebar() {
      if (sidebar) sidebar.classList.remove("open");
      if (backdrop) backdrop.classList.remove("open");
    }

    if (menuBtn && sidebar && backdrop) {
      menuBtn.addEventListener("click", () => {
        sidebar.classList.toggle("open");
        backdrop.classList.toggle("open");
      });
      backdrop.addEventListener("click", closeSidebar);
    }
  });

  // 3. Global CSRF-aware JSON POST helper
  window.eventmatePost = async function (url, payload) {
    const csrfMeta = document.querySelector('meta[name="csrf-token"]');
    const token = csrfMeta ? csrfMeta.getAttribute("content") : "";
    const resp = await fetch(url, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-CSRF-Token": token,
      },
      body: JSON.stringify(payload),
    });
    const data = await resp.json();
    if (!resp.ok) {
      throw new Error(data.error || "Request failed");
    }
    return data;
  };

  // 4. Toast Notification Helper
  window.showToast = function (message, type = "success") {
    const container = document.getElementById("emToastContainer");
    if (!container) {
      alert(message);
      return;
    }
    const bgMap = {
      success: "text-bg-success",
      danger: "text-bg-danger",
      warning: "text-bg-warning",
      info: "text-bg-primary",
    };
    const toastEl = document.createElement("div");
    toastEl.className = `toast align-items-center ${bgMap[type] || "text-bg-dark"} border-0 show mb-2`;
    toastEl.setAttribute("role", "alert");
    toastEl.innerHTML = `
      <div class="d-flex">
        <div class="toast-body fw-medium">${message}</div>
        <button type="button" class="btn-close btn-close-white me-2 m-auto" onclick="this.closest('.toast').remove()"></button>
      </div>
    `;
    container.appendChild(toastEl);
    setTimeout(() => toastEl.remove(), 4500);
  };

  // 5. INR Currency Formatter
  window.formatINR = function (amount) {
    return "₹" + Number(amount || 0).toLocaleString("en-IN");
  };
})();
