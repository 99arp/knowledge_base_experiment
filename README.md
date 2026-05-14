# Python chat client

Request settings live in [config.yaml](/home/pj/Desktop/command_agent/config.yaml:1) and are
validated by the `pydantic` models in
[config.py](/home/pj/Desktop/command_agent/config.py:1).

The repository also contains a `temporal_kg` MVP. To watch the full pipeline
step by step, run:

```bash
env UV_CACHE_DIR=/tmp/uv-cache uv run python -m temporal_kg.service.trace
```

That prints:

- incoming signal values
- formula truth/robustness updates
- completed or open violation intervals
- event graph and inference graph snapshots

For a demo-friendly live visualization that rewrites an interactive HTML graph
as the KG changes, run:

```bash
env UV_CACHE_DIR=/tmp/uv-cache uv run python -m temporal_kg.demo.live_demo
```

Then open [output/live_demo.html](/home/pj/Desktop/command_agent/output/live_demo.html:1)
in a browser while the process is running.

For an actual live monitor layer attached to the running service, use:

```bash
env UV_CACHE_DIR=/tmp/uv-cache uv run python -m temporal_kg.service.monitor
```

That starts the service and a local dashboard on `http://127.0.0.1:8765/`.
The dashboard shows live signal values, formula truth/robustness, open
violation intervals, materialized KG events, and inferred facts.

The temporal KG flow is:

1. STL monitoring evaluates the input signals.
2. Violations or other outputs are materialized as temporal RDF facts.
3. Those facts are stored in an RDF dataset with OWL-Time intervals and instants.
4. You query or visualize the stored temporal facts with RDF-native tooling.

This means the answer to "can I query what STL produced later?" is yes. The
MVP stores the monitor output as a temporal knowledge base, so RDF-native queries can answer
questions like:

- which violations involved `robot_1`
- which facts were active at a given timestamp
- which formulas were violated during a time window

The canonical serialized graph is [output/kg.trig](/home/pj/Desktop/command_agent/output/kg.trig:1).
For built-in visualization in this repo, use:

- [output/live_demo.html](/home/pj/Desktop/command_agent/output/live_demo.html:1) for the generated demo graph
- `http://127.0.0.1:8765/` from `temporal_kg.service.monitor` for the live dashboard

Run:

```bash
python main.py "Say hello"
```

Run with a specific model profile:

```bash
python main.py "Say hello" qwen3_14b_precise
```

The config is split into:

- `api`: shared endpoint and token
- `default_model`: the model profile used when no alias is passed
- `models`: named model-specific request profiles

Each entry under `models` can define its own:

- `model`
- `max_tokens`
- `temperature`
- `top_p`

Any extra fields added to a model profile are passed through into the request payload.
