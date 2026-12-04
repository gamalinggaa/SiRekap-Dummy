/**
 * SiRekap Chart.js Visualizations — Restrained Academic Ledger Palette (CSP-safe).
 */
(function () {
  "use strict";

  const FONT_FAMILY = "'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif";
  const GRID_COLOR = "#eef1f6";
  const TICK_COLOR = "#525b6b";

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
    Chart.defaults.font.size = 12;
    Chart.defaults.color = TICK_COLOR;
    Chart.defaults.plugins.tooltip.backgroundColor = "#111827";
    Chart.defaults.plugins.tooltip.padding = 10;
    Chart.defaults.plugins.tooltip.cornerRadius = 6;
  }

  function renderStudentCharts() {
    const payload = readJsonScript("student-chart-data");
    if (!payload || typeof Chart === "undefined") return;

    const trendCanvas = document.getElementById("studentTrendChart");
    if (trendCanvas && payload.trend && payload.trend.labels.length > 0) {
      new Chart(trendCanvas, {
        type: "line",
        data: {
          labels: payload.trend.labels,
          datasets: [
            {
              label: "Nilai saya",
              data: payload.trend.studentScores,
              borderColor: "#163a70",
              backgroundColor: "rgba(22, 58, 112, 0.07)",
              pointBackgroundColor: "#ffffff",
              pointBorderColor: "#163a70",
              pointBorderWidth: 2,
              pointRadius: 4,
              pointHoverRadius: 6,
              borderWidth: 2.25,
              fill: true,
              tension: 0.2,
            },
            {
              label: "Rata-rata kelas",
              data: payload.trend.classAverages,
              borderColor: "#94a3b8",
              borderDash: [5, 5],
              pointRadius: 2.5,
              borderWidth: 1.75,
              fill: false,
              tension: 0.2,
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
            legend: {
              position: "top",
              align: "end",
              labels: { boxWidth: 12, usePointStyle: true },
            },
            tooltip: { mode: "index", intersect: false },
          },
        },
      });
    }

    const courseCanvas = document.getElementById("studentCourseChart");
    if (courseCanvas && payload.courses && payload.courses.labels.length > 0) {
      new Chart(courseCanvas, {
        type: "bar",
        data: {
          labels: payload.courses.labels,
          datasets: [
            {
              label: "Rata-rata nilai",
              data: payload.courses.averages,
              backgroundColor: "#163a70",
              hoverBackgroundColor: "#0f2b54",
              borderRadius: 5,
              maxBarThickness: 42,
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
              ticks: { stepSize: 25 },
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
              backgroundColor: "#163a70",
              hoverBackgroundColor: "#0f2b54",
              borderRadius: 5,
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
                "#dc2626",
                "#d97706",
                "#64748b",
                "#2563eb",
                "#0f766e",
              ],
              borderWidth: 2,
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
