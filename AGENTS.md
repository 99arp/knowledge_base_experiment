# AGENTS.md

## Purpose

This repository contains two distinct pieces:

1. A simple Python chat client rooted at `main.py`.
2. A `temporal_kg` MVP that turns STL monitor outputs into temporal RDF facts,
   runs lightweight reasoning, and provides RDF-native visualization outputs.

For work on the temporal KG, treat RDF as the canonical data model.

## Architecture

The intended temporal KG pipeline is:

1. Load formulas from `config/formulas.yaml`.
2. Load signal mappings from `config/signal_mappings.yaml`.
3. Evaluate STL formulas with RTAMT.
4. Compress monitor outputs into temporal events or intervals.
5. Materialize those events as RDF with OWL-Time instants and intervals.
6. Run lightweight reasoning over the RDF dataset.
7. Serialize canonical RDF to `output/kg.trig`.

Important boundary: the KG does not evaluate STL semantics itself. RTAMT does
the monitoring; the KG stores the resulting temporal facts.

## Key Directories

- `temporal_kg/formulas/`: formula models, registry, RTAMT builder.
- `temporal_kg/grounding/`: signal-to-formula grounding and validation.
- `temporal_kg/monitoring/`: monitor ingestion, interval compression, output processing.
- `temporal_kg/kg/`: RDF namespaces, ontology, writer, SPARQL rules, graph store.
- `temporal_kg/reasoning/`: incremental reasoning over the RDF dataset.
- `temporal_kg/service/`: main service entrypoint and stream simulator.
- `temporal_kg/demo/`: demo and visualization helpers.
- `tests/`: focused unit and end-to-end tests for the temporal KG pipeline.
- `output/`: generated artifacts such as `kg.trig` and `live_demo.html`.

## Canonical Data Model

Canonical storage is RDFLib `Dataset` with named graphs.

- Formulas live in the formulas graph.
- Signal metadata lives in the signals graph.
- Temporal events live in the events graph.
- Derived facts live in the inference graph.

Temporal facts are represented with OWL-Time:

- event node -> `:HASTIME` -> interval node
- interval node -> `:HASBEGINNING` -> instant node
- interval node -> `:HASEND` -> instant node, when closed

Do not redesign this into property-graph-native temporal edges unless the user
explicitly asks for a model change.

## Visualization

`output/kg.trig` is the canonical export.

This repo already contains RDF-driven visualization surfaces:

- `temporal_kg.demo.live_demo` renders `output/live_demo.html`
- `temporal_kg.service.monitor` serves a live dashboard at `http://127.0.0.1:8765/`

When changing RDF semantics, keep these RDF-based visualization outputs aligned
with the RDF writer.

## Common Commands

Run focused tests:

```bash
env UV_CACHE_DIR=/tmp/uv-cache uv run pytest
```

Run the temporal KG trace:

```bash
env UV_CACHE_DIR=/tmp/uv-cache uv run python -m temporal_kg.service.trace
```

Run the live demo generator:

```bash
env UV_CACHE_DIR=/tmp/uv-cache uv run python -m temporal_kg.demo.live_demo
```

Run the monitor service:

```bash
env UV_CACHE_DIR=/tmp/uv-cache uv run python -m temporal_kg.service.monitor
```

Regenerate RDF output from the service:

```bash
env UV_CACHE_DIR=/tmp/uv-cache uv run python -c "from temporal_kg.service.main import run_service; run_service(output_path='output/kg.trig', max_iterations=4, sleep_seconds=0.0, serialize_every=1)"
```

## Editing Guidance

- Prefer small, local changes that preserve the current STL -> RDF -> reasoning -> export flow.
- Keep RDF as the source of truth.
- When editing temporal modeling, inspect `temporal_kg/kg/rdf_writer.py` and the visualization code that consumes the dataset.
- Treat files under `output/` as generated artifacts unless the user explicitly wants hand-edited examples.

## Testing Expectations

At minimum, for temporal KG changes, run the most relevant tests in `tests/`.

Prefer these targeted tests when applicable:

- `tests/test_rdf_writer.py`
- `tests/test_end_to_end.py`
- `tests/test_reasoner.py`
- `tests/test_live_demo.py`

## Querying Guidance

There are two valid query surfaces in this repo:

1. SPARQL over the RDF dataset.
2. Python or app-level traversal over the RDFLib dataset used by the demo and monitor.

Use SPARQL when the task is about canonical RDF semantics or ontology-level logic.
Use app-level traversal when the task is about UI-oriented summaries, graph
rendering, or live dashboards.
