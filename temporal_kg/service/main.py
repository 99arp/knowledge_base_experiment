from __future__ import annotations

import time
from pathlib import Path

from rdflib import Dataset

from temporal_kg.formulas.registry import FormulaRegistry
from temporal_kg.grounding.resolver import GroundingResolver
from temporal_kg.grounding.signal_mapping import SignalMappingRegistry
from temporal_kg.kg.graph_store import GraphStore
from temporal_kg.kg.rdf_writer import RDFUpdateWriter
from temporal_kg.monitoring.interval_compressor import IntervalCompressor
from temporal_kg.monitoring.live_monitor import LiveMonitorServer
from temporal_kg.monitoring.monitor_manager import RTAMTMonitorManager
from temporal_kg.monitoring.output_processor import MonitorOutputProcessor
from temporal_kg.reasoning.reasoner import ReasoningEngine
from temporal_kg.service.stream_simulator import StreamSimulator


def run_service(
    *,
    formulas_path: str | Path = "config/formulas.yaml",
    signal_mappings_path: str | Path = "config/signal_mappings.yaml",
    output_path: str | Path = "output/kg.trig",
    stream: StreamSimulator | None = None,
    max_iterations: int | None = None,
    sleep_seconds: float = 0.1,
    serialize_every: int = 1,
    enable_live_monitor: bool = False,
    monitor_host: str = "127.0.0.1",
    monitor_port: int = 8765,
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
    output_processor = MonitorOutputProcessor(compressor, rdf_writer)
    reasoner = ReasoningEngine(dataset)
    live_monitor = LiveMonitorServer(host=monitor_host, port=monitor_port) if enable_live_monitor else None

    for formula in formulas:
        rdf_writer.write_formula(formula)
    for signal_mapping in signal_registry.list_signals():
        rdf_writer.write_signal_mapping(signal_mapping)

    if live_monitor is not None:
        live_monitor.start()
        print(f"Live monitor available at {live_monitor.url}")
        live_monitor.publish(
            service_status="running",
            step=0,
            formulas=formulas,
            sample_batch={},
            monitor_samples=[],
            open_events=[],
            completed_events=[],
            dataset=dataset,
        )

    stream = stream or StreamSimulator()
    iteration = 0

    try:
        while max_iterations is None or iteration < max_iterations:
            sample_batch = stream.next_batch()
            monitor_samples = monitor_manager.ingest(sample_batch)
            completed_events = []

            for monitor_sample in monitor_samples:
                completed_events.extend(output_processor.process(monitor_sample))

            reasoner.run_incremental_rules()
            iteration += 1

            if live_monitor is not None:
                live_monitor.publish(
                    service_status="running",
                    step=iteration,
                    formulas=formulas,
                    sample_batch=sample_batch,
                    monitor_samples=monitor_samples,
                    open_events=list(compressor.open_events.values()),
                    completed_events=completed_events,
                    dataset=dataset,
                )

            if iteration % serialize_every == 0:
                graph_store.serialize(output_path)

            if sleep_seconds > 0:
                time.sleep(sleep_seconds)
    finally:
        flushed_events = compressor.flush()
        for event in flushed_events:
            rdf_writer.write_event(event)
        reasoner.run_incremental_rules()
        graph_store.serialize(output_path)
        if live_monitor is not None:
            live_monitor.publish(
                service_status="stopped",
                step=iteration,
                formulas=formulas,
                sample_batch={},
                monitor_samples=[],
                open_events=[],
                completed_events=flushed_events,
                dataset=dataset,
            )
            live_monitor.stop()

    return dataset


def main() -> None:
    run_service()


if __name__ == "__main__":
    main()
