/* Shared client-side utilities for Digital Footprint Investigation Engine */

window.DFIE = {
  escapeHtml(value) {
    if (value === null || value === undefined) return "";
    return String(value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  },

  riskBadgeClass(level) {
    const l = (level || "low").toLowerCase();
    if (l === "high" || l === "critical") return "badge-risk-high";
    if (l === "elevated") return "badge-risk-elevated";
    if (l === "moderate") return "badge-risk-moderate";
    return "badge-risk-low";
  },

  epistemicClass(category) {
    const c = (category || "").toLowerCase();
    if (c.includes("fact")) return "epistemic-fact";
    if (c.includes("ai")) return "epistemic-ai";
    return "epistemic-allegation";
  },

  stanceBadge(stance) {
    const s = (stance || "Contextual").toLowerCase();
    if (s === "supporting") return '<span class="badge badge-risk-elevated">Supporting Claim</span>';
    if (s === "contradicting") return '<span class="badge badge-risk-low">Contradicting / Fact-Check</span>';
    return '<span class="badge badge-risk-moderate">Contextual Record</span>';
  },

  showToast(message, type = "info") {
    const container = document.getElementById("dfie-toast-container");
    if (!container) return;
    const colorMap = {
      success: "border-success text-success",
      danger: "border-danger text-danger",
      warning: "border-warning text-warning",
      info: "border-info text-info",
    };
    const cls = colorMap[type] || colorMap.info;
    const toastEl = document.createElement("div");
    toastEl.className = `toast align-items-center bg-dark text-light border ${cls} show mb-2`;
    toastEl.setAttribute("role", "alert");
    toastEl.innerHTML = `
      <div class="d-flex">
        <div class="toast-body small">${DFIE.escapeHtml(message)}</div>
        <button type="button" class="btn-close btn-close-white me-2 m-auto" aria-label="Close"></button>
      </div>`;
    toastEl.querySelector(".btn-close").addEventListener("click", () => toastEl.remove());
    container.appendChild(toastEl);
    setTimeout(() => toastEl.remove(), 4500);
  },

  async fetchJson(url, options = {}) {
    const resp = await fetch(url, {
      headers: { "Content-Type": "application/json", ...(options.headers || {}) },
      ...options,
    });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) {
      throw new Error(data.error || `Request failed with status ${resp.status}`);
    }
    return data;
  },
};
