from __future__ import annotations

from rdflib import Dataset
from rdflib.namespace import RDF

from temporal_kg.formulas.models import TemporalEvent
from temporal_kg.kg.namespaces import EVENTS_GRAPH_URI, EX, TIME
from temporal_kg.kg.rdf_writer import RDFUpdateWriter


def test_rdf_writer_creates_event_with_interval_and_subject_links() -> None:
    dataset = Dataset()
    writer = RDFUpdateWriter(dataset)
    event = TemporalEvent(
        id="event_test",
        formula_id="phi_safe_distance",
        event_type="SafetyDistanceViolation",
        truth_value=False,
        robustness=-0.32,
        start_time=0.0,
        end_time=3.0,
        subjects={"robot": "robot_1", "human": "human_1"},
        severity="high",
    )

    writer.write_event(event)

    graph = dataset.graph(EVENTS_GRAPH_URI)
    event_uri = EX.event_test
    interval_uri = EX.interval_event_test
    begin_uri = EX.instant_event_test_begin
    end_uri = EX.instant_event_test_end

    assert (event_uri, RDF.type, EX.SafetyDistanceViolation) in graph
    assert (event_uri, EX.involves, EX.robot_1) in graph
    assert (event_uri, EX.involves, EX.human_1) in graph
    assert (event_uri, TIME.hasTime, interval_uri) in graph
    assert (interval_uri, RDF.type, TIME.Interval) in graph
    assert (interval_uri, TIME.hasBeginning, begin_uri) in graph
    assert (interval_uri, TIME.hasEnd, end_uri) in graph
