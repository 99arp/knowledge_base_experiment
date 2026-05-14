from __future__ import annotations

from pathlib import Path

import pytest

from temporal_kg.formulas.registry import FormulaRegistry


def test_formula_registry_loads_default_config() -> None:
    registry = FormulaRegistry.from_yaml("config/formulas.yaml")

    formulas = registry.list_formulas()

    assert len(formulas) == 9
    assert formulas[0].variables["distance_robot_human"]["type"] == "float"
    assert any(formula.id == "phi_brake_response_window" for formula in formulas)
    assert any("eventually[0,1]" in formula.text for formula in formulas)


def test_formula_registry_rejects_unsupported_logic(tmp_path: Path) -> None:
    config_path = tmp_path / "formulas.yaml"
    config_path.write_text(
        """
formulas:
  - id: bad_formula
    logic: LTL
    text: "always(x > 0)"
    description: "bad"
    variables:
      x:
        type: float
    subjects:
      robot: robot_1
    output:
      event_type: BadEvent
""".strip(),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="Unsupported logic"):
        FormulaRegistry.from_yaml(config_path)
