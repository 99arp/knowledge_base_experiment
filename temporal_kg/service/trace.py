from __future__ import annotations

from pathlib import Path

from rdflib import Dataset, URIRef
from rdflib.namespace import RDF

from temporal_kg.formulas.registry import FormulaRegistry
from temporal_kg.grounding.resolver import GroundingResolver
from temporal_kg.grounding.signal_mapping import SignalMappingRegistry
from temporal_kg.kg.graph_store import GraphStore
from temporal_kg.kg.namespaces import EVENTS_GRAPH_URI, EX, INFERENCES_GRAPH_URI, TIME
from temporal_kg.kg.rdf_writer import RDFUpdateWriter
from temporal_kg.monitoring.interval_compressor import IntervalCompressor
from temporal_kg.monitoring.monitor_manager import RTAMTMonitorManager
from temporal_kg.reasoning.reasoner import ReasoningEngine
from temporal_kg.service.stream_simulator import StreamSimulator


def run_trace(
    *,
    formulas_path: str | Path = "config/formulas.yaml",
    signal_mappings_path: str | Path = "config/signal_mappings.yaml",
    output_path: str | Path = "output/kg.trig",
    iterations: int = 6,
) -> Dataset:
    registry = FormulaRegistry.from_yaml(formulas_path)
    formulas = registry.list_formulas()
    formulas_by_id = {formula.id: formula for formula in formulas}

    signal_registry = SignalMappingRegistry.from_yaml(signal_mappings_path)
    GroundingResolver(signal_registry).validate_formulas(formulas)

    graph_store = GraphStore()
    dataset = graph_store.dataset
    monitor_manager = RTAMTMonitorManager(formulas)
    compressor = IntervalCompressor(formulas_by_id)
    rdf_writer = RDFUpdateWriter(dataset)
    reasoner = ReasoningEngine(dataset)
    stream = StreamSimulator()

    for formula in formulas:
        rdf_writer.write_formula(formula)
    for signal_mapping in signal_registry.list_signals():
        rdf_writer.write_signal_mapping(signal_mapping)

    print("Pipeline trace")
    print(f"Formulas loaded: {[formula.id for formula in formulas]}")
    print(f"Signal mappings loaded: {[signal.signal_name for signal in signal_registry.list_signals()]}")

    for step in range(iterations):
        sample_batch = stream.next_batch()
        print(f"\nStep {step + 1}")
        print(f"  signals: {format_sample_batch(sample_batch)}")

        monitor_samples = monitor_manager.ingest(sample_batch)
        if not monitor_samples:
            print("  formula outputs: waiting for enough samples to evaluate")
        else:
            print("  formula outputs:")
            for sample in monitor_samples:
                print(
                    "    "
                    f"{sample.formula_id}: truth={sample.truth_value} "
                    f"robustness={sample.robustness:.3f} at t={sample.timestamp:.1f}"
                )

        completed_events = []
        for sample in monitor_samples:
            completed_events.extend(compressor.update(sample))

        if completed_events:
            print("  completed violation intervals:")
            for event in completed_events:
                rdf_writer.write_event(event)
                print(
                    "    "
                    f"{event.event_type} ({event.id}) "
                    f"formula={event.formula_id} interval=[{event.start_time:.1f}, {event.end_time:.1f}] "
                    f"subjects={list(event.subjects.values())}"
                )
        else:
            print("  completed violation intervals: none")

        if compressor.open_events:
            print("  open violation intervals:")
            for event in compressor.open_events.values():
                print(
                    "    "
                    f"{event.event_type} ({event.id}) "
                    f"formula={event.formula_id} started_at={event.start_time:.1f} "
                    f"current_min_robustness={event.robustness:.3f}"
                )
        else:
            print("  open violation intervals: none")

        reasoner.run_incremental_rules()
        print("  event graph snapshot:")
        event_lines = collect_event_snapshot(dataset)
        if event_lines:
            for line in event_lines:
                print(f"    {line}")
        else:
            print("    no event triples yet")

        print("  inference graph snapshot:")
        inference_lines = collect_inference_snapshot(dataset)
        if inference_lines:
            for line in inference_lines:
                print(f"    {line}")
        else:
            print("    no inferred triples yet")

        graph_store.serialize(output_path)

    flushed_events = compressor.flush()
    if flushed_events:
        print("\nFinal flush")
        for event in flushed_events:
            rdf_writer.write_event(event)
            print(
                "  "
                f"flushed {event.event_type} ({event.id}) "
                f"interval=[{event.start_time:.1f}, {event.end_time:.1f}]"
            )
        reasoner.run_incremental_rules()
        graph_store.serialize(output_path)

    print(f"\nSerialized dataset: {output_path}")
    return dataset


def collect_event_snapshot(dataset: Dataset) -> list[str]:
    events_graph = dataset.graph(EVENTS_GRAPH_URI)
    lines: list[str] = []

    event_uris = sorted(
        {
            event_uri
            for event_uri in events_graph.subjects(RDF.type, None)
            if str(event_uri).startswith(str(EX["event_"]))
        },
        key=str,
    )

    for event_uri in event_uris:
        formula_uri = next(events_graph.objects(event_uri, EX.violatesFormula), None)
        interval_uri = next(events_graph.objects(event_uri, TIME.hasTime), None)
        event_type_uri = next(events_graph.objects(event_uri, RDF.type), None)
        involves = sorted(short_uri(uri) for uri in events_graph.objects(event_uri, EX.involves))
        lines.append(
            f"{short_uri(event_uri)} formula={short_uri(formula_uri)} "
            f"involves={involves} interval={short_uri(interval_uri)}"
        )
        if isinstance(interval_uri, URIRef):
            begin_uri = next(events_graph.objects(interval_uri, TIME.hasBeginning), None)
            end_uri = next(events_graph.objects(interval_uri, TIME.hasEnd), None)
            lines.append(
                f"{short_uri(interval_uri)} begin={short_uri(begin_uri)} end={short_uri(end_uri)}"
            )
        if event_type_uri is not None:
            lines.append(f"{short_uri(event_uri)} type={short_uri(event_type_uri)}")

    return lines


def collect_inference_snapshot(dataset: Dataset) -> list[str]:
    inference_graph = dataset.graph(INFERENCES_GRAPH_URI)
    return [
        f"{short_uri(subject)} {short_uri(predicate)} {obj.n3(inference_graph.namespace_manager)}"
        for subject, predicate, obj in sorted(inference_graph, key=lambda triple: tuple(map(str, triple)))
    ]


def format_sample_batch(sample_batch: dict[str, tuple[float, float]]) -> dict[str, dict[str, float]]:
    return {
        signal_name: {"timestamp": timestamp, "value": value}
        for signal_name, (timestamp, value) in sample_batch.items()
    }


def short_uri(uri: object | None) -> str:
    if uri is None:
        return "None"
    uri_text = str(uri)
    ex_prefix = str(EX)
    time_prefix = str(TIME)
    if uri_text.startswith(ex_prefix):
        return f"ex:{uri_text[len(ex_prefix):]}"
    if uri_text.startswith(time_prefix):
        return f"time:{uri_text[len(time_prefix):]}"
    return uri_text


def main() -> None:
    run_trace()


if __name__ == "__main__":
    main()
