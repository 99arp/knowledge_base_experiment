from __future__ import annotations


class SignalBuffer:
    """Stores per-formula signal histories for RTAMT offline evaluation."""

    def __init__(self) -> None:
        self._traces: dict[str, dict[str, list[float]]] = {}

    def append(self, formula_id: str, timestamp: float, values: dict[str, float]) -> None:
        trace = self._traces.setdefault(formula_id, {"time": []})
        time_trace = trace["time"]
        if time_trace and timestamp <= time_trace[-1]:
            raise ValueError(
                f"Timestamps for formula '{formula_id}' must be strictly increasing: {timestamp} <= {time_trace[-1]}"
            )

        time_trace.append(timestamp)
        for signal_name, value in values.items():
            trace.setdefault(signal_name, []).append(value)

    def get_dataset(self, formula_id: str) -> dict[str, list[float]]:
        trace = self._traces.get(formula_id, {"time": []})
        return {key: list(values) for key, values in trace.items()}

    def sample_count(self, formula_id: str) -> int:
        return len(self._traces.get(formula_id, {}).get("time", []))
