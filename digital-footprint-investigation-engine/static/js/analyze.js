document.addEventListener("DOMContentLoaded", () => {
  const errBox = document.getElementById("analyze-error");
  const placeholder = document.getElementById("analysis-placeholder");
  const output = document.getElementById("analysis-output");
  const urlInput = document.getElementById("analyze-url");

  const showError = (msg) => {
    errBox.textContent = msg;
    errBox.classList.remove("d-none");
  };

  const clearError = () => errBox.classList.add("d-none");

  document.querySelectorAll(".sample-url-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      urlInput.value = btn.dataset.url;
      document.getElementById("url-analyze-form").dispatchEvent(new Event("submit"));
    });
  });

  document.getElementById("url-analyze-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    clearError();
    const submitBtn = document.getElementById("url-submit-btn");
    const originalHtml = submitBtn.innerHTML;
    submitBtn.disabled = true;
    submitBtn.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span>Analyzing Public URL...';

    try {
      const result = await DFIE.fetchJson("/api/analyze", {
        method: "POST",
        body: JSON.stringify({ mode: "url", url: urlInput.value.trim() }),
      });
      renderAnalysisResult(result, placeholder, output);
      DFIE.showToast("Public footprint analyzed & saved to investigation history.", "success");
    } catch (err) {
      showError(err.message);
    } finally {
      submitBtn.disabled = false;
      submitBtn.innerHTML = originalHtml;
    }
  });

  document.getElementById("text-analyze-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    clearError();
    const submitBtn = document.getElementById("text-submit-btn");
    const originalHtml = submitBtn.innerHTML;
    submitBtn.disabled = true;
    submitBtn.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span>Running NLP Pipeline...';

    try {
      const result = await DFIE.fetchJson("/api/analyze", {
        method: "POST",
        body: JSON.stringify({
          mode: "text",
          title: document.getElementById("manual-title").value.trim(),
          url: document.getElementById("manual-url").value.trim(),
          published_at: document.getElementById("manual-date").value.trim(),
          text: document.getElementById("manual-text").value.trim(),
        }),
      });
      renderAnalysisResult(result, placeholder, output);
      DFIE.showToast("Public text analyzed & saved to SQLite.", "success");
    } catch (err) {
      showError(err.message);
    } finally {
      submitBtn.disabled = false;
      submitBtn.innerHTML = originalHtml;
    }
  });
});

function renderAnalysisResult(res, placeholder, output) {
  placeholder.classList.add("d-none");
  output.classList.remove("d-none");

  const doc = res.document;
  const a = res.analysis;
  const invId = res.investigation_id;
  const badgeCls = DFIE.riskBadgeClass(a.risk_level);

  const kwBadges = (a.keywords || [])
    .map((k) => `<span class="badge bg-dark border border-secondary text-cyber me-1 mb-1">${DFIE.escapeHtml(k)}</span>`)
    .join("");

  const factsHtml = (a.verified_facts || [])
    .map((f) => `<li class="mb-1">${DFIE.escapeHtml(f)}</li>`)
    .join("");

  const claimsHtml = (a.extracted_claims || [])
    .map(
      (c) => `
      <div class="p-3 rounded bg-surface-dark border border-warning border-opacity-25 mb-2">
        <div class="small text-white mb-1">${DFIE.escapeHtml(c.claim_text)}</div>
        <span class="epistemic-pill epistemic-allegation">${DFIE.escapeHtml(c.epistemic_status)}</span>
      </div>`
    )
    .join("");

  const signalsHtml = (a.signals || [])
    .map(
      (s) => `
      <div class="mb-3">
        <div class="d-flex justify-content-between small mb-1">
          <span class="text-white fw-semibold">${DFIE.escapeHtml(s.factor)}</span>
          <span class="font-mono text-purple">${s.score}/100</span>
        </div>
        <div class="progress progress-cyber mb-1">
          <div class="progress-bar bg-primary" style="width: ${s.score}%"></div>
        </div>
        <div class="small text-muted">${DFIE.escapeHtml(s.detail)}</div>
      </div>`
    )
    .join("");

  const simHtml = (a.similarity_matches || []).length
    ? a.similarity_matches
        .map(
          (m) => `
        <div class="p-2 rounded bg-surface-dark border border-secondary border-opacity-25 mb-2 small">
          <div class="d-flex justify-content-between">
            <strong class="text-white">${DFIE.escapeHtml(m.title)}</strong>
            <span class="text-purple font-mono">${m.similarity_pct}% overlap</span>
          </div>
          <div class="text-muted">${DFIE.escapeHtml(m.text)}</div>
        </div>`
        )
        .join("")
    : '<div class="small text-muted">No strong overlap (>12%) detected against stored investigations.</div>';

  output.innerHTML = `
    <div class="d-flex flex-wrap justify-content-between align-items-start gap-3 mb-3">
      <div>
        <span class="badge bg-dark border border-secondary mb-1">Saved Investigation #${invId}</span>
        <h4 class="text-white fw-bold mb-1">${DFIE.escapeHtml(doc.title)}</h4>
        <div class="small font-mono text-cyber text-break">${DFIE.escapeHtml(doc.url)}</div>
      </div>
      <div class="text-end">
        <div class="small text-muted">AI Risk Indicator</div>
        <span class="badge fs-6 ${badgeCls}">${a.risk_score}/100 (${DFIE.escapeHtml(a.risk_level)})</span>
      </div>
    </div>

    <div class="alert alert-dark border-secondary small text-muted mb-3">
      <i class="bi bi-shield-check text-purple me-1"></i>${DFIE.escapeHtml(a.epistemic_notice)}
    </div>

    <div class="mb-3">
      <div class="small text-muted mb-1">Extracted Keywords (TF-IDF):</div>
      <div>${kwBadges || '<span class="small text-muted">None</span>'}</div>
    </div>

    <div class="row g-3 mb-3">
      <div class="col-md-6">
        <div class="p-3 rounded bg-surface-dark border border-success border-opacity-25 h-100">
          <div class="d-flex justify-content-between align-items-center mb-2">
            <strong class="small text-white">Observed Metadata</strong>
            <span class="epistemic-pill epistemic-fact">Verified Fact</span>
          </div>
          <ul class="small text-secondary ps-3 mb-0">${factsHtml}</ul>
        </div>
      </div>
      <div class="col-md-6">
        <div class="p-3 rounded bg-surface-dark border border-secondary border-opacity-25 h-100">
          <div class="d-flex justify-content-between align-items-center mb-2">
            <strong class="small text-white">AI Signal Breakdown</strong>
            <span class="epistemic-pill epistemic-ai">AI Assessment</span>
          </div>
          ${signalsHtml}
        </div>
      </div>
    </div>

    <div class="mb-3">
      <div class="d-flex justify-content-between align-items-center mb-2">
        <strong class="small text-white">Extracted Claims</strong>
        <span class="epistemic-pill epistemic-allegation">Allegations / Unverified</span>
      </div>
      ${claimsHtml || '<div class="small text-muted">No assertion sentences extracted.</div>'}
    </div>

    <div class="mb-4">
      <strong class="small text-white d-block mb-2">Corpus Similarity Matches</strong>
      ${simHtml}
    </div>

    <div class="d-flex flex-wrap gap-2">
      <a href="/network?investigation_id=${invId}" class="btn btn-sm btn-outline-cyber"><i class="bi bi-diagram-3 me-1"></i>View Network Graph</a>
      <a href="/evidence?investigation_id=${invId}" class="btn btn-sm btn-outline-light"><i class="bi bi-folder2-open me-1"></i>Manage Evidence</a>
      <a href="/reports?investigation_id=${invId}" class="btn btn-sm btn-cyber"><i class="bi bi-file-earmark-pdf me-1"></i>Preview &amp; Download PDF</a>
    </div>
  `;
}
