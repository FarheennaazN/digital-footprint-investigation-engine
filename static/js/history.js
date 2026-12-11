document.addEventListener("DOMContentLoaded", () => {
  document.getElementById("hist-search-btn")?.addEventListener("click", runHistorySearch);
  ["hist-source-type", "hist-risk-level", "hist-date-from", "hist-date-to"].forEach((id) => {
    document.getElementById(id)?.addEventListener("change", runHistorySearch);
  });
  document.getElementById("hist-query")?.addEventListener("keydown", (e) => {
    if (e.key === "Enter") runHistorySearch();
  });

  runHistorySearch();
});

async function runHistorySearch() {
  const params = new URLSearchParams();
  const q = document.getElementById("hist-query")?.value.trim() || "";
  const sourceType = document.getElementById("hist-source-type")?.value || "all";
  const riskLevel = document.getElementById("hist-risk-level")?.value || "all";
  const dateFrom = document.getElementById("hist-date-from")?.value || "";
  const dateTo = document.getElementById("hist-date-to")?.value || "";

  if (q) params.set("q", q);
  if (sourceType !== "all") params.set("source_type", sourceType);
  if (riskLevel !== "all") params.set("risk_level", riskLevel);
  if (dateFrom) params.set("date_from", dateFrom);
  if (dateTo) params.set("date_to", dateTo);

  try {
    const data = await DFIE.fetchJson(`/api/search?${params.toString()}`);
    renderCases(data.investigations || []);
    renderEntities(data.entities || []);
    renderClaims(data.claims || []);
  } catch (err) {
    DFIE.showToast("Search failed: " + err.message, "danger");
  }
}

function renderCases(cases) {
  document.getElementById("cnt-cases").textContent = cases.length;
  const tbody = document.getElementById("hist-cases-body");
  if (!cases.length) {
    tbody.innerHTML = '<tr><td colspan="6" class="text-center text-muted py-4">No matching investigations found.</td></tr>';
    return;
  }
  tbody.innerHTML = cases
    .map(
      (c) => `
      <tr>
        <td>
          <div class="fw-semibold text-white">#${c.id} — ${DFIE.escapeHtml(c.title)}</div>
          <div class="small font-mono text-cyber text-truncate" style="max-width: 320px;">${DFIE.escapeHtml(c.target_url || "")}</div>
        </td>
        <td><span class="badge bg-dark border border-secondary text-capitalize">${DFIE.escapeHtml(c.source_type)}</span></td>
        <td><span class="badge ${DFIE.riskBadgeClass(c.risk_level)}">${c.risk_score}/100 (${DFIE.escapeHtml(c.risk_level)})</span></td>
        <td class="small text-muted">${c.entity_count} nodes &bull; ${c.claim_count} claims &bull; ${c.evidence_count} evidence</td>
        <td class="small font-mono text-muted">${DFIE.escapeHtml(c.created_at)}</td>
        <td class="text-end text-nowrap">
          <a href="/network?investigation_id=${c.id}" class="btn btn-sm btn-outline-cyber" title="Graph"><i class="bi bi-diagram-3"></i></a>
          <a href="/evidence?investigation_id=${c.id}" class="btn btn-sm btn-outline-light" title="Evidence"><i class="bi bi-folder2-open"></i></a>
          <a href="/reports?investigation_id=${c.id}" class="btn btn-sm btn-cyber" title="Report"><i class="bi bi-file-earmark-pdf"></i></a>
        </td>
      </tr>`
    )
    .join("");
}

function renderEntities(entities) {
  document.getElementById("cnt-entities").textContent = entities.length;
  const tbody = document.getElementById("hist-entities-body");
  if (!entities.length) {
    tbody.innerHTML = '<tr><td colspan="5" class="text-center text-muted py-4">No matching entities found.</td></tr>';
    return;
  }
  tbody.innerHTML = entities
    .map(
      (e) => `
      <tr>
        <td class="fw-semibold text-white">${DFIE.escapeHtml(e.name)}</td>
        <td><span class="badge bg-dark border border-secondary text-capitalize">${DFIE.escapeHtml(e.entity_type)}</span></td>
        <td class="small font-mono text-cyber">${DFIE.escapeHtml(e.platform_or_domain || "N/A")}</td>
        <td class="small text-muted"><a href="/network?investigation_id=${e.investigation_id}" class="text-decoration-none text-light">#${e.investigation_id} — ${DFIE.escapeHtml(e.investigation_title)}</a></td>
        <td class="small font-mono text-muted">${DFIE.escapeHtml(e.published_at || e.created_at)}</td>
      </tr>`
    )
    .join("");
}

function renderClaims(claims) {
  document.getElementById("cnt-claims").textContent = claims.length;
  const tbody = document.getElementById("hist-claims-body");
  if (!claims.length) {
    tbody.innerHTML = '<tr><td colspan="4" class="text-center text-muted py-4">No matching claims found.</td></tr>';
    return;
  }
  tbody.innerHTML = claims
    .map(
      (cl) => `
      <tr>
        <td class="small text-white">${DFIE.escapeHtml(cl.claim_text)}</td>
        <td class="small text-cyber">${DFIE.escapeHtml(cl.keywords)}</td>
        <td class="font-mono text-purple">${Math.round((cl.similarity_score || 0) * 100)}%</td>
        <td class="small text-muted"><a href="/evidence?investigation_id=${cl.investigation_id}" class="text-decoration-none text-light">#${cl.investigation_id} — ${DFIE.escapeHtml(cl.investigation_title)}</a></td>
      </tr>`
    )
    .join("");
}
