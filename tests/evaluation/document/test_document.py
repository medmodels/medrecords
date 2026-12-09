import json
import math
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from importlib.resources import files
from itertools import starmap
from pathlib import Path
from typing import Dict, List, Mapping, Optional, Sequence, Tuple, TypedDict, Union
from unittest.mock import patch

import pytest
import typst
from graphrecords import Value

from medrecords.evaluation.analytic import (
    Analytic,
    Detail,
    Function,
    ReportValue,
    Shown,
)
from medrecords.evaluation.catalogue.checks import FailedAnalytics
from medrecords.evaluation.catalogue.histograms import SharedHistograms
from medrecords.evaluation.document.document import (
    _DEFAULT_COMPANY,
    _PACKAGES,
    Company,
    Document,
    _printed_report,
)
from medrecords.evaluation.entry import (
    Entry,
    Failure,
    KeyedResult,
    KeyedResults,
    Layout,
    ResultEntry,
    ResultRecord,
    SectionEntry,
)
from medrecords.evaluation.evaluation import Evaluation
from medrecords.evaluation.outline import Result, Section, failures, reference
from medrecords.evaluation.report import Report
from medrecords.evaluation.step import Inputs, Key, Step, combine, constant
from medrecords.evaluation.values._json import Json
from medrecords.evaluation.values.axis import (
    Axis,
    ReferenceDiagonal,
    ReferenceValue,
    Scale,
)
from medrecords.evaluation.values.chart import (
    Arrangement,
    Counts,
    Curve,
    Intervals,
    Matrix,
    Scatter,
)
from medrecords.evaluation.values.distribution import Distribution, Histogram
from medrecords.evaluation.values.measurement import Assessment, Measurement, Unit
from medrecords.evaluation.values.reference import Reference
from medrecords.evaluation.values.table import Cell, Table
from medrecords.evaluation.values.text import Text

from .._fixtures import create_plot, create_report, create_result_records

Data = Mapping[str, Sequence[float]]

COHORTS = ("real", "synthetic", "control")

EDGES = [10.0, 20.0, 30.0, 40.0, 50.0]

MINUS = "\N{MINUS SIGN}"

POINTS_PER_CENTIMETRE = 72 / 2.54

TEXT_WIDTH = (21.0 - 2 * 2.2) * POINTS_PER_CENTIMETRE

BLUE, NAVY, CYAN = "#0077b6", "#03045e", "#00b4d8"


class TypstCall(TypedDict):
    source: Path
    output: Path
    root: Optional[Path]
    font_paths: List[Path]
    ignore_system_fonts: bool
    inputs: Dict[str, str]
    package_path: Optional[Path]


class AxisRecord(TypedDict):
    lim: List[float]
    labels: List[str]


class RecordingTypst:
    def __init__(self) -> None:
        self.calls: List[TypstCall] = []

    def compile(
        self,
        source: Path,
        output: Path,
        root: Optional[Path] = None,
        font_paths: Optional[List[Path]] = None,
        *,
        ignore_system_fonts: bool = False,
        sys_inputs: Optional[Dict[str, str]] = None,
        package_path: Optional[Path] = None,
    ) -> None:
        self.calls.append(
            {
                "source": source,
                "output": output,
                "root": root,
                "font_paths": [] if font_paths is None else font_paths,
                "ignore_system_fonts": ignore_system_fonts,
                "inputs": {} if sys_inputs is None else sys_inputs,
                "package_path": package_path,
            }
        )


class Draw(Analytic[int, Data]):
    def __init__(self, size: int) -> None:
        self._size = size

    def compute(self, value: int, /) -> Data:
        return {
            cohort: [float(value + index + step % 7) for step in range(self._size)]
            for index, cohort in enumerate(COHORTS)
        }

    def parameters(self) -> Mapping[str, Detail]:
        return {"patients": self._size}


class Ages(Analytic[Sequence[float], Histogram]):
    def __init__(self, bins: int) -> None:
        self._bins = bins

    def compute(self, value: Sequence[float], /) -> Histogram:
        return Histogram(
            [0.0, 10.0, 20.0],
            [sum(1 for one in value if one < 10), sum(1 for one in value if one >= 10)],
            axis=Axis("age"),
        )

    def parameters(self) -> Mapping[str, Detail]:
        return {"bins": self._bins}


class Spread(Analytic[Sequence[float], Histogram]):
    def compute(self, value: Sequence[float], /) -> Histogram:
        return Distribution(value).histogram("age")


class Mean(Analytic[Sequence[float], Measurement]):
    def compute(self, value: Sequence[float], /) -> Measurement:
        mean = sum(value) / len(value)

        return Measurement(mean, mean - 1, mean + 1, confidence=0.95)


class Limit(Analytic[Measurement, Assessment]):
    def compute(self, value: Measurement, /) -> Assessment:
        return Assessment(value.value, "at most 9", passed=value.value <= 9)


class Codes(Analytic[Sequence[float], Counts]):
    def compute(self, value: Sequence[float], /) -> Counts:
        return Counts({f"code {index}": 8 - index for index in range(8)})


class Estimates(Analytic[Sequence[float], Intervals]):
    def compute(self, value: Sequence[float], /) -> Intervals:
        return Intervals(
            {
                f"analysis {index}": Measurement(
                    index, index - 1, index + 1, confidence=0.9 if index == 0 else 0.95
                )
                for index in range(6)
            },
            axis=Axis("ratio"),
            reference=ReferenceValue(1),
        )


class Points(Analytic[Sequence[float], Scatter]):
    def compute(self, value: Sequence[float], /) -> Scatter:
        return Scatter(
            [(one, one + 1) for one in value[:5]],
            x=Axis("real"),
            y=Axis("other"),
            labels={0: "first"},
            reference=ReferenceDiagonal(),
        )


class Line(Analytic[Sequence[float], Curve]):
    def compute(self, value: Sequence[float], /) -> Curve:
        return Curve([(one, one / 2) for one in value[:5]], x=Axis("x"), y=Axis("y"))


class Listing(Analytic[Sequence[float], Table]):
    def compute(self, value: Sequence[float], /) -> Table:
        return Table(
            ["patient", "age"], [[index, one] for index, one in enumerate(value)]
        )


class Broken(Analytic[object, Table]):
    def compute(self, value: object, /) -> Table:
        msg = "the registry could not be read"
        raise RuntimeError(msg)


class BrokenFor(Analytic[Sequence[float], Histogram]):
    def compute(self, value: Sequence[float], /) -> Histogram:
        if value[0] > 5:
            msg = "no bins"
            raise ValueError(msg)

        return Histogram([0.0, 1.0], [1], axis=Axis("value"))


class Explained(Analytic[int, int]):
    def compute(self, value: int, /) -> int:
        return value

    def parameters(self) -> Mapping[str, Detail]:
        return {
            "query": "Count\n└─ AllNodes",
            "limit": 3,
            "queries": ["Count", "Mean\n└─ AllNodes"],
        }


class ByDecade(Analytic[Data, Mapping[str, Data]]):
    def compute(self, value: Data, /) -> Mapping[str, Data]:
        return {"40s": value, "50s": value}


class Where(Analytic[Tuple[Reference, Mapping[str, Mapping[str, Measurement]]], Table]):
    def compute(
        self, value: Tuple[Reference, Mapping[str, Mapping[str, Measurement]]], /
    ) -> Table:
        where, means = value

        return Table(["decade"], [[where.at(decade)] for decade in means])


class Cohorts(Analytic[Data, Table]):
    def compute(self, value: Data, /) -> Table:
        return Table(["cohort"], [[cohort] for cohort in value])


class Places(Analytic[Tuple[Reference, Reference, Reference], Table]):
    def compute(self, value: Tuple[Reference, Reference, Reference], /) -> Table:
        return Table(["where"], [[where] for where in value])


class Lead(Analytic[Reference, Text]):
    def compute(self, value: Reference, /) -> Text:
        return Text(
            [
                "Lorem ipsum.",
                ["Dolor ", value.at("40s"), " and ", value.at("50s", "sit"), "."],
            ]
        )


def create_evaluation() -> Evaluation[int]:
    seed = Inputs[int]()
    data = seed.then(Draw(20))
    means = data.each(Mean())
    broken = data.then(Broken())
    by_decade = data.then(ByDecade())
    decade_means = by_decade.each(lambda decade: decade.each(Mean()))

    overview: Section[Shown] = Section(
        "Overview",
        [
            Result("Mean", means, description="Lorem ipsum."),
            Result("Limit", means.each(Limit())),
            Result("Ages", data.each(Ages(12))),
            Result("Panels", data.each(Ages(12)), arrangement=Arrangement.Panels),
            Result("Spread", data.each(Spread())),
            Result("Shared", data.then(SharedHistograms("age"))),
            Result(
                "Overall",
                constant(Measurement(5.0, 4.0, 6.0, confidence=0.95)),
            ),
            Result("Codes", data.each(Codes()), rows=3),
            Result("Estimates", data.each(Estimates()), rows=2),
            Result("Points", data.each(Points()), arrangement=Arrangement.Overlay),
            Result("Curves", data.each(Line())),
            Result(
                "Matrix",
                constant(Matrix(["a", "b"], ["c", "d"], [[1.0, 0.5], [0.5, 1.0]])),
            ),
            Result("Plot", constant(create_plot())),
            Result("Listing", data.each(Listing()), rows=2),
            Result(
                "One listing",
                data.then(Function(lambda cohorts: Table(["a"], [[1], [2], [3]]))),
                rows=1,
            ),
            Result("Count", data.then(Function(len, "cohorts"))),
        ],
        description="Every kind.",
    )
    failing: Section[Shown] = Section(
        "Failures",
        [
            Result("By cohort", data.each(BrokenFor())),
            Result("Registry", broken),
            Result("Tolerated", broken.or_failure()),
        ],
    )
    decade = Key[str]()
    decades = Section.by_key(
        "Decades",
        decade,
        [
            Result("Mean", decade_means[decade]),
            Section(
                "Detail",
                [
                    Result(
                        "Ages",
                        by_decade.each(lambda cohorts: cohorts.each(Ages(8)))[decade],
                    )
                ],
            ),
        ],
        titles=constant({"40s": "Forty to fifty"}),
        layout=Layout.Appendix,
    )
    hidden: Section[Shown] = Section(
        "Raw", [Result("Listing", data.each(Listing()))], layout=Layout.Hidden
    )
    summary: Section[Shown] = Section(
        "Summary",
        [
            Result("Answer", constant(Text(["Lorem ipsum.", "Dolor sit."]))),
            Result("Decades", combine(reference(decades), decade_means).then(Where())),
            Result(
                "Not computed", failures(overview, failing).then(Function(len, "count"))
            ),
        ],
        description="In short.",
        layout=Layout.Inline,
    )

    return Evaluation(
        "Sample",
        seed,
        [
            summary,
            overview,
            failing,
            decades,
            hidden,
            Result("Closing", constant("sit")),
        ],
        "Lorem ipsum.",
        kind="Sample report",
        parameters={"Seed": 5},
        keys=COHORTS,
    )


def create_referring_report() -> Report:
    seed = Inputs[int]()
    data = seed.then(Draw(20))
    by_decade = data.then(ByDecade())

    numbers = Result("Numbers", data.then(Cohorts()), "The numbers", rows=2)
    ages = Result(
        "Ages", data.each(Ages(12)), "Ages", ["They are in ", reference(numbers), "."]
    )
    untitled = Result("Untitled", data.then(Cohorts()), rows=2)
    lines = Result("Lines", data.then(Function(len, "cohorts")))
    ages_section: Section[Shown] = Section(
        "Ages",
        [
            ages,
            numbers,
            untitled,
            Result("Words", constant(Text(["Lorem."])), "In short"),
            Result("Registry", data.then(Broken())),
            lines,
        ],
        description=[
            "See ",
            reference(numbers, "the numbers"),
            ", ",
            reference(untitled),
            " and ",
            reference(lines),
            ".",
        ],
    )
    decade = Key[str]()
    decades = Section.by_key(
        "Decades",
        decade,
        [Result("Mean", by_decade.each(lambda cohorts: cohorts.each(Mean()))[decade])],
        layout=Layout.Appendix,
    )
    summary: Section[Shown] = Section(
        "Summary",
        [
            Result("Lead", reference(decades).then(Lead())),
            Result(
                "Places",
                combine(
                    reference(numbers), reference(numbers, "amet"), reference(untitled)
                ).then(Places()),
            ),
            Result("Not computed", failures(ages_section).then(FailedAnalytics())),
        ],
        layout=Layout.Inline,
    )

    return Evaluation("Lorem", seed, [summary, ages_section, decades]).report(1)


def create_explained_report() -> Report:
    seed = Inputs[int]()
    shown: Section[Shown] = Section(
        "Ipsum",
        [
            Result("Dolor", seed.then(Explained())),
            Result("Amet", seed.then(Function(float, "number"))),
        ],
    )
    hidden: Section[Shown] = Section(
        "Raw", [Result("Sit", seed.then(Explained()))], layout=Layout.Hidden
    )

    return Evaluation("Lorem", seed, [shown, hidden]).report(1)


def create_company() -> Company:
    return {
        "name": "lorem",
        "street": "ipsum 1",
        "city": "dolor",
        "web": "sit.example",
        "mail": "amet@sit.example",
    }


def create_call(document: Document) -> TypstCall:
    recording = RecordingTypst()

    with patch("medrecords.evaluation.document.document.typst", recording):
        document.to_pdf("report.pdf")

    return recording.calls[0]


def create_query(document: Document, selector: str) -> List[Json]:
    found = json.loads(
        typst.query(
            str(
                files("medrecords.evaluation.document")
                .joinpath("template")
                .joinpath("report.typ")
            ),
            selector,
            sys_inputs=create_call(document)["inputs"],
            package_path=_PACKAGES,
        )
    )

    assert isinstance(found, list)

    return found


def create_records(
    report: Report,
    *,
    cover: bool = True,
    failure_details: bool = True,
) -> Dict[Tuple[str, ...], Dict[str, Json]]:
    document = Document(report, cover=cover, failure_details=failure_details)
    records: Dict[Tuple[str, ...], Dict[str, Json]] = {}

    for rendering in create_query(document, "<rendering>"):
        assert isinstance(rendering, dict)

        record = rendering["value"]

        assert isinstance(record, dict)
        assert isinstance(record["path"], list)

        records[tuple(str(name) for name in record["path"])] = record

    return records


def create_parameter_records(document: Document) -> List[Dict[str, Json]]:
    records: List[Dict[str, Json]] = []

    for rendering in create_query(document, "<rendering>"):
        assert isinstance(rendering, dict)

        record = rendering["value"]

        assert isinstance(record, dict)

        if record["picture"] == "parameters":
            records.append(record)

    return records


def create_text(content: Json) -> str:
    assert isinstance(content, dict)

    text = content.get("text")
    children = content.get("children")

    if isinstance(text, str):
        return text

    if isinstance(children, list):
        return "".join(create_text(child) for child in children)

    if content.get("func") == "space":
        return " "

    return create_text(content["body"])


def create_headings(document: Document) -> List[Tuple[Json, str, Json, Json]]:
    headings: List[Tuple[Json, str, Json, Json]] = []

    for heading in create_query(document, "heading"):
        assert isinstance(heading, dict)

        headings.append(
            (
                heading["level"],
                create_text(heading["body"]),
                heading["outlined"],
                heading["numbering"],
            )
        )

    return headings


def create_failure_lines(document: Document) -> List[Tuple[str, Json]]:
    lines: List[Tuple[str, Json]] = []

    for marker in create_query(document, "<failure-lines>"):
        assert isinstance(marker, dict)

        recorded = marker["value"]

        assert isinstance(recorded, list)

        for line in recorded:
            assert isinstance(line, dict)

            lead = line["lead"]
            lines.append(
                (
                    lead if isinstance(lead, str) else create_text(lead),
                    line["exception"],
                )
            )

    return lines


def create_figures(document: Document) -> List[Tuple[Json, str, Json]]:
    figures: List[Tuple[Json, str, Json]] = []

    for figure in create_query(document, "figure"):
        assert isinstance(figure, dict)

        figures.append(
            (figure["kind"], create_text(figure["caption"]), figure["label"])
        )

    return figures


def create_targets(document: Document) -> List[Json]:
    targets: List[Json] = []

    for found in create_query(document, "ref"):
        assert isinstance(found, dict)

        targets.append(found["target"])

    return targets


def create_destinations(document: Document) -> List[str]:
    destinations: List[str] = []

    for link in create_query(document, "link"):
        assert isinstance(link, dict)

        destination = link["dest"]

        assert isinstance(destination, str)

        destinations.append(destination)

    return destinations


def create_links(document: Document) -> List[Tuple[str, str]]:
    links: List[Tuple[str, str]] = []

    for link in create_query(document, "link"):
        assert isinstance(link, dict)

        destination = link["dest"]

        assert isinstance(destination, str)

        if destination.startswith("label("):
            links.append((destination, create_text(link["body"])))

    return links


def create_axes(record: Dict[str, Json]) -> Dict[str, AxisRecord]:
    axes = record["axes"]

    assert isinstance(axes, dict)

    found: Dict[str, AxisRecord] = {}

    for side, axis in axes.items():
        assert isinstance(axis, dict)

        lim = axis["lim"]
        labels = axis["labels"]

        assert isinstance(lim, list)
        assert isinstance(labels, list)

        found[side] = {
            "lim": [limit for limit in lim if isinstance(limit, (int, float))],
            "labels": [label for label in labels if isinstance(label, str)],
        }

    return found


def create_table_columns(report: Report) -> List[List[Union[float, str]]]:
    tables: List[List[Union[float, str]]] = []

    for table in create_query(Document(report), "table"):
        assert isinstance(table, dict)

        columns = table["columns"]

        assert isinstance(columns, list)

        tables.append(
            [
                float(column.removeprefix("0% + ").removesuffix("pt"))
                if column.endswith("pt")
                else column
                for column in columns
                if isinstance(column, str)
            ]
        )

    return tables


def create_fixed_width(columns: List[Union[float, str]]) -> float:
    return sum(column for column in columns if isinstance(column, float))


def create_length(content: Json) -> int:
    assert isinstance(content, list)

    return len(content)


def create_levels(printed: Json) -> List[str]:
    assert isinstance(printed, list)

    levels: List[str] = []

    for row in printed:
        assert isinstance(row, list)
        assert isinstance(row[0], dict)

        interval = row[0]["interval"]

        assert isinstance(interval, str)

        levels.append(interval.partition(" CI ")[0])

    return levels


def create_entry(
    entries: Sequence[Dict[str, object]], *names: object
) -> Dict[str, object]:
    found = next(entry for entry in entries if entry["name"] == names[0])
    inside = found.get("entries")

    if len(names) == 1 or not isinstance(inside, list):
        return found

    return create_entry(inside, *names[1:])


def create_result(
    name: str, value: ReportValue, *, section: Sequence[Value] = ()
) -> ResultEntry:
    return ResultEntry(
        ResultRecord((*section, name), name.capitalize(), None, [], value)
    )


def create_keyed(
    name: str,
    *values: ReportValue,
    arrangement: Optional[Arrangement] = None,
    rows: Optional[int] = None,
) -> ResultEntry:
    return ResultEntry(
        ResultRecord(
            (name,),
            name.capitalize(),
            None,
            [],
            KeyedResults(
                list(
                    starmap(
                        KeyedResult,
                        zip(("real", "synthetic", 2024), values, strict=False),
                    )
                )
            ),
            arrangement=arrangement,
            rows=rows,
        )
    )


def create_keyed_by(
    name: str, results: Sequence[KeyedResult], arrangement: Optional[Arrangement] = None
) -> ResultEntry:
    return ResultEntry(
        ResultRecord(
            (name,),
            name.capitalize(),
            None,
            [],
            KeyedResults(results),
            arrangement=arrangement,
        )
    )


def create_plain_report(*entries: Entry, keys: Sequence[Value] = ()) -> Report:
    return Report(
        "lorem",
        None,
        entries,
        create_result_records(entries),
        [],
        datetime(2026, 9, 2, tzinfo=timezone.utc),
        timedelta(seconds=1),
        version="0.4.0",
        keys=keys,
    )


def create_scatter() -> Scatter:
    return Scatter(
        [(0.001 * 2**index, 0.0012 * 2**index) for index in range(10)]
        + [(0.0, 0.5), (0.004, 0.0)],
        x=Axis("lorem", scale=Scale.Logarithmic),
        y=Axis("ipsum", scale=Scale.Logarithmic),
        reference=ReferenceDiagonal(label="sit"),
        labels={
            9: "dolor",
            8: "sit amet",
            7: "consectetur",
            0: "adipiscing",
            10: "elit",
        },
    )


def create_curve(slope: float, scale: Scale = Scale.Linear) -> Curve:
    return Curve(
        [(0.1 * step, 0.1 * step * slope) for step in range(1, 11)],
        x=Axis("lorem", scale=scale),
        y=Axis("ipsum"),
        reference=ReferenceDiagonal(),
    )


def create_intervals(
    start: int,
    rows: int = 3,
    scale: Scale = Scale.Logarithmic,
    unit: Optional[Unit] = None,
) -> Intervals:
    return Intervals(
        {
            f"C{row:02d}": Measurement(
                0.25 * (row + 1), 0.125 * (row + 1), 0.5 * (row + 1), unit=unit
            )
            for row in range(start, start + rows)
        },
        axis=Axis("lorem", scale=scale, unit=unit),
        reference=ReferenceValue(1, label="sit"),
    )


def create_codes(start: int, total: int) -> Counts:
    return Counts(
        {f"C{code:02d}": 100 - code for code in range(start, start + 20)}, total
    )


class TestDocument(unittest.TestCase):
    def test_init(self) -> None:
        call = create_call(Document(create_report()))

        assert call["source"].name == "report.typ"
        assert call["output"] == Path("report.pdf")
        assert call["inputs"]["logo"].startswith("<svg")
        assert call["root"] is None
        assert [path.name for path in call["font_paths"]] == ["template"]
        assert call["ignore_system_fonts"] is True
        assert call["package_path"] == _PACKAGES
        assert json.loads(call["inputs"]["report"])["name"] == "lorem"
        assert json.loads(call["inputs"]["options"]) == {
            "cover": True,
            "contents": True,
            "section_breaks": True,
            "failure_details": True,
            "run_details": False,
            "company": _DEFAULT_COMPANY,
        }

    def test_options(self) -> None:
        company = create_company()
        call = create_call(
            Document(
                create_report(),
                template="amet/template.typ",
                logo=None,
                company=company,
                cover=False,
                contents=False,
                section_breaks=False,
                failure_details=False,
                run_details=True,
            )
        )
        company["name"] = "sit"

        assert call["source"] == Path("amet/template.typ")
        assert call["root"] == Path("amet")
        assert call["ignore_system_fonts"] is False
        assert call["inputs"]["logo"] == ""
        assert json.loads(call["inputs"]["options"]) == {
            "cover": False,
            "contents": False,
            "section_breaks": False,
            "failure_details": False,
            "run_details": True,
            "company": create_company(),
        }

    def test_repr(self) -> None:
        assert repr(Document(create_report())) == "Document('lorem')"

    def test_printed_report(self) -> None:
        report = create_evaluation().report(5)
        printed = _printed_report(report)
        entries = printed["entries"]

        assert isinstance(entries, list)
        assert printed["medrecords"] == report.version
        assert printed["kind"] == "Sample report"
        assert [entry["name"] for entry in entries] == [
            "Summary",
            "Overview",
            "Failures",
            "Decades",
            "Closing",
        ]
        assert create_entry(entries, "Overview", "One listing")["rows"] == 1
        assert create_entry(entries, "Overview", "One listing")["result"] == {
            "kind": "table",
            "headings": ["a"],
            "rows": [[1], [2], [3]],
            "units": [None],
        }

        listing = create_entry(entries, "Overview", "Listing")["result"]
        spread = create_entry(entries, "Overview", "Spread")["result"]
        registry = create_entry(entries, "Failures", "Registry")["result"]
        tolerated = create_entry(entries, "Failures", "Tolerated")["result"]
        by_cohort = create_entry(entries, "Failures", "By cohort")["result"]

        assert isinstance(listing, dict)
        assert isinstance(spread, dict)
        assert isinstance(registry, dict)
        assert isinstance(tolerated, dict)
        assert isinstance(by_cohort, dict)
        assert [len(keyed["result"]["rows"]) for keyed in listing["results"]] == [
            20,
            20,
            20,
        ]
        assert spread["results"][0]["result"]["axis"] == {
            "label": "age",
            "scale": "linear",
            "unit": None,
        }
        assert registry["kind"] == "failure"
        assert registry["cause"] == "tests.evaluation.document.test_document.Broken"
        assert registry["message"] == "the registry could not be read"
        assert tolerated["kind"] == "failure"
        assert tolerated["cause"] is None
        assert [keyed["result"].get("cause") for keyed in by_cohort["results"]] == [
            None,
            "tests.evaluation.document.test_document.BrokenFor",
            "tests.evaluation.document.test_document.BrokenFor",
        ]

    def test_to_pdf(self) -> None:
        empty = Report(
            "lorem",
            None,
            [],
            [],
            [],
            datetime(2026, 9, 2, tzinfo=timezone.utc),
            timedelta(seconds=1),
            version="0.4.0",
        )

        with tempfile.TemporaryDirectory() as directory:
            full = Path(directory) / "full.pdf"
            nothing = Path(directory) / "empty.pdf"

            Document(create_evaluation().report(5)).to_pdf(full)
            Document(empty, cover=False, contents=False).to_pdf(nothing)

            assert full.exists()
            assert nothing.exists()

    def test_custom_template(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            template = Path(directory) / "template.typ"
            template.write_text(
                "#let report = json(bytes(sys.inputs.report))\n= #report.name\n",
                encoding="utf-8",
            )
            path = Path(directory) / "report.pdf"

            Document(create_report(), template=template).to_pdf(path)

            assert path.exists()

    def test_invalid_to_pdf(self) -> None:
        report = create_plain_report(
            keys=["lorem", "ipsum", "dolor", "sit", "amet", "elit", "sed"]
        )

        with (
            tempfile.TemporaryDirectory() as directory,
            pytest.raises(
                typst.TypstError,
                match="the report declares 7 keys, but the template has colours for "
                "only 6",
            ),
        ):
            Document(report).to_pdf(Path(directory) / "report.pdf")

    def test_headings(self) -> None:
        report = create_evaluation().report(5)

        assert create_headings(Document(report, run_details=True)) == [
            (1, "Contents", False, None),
            (1, "Overview", True, "1.1"),
            (1, "Failures", True, "1.1"),
            (1, "Appendix", True, None),
            (2, "Decades", True, None),
            (3, "Forty to fifty", False, None),
            (4, "Detail", False, None),
            (3, "50s", False, None),
            (4, "Detail", False, None),
            (1, "Run details", True, None),
            (2, "Parameters", False, None),
        ]
        assert [
            heading[1] for heading in create_headings(Document(report, contents=False))
        ] == [
            "Overview",
            "Failures",
            "Appendix",
            "Decades",
            "Forty to fifty",
            "Detail",
            "50s",
            "Detail",
        ]
        assert create_headings(Document(report, cover=False)) == create_headings(
            Document(report)
        )
        assert (
            create_headings(Document(create_plain_report(create_result("count", 1))))
            == []
        )

    def test_appendix_breadcrumb(self) -> None:
        report = create_plain_report(
            SectionEntry(
                "layouts",
                "Layouts",
                None,
                [
                    SectionEntry(
                        "concepts",
                        "Concepts",
                        None,
                        [create_result("count", 1, section=("layouts", "concepts"))],
                        layout=Layout.Appendix,
                    )
                ],
            )
        )

        assert create_headings(Document(report)) == [
            (1, "Contents", False, None),
            (1, "Layouts", True, "1.1"),
            (1, "Appendix", True, None),
            (2, "Layouts / Concepts", True, None),
        ]

    def test_failed_keys_of_table(self) -> None:
        failure = Failure("builtins.ValueError", "sit", "")
        alone = create_plain_report(create_keyed("broken", 3, failure))
        together = create_plain_report(
            create_keyed("counts", 3, 2), create_keyed("broken", 3, failure)
        )

        assert create_failure_lines(Document(alone)) == [
            ("synthetic", "builtins.ValueError: sit")
        ]
        assert create_failure_lines(Document(together)) == [
            ("Broken, synthetic", "builtins.ValueError: sit")
        ]
        assert create_failure_lines(Document(alone, failure_details=False)) == [
            ("synthetic", None)
        ]

    def test_nested_appendix(self) -> None:
        report = create_plain_report(
            SectionEntry(
                "layouts",
                "Layouts",
                None,
                [
                    SectionEntry(
                        "concepts",
                        "Concepts",
                        None,
                        [
                            create_result("count", 1, section=("layouts", "concepts")),
                            SectionEntry(
                                "codes",
                                "Codes",
                                None,
                                [
                                    create_result(
                                        "count",
                                        2,
                                        section=("layouts", "concepts", "codes"),
                                    )
                                ],
                                layout=Layout.Appendix,
                            ),
                        ],
                        layout=Layout.Appendix,
                    )
                ],
            )
        )
        document = Document(report)
        codes = 'label("entry(\\"layouts\\", \\"concepts\\", \\"codes\\")")'

        assert create_headings(document) == [
            (1, "Contents", False, None),
            (1, "Layouts", True, "1.1"),
            (1, "Appendix", True, None),
            (2, "Layouts / Concepts", True, None),
            (2, "Layouts / Concepts / Codes", True, None),
        ]
        assert [
            body for destination, body in create_links(document) if destination == codes
        ] == ["in the appendix from p. 3"]

    def test_cover(self) -> None:
        report = create_evaluation().report(5)
        plain = create_plain_report(create_result("count", 1))

        assert create_records(report)[()] == {
            "path": [],
            "kind": None,
            "picture": "cover",
            "printed": ["Sample report", f"medrecords {report.version}"],
        }
        assert create_records(report, cover=False)[()]["picture"] == "block"
        assert create_records(plain)[()]["printed"] == [
            "Evaluation report",
            "medrecords 0.4.0",
        ]

    def test_company(self) -> None:
        report = create_plain_report(create_result("count", 1))
        destinations = create_destinations(Document(report))
        anonymous = create_destinations(Document(report, company=None))

        assert "mailto:info@medmodels.de" in destinations
        assert "https://medmodels.de" in destinations
        assert not any(destination.startswith("mailto:") for destination in anonymous)
        assert not any(destination.startswith("https:") for destination in anonymous)

    def test_run_details_parameters(self) -> None:
        report = create_explained_report()
        sample = create_evaluation().report(5)
        names = ["query", "limit", "queries"]

        assert create_parameter_records(Document(report, run_details=True)) == [
            {
                "path": [],
                "kind": None,
                "picture": "parameters",
                "analytic": "tests.evaluation.document.test_document.Explained",
                "names": names,
            },
            {
                "path": [],
                "kind": None,
                "picture": "parameters",
                "analytic": "tests.evaluation.document.test_document.Explained",
                "names": names,
            },
        ]
        assert create_parameter_records(Document(report)) == []
        assert [
            (record["analytic"], record["names"])
            for record in create_parameter_records(Document(sample, run_details=True))
        ] == [
            ("tests.evaluation.document.test_document.Draw", ["patients"]),
            ("tests.evaluation.document.test_document.Ages", ["bins"]),
            ("tests.evaluation.document.test_document.Ages", ["bins"]),
            ("tests.evaluation.document.test_document.Ages", ["bins"]),
        ]

    def test_not_computed(self) -> None:
        report = create_evaluation().report(5)
        detailed = create_records(report)
        brief = create_records(report, failure_details=False)
        message = "builtins.RuntimeError: the registry could not be read"

        assert detailed["Failures", "Registry"]["printed"] is None
        assert (
            detailed["Failures", "Registry"]["exception"]
            == f"tests.evaluation.document.test_document.Broken failed. {message}"
        )
        assert detailed["Failures", "Tolerated"]["exception"] == message
        assert brief["Failures", "Registry"]["exception"] is None
        assert brief["Failures", "Tolerated"]["exception"] is None

    def test_references(self) -> None:
        links = create_links(Document(create_evaluation().report(5)))

        assert ('label("entry(\\"Decades\\", \\"40s\\")")', "Forty to fifty") in links
        assert ('label("entry(\\"Decades\\", \\"50s\\")")', "50s") in links
        assert [
            body
            for destination, body in links
            if destination == 'label("entry(\\"Decades\\",)")'
        ] == ["in the appendix from p. 11"]

    def test_numbers_titled_tables_and_figures(self) -> None:
        document = Document(create_referring_report())

        assert create_figures(document) == [
            ("image", "Ages", 'label("entry(\\"Ages\\", \\"Ages\\")")'),
            ("table", "The numbers", 'label("entry(\\"Ages\\", \\"Numbers\\")")'),
        ]

    def test_numbers_results_by_how_they_are_set(self) -> None:
        report = create_plain_report(
            create_keyed(
                "checks",
                Assessment(3, "at least 3", passed=True),
                Assessment(2, "at least 3", passed=False),
            ),
            create_keyed("tables", Table(["a"], [[1]]), Table(["a"], [[2]])),
            create_result("table", Table(["a"], [[1]])),
            create_result("scatter", create_scatter()),
            create_keyed("curves", create_curve(1), create_curve(2)),
            create_result("plot", create_plot()),
            create_result("text", Text(["Lorem."])),
            create_keyed("texts", Text(["Lorem."]), Text(["Ipsum."])),
        )

        assert create_figures(Document(report)) == [
            ("table", "Checks", 'label("entry(\\"checks\\",)")'),
            ("table", "Tables", 'label("entry(\\"tables\\",)")'),
            ("table", "Table", 'label("entry(\\"table\\",)")'),
            ("image", "Scatter", 'label("entry(\\"scatter\\",)")'),
            ("image", "Curves", 'label("entry(\\"curves\\",)")'),
            ("image", "Plot", 'label("entry(\\"plot\\",)")'),
        ]

    def test_sets_untitled_results_without_a_caption(self) -> None:
        document = Document(create_referring_report())
        untitled = create_query(document, 'label("entry(\\"Ages\\", \\"Untitled\\")")')

        assert [found["func"] for found in untitled if isinstance(found, dict)] == [
            "metadata"
        ]

    def test_references_in_text(self) -> None:
        document = Document(create_referring_report())
        links = create_links(document)

        assert create_targets(document) == [
            'label("entry(\\"Ages\\", \\"Numbers\\")")',
            'label("entry(\\"Ages\\", \\"Numbers\\")")',
        ]
        assert ('label("entry(\\"Decades\\", \\"40s\\")")', "40s") in links
        assert ('label("entry(\\"Decades\\", \\"50s\\")")', "sit") in links
        assert ('label("entry(\\"Ages\\", \\"Numbers\\")")', "amet") in links
        assert ('label("entry(\\"Ages\\", \\"Numbers\\")")', "the numbers") in links
        assert ('label("entry(\\"Ages\\", \\"Untitled\\")")', "Untitled") in links
        assert ('label("entry(\\"Ages\\", \\"Lines\\")")', "Lines") in links
        assert ('label("entry(\\"Ages\\", \\"Registry\\")")', "Registry") in links

    def test_rendered(self) -> None:
        records = create_records(create_evaluation().report(5))

        assert records["Summary", "Answer"]["picture"] == "text"
        assert records["Summary", "Decades"]["kind"] == "table"
        assert records["Overview", "Ages"]["picture"] == "overlay"
        assert records["Overview", "Panels"]["picture"] == "panels"
        assert records["Overview", "Spread"]["picture"] == "apart"
        assert records["Overview", "Shared"]["picture"] == "overlay"
        assert records["Overview", "Points"]["picture"] == "overlay"
        assert records["Overview", "Points"]["kind"] == "scatter"
        assert records["Overview", "Curves"]["kind"] == "curve"
        assert records["Overview", "Matrix"]["kind"] == "matrix"
        assert records["Overview", "Plot"]["kind"] == "plot"
        assert create_length(records["Overview", "Codes"]["printed"]) == 4
        assert create_length(records["Overview", "Estimates"]["printed"]) == 2
        assert create_length(records["Overview", "Listing"]["printed"]) == 6
        assert create_length(records["Overview", "One listing"]["printed"]) == 1
        assert records["Overview", "Overall"]["printed"] == [
            "5.000",
            "95% CI 4.000 to 6.000",
        ]
        assert records["Overview", "Mean"]["printed"] == [
            ["7.850", "6.850 to 8.850"],
            ["8.850", "7.850 to 9.850"],
            ["9.850", "8.850 to 10.850"],
        ]
        assert create_levels(records["Overview", "Estimates"]["printed"]) == [
            "90%",
            "95%",
        ]
        assert records["Decades", "40s", "Detail", "Ages"]["picture"] == "overlay"
        assert ("Decades", "50s", "Mean") in records
        assert not any(path[:1] == ("Raw",) for path in records)
        assert records["Overview", "Ages"]["series"] == [
            ["real", BLUE],
            ["synthetic", NAVY],
            ["control", CYAN],
        ]

    def test_prints_results_by_key_without_keys(self) -> None:
        seed = Inputs[int]()
        part = Key[str]()
        empty: Step[Mapping[str, int]] = constant({})
        report = Evaluation(
            "Lorem",
            seed,
            [Section.by_key("Parts", part, [Result("Count", empty[part], "Count")])],
        ).report(1)
        records = create_records(report, cover=False)

        assert records["Parts", "Count"]["picture"] == "none"
        assert create_headings(Document(report, cover=False)) == [
            (1, "Contents", False, None),
            (1, "Parts", True, "1.1"),
        ]

    def test_rendered_entries(self) -> None:
        report = create_plain_report(
            ResultEntry(ResultRecord(("first",), "first", None, [], 1)),
            SectionEntry("section", "Section", None, []),
            ResultEntry(ResultRecord(("after",), "after", None, [], Table([], []))),
            SectionEntry(
                "inline",
                "Inline",
                None,
                [
                    ResultEntry(
                        ResultRecord(
                            ("inline", "inside"), "inside", None, [], KeyedResults([])
                        )
                    )
                ],
                layout=Layout.Inline,
            ),
        )
        records = create_records(report, cover=False)

        assert [path for path in records if path] == [
            ("first",),
            ("section",),
            ("after",),
            ("inline", "inside"),
        ]
        assert records["inline", "inside"]["picture"] == "none"

    def test_arrangement(self) -> None:
        def create_picture(count: int, arrangement: Optional[Arrangement]) -> Json:
            results = [
                KeyedResult(index, create_curve(1.0 + index)) for index in range(count)
            ]
            report = create_plain_report(
                create_keyed_by("curves", results, arrangement)
            )

            return create_records(report)["curves",]["picture"]

        assert create_picture(2, None) == "overlay"
        assert create_picture(3, None) == "overlay"
        assert create_picture(4, None) == "panels"
        assert create_picture(2, Arrangement.Panels) == "panels"
        assert create_picture(4, Arrangement.Overlay) == "overlay"

    def test_arranges_pictures(self) -> None:
        report = create_plain_report(
            create_result(
                "histogram",
                Histogram.from_values(
                    [5.0, 12.0, 33.0, 34.0, 45.0, 51.0], EDGES, axis=Axis("lorem")
                ),
            ),
            create_result(
                "empty_histogram", Histogram(EDGES, [0, 0, 0, 0], axis=Axis("lorem"))
            ),
            create_result(
                "logarithmic",
                Histogram(
                    [0.01, 0.1, 1.0, 10.0, 100.0],
                    [1, 5, 3, 1],
                    below_count=1,
                    above_count=1,
                    axis=Axis("tempor", scale=Scale.Logarithmic),
                    count_label="incididunt",
                ),
            ),
            create_result("scatter", create_scatter()),
            create_result("curve", create_curve(1.5, Scale.Logarithmic)),
            create_result("empty_curve", Curve([], x=Axis("lorem"), y=Axis("ipsum"))),
            create_result("intervals", create_intervals(0)),
            create_result("empty_intervals", Intervals({}, axis=Axis("lorem"))),
            create_keyed(
                "panel_counts",
                Counts({"F": 3, None: 1}),
                Counts({"F": 2}),
                arrangement=Arrangement.Panels,
            ),
            create_keyed("curves", create_curve(1.5), create_curve(0.5)),
            create_keyed(
                "differing_curves",
                create_curve(1.5),
                create_curve(0.5, Scale.Logarithmic),
            ),
            create_keyed(
                "listed_curves",
                create_curve(1.5),
                Curve(
                    [], x=Axis("lorem"), y=Axis("ipsum"), reference=ReferenceDiagonal()
                ),
            ),
            create_keyed(
                "no_curves",
                Curve([], x=Axis("lorem"), y=Axis("ipsum")),
                Curve([], x=Axis("lorem"), y=Axis("ipsum")),
            ),
            create_keyed(
                "intervals_by_key",
                create_intervals(0),
                create_intervals(1),
                Intervals(
                    {},
                    axis=Axis("lorem", scale=Scale.Logarithmic),
                    reference=ReferenceValue(1, label="sit"),
                ),
            ),
            create_keyed(
                "differing_intervals",
                create_intervals(0, unit=Unit.Points),
                create_intervals(0),
            ),
            create_keyed(
                "differing_scales",
                create_intervals(0),
                create_intervals(0, scale=Scale.Linear),
            ),
            create_keyed(
                "sexes", Counts({"F": 162, "M": 137, None: 1}), Counts({"M": 140})
            ),
            create_keyed("years", 1, 2, 3),
        )
        records = create_records(report)
        pictures = {path: record["picture"] for path, record in records.items()}

        assert pictures["histogram",] == "overlay"
        assert pictures["empty_histogram",] == "none"
        assert pictures["logarithmic",] == "overlay"
        assert pictures["scatter",] == "overlay"
        assert pictures["curve",] == "overlay"
        assert pictures["empty_curve",] == "none"
        assert pictures["intervals",] == "overlay"
        assert pictures["empty_intervals",] == "none"
        assert pictures["panel_counts",] == "panels"
        assert pictures["curves",] == "overlay"
        assert pictures["differing_curves",] == "apart"
        assert pictures["differing_curves", "real"] == "overlay"
        assert pictures["listed_curves",] == "overlay"
        assert pictures["no_curves",] == "none"
        assert pictures["intervals_by_key",] == "overlay"
        assert pictures["differing_intervals",] == "apart"
        assert pictures["differing_intervals", "real"] == "overlay"
        assert pictures["differing_scales",] == "apart"
        assert pictures["sexes",] == "overlay"
        assert pictures["years",] == "table"

    def test_sets_number_axes(self) -> None:
        report = create_plain_report(
            create_result("scatter", create_scatter()),
            create_result(
                "histogram",
                Histogram(
                    [-40000.0 + 2000.0 * edge for edge in range(21)],
                    [1] * 20,
                    axis=Axis("lorem"),
                ),
            ),
            create_result("whole", Distribution([0, 0, 1, 2, 2, 3]).histogram("lorem")),
            create_result("counts", Counts({"F": 162, "M": 137, None: 1})),
            create_result("curve", create_curve(1.5)),
            create_result(
                "shares", create_intervals(0, scale=Scale.Linear, unit=Unit.Share)
            ),
            create_result(
                "share",
                Intervals(
                    {"dolor": Measurement(1.0, unit=Unit.Share)},
                    axis=Axis("lorem", unit=Unit.Share),
                ),
            ),
            create_result(
                "one", Intervals({"dolor": Measurement(-2.0)}, axis=Axis("lorem"))
            ),
            create_result(
                "negative",
                Intervals(
                    {"dolor": Measurement(-20.0), "sit": Measurement(-0.5)},
                    axis=Axis("lorem", scale=Scale.Logarithmic),
                ),
            ),
            create_result(
                "decade",
                Intervals(
                    {"dolor": Measurement(1.0)},
                    axis=Axis("lorem", scale=Scale.Logarithmic),
                ),
            ),
            create_result(
                "small",
                Intervals(
                    {"dolor": Measurement(0.01)},
                    axis=Axis("lorem", scale=Scale.Logarithmic),
                ),
            ),
            create_result(
                "point",
                Scatter(
                    [(0.1, 1.0)],
                    x=Axis("lorem", scale=Scale.Logarithmic, unit=Unit.Share),
                    y=Axis("ipsum", scale=Scale.Logarithmic),
                ),
            ),
        )
        records = create_records(report)
        axes = {path: create_axes(record) for path, record in records.items() if path}
        decades = ["0", "0.001", "0.01", "0.1", "1"]

        assert axes["scatter",] == {
            "x": {"lim": [0, 1.0], "labels": decades},
            "y": {"lim": [0, 1.0], "labels": decades},
        }
        assert axes["histogram",]["x"]["lim"] == [-40000.0, 0.0]
        assert len(axes["histogram",]["x"]["labels"]) == 9
        assert axes["histogram",]["y"]["labels"][-1] == "5%"
        assert axes["whole",]["x"] == {
            "lim": [-0.5, 3.5],
            "labels": ["0", "1", "2", "3"],
        }
        assert axes["counts",]["x"]["lim"] == [0.0, 0.55]
        assert axes["curve",]["y"]["labels"][-1] == "1.5"
        assert axes["shares",]["x"]["labels"][:2] == ["10%", "20%"]
        assert max(axes["share",]["x"]["lim"]) <= 1
        assert axes["share",]["x"]["labels"][-1] == "100.0%"
        assert axes["one",]["x"]["labels"][0] == f"{MINUS}2.10"
        assert axes["negative",]["x"] == {
            "lim": [-100.0, 1.0],
            "labels": [f"{MINUS}100", f"{MINUS}10", f"{MINUS}1", "0"],
        }
        assert axes["decade",]["x"] == {
            "lim": [0.1, 10.0],
            "labels": ["0.1", "1", "10"],
        }
        assert axes["small",]["x"] == {
            "lim": [0.001, 0.1],
            "labels": ["0.001", "0.01", "0.1"],
        }
        assert axes["point",] == {
            "x": {"lim": [0.01, 1.0], "labels": ["1%", "10%", "100%"]},
            "y": {"lim": [0.1, 10.0], "labels": ["0.1", "1", "10"]},
        }

    def test_shades_matrices_by_magnitude(self) -> None:
        labels = ["lorem", "ipsum"]
        report = create_plain_report(
            create_result(
                "matrix",
                Matrix(
                    labels,
                    labels,
                    [[0.5, None], [0.0004, 1.0]],
                    row_label="sit",
                    column_label="amet",
                    unit=Unit.Share,
                ),
            ),
            create_keyed(
                "keyed",
                Matrix(labels, ["dolor"], [[1.0], [-2.0]]),
                Matrix(labels, ["dolor"], [[0.25], [0.0]]),
            ),
            create_keyed(
                "differing",
                Matrix(labels, ["dolor"], [[1.0], [2.0]]),
                Matrix(["sit"], ["dolor"], [[0.0]]),
            ),
            create_result("empty", Matrix(labels, ["dolor"], [[None], [None]])),
            create_result("negative", Matrix(["sit"], labels, [[-4.0, -1.0]])),
            create_result("zero", Matrix(["sit"], ["dolor"], [[0.0]])),
        )
        records = create_records(report)

        assert records["matrix",]["picture"] == "matrix"
        assert records["keyed",]["picture"] == "matrix"
        assert records["differing",]["picture"] == "apart"
        assert records["differing", "real"]["picture"] == "matrix"
        assert records["empty",]["picture"] == "none"
        assert records["matrix",]["cells"] == [
            [
                [{"printed": "50.00%", "depth": 0.5, "negative": False}, None],
                [
                    {"printed": "0.04%", "depth": 0.0004, "negative": False},
                    {"printed": "100.00%", "depth": 1, "negative": False},
                ],
            ]
        ]
        assert records["keyed",]["cells"] == [
            [
                [{"printed": "1.000", "depth": 0.5, "negative": False}],
                [{"printed": f"{MINUS}2.000", "depth": 1, "negative": True}],
            ],
            [
                [{"printed": "0.250", "depth": 0.125, "negative": False}],
                [{"printed": "0.000", "depth": 0, "negative": False}],
            ],
        ]
        assert records["negative",]["cells"] == [
            [
                [
                    {"printed": f"{MINUS}4", "depth": 1, "negative": True},
                    {"printed": f"{MINUS}1", "depth": 0.25, "negative": True},
                ]
            ]
        ]
        assert records["zero",]["cells"] == [
            [[{"printed": "0", "depth": 0, "negative": False}]]
        ]

    def test_sets_listings_by_content(self) -> None:
        entries: List[Entry] = [
            create_result("integer", 1),
            create_result("measurement", Measurement(0.5, 0.25, 0.75)),
            create_result("null", None),
            ResultEntry(ResultRecord(("described",), "Described", "sit", [], 1)),
            create_result("passed", Assessment(5, "at least 5", passed=True)),
            create_result(
                "limited",
                Assessment(
                    0.004,
                    "at most 0.3 pp",
                    passed=False,
                    unit=Unit.Points,
                    passed_label="within limit",
                    failed_label="over limit",
                ),
            ),
            create_result("unrequired", Assessment(1, "", passed=True)),
            create_result("failure", Failure("builtins.ValueError", "sit", "")),
            create_keyed("counts", 3, 2),
            create_keyed("shares", Measurement(0.5, 0.25, 0.75), 0.0004),
            create_keyed("broken", 3, Failure("builtins.ValueError", "sit", "")),
            create_keyed("years", 1, 2, 3),
            create_keyed(
                "checks",
                Assessment(3, "at least 3", passed=True),
                Assessment(2, "at least 3", passed=False),
            ),
            create_keyed("mixed", 1, Assessment(2, "at least 3", passed=False)),
            create_keyed_by("unnamed", [KeyedResult(None, 3), KeyedResult("real", 2)]),
            create_result("last", 1.5),
        ]
        report = Report(
            "lorem",
            None,
            entries,
            create_result_records(entries),
            [],
            datetime(2026, 9, 2, tzinfo=timezone.utc),
            timedelta(seconds=1),
            version="0.4.0",
        )
        records = create_records(report)

        assert records["integer",]["picture"] == "figures"
        assert records["measurement",]["picture"] == "figures"
        assert records["null",]["picture"] == "figures"
        assert records["described",]["picture"] == "value"
        assert records["passed",]["picture"] == "value"
        assert records["failure",]["picture"] == "value"
        assert records["counts",]["picture"] == "table"
        assert records["shares",]["picture"] == "table"
        assert records["broken",]["picture"] == "table"
        assert records["years",]["picture"] == "table"
        assert records["checks",]["picture"] == "list"
        assert records["mixed",]["picture"] == "list"
        assert records["last",]["picture"] == "figures"
        assert records["measurement",]["printed"] == ["0.500", "0.250 to 0.750"]
        assert records["counts",]["printed"] == [["3"], ["2"]]
        assert records["shares",]["printed"] == [
            ["0.5000", "0.2500 to 0.7500"],
            ["0.0004"],
        ]
        assert records["broken",]["printed"] == [["3"]]
        assert records["unnamed",]["picture"] == "table"
        assert records["unnamed",]["printed"] == [["3"], ["2"]]
        assert records["passed",]["verdict"] == {
            "outcome": "passed",
            "requirement": "required: at least 5",
        }
        assert records["limited",]["verdict"] == {
            "outcome": "over limit",
            "requirement": "at most 0.3 pp",
        }
        assert records["unrequired",]["verdict"] == {
            "outcome": "passed",
            "requirement": None,
        }
        assert records["described",]["verdict"] is None
        assert records["mixed",]["verdicts"] == [
            None,
            {"outcome": "failed", "requirement": "required: at least 3"},
        ]

    def test_colours_series(self) -> None:
        entries = [
            create_keyed("all", Counts({"F": 1}), Counts({"F": 2}), Counts({"F": 3})),
            create_keyed_by(
                "some",
                [
                    KeyedResult(key, Distribution([1.0, 2.0]).histogram("lorem"))
                    for key in ("lorem", 2024, "synthetic")
                ],
            ),
            create_keyed(
                "panels",
                create_curve(1.5),
                create_curve(0.5),
                arrangement=Arrangement.Panels,
            ),
            create_keyed_by(
                "many",
                [
                    KeyedResult(key, create_intervals(0))
                    for key in ("synthetic", "R1", "R2", "R3")
                ],
            ),
            create_result("single", Counts({"F": 1})),
        ]
        declared = create_records(
            create_plain_report(*entries, keys=["real", "synthetic", 2024])
        )
        undeclared = create_records(create_plain_report(*entries))

        assert declared["all",]["series"] == [
            ["real", BLUE],
            ["synthetic", NAVY],
            [2024, CYAN],
        ]
        assert declared["some",]["series"] == [
            ["lorem", BLUE],
            [2024, CYAN],
            ["synthetic", NAVY],
        ]
        assert declared["panels",]["series"] == [["real", BLUE], ["synthetic", NAVY]]
        assert declared["many",]["series"] == [
            ["synthetic", NAVY],
            ["R1", BLUE],
            ["R2", BLUE],
            ["R3", BLUE],
        ]
        assert declared["single",]["series"] == [[None, BLUE]]
        assert undeclared["all",]["series"] == [
            ["real", BLUE],
            ["synthetic", NAVY],
            [2024, CYAN],
        ]
        assert undeclared["some",]["series"] == [
            ["lorem", BLUE],
            [2024, NAVY],
            ["synthetic", CYAN],
        ]
        assert undeclared["panels",]["series"] == [["real", BLUE], ["synthetic", BLUE]]

    def test_fits_axes_to_references(self) -> None:
        points = [(1.0, 40.0), (2.0, 90.0)]
        diagonal = ReferenceDiagonal(label="sit", band=[(0, -10, 10), (50, 40, 60)])
        report = create_plain_report(
            create_result(
                "paired",
                Scatter(
                    points,
                    x=Axis("lorem"),
                    y=Axis("ipsum"),
                    reference=ReferenceDiagonal(),
                ),
            ),
            create_result(
                "unpaired", Scatter(points, x=Axis("lorem"), y=Axis("ipsum"))
            ),
            create_result(
                "mixed",
                Curve(
                    points,
                    x=Axis("lorem", scale=Scale.Logarithmic),
                    y=Axis("ipsum"),
                    reference=ReferenceDiagonal(),
                ),
            ),
            create_result(
                "banded",
                Curve(
                    points,
                    x=Axis("lorem"),
                    y=Axis("ipsum"),
                    band=[(20, 60), (70, 200)],
                ),
            ),
            create_keyed(
                "curves",
                Curve(points, x=Axis("lorem"), y=Axis("ipsum"), reference=diagonal),
                Curve([], x=Axis("lorem"), y=Axis("ipsum"), reference=diagonal),
            ),
            create_result(
                "intervals",
                Intervals(
                    {
                        "dolor": Measurement(1.5, 1.0, 2.0),
                        "amet": Measurement(1.0, lower=0.5),
                        "elit": Measurement(2.0),
                    },
                    axis=Axis("lorem"),
                    reference=ReferenceValue(0, label="sit", band=(-5, 5)),
                ),
            ),
            create_keyed(
                "keyed",
                Intervals(
                    {"dolor": Measurement.from_proportion(1, 4)},
                    axis=Axis("lorem", unit=Unit.Share),
                ),
                Intervals(
                    {
                        "dolor": Measurement(0.5, unit=Unit.Share),
                        "amet": Measurement(0.0004, unit=Unit.Share),
                    },
                    axis=Axis("lorem", unit=Unit.Share),
                ),
            ),
        )
        records = create_records(report)
        axes = {path: create_axes(record) for path, record in records.items() if path}
        quarter = Measurement.from_proportion(1, 4)

        assert quarter.lower is not None
        assert quarter.upper is not None
        assert axes["paired",]["x"]["lim"] == [0.0, 90.0]
        assert axes["paired",]["y"]["lim"] == [0.0, 90.0]
        assert axes["unpaired",]["x"]["lim"] == [1.0, 2.0]
        assert axes["unpaired",]["y"]["lim"] == [40.0, 90.0]
        assert axes["mixed",]["x"]["lim"] == [1.0, 100.0]
        assert axes["mixed",]["y"]["lim"] == [0.0, 90.0]
        assert axes["banded",]["y"]["lim"] == [20.0, 200.0]
        assert axes["curves",]["x"]["lim"] == [-10.0, 90.0]
        assert axes["curves",]["y"]["lim"] == [-10.0, 90.0]
        assert axes["intervals",]["x"]["lim"] == [-5.0, 5.0]
        assert records["intervals",]["printed"] == [
            [{"estimate": "1.500", "interval": "1.000 to 2.000"}],
            [{"estimate": "1.000", "interval": "0.500 or more"}],
            [{"estimate": "2.000", "interval": None}],
        ]
        assert records["keyed",]["printed"] == [
            [
                {
                    "estimate": "25.00%",
                    "interval": f"95% CI {quarter.lower:.2%} to {quarter.upper:.2%}",
                },
                {"estimate": "50.00%", "interval": None},
            ],
            [None, {"estimate": "0.04%", "interval": None}],
        ]

    def test_prints_numbers_together(self) -> None:
        report = create_plain_report(
            create_result("float", 0.5),
            create_result("small", 0.00025),
            create_result("tiny", -1.5e-9),
            create_result("measurement", Measurement(0.87, 0.82, 0.91, 0.003)),
            create_result("close", Measurement(0.0012, 0.00118, 0.00123)),
            create_result("equal", Measurement(0.5, 0.5, 0.5)),
            create_result("lower", Measurement(1.0, lower=0.5, p_value=1e-30)),
            create_result("upper", Measurement(1.0, upper=1.5)),
            create_result("infinite", Measurement(math.inf, -math.inf, math.inf)),
            create_result("counted", Measurement.from_proportion(112, 100000)),
            create_result("every", Measurement.from_proportion(10000, 10000)),
            create_result("points", Measurement(0.0004, unit=Unit.Points)),
            create_result(
                "passed", Assessment(0.0004, "sit", passed=True, unit=Unit.Share)
            ),
            create_result("failure", Failure("builtins.ValueError", "sit", "")),
            create_keyed("keyed", 0.5, 0.0004, Measurement(12.0, 11.0, 13.0)),
            create_keyed(
                "units",
                Measurement(0.5, 0.2, 0.8, unit=Unit.Share),
                Assessment(0.001, "sit", passed=True, unit=Unit.Points),
                Failure("builtins.ValueError", "sit", ""),
            ),
            create_result(
                "table",
                Table(
                    ["a", "b", "c", "d"],
                    [
                        ["sit", Measurement.from_proportion(1, 4), 1.0, 0.0004],
                        [Reference(("table",)), 0.5, 2.0, Measurement(0.25, lower=0.2)],
                        [None, None, 3.0, 1],
                    ],
                    units={"b": Unit.Share},
                ),
            ),
            create_keyed("tables", Table(["a"], [[0.5]]), Table(["a"], [[0.0004]])),
            create_result("counts", Counts({"F": 30, "M": 4}, 100000)),
            create_result("vanishing", Table(["a"], [[0.0888], [5.6e-17]])),
            ResultEntry(
                ResultRecord(
                    ("wider",),
                    "Wider",
                    "sit",
                    [],
                    Measurement(-0.001, -0.002, 0.001, unit=Unit.Points),
                )
            ),
            ResultEntry(
                ResultRecord(
                    ("narrower",),
                    "Narrower",
                    "sit",
                    [],
                    Measurement(-0.0007, -0.0026, 0.0004, unit=Unit.Points),
                )
            ),
            create_keyed("first", 1.5, 0.25),
            create_keyed("second", 812.5, 0.0004),
        )
        records = create_records(report)
        printed = {path: record.get("printed") for path, record in records.items()}
        quarter = Measurement.from_proportion(1, 4)

        assert quarter.lower is not None
        assert quarter.upper is not None
        assert printed["float",] == ["0.500"]
        assert printed["small",] == ["0.0003"]
        assert printed["tiny",] == [f"> {MINUS}0.001"]
        assert printed["measurement",] == ["0.870", "0.820 to 0.910", "p = 0.003"]
        assert printed["close",] == ["0.00120", "0.00118 to 0.00123"]
        assert printed["equal",] == ["0.500", "0.500 to 0.500"]
        assert printed["lower",] == ["1.000", "0.500 or more", "p < 0.001"]
        assert printed["upper",] == ["1.000", "1.500 or less"]
        assert printed["infinite",] == ["infinity", "minus infinity to infinity"]
        assert printed["counted",] == [
            "0.11%",
            "95% CI 0.09% to 0.13%",
            "112 of 100\N{NARROW NO-BREAK SPACE}000",
        ]
        assert printed["every",] == [
            "100.00%",
            "95% CI 99.96% to 100.00%",
            "10\N{NARROW NO-BREAK SPACE}000 of 10\N{NARROW NO-BREAK SPACE}000",
        ]
        assert printed["points",] == ["0.04 pp"]
        assert printed["passed",] == ["0.04%"]
        assert printed["failure",] is None
        assert printed["keyed",] == [
            ["0.5000"],
            ["0.0004"],
            ["12.0000", "11.0000 to 13.0000"],
        ]
        assert printed["units",] == [["50.0%", "20.0% to 80.0%"], ["0.1 pp"]]
        assert printed["table",] == [
            [
                ["sit"],
                [
                    "25.0%",
                    f"95% CI {quarter.lower:.1%} to {quarter.upper:.1%}",
                    "1 of 4",
                ],
                ["1"],
                ["0.0004"],
            ],
            [None, ["50.0%"], ["2"], ["0.2500", "0.2000 or more"]],
            [[""], [""], ["3"], ["1"]],
        ]
        assert printed["tables",] == [[["0.5000"]], [["0.0004"]]]
        assert printed["counts",] == [["0.030%"], ["0.004%"], ["99.966%"]]
        assert printed["vanishing",] == [[["0.089"]], [["< 0.001"]]]
        assert printed["wider",] == [f"{MINUS}0.10 pp", f"{MINUS}0.20 pp to 0.10 pp"]
        assert printed["narrower",] == [f"{MINUS}0.07 pp", f"{MINUS}0.26 pp to 0.04 pp"]
        assert printed["first",] == [["1.5000"], ["0.2500"]]
        assert printed["second",] == [["812.5000"], ["0.0004"]]

    def test_shows_the_rows(self) -> None:
        rows = [[row] for row in range(400)]
        report = create_plain_report(
            ResultEntry(
                ResultRecord(("table",), "Table", None, [], Table(["a"], rows), rows=5)
            ),
            create_result("whole", Table(["a"], rows[:30])),
            create_keyed("keyed", Table(["a"], rows), Table(["a"], rows), rows=5),
            create_keyed("codes", create_codes(0, 2500), create_codes(5, 2300), rows=4),
            create_keyed("intervals", create_intervals(0, 6), rows=2),
        )
        records = create_records(report)

        assert create_length(records["table",]["printed"]) == 5
        assert create_length(records["whole",]["printed"]) == 30
        assert create_length(records["keyed",]["printed"]) == 10
        assert create_length(records["codes",]["printed"]) == 5
        assert create_length(records["intervals",]["printed"]) == 2

    def test_sets_wide_tables_in_blocks(self) -> None:
        headings = ["lorem", *(f"ipsum {column}" for column in range(14))]
        row: List[Cell] = ["dolor", *(1234567.5 * column for column in range(14))]
        table = create_plain_report(create_result("table", Table(headings, [row])))

        blocks = create_table_columns(table)

        assert len(blocks) > 1
        assert all(block[0] == "1fr" for block in blocks)
        assert sum(len(block) - 1 for block in blocks) == 14
        assert all(create_fixed_width(block) < TEXT_WIDTH for block in blocks)

        keyed = create_plain_report(
            create_keyed_by(
                "keyed",
                [
                    KeyedResult(f"ipsum {column}", 123456789 * column)
                    for column in range(14)
                ],
            )
        )

        blocks = create_table_columns(keyed)

        assert create_records(keyed)["keyed",]["picture"] == "table"
        assert len(blocks) > 1
        assert all(block[0] == "1fr" for block in blocks)
        assert sum(len(block) - 1 for block in blocks) == 14

        labels = [f"C{column}" for column in range(14)]
        cells: List[Sequence[Optional[float]]] = [
            [1234567.5 * column for column in range(14)]
        ]
        matrix = create_plain_report(
            create_keyed(
                "matrix", Matrix(["sit"], labels, cells), Matrix(["sit"], labels, cells)
            )
        )

        blocks = create_table_columns(matrix)

        assert create_records(matrix)["matrix",]["blocks"] == [
            list(range(8)),
            list(range(8, 14)),
        ]
        assert [len(block) for block in blocks] == [9, 7, 9, 7]
        assert all(create_fixed_width(block) <= TEXT_WIDTH for block in blocks)

    def test_keyed_results_of_several_kinds(self) -> None:
        records = create_records(
            create_plain_report(
                create_keyed(
                    "mixed",
                    Counts({"F": 3}),
                    0.5,
                    Table(["a"], [["sit"]]),
                ),
                create_keyed(
                    "absent", Distribution([1.0, 2.0, 3.5]).histogram("lorem"), None
                ),
            )
        )

        assert records["mixed", "real"]["picture"] == "overlay"
        assert records["mixed", "2024"]["picture"] == "table"
        assert records["absent", "real"]["picture"] == "overlay"
        assert ("mixed",) not in records

    def test_draws_a_scatter_under_every_key(self) -> None:
        records = create_records(
            create_plain_report(
                create_keyed(
                    "scatters",
                    Scatter([(1, 2), (2, 1)], x=Axis("lorem"), y=Axis("ipsum")),
                    Scatter([(1, 2)], x=Axis("lorem"), y=Axis("ipsum")),
                ),
                keys=["real", "synthetic"],
            )
        )

        assert records["scatters",]["picture"] == "overlay"
        assert records["scatters",]["series"] == [["real", BLUE], ["synthetic", NAVY]]

    def test_colours_keys_of_any_type(self) -> None:
        since: Dict[str, Json] = {
            "kind": "datetime",
            "year": 2026,
            "month": 9,
            "day": 2,
            "hour": 0,
            "minute": 0,
            "second": 0,
            "microsecond": 0,
            "offset": None,
        }
        keys = (None, datetime(2026, 9, 2), True)
        results = [
            KeyedResult(
                key, Curve([(0, index), (1, 1)], x=Axis("lorem"), y=Axis("ipsum"))
            )
            for index, key in enumerate(keys)
        ]
        records = create_records(
            create_plain_report(create_keyed_by("curves", results), keys=[True, None])
        )

        assert records["curves",]["series"] == [
            [None, NAVY],
            [since, CYAN],
            [True, BLUE],
        ]

    def test_draws_keys_with_different_labels_apart(self) -> None:
        records = create_records(
            create_plain_report(
                create_keyed(
                    "counts",
                    Counts({"F": 1}, count_label="patients"),
                    Counts({"F": 1}, count_label="visits"),
                ),
                create_keyed(
                    "histograms",
                    Histogram(
                        EDGES, [1, 2, 3, 4], axis=Axis("lorem"), count_label="patients"
                    ),
                    Histogram(
                        EDGES, [1, 2, 3, 4], axis=Axis("lorem"), count_label="visits"
                    ),
                ),
                create_keyed("absent", Counts({"F": 1}), Counts({})),
            )
        )

        assert records["counts",]["picture"] == "apart"
        assert records["histograms",]["picture"] == "apart"
        assert records["absent",]["series"] == [["real", BLUE]]


if __name__ == "__main__":
    unittest.main()
