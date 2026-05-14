from __future__ import annotations

from rdflib import Dataset, Literal
from rdflib.namespace import RDF, XSD

from temporal_kg.kg.namespaces import EX
from temporal_kg.reasoning.reasoner import ReasoningEngine


def test_reasoner_infers_requires_intervention_for_high_severity_safety_violation() -> None:
    dataset = Dataset()
    dataset.default_union = True
    default_graph = dataset.default_context
    default_graph.add((EX.robot_1, RDF.type, EX.Robot))
    default_graph.add((EX.event_1, RDF.type, EX.SafetyDistanceViolation))
    default_graph.add((EX.event_1, EX.involves, EX.robot_1))
    default_graph.add((EX.event_1, EX.severity, Literal("high")))
    default_graph.add((EX.event_1, EX.truthValue, Literal(False, datatype=XSD.boolean)))

    reasoner = ReasoningEngine(dataset)
    reasoner.run_incremental_rules()

    assert (EX.robot_1, EX.requiresIntervention, Literal(True)) in reasoner.inference_graph


def test_reasoner_chains_multiple_rules_into_supervisor_review() -> None:
    dataset = Dataset()
    dataset.default_union = True
    default_graph = dataset.default_graph
    default_graph.add((EX.robot_1, RDF.type, EX.Robot))

    default_graph.add((EX.event_1, RDF.type, EX.SafetyDistanceViolation))
    default_graph.add((EX.event_1, EX.involves, EX.robot_1))
    default_graph.add((EX.event_1, EX.severity, Literal("high")))
    default_graph.add((EX.event_1, EX.truthValue, Literal(False, datatype=XSD.boolean)))

    default_graph.add((EX.event_2, RDF.type, EX.GripperForceViolation))
    default_graph.add((EX.event_2, EX.involves, EX.robot_1))
    default_graph.add((EX.event_2, EX.severity, Literal("medium")))
    default_graph.add((EX.event_2, EX.truthValue, Literal(False, datatype=XSD.boolean)))

    reasoner = ReasoningEngine(dataset)
    reasoner.run_incremental_rules()

    assert (EX.robot_1, EX.requiresManualInspection, Literal(True)) in reasoner.inference_graph
    assert (EX.robot_1, EX.requiresSupervisorReview, Literal(True)) in reasoner.inference_graph
