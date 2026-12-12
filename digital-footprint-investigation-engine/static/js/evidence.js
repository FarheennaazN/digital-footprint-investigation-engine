document.addEventListener("DOMContentLoaded", () => {
  document.getElementById("ev-apply-btn")?.addEventListener("click", loadEvidence);
  ["ev-inv-filter", "ev-type-filter", "ev-stance-filter", "ev-risk-filter", "ev-date-from"].forEach((id) => {
    document.getElementById(id)?.addEventListener("change", loadEvidence);
  });
  document.getElementById("ev-search")?.addEventListener("keydown", (e) => {
    if (e.key === "Enter") loadEvidence();
  });

  document.getElementById("add-evidence-form")?.addEventListener("submit", submitNewEvidence);
  loadEvidence();
});

async function loadEvidence() {
  const params = new URLSearchParams();
  const q = document.getElementById("ev-search")?.value.trim() || "";
  const inv = document.getElementById("ev-inv-filter")?.value || "";
  const type = document.getElementById("ev-type-filter")?.value || "all";
  const stance = document.getElementById("ev-stance-filter")?.value || "all";
  const risk = document.getElementById("ev-risk-filter")?.value || "all";
  const dateFrom = document.getElementById("ev-date-from")?.value || "";

  if (q) params.set("q", q);
  if (inv) params.set("investigation_id", inv);
  if (type !== "all") params.set("source_type", type);
  if (stance !== "all") params.set("stance", stance);
  if (risk !== "all") params.set("risk_level", risk);
  if (dateFrom) params.set("date_from", dateFrom);

  try {
    const data = await DFIE.fetchJson(`/api/evidence?${params.toString()}`);
    renderEvidenceCards(data.evidence || []);
  } catch (err) {
    DFIE.showToast("Failed to load evidence: " + err.message, "danger");
  }
}

function renderEvidenceCards(items) {
  const list = document.getElementById("evidence-list");
  let supporting = 0;
  let contradicting = 0;
  let contextual = 0;

  items.forEach((ev) => {
    if (ev.stance === "Supporting") supporting += 1;
    else if (ev.stance === "Contradicting") contradicting += 1;
    else contextual += 1;
  });

  document.getElementById("ev-cnt-supporting").textContent = supporting;
  document.getElementById("ev-cnt-contradicting").textContent = contradicting;
  document.getElementById("ev-cnt-contextual").textContent = contextual;

  if (!items.length) {
    list.innerHTML = '<div class="col-12"><div class="cyber-card p-4 text-center text-muted small">No evidence records match the selected filters.</div></div>';
    return;
  }

  list.innerHTML = items
    .map(
      (ev) => `
      <div class="col-lg-6">
        <div class="cyber-card p-4 h-100 d-flex flex-column justify-content-between">
          <div>
            <div class="d-flex flex-wrap justify-content-between align-items-start gap-2 mb-2">
              <span class="epistemic-pill ${DFIE.epistemicClass(ev.epistemic_category)}">${DFIE.escapeHtml(ev.epistemic_category)}</span>
              ${DFIE.stanceBadge(ev.stance)}
            </div>
            <h5 class="text-white fw-semibold mb-1">${DFIE.escapeHtml(ev.source_title)}</h5>
            <div class="small font-mono text-cyber text-break mb-2">${DFIE.escapeHtml(ev.source_url)}</div>
            ${
              ev.linked_claim
                ? `<div class="p-2 rounded bg-dark border border-secondary border-opacity-25 small mb-2">
                     <span class="text-muted">Linked Claim:</span> <span class="text-warning">${DFIE.escapeHtml(ev.linked_claim)}</span>
                   </div>`
                : ""
            }
            <p class="small text-secondary mb-2">"${DFIE.escapeHtml(ev.excerpt)}"</p>
            ${ev.notes ? `<div class="small text-muted mb-2"><i class="bi bi-journal-check me-1"></i>${DFIE.escapeHtml(ev.notes)}</div>` : ""}
          </div>
          <div class="pt-2 border-top border-secondary border-opacity-25 d-flex flex-wrap justify-content-between align-items-center gap-2 small text-muted">
            <span>Case #${ev.investigation_id}: ${DFIE.escapeHtml(ev.investigation_title)}</span>
            <span class="font-mono">${DFIE.escapeHtml(ev.published_at || ev.created_at)}</span>
          </div>
        </div>
      </div>`
    )
    .join("");
}

async function submitNewEvidence(e) {
  e.preventDefault();
  const payload = {
    investigation_id: Number(document.getElementById("new-ev-inv").value),
    source_title: document.getElementById("new-ev-title").value.trim(),
    source_url: document.getElementById("new-ev-url").value.trim(),
    published_at: document.getElementById("new-ev-date").value.trim(),
    source_type: document.getElementById("new-ev-type").value,
    stance: document.getElementById("new-ev-stance").value,
    epistemic_category: document.getElementById("new-ev-epistemic").value,
    excerpt: document.getElementById("new-ev-excerpt").value.trim(),
    notes: document.getElementById("new-ev-notes").value.trim(),
  };

  try {
    await DFIE.fetchJson("/api/evidence", { method: "POST", body: JSON.stringify(payload) });
    DFIE.showToast("Public evidence attached successfully.", "success");
    document.getElementById("add-evidence-form").reset();
    bootstrap.Modal.getInstance(document.getElementById("addEvidenceModal"))?.hide();
    loadEvidence();
  } catch (err) {
    DFIE.showToast(err.message, "danger");
  }
}
