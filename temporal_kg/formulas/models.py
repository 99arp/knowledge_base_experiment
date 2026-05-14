from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(slots=True)
class FormulaDefinition:
    id: str
    logic: str
    text: str
    description: str
    variables: dict[str, dict[str, Any]]
    subjects: dict[str, str]
    output: dict[str, Any]


@dataclass(slots=True)
class MonitorSample:
    formula_id: str
    timestamp: float
    robustness: float
    truth_value: bool


@dataclass(slots=True)
class SignalSample:
    signal_name: str
    timestamp: float
    value: float


@dataclass(slots=True)
class TemporalEvent:
    id: str
    formula_id: str
    event_type: str
    truth_value: bool
    robustness: float
    start_time: float
    end_time: float | None
    subjects: dict[str, str]
    severity: str | None = None
