from __future__ import annotations

from temporal_kg.formulas.models import FormulaDefinition, MonitorSample
from temporal_kg.formulas.rtamt_builder import build_rtamt_spec
from temporal_kg.monitoring.signal_buffer import SignalBuffer


class RTAMTMonitorManager:
    """
    RTAMT-backed monitor manager.

    The installed RTAMT build supports the needed bounded future formulas through
    offline discrete-time evaluation. For the MVP, we keep an in-memory trace per
    formula and recompute the most recent robustness value on every batch.
    """

    def __init__(self, formulas: list[FormulaDefinition]):
        self.formulas = {formula.id: formula for formula in formulas}
        self.specs = {
            formula.id: build_rtamt_spec(formula)
            for formula in formulas
        }
        self.signal_buffer = SignalBuffer()

    def ingest(self, sample_batch: dict[str, tuple[float, float]]) -> list[MonitorSample]:
        outputs: list[MonitorSample] = []

        for formula_id, formula in self.formulas.items():
            missing_variables = [
                variable_name
                for variable_name in formula.variables
                if variable_name not in sample_batch
            ]
            if missing_variables:
                continue

            timestamps = {
                float(sample_batch[variable_name][0])
                for variable_name in formula.variables
            }
            if len(timestamps) != 1:
                raise ValueError(
                    f"Formula '{formula_id}' received variables from multiple timestamps: {sorted(timestamps)}"
                )

            timestamp = timestamps.pop()
            values = {
                variable_name: float(sample_batch[variable_name][1])
                for variable_name in formula.variables
            }
            self.signal_buffer.append(formula_id, timestamp, values)

            # RTAMT's offline evaluator fails on single-sample traces in this build.
            if self.signal_buffer.sample_count(formula_id) < 2:
                continue

            dataset = self.signal_buffer.get_dataset(formula_id)
            result = self.specs[formula_id].evaluate(dataset)
            robustness = self._extract_robustness(result)

            outputs.append(
                MonitorSample(
                    formula_id=formula_id,
                    timestamp=timestamp,
                    robustness=robustness,
                    truth_value=robustness >= 0.0,
                )
            )

        return outputs

    def _extract_robustness(self, result: object) -> float:
        if isinstance(result, list):
            if not result:
                raise ValueError("RTAMT returned an empty result list")
            return float(result[-1][1])
        return float(result)
