from __future__ import annotations

from pathlib import Path

import yaml

from temporal_kg.formulas.models import FormulaDefinition


class FormulaRegistry:
    """Loads and validates STL formulas from YAML."""

    SUPPORTED_LOGICS = {"STL"}
    REQUIRED_FIELDS = {
        "id",
        "logic",
        "text",
        "description",
        "variables",
        "subjects",
        "output",
    }

    def __init__(self, formulas: list[FormulaDefinition]):
        self._formulas = formulas
        self._formulas_by_id = {formula.id: formula for formula in formulas}

    @classmethod
    def from_yaml(cls, path: str | Path) -> "FormulaRegistry":
        raw_data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
        raw_formulas = raw_data.get("formulas", [])
        if not isinstance(raw_formulas, list):
            raise ValueError("config/formulas.yaml must contain a top-level 'formulas' list")

        formulas = [cls._build_formula(entry) for entry in raw_formulas]
        return cls(formulas)

    @classmethod
    def _build_formula(cls, entry: object) -> FormulaDefinition:
        if not isinstance(entry, dict):
            raise ValueError("Each formula definition must be a mapping")

        missing = sorted(cls.REQUIRED_FIELDS - set(entry))
        if missing:
            raise ValueError(f"Formula definition is missing required fields: {', '.join(missing)}")

        logic = str(entry["logic"])
        if logic not in cls.SUPPORTED_LOGICS:
            raise ValueError(f"Unsupported logic '{logic}'. Supported values: {sorted(cls.SUPPORTED_LOGICS)}")

        variables = entry["variables"]
        subjects = entry["subjects"]
        output = entry["output"]
        if not isinstance(variables, dict) or not variables:
            raise ValueError("Formula 'variables' must be a non-empty mapping")
        if not isinstance(subjects, dict) or not subjects:
            raise ValueError("Formula 'subjects' must be a non-empty mapping")
        if not isinstance(output, dict) or "event_type" not in output:
            raise ValueError("Formula 'output' must be a mapping containing 'event_type'")

        return FormulaDefinition(
            id=str(entry["id"]),
            logic=logic,
            text=str(entry["text"]),
            description=str(entry["description"]),
            variables={str(name): dict(config or {}) for name, config in variables.items()},
            subjects={str(role): str(entity_id) for role, entity_id in subjects.items()},
            output={str(key): value for key, value in output.items()},
        )

    def list_formulas(self) -> list[FormulaDefinition]:
        return list(self._formulas)

    def get_formula(self, formula_id: str) -> FormulaDefinition:
        return self._formulas_by_id[formula_id]
