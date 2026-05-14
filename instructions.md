# MVP Implementation Plan: Continuous Temporal KG from STL

## 0. MVP goal

Build a Python service that:

1. Loads STL formula definitions.
2. Maps STL variables to incoming signal streams.
3. Uses **RTAMT** to evaluate formulas continuously.
4. Converts monitor outputs into temporal RDF facts.
5. Represents time with **OWL-Time** intervals/instants.
6. Continuously updates a knowledge graph.
7. Runs simple KG reasoning over derived violation/satisfaction facts.

RTAMT is suitable for this MVP because it supports STL monitoring in Python, including online monitoring for bounded-future STL fragments and discrete/dense-time variants. OWL-Time is suitable because it provides a standard vocabulary for instants, intervals, durations, temporal positions, and ordering relations. RDFLib is enough for the first KG prototype because it supports RDF parsing, serialization, graph stores, named graphs/datasets, and SPARQL querying/updating. ([GitHub][1])

---

# 1. Hard MVP scope

## In scope

Implement support for formulas like:

```text
always[0,5](distance_robot_human > 1.5)
eventually[0,10](speed_robot < 0.2)
(distance_robot_human > 1.5) and (speed_robot < 1.0)
```

Support:

```text
always
eventually
and
or
not
implication, optional
numeric predicates: >, >=, <, <=, ==
bounded time windows only
```

The MVP should use **discrete-time online monitoring first**. Dense-time can come later.

## Out of scope for MVP

Do not implement:

```text
arbitrary first-order quantification
nested object variables like distance(robot, human) inside RTAMT directly
full STL-to-SPARQL semantics
raw high-frequency signal storage inside RDF
complex OWL reasoning over numeric time series
```

Bluntly: the MVP should **not** try to make the KG itself evaluate STL. Let RTAMT do STL monitoring, then write the monitor results into the KG.

---

# 2. Architecture

```text
formula YAML
    |
    v
FormulaRegistry
    |
    v
GroundingResolver
    |
    v
RTAMTMonitorManager
    |
incoming signal stream ---> SignalBuffer
    |                           |
    v                           v
MonitorOutputProcessor ---> IntervalCompressor
    |
    v
RDFUpdateWriter
    |
    v
Temporal KG
    |
    v
ReasoningEngine
    |
    v
alerts / derived facts / SPARQL results
```

Core idea:

```text
STL formula:
  always[0,5](distance_robot_human > 1.5)

RTAMT output:
  at t=12.0, robustness = -0.3, truth = false

KG fact:
  :violation_123 a :SafetyViolation ;
      :violatesFormula :phi_safe_distance ;
      :involves :robot_1, :human_1 ;
      time:hasBeginning :instant_12_0 .
```

---

# 3. Repository structure

```text
temporal_kg_mvp/
  pyproject.toml
  README.md

  config/
    formulas.yaml
    signal_mappings.yaml
    prefixes.yaml

  temporal_kg/
    __init__.py

    formulas/
      models.py
      registry.py
      rtamt_builder.py

    grounding/
      resolver.py
      signal_mapping.py

    monitoring/
      signal_buffer.py
      monitor_manager.py
      output_processor.py
      interval_compressor.py

    kg/
      namespaces.py
      rdf_writer.py
      graph_store.py
      ontology.ttl
      shacl_shapes.ttl
      sparql/
        active_violations.rq
        infer_intervention_required.rq

    reasoning/
      reasoner.py

    service/
      main.py
      stream_simulator.py

  tests/
    test_formula_registry.py
    test_rtamt_monitor.py
    test_interval_compressor.py
    test_rdf_writer.py
    test_end_to_end.py
```

---

# 4. Formula config format

Create `config/formulas.yaml`.

```yaml
formulas:
  - id: phi_safe_distance
    logic: STL
    text: "always[0,5](distance_robot_human > 1.5)"
    description: "Robot must remain more than 1.5m away from human for the next 5 seconds."
    variables:
      distance_robot_human:
        type: float
    subjects:
      robot: robot_1
      human: human_1
    output:
      event_type: SafetyDistanceViolation
      severity_if_false: high

  - id: phi_robot_slow_near_human
    logic: STL
    text: "always[0,3](speed_robot < 0.4)"
    description: "Robot must move slowly while near human."
    variables:
      speed_robot:
        type: float
    subjects:
      robot: robot_1
    output:
      event_type: SpeedViolation
      severity_if_false: medium
```

Create `config/signal_mappings.yaml`.

```yaml
signals:
  distance_robot_human:
    source: simulator
    unit: meter
    subject: robot_1
    object: human_1
    observed_property: distance

  speed_robot:
    source: simulator
    unit: meter_per_second
    subject: robot_1
    observed_property: speed
```

---

# 5. Core data models

Implement `temporal_kg/formulas/models.py`.

```python
from dataclasses import dataclass
from typing import Any


@dataclass
class FormulaDefinition:
    id: str
    logic: str
    text: str
    description: str
    variables: dict[str, dict[str, Any]]
    subjects: dict[str, str]
    output: dict[str, Any]


@dataclass
class MonitorSample:
    formula_id: str
    timestamp: float
    robustness: float
    truth_value: bool


@dataclass
class SignalSample:
    signal_name: str
    timestamp: float
    value: float


@dataclass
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
```

---

# 6. RTAMT monitor manager

Implement `temporal_kg/monitoring/monitor_manager.py`.

Responsibilities:

1. Create one RTAMT spec per formula.
2. Declare variables.
3. Parse formula.
4. Feed new samples continuously.
5. Emit `MonitorSample`.

Pseudo-code:

```python
import rtamt

from temporal_kg.formulas.models import FormulaDefinition, SignalSample, MonitorSample


class RTAMTMonitorManager:
    def __init__(self, formulas: list[FormulaDefinition]):
        self.formulas = {f.id: f for f in formulas}
        self.specs = {}
        self._build_specs(formulas)

    def _build_specs(self, formulas: list[FormulaDefinition]) -> None:
        for formula in formulas:
            spec = rtamt.StlDiscreteTimeOnlineSpecification()

            for var_name, var_cfg in formula.variables.items():
                spec.declare_var(var_name, var_cfg.get("type", "float"))

            spec.spec = formula.text
            spec.parse()
            self.specs[formula.id] = spec

    def ingest(self, sample_batch: dict[str, tuple[float, float]]) -> list[MonitorSample]:
        """
        sample_batch format:
        {
          "distance_robot_human": (12.0, 1.2),
          "speed_robot": (12.0, 0.8)
        }
        """
        outputs = []

        for formula_id, spec in self.specs.items():
            formula = self.formulas[formula_id]

            data = []
            timestamp = None

            for var_name in formula.variables:
                if var_name not in sample_batch:
                    continue

                t, value = sample_batch[var_name]
                timestamp = t
                data.append([var_name, [(t, value)]])

            if len(data) != len(formula.variables):
                continue

            result = spec.update(data)

            if result is None:
                continue

            # RTAMT output shape may need adapter handling.
            # Normalize here.
            robustness = self._extract_robustness(result)
            truth_value = robustness >= 0.0

            outputs.append(
                MonitorSample(
                    formula_id=formula_id,
                    timestamp=timestamp,
                    robustness=robustness,
                    truth_value=truth_value,
                )
            )

        return outputs

    def _extract_robustness(self, result) -> float:
        if isinstance(result, list):
            return float(result[-1][1])
        return float(result)
```

Acceptance criteria:

```text
Given a formula always[0,5](distance_robot_human > 1.5)
And a stream where distance drops below 1.5
The monitor emits truth_value=False and robustness<0
```

---

# 7. Temporal event compression

Do **not** write one RDF event per timestep unless necessary. Compress consecutive false samples into violation intervals.

Implement `temporal_kg/monitoring/interval_compressor.py`.

```python
from temporal_kg.formulas.models import MonitorSample, TemporalEvent
from uuid import uuid4


class IntervalCompressor:
    def __init__(self, formulas_by_id):
        self.formulas_by_id = formulas_by_id
        self.open_events: dict[str, TemporalEvent] = {}

    def update(self, sample: MonitorSample) -> list[TemporalEvent]:
        formula = self.formulas_by_id[sample.formula_id]
        emitted = []

        event_key = sample.formula_id

        if sample.truth_value is False:
            if event_key not in self.open_events:
                self.open_events[event_key] = TemporalEvent(
                    id=f"event_{uuid4().hex}",
                    formula_id=sample.formula_id,
                    event_type=formula.output["event_type"],
                    truth_value=False,
                    robustness=sample.robustness,
                    start_time=sample.timestamp,
                    end_time=None,
                    subjects=formula.subjects,
                    severity=formula.output.get("severity_if_false"),
                )
            else:
                self.open_events[event_key].robustness = min(
                    self.open_events[event_key].robustness,
                    sample.robustness,
                )

        else:
            if event_key in self.open_events:
                event = self.open_events.pop(event_key)
                event.end_time = sample.timestamp
                emitted.append(event)

        return emitted
```

Acceptance criteria:

```text
Input truth sequence:
  true true false false false true

Output:
  one event interval from first false timestamp to next true timestamp
```

---

# 8. RDF / OWL-Time model

Use named graphs:

```text
:graph/formulas      stores formula metadata
:graph/signals       stores signal metadata
:graph/events        stores STL monitor events
:graph/inferences    stores derived facts
```

Use OWL-Time for temporal representation. OWL-Time supports temporal entities such as `time:Instant`, `time:Interval`, `time:hasBeginning`, `time:hasEnd`, and temporal positions/durations. ([w3.org][2])

Example event RDF:

```ttl
@prefix ex: <http://example.org/kg/> .
@prefix stl: <http://example.org/stl/> .
@prefix time: <http://www.w3.org/2006/time#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .

ex:event_abc a ex:SafetyDistanceViolation ;
    ex:violatesFormula ex:phi_safe_distance ;
    ex:truthValue false ;
    ex:robustness "-0.32"^^xsd:double ;
    ex:severity "high" ;
    ex:involves ex:robot_1 ;
    ex:involves ex:human_1 ;
    time:hasTime ex:interval_event_abc .

ex:interval_event_abc a time:Interval ;
    time:hasBeginning ex:instant_12_0 ;
    time:hasEnd ex:instant_17_0 .

ex:instant_12_0 a time:Instant ;
    time:inXSDDateTimeStamp "2026-05-14T12:00:12Z"^^xsd:dateTimeStamp .
```

For MVP, you can use epoch seconds internally and convert to `xsd:dateTimeStamp` at RDF write time.

---

# 9. RDF writer

Implement `temporal_kg/kg/rdf_writer.py`.

```python
from datetime import datetime, timezone
from rdflib import Dataset, URIRef, Literal, Namespace
from rdflib.namespace import RDF, XSD
from temporal_kg.formulas.models import TemporalEvent


EX = Namespace("http://example.org/kg/")
STL = Namespace("http://example.org/stl/")
TIME = Namespace("http://www.w3.org/2006/time#")


class RDFUpdateWriter:
    def __init__(self, dataset: Dataset):
        self.dataset = dataset
        self.events_graph = dataset.graph(URIRef("http://example.org/graph/events"))

    def write_event(self, event: TemporalEvent) -> None:
        g = self.events_graph

        event_uri = EX[event.id]
        interval_uri = EX[f"interval_{event.id}"]
        begin_uri = EX[f"instant_{event.id}_begin"]

        g.add((event_uri, RDF.type, EX[event.event_type]))
        g.add((event_uri, EX.violatesFormula, EX[event.formula_id]))
        g.add((event_uri, EX.truthValue, Literal(event.truth_value, datatype=XSD.boolean)))
        g.add((event_uri, EX.robustness, Literal(event.robustness, datatype=XSD.double)))

        if event.severity:
            g.add((event_uri, EX.severity, Literal(event.severity)))

        for _, entity_id in event.subjects.items():
            g.add((event_uri, EX.involves, EX[entity_id]))

        g.add((event_uri, TIME.hasTime, interval_uri))
        g.add((interval_uri, RDF.type, TIME.Interval))
        g.add((interval_uri, TIME.hasBeginning, begin_uri))
        g.add((begin_uri, RDF.type, TIME.Instant))
        g.add((begin_uri, TIME.inXSDDateTimeStamp, Literal(self._to_datetime(event.start_time), datatype=XSD.dateTimeStamp)))

        if event.end_time is not None:
            end_uri = EX[f"instant_{event.id}_end"]
            g.add((interval_uri, TIME.hasEnd, end_uri))
            g.add((end_uri, RDF.type, TIME.Instant))
            g.add((end_uri, TIME.inXSDDateTimeStamp, Literal(self._to_datetime(event.end_time), datatype=XSD.dateTimeStamp)))

    def _to_datetime(self, epoch_seconds: float) -> str:
        return datetime.fromtimestamp(epoch_seconds, tz=timezone.utc).isoformat()
```

---

# 10. Continuous update service

Implement `temporal_kg/service/main.py`.

```python
import time
from rdflib import Dataset

from temporal_kg.formulas.registry import FormulaRegistry
from temporal_kg.monitoring.monitor_manager import RTAMTMonitorManager
from temporal_kg.monitoring.interval_compressor import IntervalCompressor
from temporal_kg.kg.rdf_writer import RDFUpdateWriter
from temporal_kg.reasoning.reasoner import ReasoningEngine
from temporal_kg.service.stream_simulator import StreamSimulator


def main():
    registry = FormulaRegistry.from_yaml("config/formulas.yaml")
    formulas = registry.list_formulas()
    formulas_by_id = {f.id: f for f in formulas}

    dataset = Dataset()
    monitor_manager = RTAMTMonitorManager(formulas)
    compressor = IntervalCompressor(formulas_by_id)
    rdf_writer = RDFUpdateWriter(dataset)
    reasoner = ReasoningEngine(dataset)

    stream = StreamSimulator()

    while True:
        sample_batch = stream.next_batch()

        monitor_samples = monitor_manager.ingest(sample_batch)

        for monitor_sample in monitor_samples:
            completed_events = compressor.update(monitor_sample)

            for event in completed_events:
                rdf_writer.write_event(event)

        reasoner.run_incremental_rules()

        time.sleep(0.1)


if __name__ == "__main__":
    main()
```

For MVP, use a simulator. Later replace `StreamSimulator` with ROS2, Kafka, MQTT, ZeroMQ, WebSocket, or file tailing.

---

# 11. Reasoning MVP

Start with SPARQL `CONSTRUCT` rules. Example:

```sparql
PREFIX ex: <http://example.org/kg/>

CONSTRUCT {
  ?robot ex:requiresIntervention true .
}
WHERE {
  ?event a ex:SafetyDistanceViolation ;
         ex:involves ?robot ;
         ex:severity "high" .
  ?robot a ex:Robot .
}
```

Implement `temporal_kg/reasoning/reasoner.py`.

```python
from rdflib import Dataset, URIRef


class ReasoningEngine:
    def __init__(self, dataset: Dataset):
        self.dataset = dataset
        self.inference_graph = dataset.graph(URIRef("http://example.org/graph/inferences"))

    def run_incremental_rules(self) -> None:
        query = """
        PREFIX ex: <http://example.org/kg/>

        CONSTRUCT {
          ?robot ex:requiresIntervention true .
        }
        WHERE {
          ?event a ex:SafetyDistanceViolation ;
                 ex:involves ?robot ;
                 ex:severity "high" .
          ?robot a ex:Robot .
        }
        """

        inferred = self.dataset.query(query)

        for triple in inferred:
            self.inference_graph.add(triple)
```

Later, add pySHACL validation. pySHACL is a Python SHACL validator built on RDFLib and supports validation against SHACL shapes. ([PyPI][3])

---

# 12. Formula graph export

The MVP should also write the formula itself into the KG.

Example:

```ttl
ex:phi_safe_distance a stl:STLFormula ;
    stl:formulaText "always[0,5](distance_robot_human > 1.5)" ;
    stl:monitoredVariable ex:distance_robot_human ;
    ex:describesConstraint ex:SafetyDistanceConstraint .
```

For MVP, do not fully export the RTAMT AST yet. Store:

```text
formula id
formula text
logic type
variables
subjects
description
event type
severity mapping
```

AST export can be phase 2.

---

# 13. Tests the agent must implement

## Unit tests

```text
test_formula_registry.py
- loads formulas.yaml
- validates required fields
- rejects unsupported logic

test_rtamt_monitor.py
- formula parses
- true trace gives non-negative robustness
- false trace gives negative robustness

test_interval_compressor.py
- consecutive false samples become one interval
- isolated false sample becomes one interval
- true samples do not create violation events

test_rdf_writer.py
- event creates RDF triples
- event has OWL-Time interval
- event has beginning and end instants
- subjects are linked with ex:involves

test_reasoner.py
- high severity safety violation infers ex:requiresIntervention true
```

## End-to-end test

```text
Given:
  formula always[0,5](distance_robot_human > 1.5)

And signal:
  t=0, distance=2.0
  t=1, distance=1.2
  t=2, distance=1.1
  t=3, distance=2.0

Expected:
  KG contains one SafetyDistanceViolation event
  event has OWL-Time interval
  event links robot_1 and human_1
  reasoner infers robot_1 ex:requiresIntervention true
```

---

# 14. Agent task list

Give this to the implementation agent:

```text
Implement a Python MVP named temporal_kg_mvp.

Use:
- rtamt for STL monitoring
- rdflib for RDF Dataset and SPARQL
- OWL-Time vocabulary for temporal intervals and instants
- pytest for tests
- pyyaml for config loading

Build the following modules:

1. FormulaRegistry
   - Load config/formulas.yaml
   - Validate formula fields
   - Return FormulaDefinition objects

2. RTAMTMonitorManager
   - Build RTAMT online discrete-time specs from formulas
   - Declare variables
   - Parse formulas
   - Ingest sample batches
   - Return normalized MonitorSample objects

3. IntervalCompressor
   - Convert monitor samples into violation intervals
   - Keep open intervals in memory
   - Emit completed TemporalEvent objects

4. RDFUpdateWriter
   - Store formula metadata in RDF
   - Store completed events in RDF
   - Use OWL-Time time:Interval and time:Instant
   - Use named graphs for formulas, events, and inferences

5. ReasoningEngine
   - Run SPARQL CONSTRUCT rules
   - Materialize inferred facts into graph/inferences

6. StreamSimulator
   - Produce sample batches for distance_robot_human and speed_robot
   - Include at least one violation scenario

7. Service main loop
   - Load formulas
   - Start stream simulator
   - Feed samples into monitors
   - Compress monitor outputs into intervals
   - Write events to RDF
   - Run reasoning rules continuously
   - Periodically serialize KG to output/kg.trig

8. Tests
   - Add unit tests for every module
   - Add one end-to-end test
```

---

# 15. Definition of done

The MVP is done when this works:

```bash
python -m temporal_kg.service.main
```

And produces:

```text
output/kg.trig
```

Containing at least:

```text
1 STL formula resource
1 robot resource
1 human resource
1 signal resource
1 SafetyDistanceViolation event
1 OWL-Time interval
2 OWL-Time instants
1 inferred ex:requiresIntervention fact
```

The service should continuously update the graph as new signal samples arrive.

---

# 16. Important implementation constraint

Use RTAMT only as the STL monitor. Do **not** attempt to encode the full STL semantics in RDF, OWL, SHACL, or SPARQL for the MVP.

The KG should reason over **materialized temporal facts**, not over raw STL formulas.

That separation is the difference between a buildable MVP and a research swamp.

[1]: https://github.com/nickovic/rtamt?utm_source=chatgpt.com "GitHub - nickovic/rtamt: Specification-based real-time monitoring ..."
[2]: https://www.w3.org/TR/owl-time/?utm_source=chatgpt.com "Time Ontology in OWL - World Wide Web Consortium (W3C)"
[3]: https://pypi.org/project/pyshacl/?utm_source=chatgpt.com "pyshacl · PyPI"
