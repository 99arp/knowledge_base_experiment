from __future__ import annotations

import rtamt

from temporal_kg.formulas.models import FormulaDefinition


def build_rtamt_spec(formula: FormulaDefinition) -> rtamt.StlDiscreteTimeOfflineSpecification:
    spec = rtamt.StlDiscreteTimeOfflineSpecification()
    for var_name, var_cfg in formula.variables.items():
        spec.declare_var(var_name, str(var_cfg.get("type", "float")))
    spec.spec = formula.text
    spec.parse()
    return spec
