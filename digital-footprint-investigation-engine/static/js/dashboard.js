document.addEventListener("DOMContentLoaded", async () => {
  try {
    const data = await DFIE.fetchJson("/api/dashboard");
    renderRiskChart(data.risk_distribution);
    renderTimelineChart(data.timeline);
    renderStanceChart(data.stance_breakdown);
  } catch (err) {
    DFIE.showToast("Failed to load dashboard metrics: " + err.message, "danger");
  }
});

function renderRiskChart(dist) {
  const ctx = document.getElementById("riskDistributionChart");
  if (!ctx) return;
  new Chart(ctx, {
    type: "doughnut",
    data: {
      labels: ["Low", "Moderate", "Elevated", "High"],
      datasets: [
        {
          data: [dist.Low || 0, dist.Moderate || 0, dist.Elevated || 0, dist.High || 0],
          backgroundColor: ["#10b981", "#38bdf8", "#f59e0b", "#ef4444"],
          borderColor: "#0a1020",
          borderWidth: 3,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      cutout: "64%",
      plugins: {
        legend: {
          position: "bottom",
          labels: { color: "#cbd5e1", padding: 16, usePointStyle: true },
        },
      },
    },
  });
}

function renderTimelineChart(timeline) {
  const ctx = document.getElementById("timelineTrendChart");
  if (!ctx) return;
  const labels = timeline.map((t) => t.day);
  const counts = timeline.map((t) => t.count);
  const avgRisks = timeline.map((t) => t.avg_risk);

  new Chart(ctx, {
    type: "bar",
    data: {
      labels,
      datasets: [
        {
          label: "Investigations",
          data: counts,
          backgroundColor: "rgba(124, 58, 237, 0.55)",
          borderColor: "#a855f7",
          borderWidth: 1,
          borderRadius: 6,
          yAxisID: "y",
        },
        {
          label: "Avg AI Risk Score",
          data: avgRisks,
          type: "line",
          borderColor: "#38bdf8",
          backgroundColor: "rgba(56, 189, 248, 0.15)",
          tension: 0.35,
          fill: true,
          yAxisID: "y1",
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      scales: {
        x: { ticks: { color: "#94a3b8" }, grid: { color: "rgba(148,163,184,0.08)" } },
        y: {
          beginAtZero: true,
          ticks: { color: "#94a3b8", stepSize: 1 },
          grid: { color: "rgba(148,163,184,0.08)" },
        },
        y1: {
          position: "right",
          min: 0,
          max: 100,
          ticks: { color: "#38bdf8" },
          grid: { drawOnChartArea: false },
        },
      },
      plugins: {
        legend: { labels: { color: "#cbd5e1" } },
      },
    },
  });
}

function renderStanceChart(stance) {
  const ctx = document.getElementById("stanceChart");
  if (!ctx) return;
  new Chart(ctx, {
    type: "bar",
    data: {
      labels: ["Supporting Claim", "Contradicting", "Contextual"],
      datasets: [
        {
          label: "Evidence Count",
          data: [stance.Supporting || 0, stance.Contradicting || 0, stance.Contextual || 0],
          backgroundColor: ["rgba(245, 158, 11, 0.65)", "rgba(16, 185, 129, 0.65)", "rgba(56, 189, 248, 0.65)"],
          borderColor: ["#f59e0b", "#10b981", "#38bdf8"],
          borderWidth: 1,
          borderRadius: 6,
        },
      ],
    },
    options: {
      indexAxis: "y",
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: {
        x: { beginAtZero: true, ticks: { color: "#94a3b8", stepSize: 1 }, grid: { color: "rgba(148,163,184,0.08)" } },
        y: { ticks: { color: "#cbd5e1" }, grid: { display: false } },
      },
    },
  });
}
