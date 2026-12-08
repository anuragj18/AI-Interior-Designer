/* Shared Vibranium theme, navigation, and modal logic across all pages */
(function () {
  function applyTheme(t, save) {
    document.documentElement.setAttribute("data-theme", t);
    var btn = document.getElementById("theme");
    if (btn) {
      btn.setAttribute("aria-label", t === "dark" ? "Switch to light mode" : "Switch to dark mode");
    }
    if (save) {
      try { localStorage.setItem("theme", t); } catch (e) {}
    }
    if (typeof window.__onThemeChange === "function") {
      window.__onThemeChange(t);
    }
  }

  var cur = document.documentElement.getAttribute("data-theme") || "dark";
  applyTheme(cur, false);

  var btn = document.getElementById("theme");
  if (btn) {
    btn.addEventListener("click", function () {
      var next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
      applyTheme(next, true);
    });
  }

  // Studio Contact / Consultation Modal
  var contactBtn = document.getElementById("contactBtn");
  var modal = document.getElementById("contactModal");
  var closeBtn = document.getElementById("closeContact");
  if (contactBtn && modal) {
    contactBtn.addEventListener("click", function () { modal.classList.add("open"); });
    if (closeBtn) closeBtn.addEventListener("click", function () { modal.classList.remove("open"); });
    modal.addEventListener("click", function (e) {
      if (e.target === modal) modal.classList.remove("open");
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape") modal.classList.remove("open");
    });
  }

  // Closer Look hotspot interactivity
  var tip = document.getElementById("hotspotTip");
  if (tip) {
    var dots = document.querySelectorAll(".hotspot-dot");
    Array.prototype.forEach.call(dots, function (dot) {
      var showTip = function () {
        Array.prototype.forEach.call(dots, function (d) { d.classList.toggle("is-active", d === dot); });
        tip.textContent = dot.getAttribute("data-tip") || "";
      };
      dot.addEventListener("mouseenter", showTip);
      dot.addEventListener("focus", showTip);
      dot.addEventListener("click", function (e) {
        e.preventDefault();
        e.stopPropagation();
        showTip();
      });
    });
  }
})();
