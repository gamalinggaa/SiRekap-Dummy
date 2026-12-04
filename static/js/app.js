/**
 * SiRekap UI Interactions (CSP-safe: zero inline handlers).
 */
(function () {
  "use strict";

  document.addEventListener("DOMContentLoaded", function () {
    // 1. Animate SVG Radial Score Rings
    document.querySelectorAll("[data-ring-score]").forEach(function (circle) {
      const score = Number(circle.getAttribute("data-ring-score"));
      const radius = Number(circle.getAttribute("r")) || 50;
      const circumference = 2 * Math.PI * radius;
      circle.style.strokeDasharray = String(circumference);
      circle.style.strokeDashoffset = String(circumference);

      const clamped = Number.isNaN(score) ? 0 : Math.max(0, Math.min(100, score));
      const targetOffset = circumference - (clamped / 100) * circumference;
      window.requestAnimationFrame(function () {
        circle.style.strokeDashoffset = String(targetOffset);
      });
    });

    // 2. Register page role tab switcher (Mahasiswa vs Asisten Dosen)
    const roleHidden = document.getElementById("id_account_type");
    const roleTabs = document.querySelectorAll("[data-role-tab]");
    const studentFields = document.getElementById("registerStudentCodeGroup");
    const assistantFields = document.getElementById("registerAssistantCodeGroup");
    const registerSubmitBtn = document.getElementById("registerSubmitBtn");

    function activateRoleTab(roleValue) {
      if (!roleHidden) return;
      roleHidden.value = roleValue;
      roleTabs.forEach(function (tab) {
        const isActive = tab.getAttribute("data-role-tab") === roleValue;
        tab.classList.toggle("active", isActive);
        tab.setAttribute("aria-selected", isActive ? "true" : "false");
      });
      if (studentFields) {
        studentFields.classList.toggle("d-none", roleValue !== "mahasiswa");
      }
      if (assistantFields) {
        assistantFields.classList.toggle("d-none", roleValue !== "asisten_dosen");
      }
      if (registerSubmitBtn) {
        registerSubmitBtn.textContent =
          roleValue === "asisten_dosen"
            ? "Verifikasi & Daftar Asisten Dosen"
            : "Daftar sebagai Mahasiswa";
      }
    }

    if (roleHidden && roleTabs.length > 0) {
      roleTabs.forEach(function (tab) {
        tab.addEventListener("click", function () {
          activateRoleTab(tab.getAttribute("data-role-tab"));
        });
      });
      activateRoleTab(roleHidden.value || "mahasiswa");
    }

    // 3. Copy code chips (for class join codes & assistant invite codes)
    document.querySelectorAll("[data-copy-code]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        const code = btn.getAttribute("data-copy-code");
        if (!code || !navigator.clipboard) return;
        navigator.clipboard.writeText(code).then(function () {
          const original = btn.innerHTML;
          btn.textContent = "Tersalin";
          window.setTimeout(function () {
            btn.innerHTML = original;
          }, 1400);
        });
      });
    });

    // 4. Demo account quick-fill buttons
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

    // 5. Accessible Bootstrap confirmation modal for destructive / leave-class POST forms
    const confirmModalEl = document.getElementById("srConfirmModal");
    const confirmTitleEl = document.getElementById("srConfirmTitle");
    const confirmMsgEl = document.getElementById("srConfirmMessage");
    const confirmProceedBtn = document.getElementById("srConfirmProceed");
    let pendingConfirmForm = null;

    if (confirmModalEl && confirmProceedBtn && typeof bootstrap !== "undefined") {
      const confirmModal = bootstrap.Modal.getOrCreateInstance(confirmModalEl);

      confirmProceedBtn.addEventListener("click", function () {
        if (!pendingConfirmForm) return;
        const formToSubmit = pendingConfirmForm;
        pendingConfirmForm = null;
        formToSubmit.dataset.confirmed = "true";
        confirmModal.hide();
        formToSubmit.submit();
      });

      confirmModalEl.addEventListener("hidden.bs.modal", function () {
        pendingConfirmForm = null;
      });

      document.querySelectorAll("form[data-confirm]").forEach(function (form) {
        form.addEventListener("submit", function (event) {
          if (form.dataset.confirmed === "true") {
            return;
          }
          const msg = form.getAttribute("data-confirm");
          if (!msg) return;
          event.preventDefault();
          pendingConfirmForm = form;
          if (confirmTitleEl) {
            confirmTitleEl.textContent = form.getAttribute("data-confirm-title") || "Konfirmasi tindakan";
          }
          if (confirmMsgEl) {
            confirmMsgEl.textContent = msg;
          }
          confirmProceedBtn.textContent = form.getAttribute("data-confirm-btn") || "Ya, Lanjutkan";
          confirmModal.show();
        });
      });
    } else {
      document.querySelectorAll("form[data-confirm]").forEach(function (form) {
        form.addEventListener("submit", function (event) {
          const msg = form.getAttribute("data-confirm");
          if (msg && !window.confirm(msg)) {
            event.preventDefault();
          }
        });
      });
    }

    // 6. Live 0-100 visual validation on batch grade inputs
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

    // 7. Auto-submit filter selects
    document.querySelectorAll("select[data-auto-submit]").forEach(function (selectEl) {
      selectEl.addEventListener("change", function () {
        if (selectEl.form) {
          selectEl.form.submit();
        }
      });
    });

    // 8. Instant filter for Admin Class assignment pickers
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

    // 9. Interactive Target Grade Presets & Live Slider Sync
    const targetInput = document.getElementById("id_target_score");
    const targetRange = document.getElementById("targetScoreRange");
    const targetLiveVal = document.getElementById("targetRangeLabel");
    if (targetInput && targetRange) {
      const syncFromInput = function () {
        const val = Math.max(0, Math.min(100, Number(targetInput.value) || 85));
        targetRange.value = String(val);
        if (targetLiveVal) targetLiveVal.textContent = val.toFixed(1);
      };
      const syncFromRange = function () {
        const val = Number(targetRange.value);
        targetInput.value = val.toFixed(2);
        if (targetLiveVal) targetLiveVal.textContent = val.toFixed(1);
      };
      targetInput.addEventListener("input", syncFromInput);
      targetRange.addEventListener("input", syncFromRange);
      syncFromInput();

      document.querySelectorAll("[data-target-preset]").forEach(function (btn) {
        btn.addEventListener("click", function () {
          const preset = Number(btn.getAttribute("data-target-preset"));
          if (!Number.isNaN(preset)) {
            targetInput.value = preset.toFixed(2);
            syncFromInput();
          }
        });
      });
    }

    // 10. Print / Save as PDF buttons (CSP-safe)
    document.querySelectorAll("[data-print-page]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        window.print();
      });
    });
  });
})();
