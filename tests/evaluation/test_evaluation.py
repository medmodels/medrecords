import re
import unittest
from dataclasses import dataclass
from datetime import datetime
from importlib.metadata import version
from operator import itemgetter
from typing import List, Mapping, Sequence, Tuple, Union

import pytest
from graphrecords import Value, nodes
from graphrecords.querying import Index

from medrecords.evaluation._run import OnFailure, ProgressArguments
from medrecords.evaluation.analytic import Analytic, Function, Shown
from medrecords.evaluation.entry import (
    Failure,
    KeyedResult,
    KeyedResults,
    Layout,
    NoResultError,
    NotComputed,
    ResultEntry,
    ResultRecord,
    SectionEntry,
)
from medrecords.evaluation.evaluation import Evaluation
from medrecords.evaluation.outline import Failed, Result, Section, failures, reference
from medrecords.evaluation.query.grouped import GroupedValue
from medrecords.evaluation.query.query import Query
from medrecords.evaluation.report import Report
from medrecords.evaluation.step import Inputs, Key, Step, combine, constant
from medrecords.evaluation.values.axis import Axis
from medrecords.evaluation.values.chart import Arrangement, Counts
from medrecords.evaluation.values.distribution import Histogram
from medrecords.evaluation.values.measurement import Measurement
from medrecords.evaluation.values.reference import Reference
from medrecords.evaluation.values.table import Table
from medrecords.evaluation.values.text import Text
from medrecords.medrecord import MedRecord

from ._fixtures import (
    Add,
    Raises,
    Tally,
    Total,
    create_keyed_results,
    create_patients,
    create_result_at,
)

Numbers = Sequence[int]
Samples = Mapping[str, Mapping[str, Numbers]]


class Count(Analytic[Numbers, int]):
    def compute(self, value: Numbers, /) -> int:
        return len(value)


class Nested(Analytic[MedRecord, GroupedValue[Mapping[str, int], Index[str]]]):
    def compute(
        self, value: MedRecord, /
    ) -> GroupedValue[Mapping[str, int], Index[str]]:
        return GroupedValue({"a": {}, "b": {"x": 1}})


class Ratio(Analytic[Tuple[float, float], float]):
    def compute(self, value: Tuple[float, float], /) -> float:
        part, whole = value

        return part / whole


class ByConcept(Analytic[Numbers, Samples]):
    def __init__(self, *, failing: bool = False) -> None:
        self._failing = failing

    def compute(self, value: Numbers, /) -> Samples:
        if self._failing:
            msg = "No patient to compare"
            raise ValueError(msg)

        return {
            "5491": {"real": value, "synthetic": value[1:]},
            "5492": {"real": value[:1], "synthetic": value},
        }


@dataclass
class Score:
    value: float


class Similarity(Analytic[Mapping[str, Numbers], Score]):
    def compute(self, value: Mapping[str, Numbers], /) -> Score:
        return Score(len(value["synthetic"]) / len(value["real"]))


class AsMeasurement(Analytic[Score, Measurement]):
    def compute(self, value: Score, /) -> Measurement:
        return Measurement(value.value)


class Picture(Analytic[Numbers, Histogram]):
    def __init__(self, failing: str = "") -> None:
        self._failing = failing

    def compute(self, value: Numbers, /) -> Histogram:
        if len(value) == len(self._failing):
            msg = "no bins"
            raise ValueError(msg)

        return Histogram([0.0, 10.0], [len(value)], axis=Axis("value"))


class Bars(Analytic[Numbers, Counts]):
    def compute(self, value: Numbers, /) -> Counts:
        return Counts(dict.fromkeys(value, 1))


class Listing(Analytic[Mapping[str, Numbers], Table]):
    def compute(self, value: Mapping[str, Numbers], /) -> Table:
        return Table(
            ["cohort", "size"], [[key, len(one)] for key, one in value.items()]
        )


class Check(Analytic[Score, bool]):
    def compute(self, value: Score, /) -> bool:
        return value.value >= 1


class Blocking(Analytic[Tuple[Sequence[Failed], Sequence[Union[bool, Failure]]], int]):
    def compute(
        self, value: Tuple[Sequence[Failed], Sequence[Union[bool, Failure]]], /
    ) -> int:
        not_computed, limits = value

        return len(not_computed) + sum(1 for limit in limits if limit is False)


class Rows(Analytic[Tuple[Reference, Mapping[str, Measurement]], Table]):
    def compute(self, value: Tuple[Reference, Mapping[str, Measurement]], /) -> Table:
        where, measurements = value

        return Table(
            ["concept", "similarity"],
            [[where.at(key), one] for key, one in measurements.items()],
        )


class Probe:
    def __init__(self, *, failing: bool = False, picture: str = "") -> None:
        self.numbers = Inputs[Numbers]()
        self.count = self.numbers.then(Count())
        self.mean = combine(self.count, self.count).then(Ratio())
        by_concept = self.numbers.then(ByConcept(failing=failing))
        score = by_concept.each(Similarity())
        self.similarity = score.each(AsMeasurement())
        self.pictures = by_concept.each(lambda samples: samples.each(Picture(picture)))
        bars = by_concept.each(lambda samples: samples.each(Bars()))
        listing = by_concept.each(Listing())
        first = by_concept.then(
            Function[Samples, Mapping[str, Numbers]](itemgetter("5491"))
        )
        self.limit = first.then(Similarity()).then(Check())
        self.tolerated = self.limit.or_failure()

        concept = Key[str]()
        self.concepts = Section.by_key(
            "Concepts",
            concept,
            [
                Result("Similarity", self.similarity[concept]),
                Result("Listing", listing[concept], rows=20),
                Section(
                    "Pictures",
                    [
                        Result(
                            "By cohort",
                            self.pictures[concept],
                            arrangement=Arrangement.Panels,
                        ),
                        Result(
                            "Bars",
                            bars[concept],
                            arrangement=Arrangement.Overlay,
                            rows=10,
                        ),
                    ],
                ),
            ],
            titles=constant({"5491": "Appendectomy"}),
            layout=Layout.Appendix,
        )
        self.body: Section[Shown] = Section(
            "Body",
            [
                Result("Count", self.count),
                Result(
                    "First pictures",
                    first.each(Picture(picture)),
                    arrangement=Arrangement.Panels,
                ),
                Result("First bars", first.each(Bars()), rows=5),
                Result("Listing", first.then(Listing()), rows=20),
                Result("Glossary", constant(Text(["words"]))),
                Result("Limit", self.limit),
            ],
        )
        self.blocking = combine(
            failures(self.body, self.concepts), combine([self.tolerated])
        ).then(Blocking())
        self.not_computed = failures(self.body).then(Function(len, "Not computed"))
        summary: Section[Shown] = Section(
            "Summary",
            [
                Result("Mean", self.mean),
                Result(
                    "Concepts",
                    combine(reference(self.concepts), self.similarity).then(Rows()),
                ),
                Result("Blocking", self.blocking),
                Result("Not computed in the body", self.not_computed),
                Result("Tolerated", self.tolerated),
            ],
            layout=Layout.Inline,
        )
        self.evaluation = Evaluation(
            "Final",
            self.numbers,
            [summary, self.body, self.concepts],
            "Lorem ipsum.",
            kind="Probe",
            parameters={"seed": 7},
            keys=["real", "synthetic"],
        )


class TestEvaluation(unittest.TestCase):
    def test_smallest(self) -> None:
        numbers = Inputs[Numbers]()
        report = Evaluation(
            "Overview", numbers, [Result("Total", numbers.then(Total()))]
        ).report([1, 2, 3])

        assert report.entries == [
            ResultEntry(ResultRecord(("Total",), None, None, [0], 6))
        ]
        assert report.results == [create_result_at(report, "Total").record]
        assert report.started_at.utcoffset() == datetime.now().astimezone().utcoffset()

    def test_report(self) -> None:
        probe = Probe()
        report = probe.evaluation.report([1, 2, 3])

        assert report.name == "Final"
        assert report.kind == "Probe"
        assert report.description == "Lorem ipsum."
        assert report.parameters == {"seed": 7}
        assert report.keys == ["real", "synthetic"]
        assert report.version == version("medrecords")
        assert [entry.name for entry in report.entries] == [
            "Summary",
            "Body",
            "Concepts",
        ]
        assert report.entry("Concepts", "5491").title == "Appendectomy"
        assert report.entry("Concepts", "5492").title == "5492"
        assert report.entry("Summary", "Blocking") == ResultEntry(
            ResultRecord(
                ("Summary", "Blocking"), None, None, [len(report.steps) - 2], 1
            )
        )
        assert Report.from_json_string(report.to_json_string()) == report
        assert probe.evaluation.report([1, 2, 3]) == report

    def test_read(self) -> None:
        probe = Probe()
        evaluation = probe.evaluation
        report = Report.from_json_string(evaluation.report([1, 2, 3]).to_json_string())

        assert evaluation.read(report, probe.count) == 3
        assert evaluation.read(report, probe.mean) == 1
        assert evaluation.read(report, probe.similarity) == {
            "5491": Measurement(2 / 3),
            "5492": Measurement(3),
        }
        assert evaluation.read(report, probe.pictures)["5492"] == {
            "real": Histogram([0.0, 10.0], [1], axis=Axis("value")),
            "synthetic": Histogram([0.0, 10.0], [3], axis=Axis("value")),
        }
        assert evaluation.read(report, probe.tolerated) is False
        assert evaluation.read(report, probe.blocking) == 1
        assert probe.numbers.compute(probe.mean, [1, 2]) == 1

    def test_read_keys_named_like_members(self) -> None:
        parts = Inputs[Mapping[str, int]]()
        doubled = parts.each(Function(lambda value: value * 2, name="double"))
        part = Key[str]()
        evaluation = Evaluation(
            "lorem",
            parts,
            [
                Section.by_key(
                    "by part",
                    part,
                    [Result("real", doubled[part]), Result("synthetic", doubled[part])],
                )
            ],
        )

        both = evaluation.report({"real": 1, "synthetic": 2})
        one = evaluation.report({"real": 1})
        section = both.entry("by part")

        assert isinstance(section, SectionEntry)
        assert section.by_key
        assert evaluation.read(both, doubled) == {"real": 2, "synthetic": 4}
        assert evaluation.read(one, doubled) == {"real": 2}
        assert evaluation.read(
            Report.from_json_string(both.to_json_string()), doubled
        ) == {"real": 2, "synthetic": 4}
        assert evaluation.read(
            Report.from_json_string(one.to_json_string()), doubled
        ) == {"real": 2}

    def test_read_grouped(self) -> None:
        record = Inputs[MedRecord]()
        patients = nodes().filter(nodes().in_group("Patient"))
        by_sex = patients.group_by(patients.attribute("sex"))
        counts = record.then(Query(by_sex.count()))
        by_ward = record.then(
            Query(by_sex.group_by(patients.attribute("ward")).count())
        )
        sex = Key[Value]()
        evaluation = Evaluation(
            "lorem",
            record,
            [
                Result("counts", counts),
                Section.by_key("by sex", sex, [Result("by ward", by_ward[sex])]),
            ],
        )
        medrecord = create_patients()
        stored = Report.from_json_string(evaluation.report(medrecord).to_json_string())
        read_counts = evaluation.read(stored, counts)
        read_by_ward = evaluation.read(stored, by_ward)

        stored_counts = create_result_at(stored, "counts")
        stored_by_ward = create_result_at(stored, "by sex", "f", "by ward")

        assert stored_counts.result == KeyedResults(
            [KeyedResult("f", 2), KeyedResult("m", 1)], grouped=True
        )
        assert stored_by_ward.result == KeyedResults(
            [KeyedResult("North", 1), KeyedResult("South", 1)], grouped=True
        )
        assert isinstance(stored_counts.value(), GroupedValue)
        assert isinstance(stored_by_ward.value(), GroupedValue)
        assert isinstance(read_counts, GroupedValue)
        assert isinstance(read_by_ward, GroupedValue)
        assert isinstance(read_by_ward["f"], GroupedValue)
        assert read_counts == record.compute(counts, medrecord)
        assert read_by_ward == record.compute(by_ward, medrecord)

    def test_read_own_by_key(self) -> None:
        numbers = Inputs[Numbers]()
        tally = numbers.then(Function(lambda value: Tally({"all": sum(value)})))
        part = Key[str]()
        evaluation = Evaluation(
            "lorem",
            numbers,
            [
                Result("tally", tally),
                Section.by_key("by part", part, [Result("part", tally[part])]),
            ],
        )
        stored = Report.from_json_string(evaluation.report([1, 2]).to_json_string())

        assert create_keyed_results(create_result_at(stored, "tally")) == [
            KeyedResult("all", 3)
        ]
        assert create_result_at(stored, "by part", "all", "part").result == 3
        assert evaluation.read(stored, tally) == {"all": 3}

    def test_read_section_by_key_without_keys(self) -> None:
        numbers = Inputs[Numbers]()
        failing = numbers.then(Raises()).then(Function(lambda number: {"a": number}))
        part = Key[str]()
        evaluation = Evaluation(
            "lorem",
            numbers,
            [Section.by_key("parts", part, [Result("failing", failing[part])])],
        )

        report = evaluation.report([1])
        stored = Report.from_json_string(report.to_json_string())
        section = report.entry("parts")

        assert isinstance(section, SectionEntry)
        assert not section.by_key
        assert [entry.name for entry in section.entries] == ["failing"]
        assert stored == report

        with pytest.raises(
            NoResultError, match=re.escape("'failing' was not computed")
        ):
            evaluation.read(report, failing)

        with pytest.raises(
            NoResultError, match=re.escape("'failing' was not computed")
        ):
            evaluation.read(stored, failing)

    def test_read_what_no_section_shows(self) -> None:
        record = Inputs[MedRecord]()
        patients = nodes().filter(nodes().in_group("Patient"))
        nobody = patients.filter(patients.attribute("sex").equal_to("x"))
        empty = record.then(Query(nobody.group_by(nobody.attribute("sex")).count()))
        nested = record.then(Nested())
        part = Key[Value]()
        hospital = Key[str]()
        ward = Key[str]()
        evaluation = Evaluation(
            "lorem",
            record,
            [
                Section.by_key("empty", part, [Result("count", empty[part])]),
                Section.by_key(
                    "by ward",
                    ward,
                    [
                        Section.by_key(
                            "by hospital",
                            hospital,
                            [Result("nested", nested[hospital][ward])],
                        )
                    ],
                ),
            ],
        )
        medrecord = create_patients()
        report = evaluation.report(medrecord)
        stored = Report.from_json_string(report.to_json_string())
        shown = create_result_at(stored, "empty", "count")
        read_empty = evaluation.read(stored, empty)
        read_nested = evaluation.read(stored, nested)

        assert stored == report
        assert shown.keys == ()
        assert shown.result == KeyedResults([], grouped=True)
        assert create_result_at(
            stored, "by ward", "x", "by hospital", "b", "nested"
        ).keys == ("b", "x")
        assert isinstance(read_empty, GroupedValue)
        assert read_empty == record.compute(empty, medrecord)
        assert isinstance(read_nested, GroupedValue)
        assert read_nested == GroupedValue({"a": {}, "b": {"x": 1}})

    def test_invalid_read(self) -> None:
        probe = Probe()
        report = probe.evaluation.report([1, 2, 3])

        with pytest.raises(
            ValueError, match=re.escape("the step is not reported in this evaluation")
        ):
            probe.evaluation.read(report, probe.numbers)

    def test_failed_step(self) -> None:
        probe = Probe(failing=True)
        evaluation = probe.evaluation
        report = evaluation.report([1, 2, 3])
        cause = NotComputed(2)
        concepts = report.entry("Concepts")

        assert report.failure(cause).message == "No patient to compare"
        assert isinstance(concepts, SectionEntry)
        assert not concepts.by_key
        assert report.entry("Concepts", "Similarity") == ResultEntry(
            ResultRecord(("Concepts", "Similarity"), None, None, [4], cause)
        )
        assert report.entry("Body", "Limit") == ResultEntry(
            ResultRecord(("Body", "Limit"), None, None, [11], cause)
        )
        assert evaluation.read(report, probe.count) == 3
        assert evaluation.read(report, probe.not_computed) == 1
        assert evaluation.read(report, probe.blocking) == 1
        assert evaluation.read(report, probe.tolerated) == report.failure(cause)

        with pytest.raises(NoResultError, match=re.escape("'Limit' was not computed")):
            evaluation.read(report, probe.limit)

    def test_failed_key(self) -> None:
        probe = Probe(picture="x")
        evaluation = probe.evaluation
        report = evaluation.report([1, 2, 3])
        pictures = create_keyed_results(
            create_result_at(report, "Concepts", "5492", "Pictures", "By cohort")
        )
        whole = create_result_at(report, "Concepts", "5491", "Pictures", "By cohort")

        assert pictures[0].result == NotComputed(13, ("5492", "real"))
        assert pictures[1].result == Histogram([0.0, 10.0], [3], axis=Axis("value"))
        assert whole.value() == {
            "real": Histogram([0.0, 10.0], [3], axis=Axis("value")),
            "synthetic": Histogram([0.0, 10.0], [2], axis=Axis("value")),
        }
        assert evaluation.read(report, probe.similarity)["5492"] == Measurement(3)
        assert evaluation.read(report, probe.blocking) == 2
        assert evaluation.read(report, probe.not_computed) == 0

        with pytest.raises(NoResultError, match=re.escape("under '5492', 'real'")):
            evaluation.read(report, probe.pictures)

    def test_on_failure(self) -> None:
        probe = Probe(failing=True)

        with pytest.raises(ValueError, match="No patient to compare"):
            probe.evaluation.report([1, 2, 3], on_failure=OnFailure.Raise)

    def test_on_progress(self) -> None:
        numbers = Inputs[int]()
        seen: List[ProgressArguments] = []
        evaluation = Evaluation(
            "Overview",
            numbers,
            [
                Result("first", numbers.then(Add(1))),
                Result("second", numbers.then(Raises())),
            ],
        )
        report = evaluation.report(1, on_progress=seen.append)

        assert [arguments["completed"] for arguments in seen] == [1, 2]
        assert [arguments["total"] for arguments in seen] == [2, 2]
        assert [arguments["finished"] for arguments in seen] == report.steps

    def test_invalid_init(self) -> None:
        numbers = Inputs[int]()
        count = Result("count", numbers.then(Add(1)))

        with pytest.raises(
            ValueError, match=re.escape("name 'count' is already taken")
        ):
            Evaluation("Overview", numbers, [count, Result("count", numbers)])

        with pytest.raises(
            ValueError,
            match=re.escape("result ('count',) comes from other inputs than the ones"),
        ):
            Evaluation("Overview", Inputs[int](), [count])

        leaked: List[Step[int]] = []

        def leaking(number: Step[int]) -> Step[int]:
            leaked.append(number)

            return number

        numbers.then(Function(lambda number: {"a": number})).each(leaking)

        with pytest.raises(
            ValueError,
            match=re.escape(
                "result ('section', 'leaked') reads a step made inside an each outside"
            ),
        ):
            Evaluation(
                "Overview", numbers, [Section("section", [Result("leaked", leaked[0])])]
            )

        with pytest.raises(
            ValueError, match=re.escape("Result('count') is not in the outline")
        ):
            Evaluation(
                "Overview",
                numbers,
                [Result("failed", failures(count).then(Function(len)))],
            )

    def test_repr(self) -> None:
        assert repr(Evaluation("Overview", Inputs[int](), [])) == (
            "Evaluation('Overview')"
        )


if __name__ == "__main__":
    unittest.main()
