/**
 * SiRekap UI Interactions (CSP-safe: zero inline handlers).
 */
(function () {
  "use strict";

  document.addEventListener("DOMContentLoaded", function () {
    // Demo account quick-fill buttons on Login & Mock SSO pages
    document.querySelectorAll("[data-fill-target]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        const targetSelector = btn.getAttribute("data-fill-target");
        const fillValue = btn.getAttribute("data-fill-value") || "";
        const target = document.querySelector(targetSelector);
        if (target) {
          target.value = fillValue;
          target.focus();
        }
        const passTargetSel = btn.getAttribute("data-fill-pass-target");
        const passValue = btn.getAttribute("data-fill-pass-value");
        if (passTargetSel && passValue !== null) {
          const passTarget = document.querySelector(passTargetSel);
          if (passTarget) {
            passTarget.value = passValue;
          }
        }
      });
    });

    // Confirmation guard for destructive POST forms
    document.querySelectorAll("form[data-confirm]").forEach(function (form) {
      form.addEventListener("submit", function (event) {
        const msg = form.getAttribute("data-confirm");
        if (msg && !window.confirm(msg)) {
          event.preventDefault();
        }
      });
    });

    // Live 0-100 visual validation on batch grade inputs
    document.querySelectorAll("input[data-score-input]").forEach(function (input) {
      const validate = function () {
        const raw = input.value.trim();
        if (raw === "") {
          input.classList.remove("is-invalid", "is-valid");
          return;
        }
        const num = Number(raw);
        if (Number.isNaN(num) || num < 0 || num > 100) {
          input.classList.add("is-invalid");
          input.classList.remove("is-valid");
        } else {
          input.classList.remove("is-invalid");
          input.classList.add("is-valid");
        }
      };
      input.addEventListener("input", validate);
      input.addEventListener("blur", validate);
    });

    // Auto-submit filter selects
    document.querySelectorAll("select[data-auto-submit]").forEach(function (selectEl) {
      selectEl.addEventListener("change", function () {
        if (selectEl.form) {
          selectEl.form.submit();
        }
      });
    });

    // Instant filter for checkbox pickers inside Admin Class assignment form
    document.querySelectorAll("input[data-filter-list]").forEach(function (searchInput) {
      const containerId = searchInput.getAttribute("data-filter-list");
      const container = document.getElementById(containerId);
      if (!container) return;

      searchInput.addEventListener("input", function () {
        const needle = searchInput.value.trim().toLowerCase();
        container.querySelectorAll("[data-filter-item]").forEach(function (item) {
          const haystack = (item.getAttribute("data-filter-text") || item.textContent || "").toLowerCase();
          item.classList.toggle("d-none", needle !== "" && !haystack.includes(needle));
        });
      });
    });
  });
})();
