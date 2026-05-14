from __future__ import annotations

from rdflib import Dataset, Literal
from rdflib.namespace import RDF

from temporal_kg.formulas.models import FormulaDefinition, MonitorSample, TemporalEvent
from temporal_kg.kg.namespaces import EX
from temporal_kg.kg.rdf_writer import RDFUpdateWriter
from temporal_kg.monitoring.live_monitor import build_monitor_html, build_runtime_snapshot


def test_live_monitor_snapshot_contains_runtime_state() -> None:
    dataset = Dataset()
    dataset.default_union = True
    writer = RDFUpdateWriter(dataset)
    formula = FormulaDefinition(
        id="phi_safe_distance",
        logic="STL",
        text="always[0,1](distance_robot_human > 1.5)",
        description="Safety distance",
        variables={"distance_robot_human": {"type": "float"}},
        subjects={"robot": "robot_1", "human": "human_1"},
        output={"event_type": "SafetyDistanceViolation", "severity_if_false": "high"},
    )
    writer.write_formula(formula)
    dataset.default_graph.add((EX.robot_1, EX.requiresIntervention, Literal(True)))
    dataset.default_graph.add((EX.robot_1, RDF.type, EX.Robot))

    event = TemporalEvent(
        id="event_1",
        formula_id="phi_safe_distance",
        event_type="SafetyDistanceViolation",
        truth_value=False,
        robustness=-0.3,
        start_time=1.0,
        end_time=3.0,
        subjects={"robot": "robot_1", "human": "human_1"},
        severity="high",
    )
    writer.write_event(event)

    snapshot = build_runtime_snapshot(
        service_status="running",
        step=4,
        formulas=[formula],
        sample_batch={"distance_robot_human": (3.0, 2.0)},
        monitor_samples=[
            MonitorSample(
                formula_id="phi_safe_distance",
                timestamp=3.0,
                robustness=0.5,
                truth_value=True,
            )
        ],
        open_events=[],
        completed_events=[event],
        dataset=dataset,
        previous_snapshot={},
    )

    assert snapshot["service_status"] == "running"
    assert snapshot["step"] == 4
    assert snapshot["formulas"][0]["truth_value"] is True
    assert snapshot["materialized_events"][0]["formula_id"] == "ex:phi_safe_distance"
    assert snapshot["graph"]["nodes"]
    assert snapshot["graph"]["edges"]


def test_live_monitor_html_contains_dashboard_shell() -> None:
    html = build_monitor_html()

    assert "Temporal KG Live Monitor" in html
    assert "/static/monitor.js" in html
    assert "cytoscape" in html
