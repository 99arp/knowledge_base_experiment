from __future__ import annotations

from datetime import datetime, timezone

from rdflib import Dataset, Literal, URIRef
from rdflib.namespace import RDF, XSD

from temporal_kg.formulas.models import FormulaDefinition, TemporalEvent
from temporal_kg.grounding.signal_mapping import SignalMappingDefinition
from temporal_kg.kg.namespaces import (
    EVENTS_GRAPH_URI,
    EX,
    FORMULAS_GRAPH_URI,
    SIGNALS_GRAPH_URI,
    STL,
    TIME,
)


class RDFUpdateWriter:
    def __init__(self, dataset: Dataset):
        self.dataset = dataset
        self.dataset.default_union = True
        self.dataset.bind("ex", EX)
        self.dataset.bind("stl", STL)
        self.dataset.bind("time", TIME)
        self.formulas_graph = dataset.graph(FORMULAS_GRAPH_URI)
        self.signals_graph = dataset.graph(SIGNALS_GRAPH_URI)
        self.events_graph = dataset.graph(EVENTS_GRAPH_URI)

    def write_formula(self, formula: FormulaDefinition) -> None:
        g = self.formulas_graph
        formula_uri = EX[formula.id]
        g.add((formula_uri, RDF.type, STL.STLFormula))
        g.add((formula_uri, STL.formulaText, Literal(formula.text)))
        g.add((formula_uri, EX.logicType, Literal(formula.logic)))
        g.add((formula_uri, EX.description, Literal(formula.description)))
        g.add((formula_uri, EX.expectedEventType, EX[str(formula.output["event_type"])]))

        if formula.output.get("severity_if_false") is not None:
            g.add(
                (
                    formula_uri,
                    EX.severityIfFalse,
                    Literal(str(formula.output["severity_if_false"])),
                )
            )

        for variable_name, variable_cfg in formula.variables.items():
            variable_uri = EX[variable_name]
            g.add((formula_uri, STL.monitoredVariable, variable_uri))
            g.add((variable_uri, RDF.type, EX.SignalDefinition))
            g.add((variable_uri, EX.valueType, Literal(str(variable_cfg.get("type", "float")))))

        for role, entity_id in formula.subjects.items():
            entity_uri = EX[entity_id]
            g.add((formula_uri, EX.involves, entity_uri))
            g.add((formula_uri, EX.hasSubjectRole, Literal(f"{role}:{entity_id}")))
            self._ensure_entity(g, entity_id)

    def write_signal_mapping(self, mapping: SignalMappingDefinition) -> None:
        g = self.signals_graph
        signal_uri = EX[mapping.signal_name]
        g.add((signal_uri, RDF.type, EX.SignalDefinition))
        g.add((signal_uri, EX.source, Literal(mapping.source)))
        g.add((signal_uri, EX.unit, Literal(mapping.unit)))
        g.add((signal_uri, EX.observedProperty, Literal(mapping.observed_property)))
        g.add((signal_uri, EX.hasSubject, EX[mapping.subject]))
        self._ensure_entity(g, mapping.subject)
        if mapping.object_id is not None:
            g.add((signal_uri, EX.hasObject, EX[mapping.object_id]))
            self._ensure_entity(g, mapping.object_id)

    def write_event(self, event: TemporalEvent) -> None:
        g = self.events_graph

        event_uri = EX[event.id]
        interval_uri = EX[f"interval_{event.id}"]
        begin_uri = EX[f"instant_{event.id}_begin"]

        g.add((event_uri, RDF.type, EX[event.event_type]))
        g.add((event_uri, EX.violatesFormula, EX[event.formula_id]))
        g.add((event_uri, EX.truthValue, Literal(event.truth_value, datatype=XSD.boolean)))
        g.add((event_uri, EX.robustness, Literal(event.robustness, datatype=XSD.double)))

        if event.severity:
            g.add((event_uri, EX.severity, Literal(event.severity)))

        for entity_id in event.subjects.values():
            g.add((event_uri, EX.involves, EX[entity_id]))
            self._ensure_entity(g, entity_id)

        g.add((event_uri, TIME.hasTime, interval_uri))
        g.add((interval_uri, RDF.type, TIME.Interval))
        g.add((interval_uri, TIME.hasBeginning, begin_uri))
        g.add((begin_uri, RDF.type, TIME.Instant))
        g.add(
            (
                begin_uri,
                TIME.inXSDDateTimeStamp,
                Literal(self._to_datetime(event.start_time), datatype=XSD.dateTimeStamp),
            )
        )

        if event.end_time is not None:
            end_uri = EX[f"instant_{event.id}_end"]
            g.add((interval_uri, TIME.hasEnd, end_uri))
            g.add((end_uri, RDF.type, TIME.Instant))
            g.add(
                (
                    end_uri,
                    TIME.inXSDDateTimeStamp,
                    Literal(self._to_datetime(event.end_time), datatype=XSD.dateTimeStamp),
                )
            )

    def _ensure_entity(self, graph, entity_id: str) -> None:
        entity_uri = EX[entity_id]
        graph.add((entity_uri, RDF.type, self._entity_type(entity_id)))

    def _entity_type(self, entity_id: str) -> URIRef:
        if entity_id.startswith("robot_"):
            return EX.Robot
        if entity_id.startswith("human_"):
            return EX.Human
        return EX.Entity

    def _to_datetime(self, epoch_seconds: float) -> str:
        return (
            datetime.fromtimestamp(epoch_seconds, tz=timezone.utc)
            .isoformat()
            .replace("+00:00", "Z")
        )
