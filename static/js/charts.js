/**
 * SiRekap Chart.js Visualizations — Official Fasilkom UI Blue (#163269) Palette.
 */
(function () {
  "use strict";

  const FONT_FAMILY = "'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif";
  const GRID_COLOR = "#eef2f8";
  const TICK_COLOR = "#53607a";

  function readJsonScript(elementId) {
    const el = document.getElementById(elementId);
    if (!el) return null;
    try {
      return JSON.parse(el.textContent);
    } catch (err) {
      return null;
    }
  }

  function applyChartDefaults() {
    if (typeof Chart === "undefined") return;
    Chart.defaults.font.family = FONT_FAMILY;
    Chart.defaults.font.size = 11.5;
    Chart.defaults.font.weight = "500";
    Chart.defaults.color = TICK_COLOR;
    Chart.defaults.plugins.tooltip.backgroundColor = "#111b2e";
    Chart.defaults.plugins.tooltip.titleColor = "#ffffff";
    Chart.defaults.plugins.tooltip.titleFont = { family: FONT_FAMILY, size: 12, weight: "600" };
    Chart.defaults.plugins.tooltip.bodyColor = "#e2e8f0";
    Chart.defaults.plugins.tooltip.bodyFont = { family: FONT_FAMILY, size: 11.5, weight: "500" };
    Chart.defaults.plugins.tooltip.padding = 11;
    Chart.defaults.plugins.tooltip.cornerRadius = 9;
    Chart.defaults.plugins.tooltip.displayColors = true;
    Chart.defaults.plugins.tooltip.boxPadding = 4;
  }

  function fmtIdScore(val) {
    if (typeof val !== "number" || Number.isNaN(val)) return "—";
    return val.toFixed(2).replace(".", ",");
  }

  function renderStudentCharts() {
    const payload = readJsonScript("student-chart-data");
    if (!payload || typeof Chart === "undefined") return;

    const trendCanvas = document.getElementById("studentTrendChart");
    if (trendCanvas && payload.trend && payload.trend.labels.length > 0) {
      const ctx = trendCanvas.getContext("2d");
      const gradient = ctx.createLinearGradient(0, 0, 0, 260);
      gradient.addColorStop(0, "rgba(22, 50, 105, 0.18)");
      gradient.addColorStop(1, "rgba(22, 50, 105, 0.0)");

      new Chart(trendCanvas, {
        type: "line",
        data: {
          labels: payload.trend.labels,
          datasets: [
            {
              label: "Nilai Anda",
              data: payload.trend.studentScores,
              borderColor: "#163269",
              backgroundColor: gradient,
              pointBackgroundColor: "#ffffff",
              pointBorderColor: "#163269",
              pointBorderWidth: 2.5,
              pointRadius: 5,
              pointHoverRadius: 7,
              pointHoverBackgroundColor: "#163269",
              pointHoverBorderColor: "#ffffff",
              borderWidth: 2.6,
              fill: true,
              tension: 0.3,
            },
            {
              label: "Rata-Rata Kelas",
              data: payload.trend.classAverages,
              borderColor: "#94a3b8",
              borderDash: [5, 5],
              pointRadius: 3.5,
              pointHoverRadius: 5,
              pointBackgroundColor: "#94a3b8",
              borderWidth: 1.8,
              fill: false,
              tension: 0.25,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          interaction: { mode: "index", intersect: false },
          scales: {
            y: {
              min: 0,
              max: 100,
              ticks: { stepSize: 20 },
              border: { display: false },
              grid: { color: GRID_COLOR },
            },
            x: {
              border: { display: false },
              grid: { display: false },
              ticks: { maxRotation: 0, autoSkipPadding: 14 },
            },
          },
          plugins: {
            legend: {
              position: "top",
              align: "end",
              labels: { boxWidth: 10, usePointStyle: true, padding: 14 },
            },
            tooltip: {
              callbacks: {
                label: function (context) {
                  return " " + context.dataset.label + ": " + fmtIdScore(context.parsed.y);
                },
              },
            },
          },
        },
      });
    }
  }

  function renderAssistantCharts() {
    const payload = readJsonScript("assistant-chart-data");
    if (!payload || typeof Chart === "undefined") return;

    const avgCanvas = document.getElementById("assistantAssessmentChart");
    if (avgCanvas && payload.assessments && payload.assessments.labels.length > 0) {
      const gradedCounts = payload.assessments.gradedCounts || [];
      new Chart(avgCanvas, {
        type: "bar",
        data: {
          labels: payload.assessments.labels,
          datasets: [
            {
              label: "Rata-Rata Kelas",
              data: payload.assessments.averages,
              backgroundColor: "#163269",
              hoverBackgroundColor: "#274c94",
              borderRadius: 8,
              borderSkipped: false,
              maxBarThickness: 40,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          scales: {
            y: {
              min: 0,
              max: 100,
              ticks: { stepSize: 20 },
              border: { display: false },
              grid: { color: GRID_COLOR },
            },
            x: {
              border: { display: false },
              grid: { display: false },
              ticks: { maxRotation: 0, autoSkipPadding: 14 },
            },
          },
          plugins: {
            legend: { display: false },
            tooltip: {
              callbacks: {
                label: function (context) {
                  const count = gradedCounts[context.dataIndex];
                  const suffix = typeof count === "number" ? " (" + count + " mahasiswa)" : "";
                  return " Rata-Rata: " + fmtIdScore(context.parsed.y) + suffix;
                },
              },
            },
          },
        },
      });
    }

    const distCanvas = document.getElementById("assistantDistributionChart");
    const totalDist = payload.distribution
      ? payload.distribution.counts.reduce((acc, n) => acc + n, 0)
      : 0;
    if (distCanvas && totalDist > 0) {
      new Chart(distCanvas, {
        type: "doughnut",
        data: {
          labels: payload.distribution.labels,
          datasets: [
            {
              data: payload.distribution.counts,
              backgroundColor: [
                "#d61b23",
                "#f59e0b",
                "#64748b",
                "#2563eb",
                "#0f766e",
              ],
              borderWidth: 3,
              borderColor: "#ffffff",
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          cutout: "66%",
          plugins: {
            legend: {
              position: "bottom",
              labels: { boxWidth: 10, padding: 12, usePointStyle: true },
            },
          },
        },
      });
    }
  }

  document.addEventListener("DOMContentLoaded", function () {
    applyChartDefaults();
    renderStudentCharts();
    renderAssistantCharts();
  });
})();
