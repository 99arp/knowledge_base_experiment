from __future__ import annotations

from pathlib import Path

from rdflib import Dataset

from temporal_kg.kg.namespaces import EX, STL, TIME


class GraphStore:
    def __init__(self, dataset: Dataset | None = None):
        self.dataset = dataset or Dataset()
        self.dataset.default_union = True
        self.dataset.bind("ex", EX)
        self.dataset.bind("stl", STL)
        self.dataset.bind("time", TIME)

    def serialize(self, path: str | Path) -> None:
        output_path = Path(path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        self.dataset.serialize(destination=output_path, format="trig")
