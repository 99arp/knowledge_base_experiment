from __future__ import annotations

from rdflib.namespace import RDF

from temporal_kg.kg.namespaces import EVENTS_GRAPH_URI, EX, FORMULAS_GRAPH_URI, TIME
from temporal_kg.service.main import run_service


def test_end_to_end_service_materializes_event_and_inference(tmp_path) -> None:
    output_path = tmp_path / "kg.trig"
    dataset = run_service(
        output_path=output_path,
        max_iterations=4,
        sleep_seconds=0.0,
        serialize_every=1,
    )

    events_graph = dataset.graph(EVENTS_GRAPH_URI)
    formulas_graph = dataset.graph(FORMULAS_GRAPH_URI)
    violation_events = list(events_graph.subjects(RDF.type, EX.SafetyDistanceViolation))

    assert output_path.exists()
    assert (EX.phi_safe_distance, RDF.type, EX.STLFormula) not in formulas_graph
    assert (EX.phi_safe_distance, RDF.type, None) in formulas_graph
    assert len(violation_events) == 1

    event_uri = violation_events[0]
    interval_uri = next(events_graph.objects(event_uri, TIME.hasTime))

    assert (event_uri, EX.involves, EX.robot_1) in events_graph
    assert (event_uri, EX.involves, EX.human_1) in events_graph
    assert (interval_uri, RDF.type, TIME.Interval) in events_graph
    assert (EX.robot_1, EX.requiresIntervention, None) in dataset.graph(
        "http://example.org/graph/inferences"
    )
