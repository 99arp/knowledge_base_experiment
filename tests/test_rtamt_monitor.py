from __future__ import annotations

from temporal_kg.formulas.models import FormulaDefinition
from temporal_kg.monitoring.monitor_manager import RTAMTMonitorManager


def build_formula() -> FormulaDefinition:
    return FormulaDefinition(
        id="phi_safe_distance_short",
        logic="STL",
        text="always[0,1](distance_robot_human > 1.5)",
        description="Short horizon safety distance",
        variables={"distance_robot_human": {"type": "float"}},
        subjects={"robot": "robot_1", "human": "human_1"},
        output={"event_type": "SafetyDistanceViolation", "severity_if_false": "high"},
    )


def test_rtamt_monitor_emits_non_negative_robustness_for_true_trace() -> None:
    manager = RTAMTMonitorManager([build_formula()])

    assert manager.ingest({"distance_robot_human": (0.0, 2.0)}) == []
    samples = manager.ingest({"distance_robot_human": (1.0, 2.2)})

    assert len(samples) == 1
    assert samples[0].truth_value is True
    assert samples[0].robustness >= 0.0


def test_rtamt_monitor_emits_negative_robustness_for_false_trace() -> None:
    manager = RTAMTMonitorManager([build_formula()])

    assert manager.ingest({"distance_robot_human": (0.0, 2.0)}) == []
    samples = manager.ingest({"distance_robot_human": (1.0, 1.2)})

    assert len(samples) == 1
    assert samples[0].truth_value is False
    assert samples[0].robustness < 0.0
