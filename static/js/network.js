const NODE_COLORS = {
  account: "#38bdf8",
  website: "#a855f7",
  article: "#6366f1",
  claim: "#f59e0b",
};

let networkSvg = null;
let networkZoom = null;

document.addEventListener("DOMContentLoaded", () => {
  const applyBtn = document.getElementById("net-apply-btn");
  const resetBtn = document.getElementById("net-reset-zoom");

  applyBtn?.addEventListener("click", loadNetworkGraph);
  document.getElementById("net-investigation-filter")?.addEventListener("change", loadNetworkGraph);
  document.getElementById("net-type-filter")?.addEventListener("change", loadNetworkGraph);
  document.getElementById("net-search-input")?.addEventListener("keydown", (e) => {
    if (e.key === "Enter") loadNetworkGraph();
  });

  resetBtn?.addEventListener("click", () => {
    if (networkSvg && networkZoom) {
      networkSvg.transition().duration(350).call(networkZoom.transform, d3.zoomIdentity);
    }
  });

  loadNetworkGraph();
});

async function loadNetworkGraph() {
  const invId = document.getElementById("net-investigation-filter")?.value || "";
  const entityType = document.getElementById("net-type-filter")?.value || "all";
  const q = document.getElementById("net-search-input")?.value.trim() || "";

  const params = new URLSearchParams();
  if (invId) params.set("investigation_id", invId);
  if (entityType !== "all") params.set("entity_type", entityType);
  if (q) params.set("q", q);

  try {
    const data = await DFIE.fetchJson(`/api/network?${params.toString()}`);
    renderD3Graph(data.nodes || [], data.links || []);
  } catch (err) {
    DFIE.showToast("Failed to load network graph: " + err.message, "danger");
  }
}

function renderD3Graph(nodes, links) {
  const container = document.getElementById("network-canvas");
  container.innerHTML = "";

  if (!nodes.length) {
    container.innerHTML = '<div class="d-flex h-100 align-items-center justify-content-center text-muted small">No entities match the active filter criteria.</div>';
    return;
  }

  const width = container.clientWidth || 760;
  const height = container.clientHeight || 560;

  networkSvg = d3
    .select(container)
    .append("svg")
    .attr("width", "100%")
    .attr("height", "100%")
    .attr("viewBox", [0, 0, width, height]);

  const gLayer = networkSvg.append("g");

  networkZoom = d3
    .zoom()
    .scaleExtent([0.3, 3.2])
    .on("zoom", (event) => gLayer.attr("transform", event.transform));

  networkSvg.call(networkZoom);

  networkSvg
    .append("defs")
    .append("marker")
    .attr("id", "arrow-head")
    .attr("viewBox", "0 -5 10 10")
    .attr("refX", 22)
    .attr("refY", 0)
    .attr("markerWidth", 6)
    .attr("markerHeight", 6)
    .attr("orient", "auto")
    .append("path")
    .attr("d", "M0,-5L10,0L0,5")
    .attr("fill", "rgba(148, 163, 184, 0.55)");

  const simulation = d3
    .forceSimulation(nodes)
    .force("link", d3.forceLink(links).id((d) => d.id).distance(115))
    .force("charge", d3.forceManyBody().strength(-330))
    .force("center", d3.forceCenter(width / 2, height / 2))
    .force("collision", d3.forceCollide().radius(28));

  const linkSel = gLayer
    .append("g")
    .selectAll("line")
    .data(links)
    .join("line")
    .attr("stroke", "rgba(148, 163, 184, 0.36)")
    .attr("stroke-width", (d) => Math.max(1.2, (d.strength || 0.5) * 2.8))
    .attr("marker-end", "url(#arrow-head)");

  const nodeGroup = gLayer
    .append("g")
    .selectAll("g")
    .data(nodes)
    .join("g")
    .style("cursor", "pointer")
    .call(
      d3
        .drag()
        .on("start", (event, d) => {
          if (!event.active) simulation.alphaTarget(0.3).restart();
          d.fx = d.x;
          d.fy = d.y;
        })
        .on("drag", (event, d) => {
          d.fx = event.x;
          d.fy = event.y;
        })
        .on("end", (event, d) => {
          if (!event.active) simulation.alphaTarget(0);
          d.fx = null;
          d.fy = null;
        })
    );

  nodeGroup
    .append("circle")
    .attr("r", (d) => (d.entity_type === "claim" ? 13 : 15))
    .attr("fill", (d) => NODE_COLORS[d.entity_type] || "#94a3b8")
    .attr("stroke", "#050811")
    .attr("stroke-width", 2.5);

  nodeGroup
    .append("text")
    .text((d) => (d.name.length > 26 ? d.name.slice(0, 24) + "..." : d.name))
    .attr("x", 18)
    .attr("y", 4)
    .attr("fill", "#e2e8f0")
    .attr("font-size", "11px")
    .attr("font-family", "Inter, sans-serif");

  nodeGroup.on("click", (_, clicked) => {
    const connectedIds = new Set([clicked.id]);
    const nodeLinks = [];
    links.forEach((l) => {
      const sId = typeof l.source === "object" ? l.source.id : l.source;
      const tId = typeof l.target === "object" ? l.target.id : l.target;
      if (sId === clicked.id || tId === clicked.id) {
        connectedIds.add(sId);
        connectedIds.add(tId);
        nodeLinks.push(l);
      }
    });

    nodeGroup.select("circle").attr("opacity", (d) => (connectedIds.has(d.id) ? 1 : 0.25));
    linkSel
      .attr("stroke", (l) => {
        const sId = typeof l.source === "object" ? l.source.id : l.source;
        const tId = typeof l.target === "object" ? l.target.id : l.target;
        return sId === clicked.id || tId === clicked.id ? "#38bdf8" : "rgba(148,163,184,0.12)";
      })
      .attr("stroke-width", (l) => {
        const sId = typeof l.source === "object" ? l.source.id : l.source;
        const tId = typeof l.target === "object" ? l.target.id : l.target;
        return sId === clicked.id || tId === clicked.id ? 2.8 : 1;
      });

    showNodeInspector(clicked, nodeLinks);
  });

  simulation.on("tick", () => {
    linkSel
      .attr("x1", (d) => d.source.x)
      .attr("y1", (d) => d.source.y)
      .attr("x2", (d) => d.target.x)
      .attr("y2", (d) => d.target.y);

    nodeGroup.attr("transform", (d) => `translate(${d.x},${d.y})`);
  });
}

function showNodeInspector(node, nodeLinks) {
  const body = document.getElementById("node-inspector-body");
  const color = NODE_COLORS[node.entity_type] || "#94a3b8";

  const connectionsHtml = nodeLinks.length
    ? nodeLinks
        .map((l) => {
          const sName = typeof l.source === "object" ? l.source.name : l.source;
          const tName = typeof l.target === "object" ? l.target.name : l.target;
          return `
            <div class="p-2 rounded bg-surface-dark border border-secondary border-opacity-25 mb-2">
              <div class="small text-white fw-semibold">${DFIE.escapeHtml(sName)} &rarr; ${DFIE.escapeHtml(tName)}</div>
              <div class="small text-cyber font-mono">${DFIE.escapeHtml(l.relationship_type)} (Strength: ${l.strength})</div>
              <div class="small text-muted">${DFIE.escapeHtml(l.description || "")}</div>
            </div>`;
        })
        .join("")
    : '<div class="small text-muted">No visible links under current filter.</div>';

  body.innerHTML = `
    <div class="mb-3">
      <span class="badge text-uppercase mb-2" style="background: ${color}22; color: ${color}; border: 1px solid ${color}66;">
        ${DFIE.escapeHtml(node.entity_type)}
      </span>
      <h5 class="text-white fw-bold mb-1">${DFIE.escapeHtml(node.name)}</h5>
      <div class="small text-muted">Case: #${node.investigation_id} — ${DFIE.escapeHtml(node.investigation_title)}</div>
    </div>
    <div class="p-3 rounded bg-surface-dark border border-secondary border-opacity-25 mb-3 small">
      <div class="mb-1"><span class="text-muted">Domain / Platform:</span> <span class="text-light">${DFIE.escapeHtml(node.platform_or_domain || "N/A")}</span></div>
      <div class="mb-1"><span class="text-muted">Published:</span> <span class="font-mono text-light">${DFIE.escapeHtml(node.published_at || "Not specified")}</span></div>
      <div class="mb-1"><span class="text-muted">AI Risk Indicator:</span> <span class="text-purple fw-semibold">${node.risk_score}/100</span></div>
      <div class="text-break"><span class="text-muted">Source URL:</span> <span class="font-mono text-cyber">${DFIE.escapeHtml(node.url || "N/A")}</span></div>
    </div>
    <h6 class="small text-uppercase text-muted fw-semibold mb-2">Connected Edges (${nodeLinks.length})</h6>
    <div style="max-height: 250px; overflow-y: auto;">${connectionsHtml}</div>
    <div class="mt-3 d-flex gap-2">
      <a href="/evidence?investigation_id=${node.investigation_id}" class="btn btn-sm btn-outline-cyber flex-grow-1">View Evidence</a>
      <a href="/reports?investigation_id=${node.investigation_id}" class="btn btn-sm btn-cyber flex-grow-1">Open Report</a>
    </div>
  `;
}
