from __future__ import annotations

from temporal_kg.formulas.models import FormulaDefinition, MonitorSample
from temporal_kg.monitoring.interval_compressor import IntervalCompressor


def build_formula() -> FormulaDefinition:
    return FormulaDefinition(
        id="phi_safe_distance",
        logic="STL",
        text="always[0,1](distance_robot_human > 1.5)",
        description="Safety distance",
        variables={"distance_robot_human": {"type": "float"}},
        subjects={"robot": "robot_1", "human": "human_1"},
        output={"event_type": "SafetyDistanceViolation", "severity_if_false": "high"},
    )


def test_interval_compressor_merges_consecutive_false_samples() -> None:
    compressor = IntervalCompressor({"phi_safe_distance": build_formula()})

    assert compressor.update(MonitorSample("phi_safe_distance", 1.0, -0.2, False)) == []
    assert compressor.update(MonitorSample("phi_safe_distance", 2.0, -0.5, False)) == []
    events = compressor.update(MonitorSample("phi_safe_distance", 3.0, 0.2, True))

    assert len(events) == 1
    assert events[0].start_time == 1.0
    assert events[0].end_time == 3.0
    assert events[0].robustness == -0.5


def test_interval_compressor_handles_isolated_false_sample() -> None:
    compressor = IntervalCompressor({"phi_safe_distance": build_formula()})

    assert compressor.update(MonitorSample("phi_safe_distance", 5.0, -0.1, False)) == []
    events = compressor.update(MonitorSample("phi_safe_distance", 6.0, 0.4, True))

    assert len(events) == 1
    assert events[0].start_time == 5.0
    assert events[0].end_time == 6.0


def test_interval_compressor_ignores_true_samples() -> None:
    compressor = IntervalCompressor({"phi_safe_distance": build_formula()})

    events = compressor.update(MonitorSample("phi_safe_distance", 1.0, 0.3, True))

    assert events == []
