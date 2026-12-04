/**
 * SiRekap Chart.js Visualizations — Teal & Makara Paper Palette (CSP-safe).
 */
(function () {
  "use strict";

  const FONT_FAMILY = "'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif";
  const GRID_COLOR = "rgba(17, 20, 27, 0.06)";
  const TICK_COLOR = "#5b6474";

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
    Chart.defaults.plugins.tooltip.backgroundColor = "#11141b";
    Chart.defaults.plugins.tooltip.titleColor = "#facc15";
    Chart.defaults.plugins.tooltip.bodyColor = "#f8fafc";
    Chart.defaults.plugins.tooltip.padding = 12;
    Chart.defaults.plugins.tooltip.cornerRadius = 10;
  }

  function renderStudentCharts() {
    const payload = readJsonScript("student-chart-data");
    if (!payload || typeof Chart === "undefined") return;

    const trendCanvas = document.getElementById("studentTrendChart");
    if (trendCanvas && payload.trend && payload.trend.labels.length > 0) {
      const ctx = trendCanvas.getContext("2d");
      const gradient = ctx.createLinearGradient(0, 0, 0, 260);
      gradient.addColorStop(0, "rgba(13, 148, 136, 0.22)");
      gradient.addColorStop(1, "rgba(13, 148, 136, 0.0)");

      new Chart(trendCanvas, {
        type: "line",
        data: {
          labels: payload.trend.labels,
          datasets: [
            {
              label: "Nilai saya",
              data: payload.trend.studentScores,
              borderColor: "#0d9488",
              backgroundColor: gradient,
              pointBackgroundColor: "#ffffff",
              pointBorderColor: "#0d9488",
              pointBorderWidth: 2.5,
              pointRadius: 5,
              pointHoverRadius: 7,
              borderWidth: 2.75,
              fill: true,
              tension: 0.3,
            },
            {
              label: "Rata-rata kelas",
              data: payload.trend.classAverages,
              borderColor: "#94a3b8",
              borderDash: [5, 5],
              pointRadius: 3,
              pointBackgroundColor: "#94a3b8",
              borderWidth: 2,
              fill: false,
              tension: 0.28,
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
              backgroundColor: ["#11141b", "#0d9488", "#1d4ed8", "#d97706"],
              borderRadius: 8,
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
              backgroundColor: "#11141b",
              hoverBackgroundColor: "#0d9488",
              borderRadius: 8,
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
                "#0d9488",
              ],
              borderWidth: 3,
              borderColor: "#ffffff",
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          cutout: "68%",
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
