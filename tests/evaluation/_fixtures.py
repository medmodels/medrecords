import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import (
    Dict,
    ItemsView,
    Iterator,
    KeysView,
    List,
    Mapping,
    Optional,
    Sequence,
    Tuple,
    Union,
    ValuesView,
)

from graphrecords import Value

from medrecords.evaluation.analytic import Analytic, Detail
from medrecords.evaluation.entry import (
    Entry,
    Failure,
    KeyedResult,
    KeyedResults,
    Layout,
    NotComputed,
    ResultEntry,
    ResultRecord,
    SectionEntry,
    StepRecord,
    StepRun,
)
from medrecords.evaluation.report import Report
from medrecords.evaluation.step import Step
from medrecords.evaluation.values._json import Json
from medrecords.evaluation.values.axis import ReferenceDiagonal
from medrecords.evaluation.values.chart import Arrangement
from medrecords.evaluation.values.measurement import Measurement
from medrecords.evaluation.values.plot import Plot
from medrecords.evaluation.values.table import Table
from medrecords.medrecord import MedRecord


class Tally:
    def __init__(self, counts: Mapping[str, int]) -> None:
        self._counts = dict(counts)

    def __getitem__(self, key: str, /) -> int:
        return self._counts[key]

    def get(self, key: str, /) -> Optional[int]:
        return self._counts.get(key)

    def __iter__(self) -> Iterator[str]:
        return iter(self._counts)

    def __len__(self) -> int:
        return len(self._counts)

    def __contains__(self, key: object, /) -> bool:
        return key in self._counts

    def keys(self) -> KeysView[str]:
        return self._counts.keys()

    def values(self) -> ValuesView[int]:
        return self._counts.values()

    def items(self) -> ItemsView[str, int]:
        return self._counts.items()


def create_patients() -> MedRecord:
    return MedRecord().add_nodes_in_group(
        [
            ("lorem", {"sex": "f", "ward": "North"}),
            ("ipsum", {"sex": "m", "ward": "North"}),
            ("dolor", {"sex": "f", "ward": "South"}),
        ],
        "Patient",
    )


class Add(Analytic[int, int]):
    def __init__(self, amount: int) -> None:
        self._amount = amount

    def compute(self, value: int, /) -> int:
        return value + self._amount

    def parameters(self) -> Mapping[str, Detail]:
        return {"amount": self._amount}


class Total(Analytic[Sequence[int], int]):
    def compute(self, value: Sequence[int], /) -> int:
        return sum(value)


class Halves(Analytic[Sequence[int], Mapping[str, Sequence[int]]]):
    def compute(self, value: Sequence[int], /) -> Mapping[str, Sequence[int]]:
        middle = len(value) // 2

        return {"low": value[:middle], "high": value[middle:]}


class Ratio(Analytic[Tuple[float, float], float]):
    def compute(self, value: Tuple[float, float], /) -> float:
        part, whole = value

        return part / whole


class Raises(Analytic[object, int]):
    def compute(self, value: object, /) -> int:
        msg = "sit"
        raise ValueError(msg)


class TotalBelow(Analytic[Sequence[int], int]):
    def __init__(self, limit: int) -> None:
        self._limit = limit

    def compute(self, value: Sequence[int], /) -> int:
        total = sum(value)

        if total >= self._limit:
            msg = f"{total} is not below {self._limit}"
            raise ValueError(msg)

        return total


class Undescribed(Analytic[int, int]):
    def compute(self, value: int, /) -> int:
        return value

    def parameters(self) -> Mapping[str, Detail]:
        msg = "amet"
        raise RuntimeError(msg)


def create_targets(*steps: Step[object]) -> Dict[Step[object], str]:
    return dict.fromkeys(steps, "the step")


def create_plot() -> Plot:
    return Plot(
        '<svg xmlns="http://www.w3.org/2000/svg" width="120" height="40">'
        '<rect width="120" height="40" fill="#00B4D8"/></svg>'
    )


def create_failure() -> Failure:
    return Failure("builtins.ValueError", "sit", "Traceback\nValueError: sit\n")


def create_details() -> Dict[str, Detail]:
    return {
        "limit": 3,
        "groups": ["sit", "elit"],
        "since": datetime(2026, 9, 2, tzinfo=timezone.utc),
        "window": timedelta(days=1),
        "label": None,
    }


def create_steps() -> List[StepRecord]:
    return [
        StepRecord(
            "lorem.Draw", {"seed": 7}, [], [StepRun((), timedelta(seconds=1), None)]
        ),
        StepRecord(
            "lorem.Count",
            {},
            [0],
            [
                StepRun(("real",), timedelta(seconds=0.5), None),
                StepRun(("synthetic",), timedelta(seconds=0.25), create_failure()),
            ],
        ),
    ]


def create_result_record() -> ResultRecord:
    return ResultRecord(("dolor", "amet"), "Amet", "Lorem ipsum.", [0], 15)


def create_keyed_record() -> ResultRecord:
    return ResultRecord(
        ("dolor", "by cohort"),
        "By cohort",
        None,
        [1],
        KeyedResults(
            [
                KeyedResult("real", 3),
                KeyedResult("synthetic", NotComputed(1, ("synthetic",))),
            ],
            grouped=True,
        ),
        arrangement=Arrangement.Panels,
        rows=5,
    )


def create_result_entry() -> ResultEntry:
    return ResultEntry(create_result_record())


def create_keyed_entry() -> ResultEntry:
    return ResultEntry(create_keyed_record())


def create_section_entry() -> SectionEntry:
    count = ResultRecord(
        ("dolor", "concepts", "count"),
        "count",
        None,
        [0],
        KeyedResults([KeyedResult(5491, 2), KeyedResult(5492, 4)]),
    )

    return SectionEntry(
        "dolor",
        "Dolor",
        "Sit amet.",
        [
            create_result_entry(),
            create_keyed_entry(),
            SectionEntry(
                "concepts",
                "Concepts",
                None,
                [
                    SectionEntry(
                        5491, "Appendectomy", None, [ResultEntry(count, [5491])]
                    ),
                    SectionEntry(5492, "5492", None, [ResultEntry(count, [5492])]),
                ],
                layout=Layout.Appendix,
                by_key=True,
            ),
        ],
    )


def create_result_records(entries: Sequence[Entry]) -> List[ResultRecord]:
    records: List[ResultRecord] = []

    for entry in entries:
        if isinstance(entry, SectionEntry):
            inside = create_result_records(entry.entries)
            records.extend(
                record
                for record in inside
                if not any(record is known for known in records)
            )
        elif not any(entry.record is known for known in records):
            records.append(entry.record)

    return records


def create_report() -> Report:
    entries: List[Entry] = [
        ResultEntry(
            ResultRecord(
                ("table",), "table", None, [], Table(["a"], [[1], [2], [3]]), rows=2
            )
        ),
        create_section_entry(),
    ]

    return Report(
        "lorem",
        "Ipsum dolor.",
        entries,
        create_result_records(entries),
        create_steps(),
        datetime(2026, 9, 2, 10, 0, tzinfo=timezone.utc),
        timedelta(seconds=2),
        version="0.4.0",
        kind="Sample report",
        parameters={"seed": 7, "records": ["real", "synthetic"]},
        keys=["real", "synthetic"],
    )


def create_result_at(holder: Union[Report, SectionEntry], *path: Value) -> ResultEntry:
    entry = holder.entry(*path)

    assert isinstance(entry, ResultEntry)

    return entry


def create_keyed_results(entry: ResultEntry) -> List[KeyedResult]:
    result = entry.result

    assert isinstance(result, KeyedResults)

    return result.results


def write_json(directory: str, content: object) -> Path:
    path = Path(directory) / "report.json"
    path.write_text(json.dumps(content), encoding="utf-8")

    return path


SINCE = datetime(2026, 9, 2, tzinfo=timezone.utc)
SINCE_DOCUMENT: Dict[str, Json] = {
    "kind": "datetime",
    "year": 2026,
    "month": 9,
    "day": 2,
    "hour": 0,
    "minute": 0,
    "second": 0,
    "microsecond": 0,
    "offset": 0,
}
INFINITY_DOCUMENT: Dict[str, Json] = {"kind": "float", "value": "inf"}


def create_reference_diagonal() -> ReferenceDiagonal:
    return ReferenceDiagonal(label="lorem", band=[(0, 0, 0.5), (1, 0.5, 1)])


def create_measurement_document() -> Dict[str, Json]:
    measurement = Measurement.from_proportion(1, 4)

    return {
        "kind": "measurement",
        "value": 0.25,
        "lower": measurement.lower,
        "upper": measurement.upper,
        "p_value": None,
        "unit": "share",
        "count": 1,
        "total": 4,
        "confidence": 0.95,
    }


def create_reference_value_document() -> Dict[str, Json]:
    return {"value": 0.5, "label": "lorem", "band": [0.25, 0.75]}


def create_reference_diagonal_document() -> Dict[str, Json]:
    return {
        "label": "lorem",
        "band": [[0.0, 0.0, 0.5], [1.0, 0.5, 1.0]],
    }
