/**
 * SiRekap Chart.js Visualizations (CSP-safe: reads data from json_script elements).
 */
(function () {
  "use strict";

  function readJsonScript(elementId) {
    const el = document.getElementById(elementId);
    if (!el) return null;
    try {
      return JSON.parse(el.textContent);
    } catch (err) {
      return null;
    }
  }

  function renderStudentCharts() {
    const payload = readJsonScript("student-chart-data");
    if (!payload || typeof Chart === "undefined") return;

    // 1. Line Chart: Perkembangan Nilai Mahasiswa vs Rata-Rata Kelas
    const trendCanvas = document.getElementById("studentTrendChart");
    if (trendCanvas && payload.trend && payload.trend.labels.length > 0) {
      new Chart(trendCanvas, {
        type: "line",
        data: {
          labels: payload.trend.labels,
          datasets: [
            {
              label: "Nilai Saya",
              data: payload.trend.studentScores,
              borderColor: "#0b2545",
              backgroundColor: "rgba(11, 37, 69, 0.12)",
              pointBackgroundColor: "#ffcd00",
              pointBorderColor: "#0b2545",
              pointBorderWidth: 2,
              pointRadius: 5,
              borderWidth: 3,
              fill: true,
              tension: 0.28,
            },
            {
              label: "Rata-Rata Kelas",
              data: payload.trend.classAverages,
              borderColor: "#64748b",
              borderDash: [6, 5],
              pointRadius: 3,
              borderWidth: 2,
              fill: false,
              tension: 0.25,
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
              grid: { color: "rgba(148, 163, 184, 0.2)" },
            },
            x: {
              grid: { display: false },
            },
          },
          plugins: {
            legend: { position: "top" },
            tooltip: { mode: "index", intersect: false },
          },
        },
      });
    }

    // 2. Bar Chart: Rata-Rata Nilai per Kelas
    const courseCanvas = document.getElementById("studentCourseChart");
    if (courseCanvas && payload.courses && payload.courses.labels.length > 0) {
      new Chart(courseCanvas, {
        type: "bar",
        data: {
          labels: payload.courses.labels,
          datasets: [
            {
              label: "Rata-Rata Nilai",
              data: payload.courses.averages,
              backgroundColor: ["#0b2545", "#1d4ed8", "#0f766e", "#d97706"],
              borderRadius: 8,
              maxBarThickness: 54,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          scales: {
            y: { min: 0, max: 100, ticks: { stepSize: 20 } },
            x: { grid: { display: false } },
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

    // 1. Bar Chart: Rata-Rata Nilai per Kuis/Ujian
    const avgCanvas = document.getElementById("assistantAssessmentChart");
    if (avgCanvas && payload.assessments && payload.assessments.labels.length > 0) {
      new Chart(avgCanvas, {
        type: "bar",
        data: {
          labels: payload.assessments.labels,
          datasets: [
            {
              label: "Rata-Rata Kelas",
              data: payload.assessments.averages,
              backgroundColor: "rgba(11, 37, 69, 0.88)",
              hoverBackgroundColor: "#ffcd00",
              borderRadius: 8,
              maxBarThickness: 46,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          scales: {
            y: { min: 0, max: 100, ticks: { stepSize: 20 } },
            x: { grid: { display: false } },
          },
          plugins: {
            legend: { display: false },
          },
        },
      });
    }

    // 2. Doughnut Chart: Distribusi Rentang Nilai Mahasiswa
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
                "#f59e0b",
                "#3b82f6",
                "#0ea5e9",
                "#16a34a",
              ],
              borderWidth: 2,
              borderColor: "#ffffff",
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          cutout: "60%",
          plugins: {
            legend: { position: "bottom" },
          },
        },
      });
    }
  }

  document.addEventListener("DOMContentLoaded", function () {
    renderStudentCharts();
    renderAssistantCharts();
  });
})();
