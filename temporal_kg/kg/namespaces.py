from __future__ import annotations

from rdflib import Namespace, URIRef


EX = Namespace("http://example.org/kg/")
STL = Namespace("http://example.org/stl/")
TIME = Namespace("http://www.w3.org/2006/time#")

FORMULAS_GRAPH_URI = URIRef("http://example.org/graph/formulas")
SIGNALS_GRAPH_URI = URIRef("http://example.org/graph/signals")
EVENTS_GRAPH_URI = URIRef("http://example.org/graph/events")
INFERENCES_GRAPH_URI = URIRef("http://example.org/graph/inferences")
