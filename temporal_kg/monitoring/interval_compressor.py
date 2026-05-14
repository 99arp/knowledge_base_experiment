from __future__ import annotations

from uuid import uuid4

from temporal_kg.formulas.models import FormulaDefinition, MonitorSample, TemporalEvent


class IntervalCompressor:
    def __init__(self, formulas_by_id: dict[str, FormulaDefinition]):
        self.formulas_by_id = formulas_by_id
        self.open_events: dict[str, TemporalEvent] = {}

    def update(self, sample: MonitorSample) -> list[TemporalEvent]:
        formula = self.formulas_by_id[sample.formula_id]
        emitted: list[TemporalEvent] = []
        event_key = sample.formula_id

        if sample.truth_value is False:
            if event_key not in self.open_events:
                self.open_events[event_key] = TemporalEvent(
                    id=f"event_{uuid4().hex}",
                    formula_id=sample.formula_id,
                    event_type=str(formula.output["event_type"]),
                    truth_value=False,
                    robustness=sample.robustness,
                    start_time=sample.timestamp,
                    end_time=None,
                    subjects=formula.subjects,
                    severity=str(formula.output.get("severity_if_false"))
                    if formula.output.get("severity_if_false") is not None
                    else None,
                )
            else:
                self.open_events[event_key].robustness = min(
                    self.open_events[event_key].robustness,
                    sample.robustness,
                )
        elif event_key in self.open_events:
            event = self.open_events.pop(event_key)
            event.end_time = sample.timestamp
            emitted.append(event)

        return emitted

    def flush(self, end_time: float | None = None) -> list[TemporalEvent]:
        emitted: list[TemporalEvent] = []
        for event_key in list(self.open_events):
            event = self.open_events.pop(event_key)
            event.end_time = end_time if end_time is not None else event.start_time
            emitted.append(event)
        return emitted
