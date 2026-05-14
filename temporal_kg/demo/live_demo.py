from __future__ import annotations

import time
from pathlib import Path

from rdflib import Dataset

from temporal_kg.demo.visualizer import LiveGraphVisualizer
from temporal_kg.formulas.registry import FormulaRegistry
from temporal_kg.grounding.resolver import GroundingResolver
from temporal_kg.grounding.signal_mapping import SignalMappingRegistry
from temporal_kg.kg.graph_store import GraphStore
from temporal_kg.kg.rdf_writer import RDFUpdateWriter
from temporal_kg.monitoring.interval_compressor import IntervalCompressor
from temporal_kg.monitoring.monitor_manager import RTAMTMonitorManager
from temporal_kg.reasoning.reasoner import ReasoningEngine
from temporal_kg.service.stream_simulator import StreamSimulator


def run_live_demo(
    *,
    formulas_path: str | Path = "config/formulas.yaml",
    signal_mappings_path: str | Path = "config/signal_mappings.yaml",
    trig_output_path: str | Path = "output/kg.trig",
    html_output_path: str | Path = "output/live_demo.html",
    iterations: int = 12,
    step_delay_seconds: float = 1.0,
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
    visualizer = LiveGraphVisualizer(refresh_seconds=max(1, int(round(step_delay_seconds))))

    for formula in formulas:
        rdf_writer.write_formula(formula)
    for signal_mapping in signal_registry.list_signals():
        rdf_writer.write_signal_mapping(signal_mapping)

    base_batches = StreamSimulator().batches
    repeated_batches = (base_batches * ((iterations // len(base_batches)) + 1))[:iterations]
    stream = StreamSimulator(batches=repeated_batches)

    print(f"Rendering live demo to {html_output_path}")
    print("Open that file in a browser. It auto-refreshes while this process runs.")

    try:
        for step in range(1, iterations + 1):
            sample_batch = stream.next_batch()
            monitor_samples = monitor_manager.ingest(sample_batch)
            completed_events = []
            for sample in monitor_samples:
                completed_events.extend(compressor.update(sample))
            for event in completed_events:
                rdf_writer.write_event(event)

            reasoner.run_incremental_rules()
            graph_store.serialize(trig_output_path)
            visualizer.render(
                dataset=dataset,
                html_path=html_output_path,
                step=step,
                sample_batch=sample_batch,
                monitor_samples=monitor_samples,
                open_events=list(compressor.open_events.values()),
                completed_events=completed_events,
            )
            print(f"Step {step}/{iterations}: wrote {html_output_path}")
            if step_delay_seconds > 0:
                time.sleep(step_delay_seconds)
    finally:
        flushed_events = compressor.flush()
        for event in flushed_events:
            rdf_writer.write_event(event)
        reasoner.run_incremental_rules()
        graph_store.serialize(trig_output_path)
        visualizer.render(
            dataset=dataset,
            html_path=html_output_path,
            step=iterations,
            sample_batch={},
            monitor_samples=[],
            open_events=[],
            completed_events=flushed_events,
        )

    return dataset


def main() -> None:
    run_live_demo()


if __name__ == "__main__":
    main()
