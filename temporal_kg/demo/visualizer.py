from __future__ import annotations

from html import escape
from pathlib import Path

from pyvis.network import Network
from rdflib import Dataset
from rdflib.namespace import RDF

from temporal_kg.formulas.models import MonitorSample, TemporalEvent
from temporal_kg.kg.namespaces import (
    EVENTS_GRAPH_URI,
    EX,
    FORMULAS_GRAPH_URI,
    INFERENCES_GRAPH_URI,
    SIGNALS_GRAPH_URI,
    STL,
    TIME,
)


class LiveGraphVisualizer:
    def __init__(self, refresh_seconds: int = 1):
        self.refresh_seconds = refresh_seconds

    def render(
        self,
        *,
        dataset: Dataset,
        html_path: str | Path,
        step: int,
        sample_batch: dict[str, tuple[float, float]],
        monitor_samples: list[MonitorSample],
        open_events: list[TemporalEvent],
        completed_events: list[TemporalEvent],
    ) -> None:
        network = Network(
            height="88vh",
            width="100%",
            directed=True,
            bgcolor="#08111f",
            font_color="#e5eef7",
            cdn_resources="in_line",
        )
        network.set_options(
            """
            {
              "nodes": {
                "font": {"size": 18, "face": "courier new"},
                "borderWidth": 2,
                "shadow": {"enabled": true, "color": "rgba(0,0,0,0.35)", "size": 10}
              },
              "edges": {
                "color": {"color": "#8fb8ff", "highlight": "#f8fafc"},
                "font": {"size": 14, "face": "courier new", "align": "middle"},
                "arrows": {"to": {"enabled": true, "scaleFactor": 0.7}},
                "smooth": {"type": "dynamic"}
              },
              "physics": {
                "enabled": true,
                "solver": "forceAtlas2Based",
                "forceAtlas2Based": {
                  "gravitationalConstant": -45,
                  "springLength": 140,
                  "springConstant": 0.04
                },
                "stabilization": {"enabled": true, "iterations": 300}
              },
              "interaction": {
                "hover": true,
                "navigationButtons": true,
                "keyboard": true
              }
            }
            """
        )

        formula_statuses = {sample.formula_id: sample for sample in monitor_samples}
        inference_subjects = {
            str(subject)
            for subject, predicate, obj in dataset.graph(INFERENCES_GRAPH_URI).triples(
                (None, EX.requiresIntervention, None)
            )
        }

        self._add_signal_nodes(network, dataset, sample_batch)
        self._add_formula_nodes(network, dataset, formula_statuses)
        self._add_entity_nodes(network, dataset, inference_subjects)
        self._add_event_nodes(network, dataset)

        html = network.generate_html()
        html = html.replace(
            "<head>",
            (
                "<head>\n"
                f"<meta http-equiv=\"refresh\" content=\"{self.refresh_seconds}\">\n"
                "<title>Temporal KG Live Demo</title>\n"
                "<style>\n"
                "body { margin: 0; background: #050b14; color: #e5eef7; font-family: 'Courier New', monospace; }\n"
                ".demo-panel { position: fixed; z-index: 9999; top: 16px; left: 16px; width: 420px; "
                "max-height: calc(100vh - 32px); overflow: auto; background: rgba(7, 16, 30, 0.86); "
                "backdrop-filter: blur(6px); border: 1px solid rgba(143, 184, 255, 0.3); "
                "box-shadow: 0 20px 60px rgba(0,0,0,0.35); border-radius: 14px; padding: 16px 18px; }\n"
                ".demo-panel h1 { margin: 0 0 8px; font-size: 22px; }\n"
                ".demo-panel h2 { margin: 16px 0 6px; font-size: 14px; text-transform: uppercase; color: #8fb8ff; }\n"
                ".demo-panel p, .demo-panel li { font-size: 13px; line-height: 1.45; }\n"
                ".demo-panel ul { margin: 0; padding-left: 18px; }\n"
                ".demo-panel code { color: #facc15; }\n"
                ".demo-badge { display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 12px; "
                "margin-left: 8px; background: #13233d; border: 1px solid rgba(143, 184, 255, 0.25); }\n"
                ".status-true { color: #86efac; }\n"
                ".status-false { color: #fca5a5; }\n"
                ".status-waiting { color: #cbd5e1; }\n"
                ".legend { position: fixed; z-index: 9999; right: 16px; bottom: 16px; background: rgba(7, 16, 30, 0.82); "
                "border: 1px solid rgba(143, 184, 255, 0.25); border-radius: 12px; padding: 10px 12px; font-size: 12px; }\n"
                ".legend div { margin: 4px 0; }\n"
                ".chip { display: inline-block; width: 10px; height: 10px; border-radius: 999px; margin-right: 8px; }\n"
                "#mynetwork { border: none !important; }\n"
                "</style>"
            ),
        )
        html = html.replace("<body>", f"<body>{self._build_panel_html(step, sample_batch, monitor_samples, open_events, completed_events)}{self._build_legend_html()}")

        output_path = Path(html_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(html, encoding="utf-8")

    def _add_signal_nodes(
        self,
        network: Network,
        dataset: Dataset,
        sample_batch: dict[str, tuple[float, float]],
    ) -> None:
        signals_graph = dataset.graph(SIGNALS_GRAPH_URI)
        signal_names = {
            str(signal_uri).removeprefix(str(EX))
            for signal_uri in signals_graph.subjects(RDF.type, EX.SignalDefinition)
        }

        for signal_name in sorted(signal_names):
            sample = sample_batch.get(signal_name)
            if sample is None:
                label = f"{signal_name}\nno new sample"
                title = f"signal={signal_name}\nno current sample in this frame"
            else:
                timestamp, value = sample
                label = f"{signal_name}\n{value:.3f} @ t={timestamp:.1f}"
                title = f"signal={signal_name}\ntimestamp={timestamp:.1f}\nvalue={value:.3f}"
            network.add_node(
                f"signal:{signal_name}",
                label=label,
                title=escape(title),
                color={"background": "#16a34a", "border": "#bbf7d0"},
                shape="box",
            )

    def _add_formula_nodes(
        self,
        network: Network,
        dataset: Dataset,
        formula_statuses: dict[str, MonitorSample],
    ) -> None:
        formulas_graph = dataset.graph(FORMULAS_GRAPH_URI)
        for formula_uri in formulas_graph.subjects(RDF.type, STL.STLFormula):
            formula_id = str(formula_uri).removeprefix(str(EX))
            text = next(formulas_graph.objects(formula_uri, STL.formulaText), None)
            status = formula_statuses.get(formula_id)

            if status is None:
                truth_label = "waiting"
                color = {"background": "#475569", "border": "#cbd5e1"}
            elif status.truth_value:
                truth_label = f"TRUE {status.robustness:.3f}"
                color = {"background": "#15803d", "border": "#dcfce7"}
            else:
                truth_label = f"FALSE {status.robustness:.3f}"
                color = {"background": "#b91c1c", "border": "#fecaca"}

            network.add_node(
                f"formula:{formula_id}",
                label=f"{formula_id}\n{truth_label}",
                title=escape(f"{formula_id}\n{text}"),
                color=color,
                shape="ellipse",
            )

            for signal_uri in formulas_graph.objects(formula_uri, STL.monitoredVariable):
                signal_name = str(signal_uri).removeprefix(str(EX))
                network.add_edge(
                    f"signal:{signal_name}",
                    f"formula:{formula_id}",
                    label="feeds",
                )

    def _add_entity_nodes(
        self,
        network: Network,
        dataset: Dataset,
        inference_subjects: set[str],
    ) -> None:
        for graph_uri in (FORMULAS_GRAPH_URI, SIGNALS_GRAPH_URI, EVENTS_GRAPH_URI):
            graph = dataset.graph(graph_uri)
            for entity_uri in graph.subjects(RDF.type, None):
                if not str(entity_uri).startswith(str(EX)):
                    continue
                entity_id = str(entity_uri).removeprefix(str(EX))
                if entity_id.startswith("phi_") or entity_id.startswith("event_") or entity_id.startswith("interval_") or entity_id.startswith("instant_") or entity_id in {"distance_robot_human", "speed_robot"}:
                    continue

                node_id = f"entity:{entity_id}"
                title = entity_id
                color = {"background": "#2563eb", "border": "#bfdbfe"}
                if str(entity_uri) in inference_subjects:
                    title = f"{entity_id}\nrequiresIntervention=true"
                    color = {"background": "#7c2d12", "border": "#fdba74"}

                network.add_node(
                    node_id,
                    label=title,
                    title=escape(title),
                    color=color,
                    shape="dot",
                    size=22,
                )

    def _add_event_nodes(self, network: Network, dataset: Dataset) -> None:
        events_graph = dataset.graph(EVENTS_GRAPH_URI)
        for event_uri in events_graph.subjects(RDF.type, None):
            event_id = str(event_uri).removeprefix(str(EX))
            if not event_id.startswith("event_"):
                continue

            event_type = next(events_graph.objects(event_uri, RDF.type), None)
            formula_uri = next(events_graph.objects(event_uri, EX.violatesFormula), None)
            robustness = next(events_graph.objects(event_uri, EX.robustness), None)
            interval_uri = next(events_graph.objects(event_uri, TIME.hasTime), None)
            label = short_name(event_type) if event_type is not None else event_id

            network.add_node(
                f"event:{event_id}",
                label=f"{label}\nrob={robustness}",
                title=escape(f"{event_id}\nformula={short_name(formula_uri)}"),
                color={"background": "#f59e0b", "border": "#fde68a"},
                shape="diamond",
            )

            if formula_uri is not None:
                formula_id = str(formula_uri).removeprefix(str(EX))
                network.add_edge(
                    f"event:{event_id}",
                    f"formula:{formula_id}",
                    label="violates",
                )

            for entity_uri in events_graph.objects(event_uri, EX.involves):
                entity_id = str(entity_uri).removeprefix(str(EX))
                network.add_edge(
                    f"event:{event_id}",
                    f"entity:{entity_id}",
                    label="involves",
                )

            if interval_uri is not None:
                interval_id = str(interval_uri).removeprefix(str(EX))
                begin_uri = next(events_graph.objects(interval_uri, TIME.hasBeginning), None)
                end_uri = next(events_graph.objects(interval_uri, TIME.hasEnd), None)
                begin_text = next(events_graph.objects(begin_uri, TIME.inXSDDateTimeStamp), None) if begin_uri else None
                end_text = next(events_graph.objects(end_uri, TIME.inXSDDateTimeStamp), None) if end_uri else None
                network.add_node(
                    f"interval:{interval_id}",
                    label="OWL-Time Interval",
                    title=escape(f"{interval_id}\nbegin={begin_text}\nend={end_text}"),
                    color={"background": "#7c3aed", "border": "#ddd6fe"},
                    shape="box",
                )
                network.add_edge(
                    f"event:{event_id}",
                    f"interval:{interval_id}",
                    label="time",
                )

    def _build_panel_html(
        self,
        step: int,
        sample_batch: dict[str, tuple[float, float]],
        monitor_samples: list[MonitorSample],
        open_events: list[TemporalEvent],
        completed_events: list[TemporalEvent],
    ) -> str:
        signal_items = "".join(
            f"<li><code>{escape(signal_name)}</code>: value={value:.3f}, t={timestamp:.1f}</li>"
            for signal_name, (timestamp, value) in sample_batch.items()
        )
        if not monitor_samples:
            formula_items = "<li class=\"status-waiting\">waiting for enough samples</li>"
        else:
            formula_items = "".join(
                (
                    "<li class=\"status-{}\"><code>{}</code>: truth={}, robustness={:.3f}, t={:.1f}</li>"
                ).format(
                    "true" if sample.truth_value else "false",
                    escape(sample.formula_id),
                    str(sample.truth_value).lower(),
                    sample.robustness,
                    sample.timestamp,
                )
                for sample in monitor_samples
            )

        open_items = "".join(
            (
                "<li><code>{}</code>: {} started at t={:.1f}, current min robustness={:.3f}</li>"
            ).format(
                escape(event.formula_id),
                escape(event.event_type),
                event.start_time,
                event.robustness,
            )
            for event in open_events
        ) or "<li>none</li>"

        completed_items = "".join(
            (
                "<li><code>{}</code>: {} interval=[{:.1f}, {:.1f}]</li>"
            ).format(
                escape(event.formula_id),
                escape(event.event_type),
                event.start_time,
                event.end_time if event.end_time is not None else event.start_time,
            )
            for event in completed_events
        ) or "<li>none</li>"

        return (
            "<div class=\"demo-panel\">"
            "<h1>Temporal KG Demo <span class=\"demo-badge\">auto-refresh</span></h1>"
            f"<p>Step <strong>{step}</strong>. The panel shows raw signals and formula state. "
            "The graph shows only materialized KG facts plus entity/formula context.</p>"
            "<h2>Incoming Signals</h2>"
            f"<ul>{signal_items}</ul>"
            "<h2>Formula Outputs</h2>"
            f"<ul>{formula_items}</ul>"
            "<h2>Open Violation Intervals</h2>"
            f"<ul>{open_items}</ul>"
            "<h2>Completed KG Events</h2>"
            f"<ul>{completed_items}</ul>"
            "</div>"
        )

    def _build_legend_html(self) -> str:
        return (
            "<div class=\"legend\">"
            "<div><span class=\"chip\" style=\"background:#16a34a\"></span>signal</div>"
            "<div><span class=\"chip\" style=\"background:#15803d\"></span>formula true</div>"
            "<div><span class=\"chip\" style=\"background:#b91c1c\"></span>formula false</div>"
            "<div><span class=\"chip\" style=\"background:#2563eb\"></span>entity</div>"
            "<div><span class=\"chip\" style=\"background:#7c2d12\"></span>entity with inference</div>"
            "<div><span class=\"chip\" style=\"background:#f59e0b\"></span>event</div>"
            "<div><span class=\"chip\" style=\"background:#7c3aed\"></span>OWL-Time interval</div>"
            "</div>"
        )


def short_name(uri: object | None) -> str:
    if uri is None:
        return "None"
    uri_text = str(uri)
    ex_prefix = str(EX)
    if uri_text.startswith(ex_prefix):
        return f"ex:{uri_text[len(ex_prefix):]}"
    return uri_text
