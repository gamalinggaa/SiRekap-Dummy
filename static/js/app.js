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

    // 9. Interactive Target Grade Planner (Live Client-Side Simulator + Slider/Presets/Stepper)
    const plannerRoot = document.getElementById("targetPlannerRoot");
    const targetInput = document.getElementById("id_target_score");
    const targetRange = document.getElementById("targetScoreRange");
    const targetLiveVal = document.getElementById("targetRangeLabel");
    const upcomingInput = document.getElementById("id_upcoming_count");
    const modeSelect = document.getElementById("id_calculation_mode");

    if (targetInput && targetRange) {
      const fmtComma = function (num, digits) {
        return Number(num).toFixed(digits).replace(".", ",");
      };

      const letterFromScore = function (score) {
        if (score >= 85) return "A";
        if (score >= 80) return "A-";
        if (score >= 75) return "B+";
        if (score >= 70) return "B";
        if (score >= 65) return "B-";
        if (score >= 60) return "C+";
        if (score >= 55) return "C";
        if (score >= 40) return "D";
        return "E";
      };

      const evalStatus = function (req) {
        if (req <= 0) {
          return {
            tag: "Sudah Tercapai",
            shortTag: "Terpenuhi",
            tagClass: "sr-tag-green",
            ringClass: "sr-ring-green",
            pinClass: "pin-green",
            barClass: "sr-bullet-fill-teal",
            guidance: "Target sudah terlampaui dari nilai saat ini. Pertahankan konsistensi belajar Anda.",
          };
        }
        if (req <= 75) {
          return {
            tag: "Realistis",
            shortTag: "Realistis",
            tagClass: "sr-tag-green",
            ringClass: "sr-ring-green",
            pinClass: "pin-green",
            barClass: "sr-bullet-fill-teal",
            guidance: "Target realistis untuk dicapai dengan ritme belajar yang konsisten.",
          };
        }
        if (req <= 90) {
          return {
            tag: "Dapat Dicapai",
            shortTag: "Dapat Dicapai",
            tagClass: "sr-tag-blue",
            ringClass: "sr-ring-blue",
            pinClass: "pin-blue",
            barClass: "",
            guidance: "Target dapat dicapai. Perbanyak latihan soal untuk menjaga performa di atas rata-rata.",
          };
        }
        if (req <= 100) {
          return {
            tag: "Menantang",
            shortTag: "Menantang",
            tagClass: "sr-tag-amber",
            ringClass: "sr-ring-amber",
            pinClass: "pin-amber",
            barClass: "sr-bullet-fill-amber",
            guidance: "Target cukup menantang — dibutuhkan performa mendekati sempurna pada komponen berikutnya.",
          };
        }
        return {
          tag: "Melebihi 100",
          shortTag: "Melebihi 100",
          tagClass: "sr-tag-red",
          ringClass: "sr-ring-red",
          pinClass: "pin-red",
          barClass: "sr-bullet-fill-amber",
          guidance:
            "Target melebihi batas maksimum 100 untuk sisa komponen yang dipilih. Sesuaikan target atau jumlah komponen tersisa.",
        };
      };

      const hasPlanData = plannerRoot && plannerRoot.hasAttribute("data-current-count");
      const meta = hasPlanData
        ? {
            currentCount: parseInt(plannerRoot.getAttribute("data-current-count"), 10) || 0,
            currentSum: parseFloat(plannerRoot.getAttribute("data-current-sum")) || 0,
            currentAvg: parseFloat(plannerRoot.getAttribute("data-current-avg")) || 0,
            usedWeight: parseFloat(plannerRoot.getAttribute("data-used-weight")) || 0,
            weightedEarned: parseFloat(plannerRoot.getAttribute("data-weighted-earned")) || 0,
            remainingWeight: parseFloat(plannerRoot.getAttribute("data-remaining-weight")) || 0,
          }
        : null;

      const computeReq = function (targetVal, mode, upcomingCount) {
        if (!meta) return 0;
        if (mode === "weighted" && meta.remainingWeight > 0) {
          return Math.round((((targetVal - meta.weightedEarned) * 100) / meta.remainingWeight) * 100) / 100;
        }
        const safeUpcoming = Math.max(1, Math.min(20, upcomingCount || 1));
        const totalSlots = meta.currentCount + safeUpcoming;
        return Math.round(((targetVal * totalSlots - meta.currentSum) / safeUpcoming) * 100) / 100;
      };

      const tpTargetHeading = document.getElementById("tpTargetHeading");
      const tpStatusBadge = document.getElementById("tpStatusBadge");
      const tpRingProgress = document.getElementById("tpRingProgress");
      const tpRingValue = document.getElementById("tpRingValue");
      const tpTargetDisplay = document.getElementById("tpTargetDisplay");
      const tpTargetLetter = document.getElementById("tpTargetLetter");
      const tpGuidance = document.getElementById("tpGuidance");
      const tpFormulaNote = document.getElementById("tpFormulaNote");
      const tpRequiredExact = document.getElementById("tpRequiredExact");
      const tpScaleTargetPin = document.getElementById("tpScaleTargetPin");
      const tpScaleReqPin = document.getElementById("tpScaleReqPin");
      const tpLegendTarget = document.getElementById("tpLegendTarget");
      const tpLegendReq = document.getElementById("tpLegendReq");
      const upcomingGroup = document.getElementById("upcomingCountGroup");
      const upcomingHint = document.getElementById("upcomingModeHint");

      const updateSliderFill = function (val) {
        const min = Number(targetRange.min) || 40;
        const max = Number(targetRange.max) || 100;
        const pct = Math.max(0, Math.min(100, ((val - min) / (max - min)) * 100));
        targetRange.style.setProperty("--range-pct", pct.toFixed(1) + "%");
      };

      const renderLivePlan = function (targetVal, skipRingInit) {
        const clampedTarget = Math.max(0, Math.min(100, targetVal));
        const targetLetter = letterFromScore(clampedTarget);
        const mode = modeSelect ? modeSelect.value : "average";
        const upcomingCount = upcomingInput
          ? Math.max(1, Math.min(20, parseInt(upcomingInput.value, 10) || 1))
          : 2;

        updateSliderFill(clampedTarget);
        if (targetLiveVal) {
          targetLiveVal.textContent = fmtComma(clampedTarget, 1) + " · " + targetLetter;
        }

        // Sync active preset pills & milestone card selection
        document.querySelectorAll(".csui-preset-btn[data-target-preset]").forEach(function (btn) {
          const pVal = Number(btn.getAttribute("data-target-preset"));
          btn.classList.toggle("active", Math.abs(pVal - clampedTarget) < 0.01);
        });
        document.querySelectorAll(".csui-milestone-card[data-milestone-threshold]").forEach(function (card) {
          const mVal = Number(card.getAttribute("data-milestone-threshold"));
          card.classList.toggle("is-selected", Math.abs(mVal - clampedTarget) < 0.01);
        });

        // Sync segmented mode buttons + upcoming count state
        document.querySelectorAll("[data-mode-choice]").forEach(function (btn) {
          btn.classList.toggle("active", btn.getAttribute("data-mode-choice") === mode);
        });
        if (upcomingGroup && meta) {
          const isWeightedActive = mode === "weighted" && meta.remainingWeight > 0;
          upcomingGroup.classList.toggle("opacity-50", isWeightedActive);
          if (upcomingHint) {
            upcomingHint.textContent = isWeightedActive
              ? "Dihitung otomatis dari sisa bobot " + meta.remainingWeight.toFixed(0) + "%"
              : "Kuis / ujian mendatang";
          }
        }

        if (!meta) return;

        const req = computeReq(clampedTarget, mode, upcomingCount);
        const displayReq = Math.max(0, req);
        const info = evalStatus(req);

        if (tpTargetHeading) tpTargetHeading.textContent = fmtComma(clampedTarget, 2);
        if (tpTargetDisplay) tpTargetDisplay.textContent = fmtComma(clampedTarget, 2);
        if (tpTargetLetter) tpTargetLetter.textContent = targetLetter;
        if (tpLegendTarget) tpLegendTarget.textContent = fmtComma(clampedTarget, 1);
        if (tpLegendReq) tpLegendReq.textContent = req > 100 ? ">100" : fmtComma(displayReq, 1);

        if (tpStatusBadge) {
          tpStatusBadge.textContent = info.tag;
          tpStatusBadge.className = "sr-tag " + info.tagClass;
        }
        if (tpGuidance) tpGuidance.textContent = info.guidance;
        if (tpFormulaNote) {
          if (mode === "weighted" && meta.remainingWeight > 0) {
            tpFormulaNote.textContent =
              "Berdasarkan total bobot terisi " +
              meta.usedWeight.toFixed(1) +
              "% (poin terkumpul " +
              meta.weightedEarned.toFixed(2) +
              ") dan sisa bobot " +
              meta.remainingWeight.toFixed(1) +
              "%.";
          } else {
            tpFormulaNote.textContent =
              "Berdasarkan " +
              meta.currentCount +
              " komponen bernilai (rata-rata " +
              meta.currentAvg.toFixed(2) +
              ") dan " +
              upcomingCount +
              " komponen mendatang.";
          }
        }

        if (tpRequiredExact) {
          tpRequiredExact.textContent =
            req <= 0
              ? "Dibutuhkan: 0,00 (terpenuhi)"
              : req > 100
                ? "Dibutuhkan: > 100 (" + fmtComma(req, 1) + ")"
                : "Dibutuhkan: " + fmtComma(displayReq, 2);
        }

        if (tpRingValue) {
          tpRingValue.textContent = req > 100 ? ">100" : fmtComma(displayReq, 1);
        }
        if (tpRingProgress && !skipRingInit) {
          const radius = Number(tpRingProgress.getAttribute("r")) || 50;
          const circumference = 2 * Math.PI * radius;
          const clampedRing = Math.max(0, Math.min(100, displayReq));
          tpRingProgress.style.strokeDasharray = String(circumference);
          tpRingProgress.style.strokeDashoffset = String(circumference - (clampedRing / 100) * circumference);
          tpRingProgress.classList.remove("sr-ring-green", "sr-ring-blue", "sr-ring-amber", "sr-ring-red");
          tpRingProgress.classList.add(info.ringClass);
        }

        if (tpScaleTargetPin) {
          tpScaleTargetPin.style.left = clampedTarget.toFixed(1) + "%";
        }
        if (tpScaleReqPin) {
          const pinPos = Math.max(0, Math.min(100, displayReq));
          tpScaleReqPin.style.left = pinPos.toFixed(1) + "%";
          tpScaleReqPin.classList.remove("pin-green", "pin-blue", "pin-amber", "pin-red");
          tpScaleReqPin.classList.add(info.pinClass);
        }

        // Update all 4 UI Letter Grade milestone cards
        document.querySelectorAll(".csui-milestone-card[data-milestone-threshold]").forEach(function (card) {
          const threshold = Number(card.getAttribute("data-milestone-threshold"));
          if (Number.isNaN(threshold)) return;
          const mReq = computeReq(threshold, mode, upcomingCount);
          const mDisplay = Math.max(0, mReq);
          const mInfo = evalStatus(mReq);

          const tagEl = card.querySelector("[data-m-tag]");
          if (tagEl) {
            tagEl.textContent = mInfo.shortTag;
            tagEl.className = "sr-tag " + mInfo.tagClass;
          }
          const reqEl = card.querySelector("[data-m-req]");
          if (reqEl) {
            if (mReq <= 100) {
              reqEl.textContent = fmtComma(mDisplay, 2);
              reqEl.style.color = "";
            } else {
              reqEl.textContent = "> 100";
              reqEl.style.color = "var(--status-red-fg)";
            }
          }
          const barEl = card.querySelector("[data-m-bar]");
          if (barEl) {
            const barWidth = Math.max(0, Math.min(100, mDisplay));
            barEl.style.width = barWidth.toFixed(0) + "%";
            barEl.className = "sr-bullet-fill" + (mInfo.barClass ? " " + mInfo.barClass : "");
          }
        });
      };

      const syncFromInput = function (skipRingInit) {
        const parsed = parseFloat(targetInput.value);
        const val = Number.isNaN(parsed) ? 85 : Math.max(0, Math.min(100, parsed));
        targetRange.value = String(Math.max(40, Math.min(100, val)));
        renderLivePlan(val, skipRingInit === true);
      };

      const syncFromRange = function () {
        const val = Number(targetRange.value);
        targetInput.value = val.toFixed(2);
        renderLivePlan(val, false);
      };

      targetInput.addEventListener("input", function () {
        syncFromInput(false);
      });
      targetRange.addEventListener("input", syncFromRange);

      document.querySelectorAll("[data-target-preset]").forEach(function (btn) {
        btn.addEventListener("click", function () {
          const preset = Number(btn.getAttribute("data-target-preset"));
          if (!Number.isNaN(preset)) {
            targetInput.value = preset.toFixed(2);
            syncFromInput(false);
          }
        });
      });

      document.querySelectorAll("[data-mode-choice]").forEach(function (btn) {
        btn.addEventListener("click", function () {
          const chosen = btn.getAttribute("data-mode-choice");
          if (modeSelect && chosen) {
            modeSelect.value = chosen;
            syncFromInput(false);
          }
        });
      });

      if (modeSelect) {
        modeSelect.addEventListener("change", function () {
          syncFromInput(false);
        });
      }

      if (upcomingInput) {
        upcomingInput.addEventListener("input", function () {
          syncFromInput(false);
        });
        document.querySelectorAll("[data-step-delta]").forEach(function (btn) {
          btn.addEventListener("click", function () {
            const delta = parseInt(btn.getAttribute("data-step-delta"), 10) || 0;
            const current = parseInt(upcomingInput.value, 10) || 1;
            const next = Math.max(1, Math.min(20, current + delta));
            upcomingInput.value = String(next);
            syncFromInput(false);
          });
        });
      }

      syncFromInput(true);
    }

    // 10. Print / Save as PDF buttons (CSP-safe)
    document.querySelectorAll("[data-print-page]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        window.print();
      });
    });
  });
})();
