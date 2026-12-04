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

  function renderStudentCharts() {
    const payload = readJsonScript("student-chart-data");
    if (!payload || typeof Chart === "undefined") return;

    const trendCanvas = document.getElementById("studentTrendChart");
    if (trendCanvas && payload.trend && payload.trend.labels.length > 0) {
      const ctx = trendCanvas.getContext("2d");
      const gradient = ctx.createLinearGradient(0, 0, 0, 260);
      gradient.addColorStop(0, "rgba(22, 50, 105, 0.16)");
      gradient.addColorStop(1, "rgba(22, 50, 105, 0.0)");

      new Chart(trendCanvas, {
        type: "line",
        data: {
          labels: payload.trend.labels,
          datasets: [
            {
              label: "Nilai saya",
              data: payload.trend.studentScores,
              borderColor: "#163269",
              backgroundColor: gradient,
              pointBackgroundColor: "#ffffff",
              pointBorderColor: "#163269",
              pointBorderWidth: 2.25,
              pointRadius: 4.5,
              pointHoverRadius: 6.5,
              borderWidth: 2.5,
              fill: true,
              tension: 0.28,
            },
            {
              label: "Rata-rata kelas",
              data: payload.trend.classAverages,
              borderColor: "#94a3b8",
              borderDash: [5, 5],
              pointRadius: 3,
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
            },
          },
          plugins: {
            legend: {
              position: "top",
              align: "end",
              labels: { boxWidth: 10, usePointStyle: true, padding: 14 },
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
      new Chart(avgCanvas, {
        type: "bar",
        data: {
          labels: payload.assessments.labels,
          datasets: [
            {
              label: "Rata-rata kelas",
              data: payload.assessments.averages,
              backgroundColor: "#163269",
              hoverBackgroundColor: "#274c94",
              borderRadius: 7,
              maxBarThickness: 38,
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
            },
          },
          plugins: {
            legend: { display: false },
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
