from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass(slots=True)
class SignalMappingDefinition:
    signal_name: str
    source: str
    unit: str
    subject: str
    observed_property: str
    object_id: str | None = None


class SignalMappingRegistry:
    def __init__(self, signals: list[SignalMappingDefinition]):
        self._signals = signals
        self._signals_by_name = {signal.signal_name: signal for signal in signals}

    @classmethod
    def from_yaml(cls, path: str | Path) -> "SignalMappingRegistry":
        raw_data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
        raw_signals = raw_data.get("signals", {})
        if not isinstance(raw_signals, dict):
            raise ValueError("config/signal_mappings.yaml must contain a top-level 'signals' mapping")

        signals: list[SignalMappingDefinition] = []
        for signal_name, entry in raw_signals.items():
            if not isinstance(entry, dict):
                raise ValueError(f"Signal mapping for '{signal_name}' must be a mapping")

            required = {"source", "unit", "subject", "observed_property"}
            missing = sorted(required - set(entry))
            if missing:
                raise ValueError(
                    f"Signal mapping '{signal_name}' is missing required fields: {', '.join(missing)}"
                )

            signals.append(
                SignalMappingDefinition(
                    signal_name=str(signal_name),
                    source=str(entry["source"]),
                    unit=str(entry["unit"]),
                    subject=str(entry["subject"]),
                    object_id=str(entry["object"]) if entry.get("object") is not None else None,
                    observed_property=str(entry["observed_property"]),
                )
            )
        return cls(signals)

    def list_signals(self) -> list[SignalMappingDefinition]:
        return list(self._signals)

    def get_signal(self, signal_name: str) -> SignalMappingDefinition:
        return self._signals_by_name[signal_name]
