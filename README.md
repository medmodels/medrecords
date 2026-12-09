<div align="center">
  <img alt="Python Versions" src="https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12%20%7C%203.13%20%7C%203.14-blue">
  <a href="https://github.com/medmodels/medrecords/blob/main/LICENSE">
    <img alt="MedRecords License" src="https://img.shields.io/github/license/medmodels/medrecords.svg">
  </a>
  <a href="https://github.com/medmodels/medrecords/actions/workflows/testing.yml">
    <img src="https://github.com/medmodels/medrecords/actions/workflows/testing.yml/badge.svg?branch=main" alt="Tests">
  </a>
  <img alt="Coverage percentage" src="https://raw.githubusercontent.com/medmodels/medrecords-static/refs/heads/main/icons/coverage-badge.svg">
  <a href="https://pypi.org/project/medrecords/">
    <img src="https://img.shields.io/pypi/v/medrecords" alt="PyPI Version">
  </a>
  <a href="https://github.com/astral-sh/ruff">
    <img alt="Code Style" src="https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json">
  </a>
</div>

# MedRecords

MedRecords is an opinionated wrapper around [GraphRecords](https://github.com/medmodels/graphrecords) for medical data. It puts a graph record to work in a medical context and makes it the input medical analyses and products run on. MedRecords is in early and active development. See [roadmap](#roadmap).

## Installation

```bash
pip install medrecords
```

## Building a Record

Every call returns a new record:

```python
import medrecords as mr

medrecord = (
    mr.MedRecord()
    .add_nodes_in_group(
        [
            ("p1", {"gender": "F", "age": 71}),
            ("p2", {"gender": "M", "age": 64}),
            ("p3", {"gender": "F", "age": 38}),
        ],
        "Patient",
    )
    .add_nodes_in_group(
        [("I10", {"label": "Essential hypertension"})],
        "Diagnosis",
    )
    .add_edges_in_group(
        [("p1", "I10", {"year": 2019}), ("p2", "I10", {"year": 2021})],
        "Patient_Diagnosis",
    )
)
```

`add_nodes` and `add_edges` do the same without a group. Polars DataFrames work as a source, naming the index columns: `add_nodes((frame, "patient_id"))`, `add_edges((frame, "patient_id", "diagnosis_id"))`.

## Reading a Record

```python
medrecord.node_count()  # 4
medrecord.group_indices()  # ['Patient', 'Diagnosis', 'Patient_Diagnosis']
medrecord.group("Patient").nodes()  # ['p1', 'p2', 'p3']

patient = medrecord.node("p1")
patient.attributes()  # {'gender': 'F', 'age': 71}
patient.groups()  # ['Patient']
```

## Querying

`mr.nodes()` and `mr.edges()` start an expression tied to no record. `medrecord.nodes()` binds one to a record, which makes it a series. A series runs when you call `evaluate()`.

```python
older = medrecord.nodes().filter(
    mr.nodes().in_group("Patient") & (mr.nodes().attribute("age") > 60)
)
list(older.evaluate())  # ['p1', 'p2']
```

```python
diagnosed = (
    medrecord.edges().filter(mr.edges().in_group("Patient_Diagnosis")).source_node()
)
list(diagnosed.evaluate())  # ['p1', 'p2']
```

```python
medrecord.nodes().filter(mr.nodes().in_group("Patient")).attribute("age").mean().evaluate()
# 57.666666666666664
```

`medrecord.query(expression)` binds a free expression the same way.

## Evaluations

An evaluation describes an analysis once and runs it on any record. A run gives a report, which is read back in code, stored as JSON and printed as a PDF.

The analysis is written as steps. `Inputs` stands for the record the evaluation runs on, `then` computes an analytic on the value of a step, and `each` computes one on the value of every key of a mapping. `Query` is the analytic that evaluates a query expression on the record, and `Function` makes an analytic of a plain function:

```python
from statistics import mean

from medrecords.evaluation import Evaluation, Function, Inputs, Query, Result, Section

PATIENTS = mr.nodes().filter(mr.nodes().in_group("Patient"))
BY_GENDER = PATIENTS.group_by(PATIENTS.attribute("gender"))

record = Inputs[mr.MedRecord]()
patients = record.then(Query(PATIENTS.count()))
ages = record.then(Query(BY_GENDER.attribute("age").discard_index()))
mean_age = ages.each(Function(mean))

evaluation = Evaluation(
    "Practice snapshot",
    record,
    [
        Section(
            "Demographics",
            [
                Result("Patients", patients),
                Result("Mean age", mean_age, description="By gender."),
            ],
        ),
    ],
)
```

`Result` puts the value of a step in the report under a name, and `Section` holds results and other sections under a heading. A value by key, like the mean age by gender, is shown as one table or chart with a column or series per key.

The report is read by step, from the run or from the stored file:

```python
from medrecords.evaluation import Document, Report

report = evaluation.report(medrecord)

report.to_json("report.json")
Document(report).to_pdf("report.pdf")

evaluation.read(report, patients)  # 3
evaluation.read(Report.from_json("report.json"), mean_age)  # {'F': 54.5, 'M': 64}
```

Nothing is computed while the steps are written. When the evaluation runs, every step is computed once, after the steps it reads, however many results use it. A step that raises does not end the run: the results that need it are recorded as not computed, the report keeps the exception, and every other result is computed.

An analytic is a subclass of `Analytic[Input, Output]` with one `compute` method from one value to one value. `combine` makes one step of several, for an analytic that needs more than one value. A result holds a number or a string, one of the value kinds of `medrecords.evaluation` such as `Table`, `Counts`, `Histogram` or `Assessment`, or a mapping of these by key.

`Section.by_key` makes a section for every key, `Layout` sets a section inline, in an appendix or leaves it out of the PDF, and `or_failure` and `failures` give the failures of steps as values that other steps can report on. `medrecords.evaluation.catalogue` holds analytics for histograms, ranked counts, limit checks and group sizes. The docstrings in `medrecords.evaluation` describe each of them.

## Roadmap

- [x] `MedRecord` on top of `GraphRecord`
- [x] OMOP vocabulary
- [x] Evaluation framework with reports and JSON and PDF export
- [ ] Opinionated handling of medical data in any source shape
- [ ] OMOP mapping
- [ ] FHIR connector
- [ ] R bindings

## Documentation

- [Documentation](https://www.medmodels.de/docs/medrecords/latest/index.html)
