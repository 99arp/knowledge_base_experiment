from __future__ import annotations

from temporal_kg.formulas.models import FormulaDefinition
from temporal_kg.grounding.signal_mapping import SignalMappingDefinition, SignalMappingRegistry


class GroundingResolver:
    """Validates that formulas refer only to known signal streams."""

    def __init__(self, signal_registry: SignalMappingRegistry):
        self.signal_registry = signal_registry

    def validate_formulas(self, formulas: list[FormulaDefinition]) -> None:
        for formula in formulas:
            for variable_name in formula.variables:
                self.signal_registry.get_signal(variable_name)

    def resolve_formula(self, formula: FormulaDefinition) -> dict[str, SignalMappingDefinition]:
        return {
            variable_name: self.signal_registry.get_signal(variable_name)
            for variable_name in formula.variables
        }
