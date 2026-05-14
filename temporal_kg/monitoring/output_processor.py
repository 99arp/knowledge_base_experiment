from __future__ import annotations

from temporal_kg.formulas.models import MonitorSample, TemporalEvent
from temporal_kg.kg.rdf_writer import RDFUpdateWriter
from temporal_kg.monitoring.interval_compressor import IntervalCompressor


class MonitorOutputProcessor:
    def __init__(self, compressor: IntervalCompressor, rdf_writer: RDFUpdateWriter):
        self.compressor = compressor
        self.rdf_writer = rdf_writer

    def process(self, sample: MonitorSample) -> list[TemporalEvent]:
        completed_events = self.compressor.update(sample)
        for event in completed_events:
            self.rdf_writer.write_event(event)
        return completed_events
