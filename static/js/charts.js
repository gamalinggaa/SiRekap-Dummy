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

  // Short axis labels: "Kuis 4: List, Dict & File I/O" -> "Kuis 4"
  function shortAxisLabel(label) {
    const text = String(label || "");
    const head = text.split(":")[0].trim();
    return head.length > 16 ? head.slice(0, 15).trim() + "…" : head;
  }

  // Zoom the y-axis toward the data so small differences stay visible
  function niceMin(values) {
    const nums = (values || []).filter(function (v) {
      return typeof v === "number" && !Number.isNaN(v);
    });
    if (!nums.length) return 0;
    const lowest = Math.min.apply(null, nums);
    return Math.max(0, Math.min(60, Math.floor((lowest - 10) / 10) * 10));
  }

  // Quiet dashed reference line at y = 85 ("Batas A"); explained in panel subtitle
  const threshold85Plugin = {
    id: "csuiThreshold85",
    beforeDatasetsDraw: function (chart) {
      const yScale = chart.scales && chart.scales.y;
      const area = chart.chartArea;
      if (!yScale || !area) return;
      const yPos = yScale.getPixelForValue(85);
      if (yPos < area.top || yPos > area.bottom) return;

      const ctx = chart.ctx;
      ctx.save();
      ctx.beginPath();
      ctx.setLineDash([5, 5]);
      ctx.strokeStyle = "rgba(214, 27, 35, 0.55)";
      ctx.lineWidth = 1.3;
      ctx.moveTo(area.left, yPos);
      ctx.lineTo(area.right, yPos);
      ctx.stroke();
      ctx.restore();
    },
  };

  // Center total label inside assistant doughnut distribution chart
  const doughnutCenterPlugin = {
    id: "csuiDoughnutCenter",
    afterDraw: function (chart) {
      const total = chart.options && chart.options.plugins && chart.options.plugins.csuiCenterTotal;
      if (typeof total !== "number" || !chart.chartArea) return;
      const area = chart.chartArea;
      const cx = (area.left + area.right) / 2;
      const cy = (area.top + area.bottom) / 2;
      const ctx = chart.ctx;
      ctx.save();
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.font = "800 22px " + FONT_FAMILY;
      ctx.fillStyle = "#163269";
      ctx.fillText(String(total), cx, cy - 7);
      ctx.font = "500 11px " + FONT_FAMILY;
      ctx.fillStyle = "#526079";
      ctx.fillText("Entri Nilai", cx, cy + 13);
      ctx.restore();
    },
  };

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
        plugins: [threshold85Plugin],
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
              min: niceMin(payload.trend.studentScores.concat(payload.trend.classAverages)),
              max: 100,
              ticks: { stepSize: 10 },
              border: { display: false },
              grid: { color: GRID_COLOR },
            },
            x: {
              border: { display: false },
              grid: { display: false },
              ticks: {
                maxRotation: 0,
                autoSkipPadding: 18,
                callback: function (value) {
                  return shortAxisLabel(this.getLabelForValue(value));
                },
              },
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
                title: function (items) {
                  if (!items.length) return "";
                  const idx = items[0].dataIndex;
                  const cls = (payload.trend.classNames || [])[idx];
                  return items[0].label + (cls ? " · " + cls : "");
                },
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
        plugins: [threshold85Plugin],
        data: {
          labels: payload.assessments.labels,
          datasets: [
            {
              label: "Rata-Rata Kelas",
              data: payload.assessments.averages,
              backgroundColor: "#163269",
              hoverBackgroundColor: "#274c94",
              borderRadius: 6,
              borderSkipped: false,
              maxBarThickness: 34,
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
              ticks: {
                maxRotation: 0,
                autoSkipPadding: 18,
                callback: function (value) {
                  return shortAxisLabel(this.getLabelForValue(value));
                },
              },
            },
          },
          plugins: {
            legend: { display: false },
            tooltip: {
              callbacks: {
                title: function (items) {
                  if (!items.length) return "";
                  const idx = items[0].dataIndex;
                  const cls = (payload.assessments.classNames || [])[idx];
                  return items[0].label + (cls ? " · " + cls : "");
                },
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
        plugins: [doughnutCenterPlugin],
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
          cutout: "68%",
          plugins: {
            csuiCenterTotal: totalDist,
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
