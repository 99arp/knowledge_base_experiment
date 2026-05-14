const stateUrl = "/api/state";
let cy = null;

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
}

function renderCards(containerId, items, renderItem, emptyText) {
  const container = document.getElementById(containerId);
  if (!items || items.length === 0) {
    container.innerHTML = `<div class="empty">${escapeHtml(emptyText)}</div>`;
    return;
  }
  container.innerHTML = items.map(renderItem).join("");
}

function metric(id, value) {
  document.getElementById(id).textContent = String(value);
}

function renderSnapshot(snapshot) {
  const statusText = `${snapshot.service_status} · localhost`;
  document.getElementById("service-status").textContent = statusText;
  const statusDot = document.getElementById("status-dot");
  statusDot.classList.remove("stopped", "error");
  if (snapshot.service_status === "stopped") {
    statusDot.classList.add("stopped");
  }

  metric("metric-step", snapshot.step);
  metric("metric-signals", snapshot.counts.signals);
  metric("metric-formulas", snapshot.counts.formulas);
  metric("metric-open-events", snapshot.counts.open_events);
  metric("metric-materialized-events", snapshot.counts.materialized_events);
  metric("metric-inferences", snapshot.counts.inferences);
  document.getElementById("last-updated").textContent =
    `Last update: ${snapshot.last_updated_at ?? "n/a"}`;

  renderCards(
    "signals-stack",
    snapshot.signals,
    (signal) => `
      <article class="card ${signal.fresh ? "signal-fresh" : ""}">
        <h4>${escapeHtml(signal.signal_name)}</h4>
        <p>value: <code>${signal.value ?? "n/a"}</code></p>
        <p>timestamp: <code>${signal.timestamp ?? "n/a"}</code></p>
      </article>`,
    "No signal values yet."
  );

  renderCards(
    "formulas-stack",
    snapshot.formulas,
    (formula) => `
      <article class="card ${formula.truth_value === true ? "formula-true" : formula.truth_value === false ? "formula-false" : ""}">
        <h4>${escapeHtml(formula.formula_id)}</h4>
        <p>${escapeHtml(formula.description)}</p>
        <p>truth: <code>${formula.truth_value === null ? "waiting" : formula.truth_value}</code></p>
        <p>robustness: <code>${formula.robustness ?? "n/a"}</code></p>
      </article>`,
    "No formulas loaded."
  );

  renderCards(
    "open-events-stack",
    snapshot.open_events,
    (event) => `
      <article class="card open-event">
        <h4>${escapeHtml(event.event_type)}</h4>
        <p>formula: <code>${escapeHtml(event.formula_id)}</code></p>
        <p>interval start: <code>${event.start_time}</code></p>
        <p>current min robustness: <code>${event.robustness}</code></p>
      </article>`,
    "No open temporal intervals."
  );

  renderCards(
    "materialized-events-stack",
    snapshot.materialized_events,
    (event) => `
      <article class="card materialized-event">
        <h4>${escapeHtml(event.event_type)}</h4>
        <p>event: <code>${escapeHtml(event.event_id)}</code></p>
        <p>formula: <code>${escapeHtml(event.formula_id)}</code></p>
        <p>interval: <code>${escapeHtml(event.begin ?? "n/a")} → ${escapeHtml(event.end ?? "n/a")}</code></p>
      </article>`,
    "No materialized RDF events yet."
  );

  renderCards(
    "activity-log",
    snapshot.activity_log,
    (entry) => `
      <article class="card">
        <h4>step ${entry.step}</h4>
        <p>${escapeHtml(entry.message)}</p>
      </article>`,
    "No activity recorded yet."
  );

  renderCards(
    "inferences-stack",
    snapshot.inferences,
    (inference) => `
      <article class="card inference">
        <h4>${escapeHtml(inference.subject)}</h4>
        <p><code>${escapeHtml(inference.predicate)}</code></p>
        <p><code>${escapeHtml(inference.object)}</code></p>
      </article>`,
    "No inferred facts yet."
  );

  renderGraph(snapshot.graph);
}

function initGraph() {
  if (!window.cytoscape) {
    document.getElementById("graph-error").classList.remove("hidden");
    return null;
  }

  const instance = window.cytoscape({
    container: document.getElementById("cy"),
    elements: [],
    wheelSensitivity: 0.18,
    layout: { name: "preset", fit: true, padding: 50 },
    style: [
      {
        selector: "node",
        style: {
          label: "data(label)",
          "text-wrap": "wrap",
          "text-max-width": 150,
          "font-size": 12,
          color: "#e2e8f0",
          "text-valign": "center",
          "text-halign": "center",
          "background-color": "#334155",
          "border-width": 2,
          "border-color": "#94a3b8",
          width: 92,
          height: 92,
          shape: "round-rectangle"
        }
      },
      { selector: ".signal-node", style: { "background-color": "#065f46", "border-color": "#86efac", shape: "round-rectangle" } },
      { selector: ".signal-stale", style: { opacity: 0.68 } },
      { selector: ".formula-node", style: { shape: "ellipse", width: 110, height: 110 } },
      { selector: ".formula-true", style: { "background-color": "#166534", "border-color": "#bbf7d0" } },
      { selector: ".formula-false", style: { "background-color": "#991b1b", "border-color": "#fecaca" } },
      { selector: ".formula-waiting", style: { "background-color": "#475569", "border-color": "#cbd5e1" } },
      { selector: ".open-event-node", style: { shape: "hexagon", "background-color": "#92400e", "border-color": "#fcd34d", width: 110, height: 110 } },
      { selector: ".materialized-event-node", style: { shape: "diamond", "background-color": "#1d4ed8", "border-color": "#bfdbfe", width: 110, height: 110 } },
      { selector: ".interval-node", style: { shape: "round-rectangle", "background-color": "#5b21b6", "border-color": "#ddd6fe", width: 120, height: 92 } },
      { selector: ".entity-node", style: { shape: "ellipse", width: 95, height: 95 } },
      { selector: ".entity-human", style: { "background-color": "#0f766e", "border-color": "#99f6e4" } },
      { selector: ".entity-robot", style: { "background-color": "#1e40af", "border-color": "#bfdbfe" } },
      { selector: ".entity-other", style: { "background-color": "#334155", "border-color": "#cbd5e1" } },
      { selector: ".inference-node", style: { shape: "round-rectangle", "background-color": "#6d28d9", "border-color": "#ddd6fe", width: 140, height: 84 } },
      {
        selector: "edge",
        style: {
          label: "data(label)",
          color: "#cbd5e1",
          "font-size": 10,
          "curve-style": "bezier",
          "target-arrow-shape": "triangle",
          width: 2,
          "line-color": "#64748b",
          "target-arrow-color": "#64748b"
        }
      },
      { selector: ".edge-feed", style: { "line-color": "#22d3ee", "target-arrow-color": "#22d3ee" } },
      { selector: ".edge-context", style: { "line-color": "#64748b", "target-arrow-color": "#64748b", opacity: 0.75 } },
      { selector: ".edge-open", style: { "line-color": "#f59e0b", "target-arrow-color": "#f59e0b" } },
      { selector: ".edge-materialized", style: { "line-color": "#60a5fa", "target-arrow-color": "#60a5fa" } },
      { selector: ".edge-time", style: { "line-color": "#a78bfa", "target-arrow-color": "#a78bfa" } },
      { selector: ".edge-inference", style: { "line-color": "#c084fc", "target-arrow-color": "#c084fc" } }
    ]
  });

  instance.on("tap", "node", (event) => {
    const node = event.target;
    node.animate({ style: { "border-width": 5 } }, { duration: 120 });
    setTimeout(() => {
      if (!node.removed()) {
        node.style("border-width", 2);
      }
    }, 180);
  });

  return instance;
}

function renderGraph(graph) {
  if (!cy) {
    cy = initGraph();
  }
  if (!cy) {
    return;
  }

  const elements = [
    ...(graph.nodes || []).map((node) => ({
      data: node.data,
      classes: node.classes || "",
      position: node.position
    })),
    ...(graph.edges || []).map((edge) => ({
      data: edge.data,
      classes: edge.classes || ""
    }))
  ];

  cy.elements().remove();
  cy.add(elements);
  cy.layout({ name: "preset", fit: true, padding: 50 }).run();
}

async function fetchState() {
  const response = await fetch(stateUrl, { cache: "no-store" });
  if (!response.ok) {
    throw new Error(`HTTP ${response.status}`);
  }
  return response.json();
}

async function refresh() {
  try {
    const snapshot = await fetchState();
    renderSnapshot(snapshot);
  } catch (error) {
    document.getElementById("service-status").textContent = `error · ${error.message}`;
    document.getElementById("status-dot").classList.add("error");
  }
}

refresh();
setInterval(refresh, 900);
