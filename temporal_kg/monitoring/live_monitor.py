from __future__ import annotations

import copy
import json
import mimetypes
import threading
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from rdflib import Dataset
from rdflib.namespace import RDF

from temporal_kg.formulas.models import FormulaDefinition, MonitorSample, TemporalEvent
from temporal_kg.kg.namespaces import (
    EVENTS_GRAPH_URI,
    EX,
    FORMULAS_GRAPH_URI,
    INFERENCES_GRAPH_URI,
    SIGNALS_GRAPH_URI,
    STL,
    TIME,
)


STATIC_DIR = Path(__file__).with_name("static")


class LiveMonitorState:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._snapshot: dict[str, Any] = {
            "service_status": "starting",
            "step": 0,
            "last_updated_at": None,
            "signals": [],
            "formulas": [],
            "open_events": [],
            "completed_events": [],
            "materialized_events": [],
            "inferences": [],
            "activity_log": [],
            "graph": {"nodes": [], "edges": []},
            "counts": {
                "signals": 0,
                "formulas": 0,
                "open_events": 0,
                "materialized_events": 0,
                "inferences": 0,
            },
        }

    def get_snapshot(self) -> dict[str, Any]:
        with self._lock:
            return copy.deepcopy(self._snapshot)

    def replace_snapshot(self, snapshot: dict[str, Any]) -> None:
        with self._lock:
            self._snapshot = copy.deepcopy(snapshot)


class LiveMonitorHTTPServer(ThreadingHTTPServer):
    def __init__(self, server_address: tuple[str, int], monitor_state: LiveMonitorState):
        super().__init__(server_address, LiveMonitorRequestHandler)
        self.monitor_state = monitor_state


class LiveMonitorRequestHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        parsed = urlparse(self.path)

        if parsed.path in {"/", "/index.html"}:
            self._serve_static("monitor.html")
            return

        if parsed.path.startswith("/static/"):
            self._serve_static(parsed.path.removeprefix("/static/"))
            return

        if parsed.path == "/api/state":
            snapshot = self.server.monitor_state.get_snapshot()
            body = json.dumps(snapshot).encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if parsed.path == "/health":
            body = b"ok"
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        self.send_error(HTTPStatus.NOT_FOUND)

    def log_message(self, format: str, *args: object) -> None:
        return

    def _serve_static(self, relative_name: str) -> None:
        body = read_static_asset(relative_name)
        content_type, _ = mimetypes.guess_type(relative_name)
        resolved_type = content_type or "application/octet-stream"
        payload = body.encode("utf-8")
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", f"{resolved_type}; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


class LiveMonitorServer:
    def __init__(self, host: str = "127.0.0.1", port: int = 8765):
        self.host = host
        self.port = port
        self.state = LiveMonitorState()
        self._httpd: LiveMonitorHTTPServer | None = None
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._httpd = LiveMonitorHTTPServer((self.host, self.port), self.state)
        self.port = self._httpd.server_address[1]
        self._thread = threading.Thread(
            target=self._httpd.serve_forever,
            name="temporal-kg-live-monitor",
            daemon=True,
        )
        self._thread.start()

    def stop(self) -> None:
        if self._httpd is not None:
            self._httpd.shutdown()
            self._httpd.server_close()
            self._httpd = None
        if self._thread is not None:
            self._thread.join(timeout=2.0)
            self._thread = None

    @property
    def url(self) -> str:
        return f"http://{self.host}:{self.port}"

    def publish(
        self,
        *,
        service_status: str,
        step: int,
        formulas: list[FormulaDefinition],
        sample_batch: dict[str, tuple[float, float]],
        monitor_samples: list[MonitorSample],
        open_events: list[TemporalEvent],
        completed_events: list[TemporalEvent],
        dataset: Dataset,
    ) -> None:
        snapshot = build_runtime_snapshot(
            service_status=service_status,
            step=step,
            formulas=formulas,
            sample_batch=sample_batch,
            monitor_samples=monitor_samples,
            open_events=open_events,
            completed_events=completed_events,
            dataset=dataset,
            previous_snapshot=self.state.get_snapshot(),
        )
        self.state.replace_snapshot(snapshot)


def build_runtime_snapshot(
    *,
    service_status: str,
    step: int,
    formulas: list[FormulaDefinition],
    sample_batch: dict[str, tuple[float, float]],
    monitor_samples: list[MonitorSample],
    open_events: list[TemporalEvent],
    completed_events: list[TemporalEvent],
    dataset: Dataset,
    previous_snapshot: dict[str, Any] | None = None,
) -> dict[str, Any]:
    previous_snapshot = previous_snapshot or {}
    formula_status_by_id = {sample.formula_id: sample for sample in monitor_samples}

    previous_signals = {
        item["signal_name"]: item
        for item in previous_snapshot.get("signals", [])
        if isinstance(item, dict) and "signal_name" in item
    }
    signals: list[dict[str, Any]] = []
    signal_names = collect_signal_names(dataset)
    for signal_name in signal_names:
        previous = previous_signals.get(signal_name)
        sample = sample_batch.get(signal_name)
        if sample is not None:
            timestamp, value = sample
            signals.append(
                {
                    "signal_name": signal_name,
                    "timestamp": timestamp,
                    "value": value,
                    "fresh": True,
                }
            )
        elif previous is not None:
            preserved = dict(previous)
            preserved["fresh"] = False
            signals.append(preserved)
        else:
            signals.append(
                {
                    "signal_name": signal_name,
                    "timestamp": None,
                    "value": None,
                    "fresh": False,
                }
            )

    previous_formula_state = {
        item["formula_id"]: item
        for item in previous_snapshot.get("formulas", [])
        if isinstance(item, dict) and "formula_id" in item
    }
    formulas_state: list[dict[str, Any]] = []
    for formula in formulas:
        status = formula_status_by_id.get(formula.id)
        previous = previous_formula_state.get(formula.id)
        formulas_state.append(
            {
                "formula_id": formula.id,
                "text": formula.text,
                "description": formula.description,
                "truth_value": status.truth_value if status is not None else (previous or {}).get("truth_value"),
                "robustness": status.robustness if status is not None else (previous or {}).get("robustness"),
                "timestamp": status.timestamp if status is not None else (previous or {}).get("timestamp"),
                "subjects": formula.subjects,
                "event_type": formula.output["event_type"],
                "severity_if_false": formula.output.get("severity_if_false"),
            }
        )

    serialized_open_events = [serialize_temporal_event(event) for event in open_events]
    serialized_completed_events = [serialize_temporal_event(event) for event in completed_events]
    materialized_events = collect_materialized_events(dataset)
    inferences = collect_inferences(dataset)
    graph = build_graph_view_model(
        signals=signals,
        formulas_state=formulas_state,
        open_events=serialized_open_events,
        materialized_events=materialized_events,
        inferences=inferences,
    )

    previous_activity = [
        entry
        for entry in previous_snapshot.get("activity_log", [])
        if isinstance(entry, dict)
    ]
    new_activity = [
        {
            "kind": "completed_event",
            "message": (
                f"{event.event_type} materialized for {event.formula_id} "
                f"on interval [{event.start_time:.1f}, {event.end_time:.1f}]"
            ),
            "step": step,
        }
        for event in completed_events
    ]
    if monitor_samples:
        new_activity.extend(
            {
                "kind": "formula_update",
                "message": (
                    f"{sample.formula_id} -> truth={str(sample.truth_value).lower()} "
                    f"robustness={sample.robustness:.3f} at t={sample.timestamp:.1f}"
                ),
                "step": step,
            }
            for sample in monitor_samples
        )
    activity_log = (new_activity + previous_activity)[:24]

    return {
        "service_status": service_status,
        "step": step,
        "last_updated_at": utc_now_iso(),
        "signals": signals,
        "formulas": formulas_state,
        "open_events": serialized_open_events,
        "completed_events": serialized_completed_events,
        "materialized_events": materialized_events,
        "inferences": inferences,
        "activity_log": activity_log,
        "graph": graph,
        "counts": {
            "signals": len(signals),
            "formulas": len(formulas_state),
            "open_events": len(serialized_open_events),
            "materialized_events": len(materialized_events),
            "inferences": len(inferences),
        },
    }


def build_graph_view_model(
    *,
    signals: list[dict[str, Any]],
    formulas_state: list[dict[str, Any]],
    open_events: list[dict[str, Any]],
    materialized_events: list[dict[str, Any]],
    inferences: list[dict[str, str]],
) -> dict[str, list[dict[str, Any]]]:
    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []
    inference_entries = [
        {"id": f"inference:{index}", **inference}
        for index, inference in enumerate(inferences)
    ]

    entity_ids = sorted(
        {
            entity_id
            for formula in formulas_state
            for entity_id in formula["subjects"].values()
        }
        | {
            subject.removeprefix("ex:")
            for event in materialized_events
            for subject in event["subjects"]
        }
        | {
            inference["subject"].removeprefix("ex:")
            for inference in inferences
            if inference["subject"].startswith("ex:")
        }
    )

    add_column_nodes(nodes, "signal", signals, 120, format_signal_node)
    add_column_nodes(nodes, "formula", formulas_state, 420, format_formula_node)
    add_column_nodes(nodes, "open_event", open_events, 720, format_open_event_node)
    add_column_nodes(nodes, "event", materialized_events, 1020, format_materialized_event_node)
    add_column_nodes(
        nodes,
        "interval",
        [event for event in materialized_events if event.get("interval_id")],
        1270,
        format_interval_node,
    )
    add_column_nodes(nodes, "entity", entity_ids, 1520, format_entity_node)
    add_column_nodes(nodes, "inference", inference_entries, 1770, format_inference_node)

    for formula in formulas_state:
        formula_id = formula["formula_id"]
        for signal in signals:
            signal_name = signal["signal_name"]
            if signal_name in formula["text"]:
                edges.append(
                    make_edge(
                        source=f"signal:{signal_name}",
                        target=f"formula:{formula_id}",
                        label="feeds",
                        classes="edge-feed",
                    )
                )
        for entity_id in sorted(formula["subjects"].values()):
            edges.append(
                make_edge(
                    source=f"formula:{formula_id}",
                    target=f"entity:{entity_id}",
                    label="appliesTo",
                    classes="edge-context",
                )
            )

    for event in open_events:
        event_id = event["id"]
        edges.append(
            make_edge(
                source=f"open_event:{event_id}",
                target=f"formula:{event['formula_id']}",
                label="pending",
                classes="edge-open",
            )
        )
        for entity_id in event["subjects"]:
            edges.append(
                make_edge(
                    source=f"open_event:{event_id}",
                    target=f"entity:{entity_id}",
                    label="involves",
                    classes="edge-open",
                )
            )

    for event in materialized_events:
        event_id = event["event_id"].removeprefix("ex:")
        formula_id = event["formula_id"].removeprefix("ex:") if event["formula_id"] else "unknown"
        edges.append(
            make_edge(
                source=f"event:{event_id}",
                target=f"formula:{formula_id}",
                label="violates",
                classes="edge-materialized",
            )
        )
        for entity_id in (subject.removeprefix("ex:") for subject in event["subjects"]):
            edges.append(
                make_edge(
                    source=f"event:{event_id}",
                    target=f"entity:{entity_id}",
                    label="involves",
                    classes="edge-materialized",
                )
            )
        if event.get("interval_id"):
            edges.append(
                make_edge(
                    source=f"event:{event_id}",
                    target=f"interval:{event['interval_id'].removeprefix('ex:')}",
                    label="time",
                    classes="edge-time",
                )
            )

    for inference in inference_entries:
        subject = inference["subject"]
        if subject.startswith("ex:"):
            edges.append(
                make_edge(
                    source=f"entity:{subject.removeprefix('ex:')}",
                    target=inference["id"],
                    label=inference["predicate"].removeprefix("ex:"),
                    classes="edge-inference",
                )
            )

    return {"nodes": nodes, "edges": edges}


def add_column_nodes(
    nodes: list[dict[str, Any]],
    kind: str,
    items: list[Any],
    x: int,
    formatter,
) -> None:
    for index, item in enumerate(items):
        node = formatter(item)
        node["position"] = {"x": x, "y": 100 + index * 130}
        if "kind" not in node["data"]:
            node["data"]["kind"] = kind
        nodes.append(node)


def format_signal_node(signal: dict[str, Any]) -> dict[str, Any]:
    value = "n/a" if signal["value"] is None else f"{float(signal['value']):.3f}"
    timestamp = "n/a" if signal["timestamp"] is None else f"t={float(signal['timestamp']):.1f}"
    classes = ["signal-node"]
    classes.append("signal-fresh" if signal["fresh"] else "signal-stale")
    return {
        "data": {
            "id": f"signal:{signal['signal_name']}",
            "label": f"{signal['signal_name']}\n{value}\n{timestamp}",
            "kind": "signal",
        },
        "classes": " ".join(classes),
    }


def format_formula_node(formula: dict[str, Any]) -> dict[str, Any]:
    truth = formula["truth_value"]
    if truth is True:
        state = "TRUE"
        classes = "formula-node formula-true"
    elif truth is False:
        state = "FALSE"
        classes = "formula-node formula-false"
    else:
        state = "WAIT"
        classes = "formula-node formula-waiting"

    robustness = "n/a" if formula["robustness"] is None else f"{float(formula['robustness']):.3f}"
    return {
        "data": {
            "id": f"formula:{formula['formula_id']}",
            "label": f"{formula['formula_id']}\n{state}\nrob={robustness}",
            "kind": "formula",
        },
        "classes": classes,
    }


def format_open_event_node(event: dict[str, Any]) -> dict[str, Any]:
    return {
        "data": {
            "id": f"open_event:{event['id']}",
            "label": (
                f"{event['event_type']}\n"
                f"open @ {float(event['start_time']):.1f}\n"
                f"rob={float(event['robustness']):.3f}"
            ),
            "kind": "open_event",
        },
        "classes": "open-event-node",
    }


def format_materialized_event_node(event: dict[str, Any]) -> dict[str, Any]:
    return {
        "data": {
            "id": f"event:{event['event_id'].removeprefix('ex:')}",
            "label": (
                f"{event['event_type'].removeprefix('ex:')}\n"
                f"{event['event_id'].removeprefix('ex:')}\n"
                f"rob={event['robustness']}"
            ),
            "kind": "materialized_event",
        },
        "classes": "materialized-event-node",
    }


def format_interval_node(event: dict[str, Any]) -> dict[str, Any]:
    return {
        "data": {
            "id": f"interval:{event['interval_id'].removeprefix('ex:')}",
            "label": f"OWL-Time\n{event['begin']}\n{event['end']}",
            "kind": "interval",
        },
        "classes": "interval-node",
    }


def format_entity_node(entity_id: str) -> dict[str, Any]:
    classes = ["entity-node"]
    if entity_id.startswith("robot_"):
        classes.append("entity-robot")
    elif entity_id.startswith("human_"):
        classes.append("entity-human")
    else:
        classes.append("entity-other")
    return {
        "data": {
            "id": f"entity:{entity_id}",
            "label": entity_id,
            "kind": "entity",
        },
        "classes": " ".join(classes),
    }


def format_inference_node(inference: dict[str, str]) -> dict[str, Any]:
    return {
        "data": {
            "id": inference["id"],
            "label": (
                f"{inference['predicate'].removeprefix('ex:')}\n"
                f"{inference['object']}"
            ),
            "kind": "inference",
        },
        "classes": "inference-node",
    }


def make_edge(*, source: str, target: str, label: str, classes: str) -> dict[str, Any]:
    return {
        "data": {
            "id": f"{source}->{target}:{label}",
            "source": source,
            "target": target,
            "label": label,
        },
        "classes": classes,
    }


def collect_signal_names(dataset: Dataset) -> list[str]:
    signals_graph = dataset.graph(SIGNALS_GRAPH_URI)
    return sorted(
        str(signal_uri).removeprefix(str(EX))
        for signal_uri in signals_graph.subjects(RDF.type, EX.SignalDefinition)
    )


def collect_materialized_events(dataset: Dataset) -> list[dict[str, Any]]:
    events_graph = dataset.graph(EVENTS_GRAPH_URI)
    event_uris = sorted(
        {
            event_uri
            for event_uri in events_graph.subjects(RDF.type, None)
            if str(event_uri).startswith(str(EX["event_"]))
        },
        key=str,
    )

    serialized: list[dict[str, Any]] = []
    for event_uri in event_uris:
        event_type = next(events_graph.objects(event_uri, RDF.type), None)
        formula_uri = next(events_graph.objects(event_uri, EX.violatesFormula), None)
        interval_uri = next(events_graph.objects(event_uri, TIME.hasTime), None)
        begin_uri = next(events_graph.objects(interval_uri, TIME.hasBeginning), None) if interval_uri else None
        end_uri = next(events_graph.objects(interval_uri, TIME.hasEnd), None) if interval_uri else None
        begin_ts = next(events_graph.objects(begin_uri, TIME.inXSDDateTimeStamp), None) if begin_uri else None
        end_ts = next(events_graph.objects(end_uri, TIME.inXSDDateTimeStamp), None) if end_uri else None
        robustness = next(events_graph.objects(event_uri, EX.robustness), None)
        severity = next(events_graph.objects(event_uri, EX.severity), None)
        serialized.append(
            {
                "event_id": short_ex(event_uri),
                "event_type": short_ex(event_type),
                "formula_id": short_ex(formula_uri),
                "subjects": sorted(short_ex(uri) for uri in events_graph.objects(event_uri, EX.involves)),
                "robustness": str(robustness) if robustness is not None else None,
                "severity": str(severity) if severity is not None else None,
                "begin": str(begin_ts) if begin_ts is not None else None,
                "end": str(end_ts) if end_ts is not None else None,
                "interval_id": short_ex(interval_uri),
            }
        )
    return serialized


def collect_inferences(dataset: Dataset) -> list[dict[str, str]]:
    inference_graph = dataset.graph(INFERENCES_GRAPH_URI)
    return [
        {
            "subject": short_ex(subject),
            "predicate": short_ex(predicate),
            "object": obj.n3(inference_graph.namespace_manager),
        }
        for subject, predicate, obj in sorted(inference_graph, key=lambda triple: tuple(map(str, triple)))
    ]


def serialize_temporal_event(event: TemporalEvent) -> dict[str, Any]:
    return {
        "id": event.id,
        "formula_id": event.formula_id,
        "event_type": event.event_type,
        "truth_value": event.truth_value,
        "robustness": event.robustness,
        "start_time": event.start_time,
        "end_time": event.end_time,
        "subjects": list(event.subjects.values()),
        "severity": event.severity,
    }


def short_ex(term: object | None) -> str | None:
    if term is None:
        return None
    text = str(term)
    ex_prefix = str(EX)
    if text.startswith(ex_prefix):
        return f"ex:{text[len(ex_prefix):]}"
    return text


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def build_monitor_html() -> str:
    return read_static_asset("monitor.html")


def read_static_asset(relative_name: str) -> str:
    asset_path = (STATIC_DIR / relative_name).resolve()
    if STATIC_DIR.resolve() not in asset_path.parents and asset_path != STATIC_DIR.resolve():
        raise ValueError(f"Invalid static asset path: {relative_name}")
    return asset_path.read_text(encoding="utf-8")
