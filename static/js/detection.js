const DEFAULT_WORKBENCH_POSTS = [
  {
    label: "Post A",
    account: "@metro_watch_feed",
    timestamp: "2026-12-08 13:52:00",
    text: "Unconfirmed sources indicate Zone 4 tap water contains elevated industrial solvents; share this warning immediately before officials delete it.",
  },
  {
    label: "Post B",
    account: "@civic_alerts_now",
    timestamp: "2026-12-08 14:04:00",
    text: "URGENT: Residents in Zone 4 warned that tap water contains undisclosed industrial solvents; share this warning immediately.",
  },
  {
    label: "Post C",
    account: "@transit_info_digest",
    timestamp: "2026-12-11 08:30:00",
    text: "Transit Board Resolution 2026-44 expands Line 14 express service headways starting February 2027.",
  },
];

document.addEventListener("DOMContentLoaded", () => {
  const selectEl = document.getElementById("detection-inv-select");
  selectEl?.addEventListener("change", loadDetectionOverview);

  const container = document.getElementById("custom-posts-container");
  DEFAULT_WORKBENCH_POSTS.forEach((p) => addCustomPostRow(container, p));

  document.getElementById("add-post-row-btn")?.addEventListener("click", () => {
    const idx = container.children.length + 1;
    addCustomPostRow(container, {
      label: `Post ${idx}`,
      account: `@public_handle_${idx}`,
      timestamp: "2026-12-11 12:00:00",
      text: "",
    });
  });

  document.getElementById("run-custom-det-btn")?.addEventListener("click", runCustomDetection);
  loadDetectionOverview();
});

async function loadDetectionOverview() {
  const invId = document.getElementById("detection-inv-select")?.value || "";
  const url = invId ? `/api/detection?investigation_id=${invId}` : "/api/detection";
  try {
    const data = await DFIE.fetchJson(url);
    const det = data.detection;
    document.getElementById("det-coord-score").textContent = `${det.coordination_score}/100 (${det.coordination_level})`;
    document.getElementById("det-coord-summary").textContent = det.summary;
    document.getElementById("det-sim-pairs").textContent = det.high_similarity_pairs ?? 0;
    document.getElementById("det-burst-pairs").textContent = det.temporal_burst_pairs ?? 0;

    const tbody = document.getElementById("det-pairs-body");
    if (!det.pairs || !det.pairs.length) {
      tbody.innerHTML = '<tr><td colspan="4" class="text-center text-muted py-4">No pairwise similarity matches above 20% in current selection.</td></tr>';
    } else {
      tbody.innerHTML = det.pairs
        .map(
          (p) => `
          <tr>
            <td>
              <div class="small text-white fw-semibold">${DFIE.escapeHtml(p.source_label)}</div>
              <div class="small text-cyber">&harr; ${DFIE.escapeHtml(p.target_label)}</div>
            </td>
            <td class="font-mono text-purple fw-semibold">${p.similarity_pct}%</td>
            <td class="small">
              ${p.minutes_apart !== null ? `<span class="font-mono">${p.minutes_apart} min</span>` : "N/A"}
              ${p.temporal_burst ? '<span class="badge badge-risk-high d-block mt-1">Burst Window</span>' : ""}
            </td>
            <td class="small text-muted">${DFIE.escapeHtml(p.explanation)}</td>
          </tr>`
        )
        .join("");
    }

    const claimsDiv = document.getElementById("det-claims-list");
    if (!data.claims || !data.claims.length) {
      claimsDiv.innerHTML = '<div class="small text-muted">No claims recorded.</div>';
    } else {
      claimsDiv.innerHTML = data.claims
        .map(
          (c) => `
          <div class="p-3 rounded bg-surface-dark border border-secondary border-opacity-25 mb-2">
            <div class="d-flex justify-content-between align-items-start gap-2 mb-1">
              <strong class="small text-white">${DFIE.escapeHtml(c.claim_text)}</strong>
              <span class="badge ${DFIE.riskBadgeClass(c.risk_level)}">${c.risk_score}/100</span>
            </div>
            <div class="small text-muted">
              Case #${c.investigation_id}: ${DFIE.escapeHtml(c.investigation_title)} &bull;
              Keywords: <span class="text-cyber">${DFIE.escapeHtml(c.keywords)}</span>
            </div>
          </div>`
        )
        .join("");
    }
  } catch (err) {
    DFIE.showToast("Detection analysis failed: " + err.message, "danger");
  }
}

function addCustomPostRow(container, preset) {
  const row = document.createElement("div");
  row.className = "p-3 rounded bg-surface-dark border border-secondary border-opacity-25 custom-post-item";
  row.innerHTML = `
    <div class="row g-2 mb-2">
      <div class="col-5">
        <input type="text" class="form-control form-control-sm post-account" value="${DFIE.escapeHtml(preset.account)}" placeholder="@handle">
      </div>
      <div class="col-7">
        <input type="text" class="form-control form-control-sm font-mono post-ts" value="${DFIE.escapeHtml(preset.timestamp)}" placeholder="YYYY-MM-DD HH:MM:SS">
      </div>
    </div>
    <textarea class="form-control form-control-sm post-text" rows="2" placeholder="Public post or excerpt...">${DFIE.escapeHtml(preset.text)}</textarea>
  `;
  container.appendChild(row);
}

async function runCustomDetection() {
  const items = Array.from(document.querySelectorAll(".custom-post-item")).map((el, idx) => ({
    label: `Post ${idx + 1} (${el.querySelector(".post-account").value.trim() || "Public"})`,
    account: el.querySelector(".post-account").value.trim() || "Public",
    timestamp: el.querySelector(".post-ts").value.trim(),
    text: el.querySelector(".post-text").value.trim(),
  }));

  const box = document.getElementById("custom-det-result");
  try {
    const res = await DFIE.fetchJson("/api/detection/run", {
      method: "POST",
      body: JSON.stringify({ items }),
    });
    box.classList.remove("d-none");
    const pairsHtml = (res.pairs || []).length
      ? res.pairs
          .map(
            (p) => `
          <div class="p-2 rounded bg-dark border border-secondary border-opacity-25 mb-2 small">
            <div class="d-flex justify-content-between text-white fw-semibold">
              <span>${DFIE.escapeHtml(p.source_label)} &harr; ${DFIE.escapeHtml(p.target_label)}</span>
              <span class="text-purple">${p.similarity_pct}%</span>
            </div>
            <div class="text-muted">${DFIE.escapeHtml(p.explanation)}</div>
          </div>`
          )
          .join("")
      : '<div class="small text-muted">No similarity >= 20% found across submitted posts.</div>';

    box.innerHTML = `
      <div class="p-3 rounded border border-info border-opacity-25 bg-surface-dark">
        <div class="d-flex justify-content-between align-items-center mb-2">
          <strong class="small text-white">Coordination Indicator</strong>
          <span class="badge ${DFIE.riskBadgeClass(res.coordination_level)}">${res.coordination_score}/100 (${res.coordination_level})</span>
        </div>
        <p class="small text-muted mb-2">${DFIE.escapeHtml(res.summary)}</p>
        ${pairsHtml}
      </div>
    `;
  } catch (err) {
    DFIE.showToast(err.message, "warning");
  }
}
