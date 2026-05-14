from __future__ import annotations

from pathlib import Path

from rdflib import Dataset

from temporal_kg.kg.namespaces import INFERENCES_GRAPH_URI


class ReasoningEngine:
    def __init__(self, dataset: Dataset):
        self.dataset = dataset
        self.dataset.default_union = True
        self.inference_graph = dataset.graph(INFERENCES_GRAPH_URI)
        self.rule_queries = self._load_rule_queries()

    def _load_rule_queries(self) -> list[str]:
        sparql_dir = Path(__file__).resolve().parents[1] / "kg" / "sparql"
        return [
            query_path.read_text(encoding="utf-8")
            for query_path in sorted(sparql_dir.glob("infer_*.rq"))
        ]

    def run_incremental_rules(self) -> None:
        self.inference_graph.remove((None, None, None))
        for query in self.rule_queries:
            inferred = self.dataset.query(query)
            for triple in inferred:
                self.inference_graph.add(triple)
