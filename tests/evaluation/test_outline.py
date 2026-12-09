import re
import unittest
from enum import Enum
from typing import List, Mapping, Optional, Sequence, Tuple

import pytest
from graphrecords import Value, nodes
from graphrecords.querying import Index

from medrecords.evaluation._run import OnFailure, Plan, Run
from medrecords.evaluation.analytic import Analytic, Function, Shown
from medrecords.evaluation.entry import (
    Entry,
    KeyedResult,
    KeyedResults,
    Layout,
    NoResultError,
    NotComputed,
    ResultEntry,
    ResultRecord,
    SectionEntry,
)
from medrecords.evaluation.outline import (
    Failed,
    Outline,
    Result,
    Section,
    failures,
    reference,
)
from medrecords.evaluation.query.grouped import GroupedValue
from medrecords.evaluation.query.query import Query
from medrecords.evaluation.step import Inputs, Key, Step, combine, constant
from medrecords.evaluation.values.chart import Arrangement, Counts
from medrecords.evaluation.values.reference import Reference
from medrecords.evaluation.values.table import Table
from medrecords.medrecord import MedRecord

from ._fixtures import (
    Add,
    Halves,
    Raises,
    Tally,
    Total,
    TotalBelow,
    create_failure,
    create_keyed_results,
    create_patients,
    create_result_at,
    create_targets,
)

Numbers = Sequence[int]

PATIENTS = nodes().filter(nodes().in_group("Patient"))
BY_SEX = PATIENTS.group_by(PATIENTS.attribute("sex"))
BY_SEX_AND_WARD = BY_SEX.group_by(PATIENTS.attribute("ward"))


class Kind(Enum):
    Low = "low"


class ByConcept(Analytic[Numbers, Mapping[int, Numbers]]):
    def compute(self, value: Numbers, /) -> Mapping[int, Numbers]:
        return {5491: value, 5492: [number * 10 for number in value]}


class Bars(Analytic[Numbers, Counts]):
    def compute(self, value: Numbers, /) -> Counts:
        return Counts({number: number for number in value})


class GroupedInside(Analytic[Numbers, Mapping[str, GroupedValue[int, Index[str]]]]):
    def compute(self, value: Numbers, /) -> Mapping[str, GroupedValue[int, Index[str]]]:
        return {"a": GroupedValue({"x": sum(value)})}


class GroupedOutside(Analytic[Numbers, GroupedValue[Mapping[str, int], Index[str]]]):
    def compute(self, value: Numbers, /) -> GroupedValue[Mapping[str, int], Index[str]]:
        return GroupedValue({"a": {"x": sum(value)}})


class GroupedOutsideEmpty(
    Analytic[Numbers, GroupedValue[Mapping[str, int], Index[str]]]
):
    def compute(self, value: Numbers, /) -> GroupedValue[Mapping[str, int], Index[str]]:
        return GroupedValue({"a": {}})


class Rows(Analytic[Tuple[Reference, Reference], Table]):
    def compute(self, value: Tuple[Reference, Reference], /) -> Table:
        return Table(["where"], [[where] for where in value])


def create_laid_out(
    outline: Outline, run: Run
) -> Tuple[List[Entry], List[ResultRecord]]:
    records = outline.records(run)

    return outline.entries(run, records), list(records.values())


def create_entries(
    numbers: Inputs[Numbers],
    members: Sequence[object],
    outline: Outline,
    value: Numbers,
) -> Tuple[List[Entry], List[ResultRecord]]:
    run = Run(Plan(numbers, outline.steps()), value, OnFailure.Record, outline=outline)

    return create_laid_out(outline, run)


def create_patient_entries(
    record: Inputs[MedRecord], outline: Outline
) -> Tuple[List[Entry], List[ResultRecord]]:
    run = Run(
        Plan(record, outline.steps()),
        create_patients(),
        OnFailure.Record,
        outline=outline,
    )

    return create_laid_out(outline, run)


def create_titles(section: SectionEntry, *path: Value) -> List[Optional[str]]:
    holder = section.entry(*path) if path else section

    assert isinstance(holder, SectionEntry)

    return [entry.title for entry in holder.entries]


def create_names(entries: Sequence[Entry]) -> List[object]:
    return [
        (entry.name, create_names(entry.entries))
        if isinstance(entry, SectionEntry)
        else entry.name
        for entry in entries
    ]


class TestResult(unittest.TestCase):
    def test_init(self) -> None:
        numbers = Inputs[Numbers]()
        bars = numbers.then(Halves()).each(Bars())
        result = Result(
            "bars", bars, "Bars", "Lorem.", arrangement=Arrangement.Panels, rows=2
        )
        outline = Outline([result])
        run = Run(Plan(numbers, outline.steps()), [1, 2], OnFailure.Record)
        entry = create_laid_out(outline, run)[0][0]

        assert isinstance(entry, ResultEntry)
        assert entry.name == "bars"
        assert entry.title == "Bars"
        assert entry.description == "Lorem."
        assert entry.arrangement is Arrangement.Panels
        assert entry.rows == 2
        assert entry.steps == [1]
        assert [keyed.key for keyed in create_keyed_results(entry)] == ["low", "high"]

    def test_without_title(self) -> None:
        numbers = Inputs[Numbers]()
        outline = Outline([Result("total", numbers.then(Total()))])

        assert create_entries(numbers, [], outline, [1, 2])[0] == [
            ResultEntry(ResultRecord(("total",), None, None, [0], 3))
        ]

    def test_description_with_references(self) -> None:
        numbers = Inputs[Numbers]()
        table = Result("table", numbers.then(Total()), "Table")
        concept = Key[int]()
        concepts = Section.by_key(
            "concepts",
            concept,
            [Result("total", numbers.then(ByConcept()).each(Total())[concept])],
            description=["Every concept, after ", reference(table), "."],
        )
        chart = Result(
            "chart",
            numbers.then(Total()),
            "Chart",
            ["The numbers are in ", reference(table, "the table"), "."],
        )
        section: Section[Shown] = Section(
            "sizes",
            [chart, table],
            description=["See ", reference(concepts), " for every concept."],
        )
        outline = Outline([section, concepts])
        entries = create_entries(numbers, [], outline, [1, 2])[0]
        sizes = entries[0]

        assert isinstance(sizes, SectionEntry)
        assert sizes.description == [
            "See ",
            Reference(("concepts",)),
            " for every concept.",
        ]
        assert sizes.entries[0].description == [
            "The numbers are in ",
            Reference(("sizes", "table"), "the table"),
            ".",
        ]
        assert entries[1].description == [
            "Every concept, after ",
            Reference(("sizes", "table")),
            ".",
        ]

    def test_invalid_description(self) -> None:
        outside = Result("outside", constant(1))

        with pytest.raises(
            ValueError, match=re.escape("Result('outside') is not in the outline")
        ):
            Outline([Section("a", [], description=["See ", reference(outside)])])

    def test_repr(self) -> None:
        assert repr(Result("count", constant(1))) == "Result('count')"


class TestSection(unittest.TestCase):
    def test_init(self) -> None:
        numbers = Inputs[Numbers]()
        section: Section[Shown] = Section(
            "sizes",
            [Result("total", numbers.then(Total())), Result(2024, constant("sit"))],
            "Sizes",
            "Lorem.",
            layout=Layout.Inline,
        )
        outline = Outline([section])

        assert create_entries(numbers, [section], outline, [1, 2])[0] == [
            SectionEntry(
                "sizes",
                "Sizes",
                "Lorem.",
                [
                    ResultEntry(ResultRecord(("sizes", "total"), None, None, [0], 3)),
                    ResultEntry(ResultRecord(("sizes", 2024), None, None, [], "sit")),
                ],
                layout=Layout.Inline,
            )
        ]

    def test_by_key(self) -> None:
        numbers = Inputs[Numbers]()
        by_concept = numbers.then(ByConcept())
        totals = by_concept.each(Total())
        halves = by_concept.each(lambda one: one.then(Halves()).each(TotalBelow(25)))
        only_first = by_concept.then(Function(lambda concepts: {5491: "first"}))
        concept = Key[int]()
        section = Section.by_key(
            "concepts",
            concept,
            [
                Result("total", totals[concept]),
                Result("only first", only_first[concept]),
                Section("detail", [Result("halves", halves[concept])]),
                Section("first", [Result("only first", only_first[concept])]),
            ],
            "Concepts",
            titles=constant({5491: "Appendectomy"}),
            layout=Layout.Appendix,
        )
        outline = Outline([section])
        entries, records = create_entries(numbers, [section], outline, [1, 2])
        entry = entries[0]

        assert isinstance(entry, SectionEntry)
        assert entry.by_key
        assert entry.layout is Layout.Appendix
        assert entry.title == "Concepts"
        assert [section.title for section in entry.entries] == ["Appendectomy", "5492"]
        assert create_names(entries) == [
            (
                "concepts",
                [
                    (
                        5491,
                        [
                            "total",
                            "only first",
                            ("detail", ["halves"]),
                            ("first", ["only first"]),
                        ],
                    ),
                    (5492, ["total", ("detail", ["halves"])]),
                ],
            )
        ]
        assert create_result_at(entry, 5491, "total").value() == 3
        assert create_result_at(entry, 5491, "detail", "halves").value() == {
            "low": 1,
            "high": 2,
        }
        assert create_result_at(entry, 5492, "detail", "halves").result == (
            KeyedResults([KeyedResult("low", 10), KeyedResult("high", 20)])
        )
        assert outline.read(records, totals) == {5491: 3, 5492: 30}
        assert outline.read(records, only_first) == {5491: "first"}
        assert outline.read(records, halves) == {
            5491: {"low": 1, "high": 2},
            5492: {"low": 10, "high": 20},
        }

    def test_by_key_with_failures(self) -> None:
        numbers = Inputs[Numbers]()
        by_concept = numbers.then(ByConcept())
        totals = by_concept.each(TotalBelow(25))
        failing = by_concept.then(Raises()).then(
            Function(lambda number: {5491: number})
        )
        concept = Key[int]()
        section = Section.by_key(
            "concepts",
            concept,
            [Result("total", totals[concept]), Result("failing", failing[concept])],
        )
        outline = Outline([section])
        entries, records = create_entries(numbers, [section], outline, [1, 2])
        entry = entries[0]

        assert isinstance(entry, SectionEntry)
        assert create_result_at(entry, 5491, "total").value() == 3
        assert create_result_at(entry, 5492, "total").result == NotComputed(1, (5492,))
        assert create_result_at(entry, 5492, "failing").result == NotComputed(2)

        with pytest.raises(NoResultError, match=re.escape("'total' was not computed")):
            outline.read(records, totals)

    def test_by_key_without_keys(self) -> None:
        numbers = Inputs[Numbers]()
        failing = numbers.then(Raises()).then(Function(lambda number: {"a": number}))
        empty = numbers.then(Function(lambda value: {"a": 1} if value else {}))
        part = Key[str]()
        section = Section.by_key(
            "parts",
            part,
            [Result("failing", failing[part]), Result("empty", empty[part])],
        )
        outline = Outline([section])
        entries, records = create_entries(numbers, [section], outline, [])
        entry = entries[0]

        assert isinstance(entry, SectionEntry)
        assert not entry.by_key
        assert create_names(entries) == [("parts", ["failing", "empty"])]
        assert create_result_at(entry, "empty").keys == ()
        assert create_result_at(entry, "empty").result == KeyedResults([])
        assert outline.read(records, empty) == {}

        with pytest.raises(
            NoResultError, match=re.escape("'failing' was not computed")
        ):
            outline.read(records, failing)

    def test_by_two_keys_without_keys_at_the_inner_level(self) -> None:
        numbers = Inputs[Numbers]()
        nested = numbers.then(GroupedOutsideEmpty())
        hospital = Key[str]()
        ward = Key[str]()
        hospitals_first = Section.by_key(
            "hospitals",
            hospital,
            [Section.by_key("wards", ward, [Result("nested", nested[hospital][ward])])],
        )
        wards_first = Section.by_key(
            "wards",
            ward,
            [
                Section.by_key(
                    "hospitals", hospital, [Result("nested", nested[hospital][ward])]
                )
            ],
        )

        for section, names in [
            (hospitals_first, [("hospitals", [("a", [("wards", ["nested"])])])]),
            (wards_first, [("wards", [("hospitals", [("a", ["nested"])])])]),
        ]:
            outline = Outline([section])
            entries, records = create_entries(numbers, [section], outline, [1])

            assert create_names(entries) == names
            assert outline.read(records, nested) == GroupedValue({"a": {}})

    def test_by_key_of_sections_without_keys(self) -> None:
        numbers = Inputs[Numbers]()
        failing = numbers.then(Raises()).then(Function(lambda number: {"a": number}))
        part = Key[str]()
        section = Section.by_key(
            "parts", part, [Section("detail", [Result("failing", failing[part])])]
        )
        outline = Outline([section])
        entries, records = create_entries(numbers, [section], outline, [])

        assert entries == [
            SectionEntry(
                "parts",
                "parts",
                None,
                [
                    SectionEntry(
                        "detail",
                        "detail",
                        None,
                        [
                            ResultEntry(
                                ResultRecord(
                                    ("parts", "detail", "failing"),
                                    None,
                                    None,
                                    [1],
                                    NotComputed(0),
                                )
                            )
                        ],
                    )
                ],
            )
        ]

        with pytest.raises(
            NoResultError, match=re.escape("'failing' was not computed")
        ):
            outline.read(records, failing)

    def test_by_key_without_titles(self) -> None:
        numbers = Inputs[Numbers]()
        totals = numbers.then(ByConcept()).each(Total())
        titles = numbers.then(Raises()).then(Function(lambda number: {5491: "sit"}))
        concept = Key[int]()
        section = Section.by_key(
            "concepts", concept, [Result("total", totals[concept])], titles=titles
        )
        outline = Outline([section])
        entries, records = create_entries(numbers, [section], outline, [1, 2])
        entry = entries[0]

        assert isinstance(entry, SectionEntry)
        assert [section.title for section in entry.entries] == ["5491", "5492"]
        assert outline.read(records, totals) == {5491: 3, 5492: 30}

    def test_by_key_with_titles_of_some_keys(self) -> None:
        numbers = Inputs[Numbers]()
        hospital = Key[str]()
        titles = (
            constant({"North": [1], "South": [9]})
            .each(TotalBelow(5))
            .each(Function(lambda total: f"Hospital {total}"))
        )
        section = Section.by_key(
            "hospitals",
            hospital,
            [Result("count", constant({"North": 2, "South": 3})[hospital])],
            titles=titles,
        )
        outline = Outline([section])
        entry = create_entries(numbers, [section], outline, [1])[0][0]

        assert isinstance(entry, SectionEntry)
        assert create_titles(entry) == ["Hospital 1", "South"]

    def test_by_key_inside_by_key(self) -> None:
        numbers = Inputs[Numbers]()
        by_half = numbers.then(Halves()).each(ByConcept())
        totals = by_half.each(lambda concepts: concepts.each(Total()))
        concept = Key[int]()
        half = Key[str]()
        inner = Section.by_key("halves", half, [Result("total", totals[half][concept])])
        outer = Section.by_key("concepts", concept, [inner])
        outline = Outline([outer])
        entries, records = create_entries(numbers, [outer], outline, [1, 2])

        assert create_names(entries) == [
            (
                "concepts",
                [
                    (5491, [("halves", [("low", ["total"]), ("high", ["total"])])]),
                    (5492, [("halves", [("low", ["total"]), ("high", ["total"])])]),
                ],
            )
        ]
        assert outline.read(records, totals) == {
            "low": {5491: 1, 5492: 10},
            "high": {5491: 2, 5492: 20},
        }

    def test_by_key_inside_by_key_in_order(self) -> None:
        numbers = Inputs[Numbers]()
        hospital = Key[str]()
        ward = Key[int]()
        per_hospital = constant({"North": 3, "South": 1})
        patients = constant({"North": {1: 2, 2: 1}, "South": {3: 1}})
        overall = constant(4)
        ward_names = constant({"North": {1: "Ward one"}, "South": {3: "Ward three"}})
        section = Section.by_key(
            "hospitals",
            hospital,
            [
                Result("patients", per_hospital[hospital]),
                Section.by_key(
                    "wards",
                    ward,
                    [
                        Result("patients", patients[hospital][ward]),
                        Result("overall", overall),
                    ],
                    titles=ward_names[hospital],
                ),
            ],
            titles=constant({"North": "Hospital North"}),
        )
        outline = Outline([section])
        entries, records = create_entries(numbers, [section], outline, [])
        entry = entries[0]

        assert isinstance(entry, SectionEntry)
        assert create_names(entries) == [
            (
                "hospitals",
                [
                    (
                        "North",
                        [
                            "patients",
                            (
                                "wards",
                                [
                                    (1, ["patients", "overall"]),
                                    (2, ["patients", "overall"]),
                                ],
                            ),
                        ],
                    ),
                    ("South", ["patients", ("wards", [(3, ["patients", "overall"])])]),
                ],
            )
        ]
        assert create_titles(entry) == ["Hospital North", "South"]
        assert create_titles(entry, "North", "wards") == ["Ward one", "2"]
        assert create_titles(entry, "South", "wards") == ["Ward three"]
        assert create_result_at(entry, "North", "wards", 2, "patients").value() == 1
        assert create_result_at(entry, "South", "wards", 3, "overall").value() == 4
        assert outline.read(records, patients) == {
            "North": {1: 2, 2: 1},
            "South": {3: 1},
        }
        assert outline.read(records, per_hospital) == {"North": 3, "South": 1}
        assert outline.read(records, overall) == 4

    def test_by_key_on_the_diagonal(self) -> None:
        numbers = Inputs[Numbers]()
        ward = Key[int]()
        pairs = constant({1: {1: 11, 2: 12}, 2: {1: 21}, 3: {3: 33}})
        section = Section.by_key("wards", ward, [Result("same", pairs[ward][ward])])
        outline = Outline([section])
        entries, records = create_entries(numbers, [section], outline, [])

        assert create_names(entries) == [("wards", [(1, ["same"]), (3, ["same"])])]
        assert outline.read(records, pairs) == {
            1: {1: 11, 2: 12},
            2: {1: 21},
            3: {3: 33},
        }

    def test_by_key_of_empty_results(self) -> None:
        numbers = Inputs[Numbers]()
        part = Key[str]()
        empty: Step[Mapping[str, int]] = constant({})
        section = Section.by_key("parts", part, [Result("count", empty[part])])
        outline = Outline([section])

        entries, records = create_entries(numbers, [section], outline, [])

        assert entries == [
            SectionEntry("parts", "parts", None, [ResultEntry(records[0])])
        ]
        assert records[0].result == KeyedResults([])

    def test_by_key_of_empty_results_inside_by_key(self) -> None:
        numbers = Inputs[Numbers]()
        hospital = Key[str]()
        ward = Key[int]()
        per_hospital = constant({"North": 3, "South": 1, "East": 2})
        patients: Step[Mapping[str, Mapping[int, int]]] = constant(
            {"North": {1: 2}, "South": {}}
        )

        for beside, names in [
            ([], ["patients"]),
            ([Result("hospital", per_hospital[hospital])], ["patients", "hospital"]),
        ]:
            section = Section.by_key(
                "hospitals",
                hospital,
                [
                    Result("patients", per_hospital[hospital]),
                    Section.by_key(
                        "wards",
                        ward,
                        [Result("patients", patients[hospital][ward]), *beside],
                    ),
                ],
            )
            outline = Outline([section])

            assert create_names(create_entries(numbers, [], outline, [])[0]) == [
                (
                    "hospitals",
                    [
                        ("North", ["patients", ("wards", [(1, names)])]),
                        ("South", ["patients", ("wards", ["patients"])]),
                        ("East", ["patients"]),
                    ],
                )
            ]

    def test_repr(self) -> None:
        assert repr(Section("sizes", [Result("count", constant(1))])) == (
            "Section('sizes', members=1)"
        )


class TestFailed(unittest.TestCase):
    def test_init(self) -> None:
        failed = Failed("lorem.Draw", ("real",), create_failure(), [Reference(("a",))])

        assert failed.analytic == "lorem.Draw"
        assert failed.keys == ("real",)
        assert failed.failure == create_failure()
        assert failed.results == [Reference(("a",))]

    def test_results(self) -> None:
        failed = Failed("lorem.Draw", (), create_failure(), [Reference(("a",))])

        failed.results.clear()

        assert failed.results == [Reference(("a",))]

    def test_eq(self) -> None:
        failed = Failed("lorem.Draw", (), create_failure(), [])

        assert failed == Failed("lorem.Draw", (), create_failure(), [])
        assert failed != Failed("lorem.Count", (), create_failure(), [])
        assert failed != Failed("lorem.Draw", ("real",), create_failure(), [])
        assert failed != Failed("lorem.Draw", (), create_failure(), [Reference(())])
        assert failed != "lorem.Draw"

    def test_repr(self) -> None:
        assert repr(Failed("lorem.Draw", (), create_failure(), [])) == (
            "Failed('lorem.Draw', results=0)"
        )


class TestReference(unittest.TestCase):
    def test_reference(self) -> None:
        numbers = Inputs[Numbers]()
        result = Result("total", numbers.then(Total()))
        section: Section[Shown] = Section("sizes", [result])
        rows = combine(reference(section), reference(result, "the total")).then(Rows())
        outline = Outline([section, Result("rows", rows)])
        records = create_entries(numbers, [], outline, [1, 2])[1]

        assert outline.read(records, rows) == Table(
            ["where"],
            [[Reference(("sizes",))], [Reference(("sizes", "total"), "the total")]],
        )

    def test_invalid_reference(self) -> None:
        numbers = Inputs[Numbers]()
        outside = Result("total", numbers.then(Total()))
        outline = Outline([Result("where", reference(outside).then(Function(str)))])

        with pytest.raises(
            ValueError, match=re.escape("Result('total') is not in the outline")
        ):
            outline.check(Plan(numbers, outline.steps()))

    def test_reference_inside_by_key(self) -> None:
        numbers = Inputs[Numbers]()
        concept = Key[int]()
        totals = numbers.then(ByConcept()).each(Total())
        inside = Result("total", totals[concept])
        concepts = Section.by_key("concepts", concept, [inside])
        outline = Outline(
            [concepts, Result("where", reference(inside).then(Function(str)))]
        )
        message = re.escape(
            "the reference of Result('total') cannot be taken, because it is inside "
            "section by key ('concepts',); take the reference of that section"
        )

        with pytest.raises(ValueError, match=message):
            outline.check(Plan(numbers, outline.steps()))

        with pytest.raises(ValueError, match=message):
            Outline(
                [
                    Section.by_key("concepts", concept, [inside]),
                    Section("about", [], description=["See ", reference(inside)]),
                ]
            )


class TestFailures(unittest.TestCase):
    def test_failures(self) -> None:
        numbers = Inputs[Numbers]()
        failing = numbers.then(Raises())
        by_half = numbers.then(Halves()).each(TotalBelow(5))
        whole = Result("whole", failing)
        timing: Section[Shown] = Section(
            "timing",
            [
                Result("after", failing.then(Add(1))),
                Result("by half", by_half),
                Result("fine", numbers.then(Total())),
                Result("given", constant(1)),
            ],
        )
        everything = failures(whole, timing)
        only_timing = failures(timing)
        outline = Outline(
            [
                whole,
                timing,
                Result("failed", everything.then(Function(len))),
                Result("failed in timing", only_timing.then(Function(len))),
            ]
        )
        plan = Plan(
            numbers, {**outline.steps(), **create_targets(everything, only_timing)}
        )
        outline.check(plan)
        run = Run(plan, [1, 2, 3, 4], OnFailure.Record, outline=outline)

        assert run.outcome(everything) == [
            Failed(
                "tests.evaluation._fixtures.Raises",
                (),
                run.failure(NotComputed(0)),
                [Reference(("whole",)), Reference(("timing", "after"))],
            ),
            Failed(
                "tests.evaluation._fixtures.TotalBelow",
                ("high",),
                run.failure(NotComputed(3, ("high",))),
                [Reference(("timing", "by half"))],
            ),
        ]
        timing_failures = run.outcome(only_timing)

        assert isinstance(timing_failures, list)
        assert [len(failed.results) for failed in timing_failures] == [1, 1]

    def test_failures_of_titles(self) -> None:
        numbers = Inputs[Numbers]()
        totals = numbers.then(ByConcept()).each(Total())
        titles = numbers.then(Raises()).then(Function(lambda number: {5491: "sit"}))
        concept = Key[int]()
        section = Section.by_key(
            "concepts", concept, [Result("total", totals[concept])], titles=titles
        )
        outer = Section("outer", [section])
        failed = failures(outer)
        outline = Outline([outer, Result("failed", failed.then(Function(len)))])
        run = Run(
            Plan(numbers, {**outline.steps(), **create_targets(failed)}),
            [1],
            OnFailure.Record,
            outline=outline,
        )
        outcome = run.outcome(failed)

        assert isinstance(outcome, list)
        assert len(outcome) == 1
        assert outcome[0].failure.message == "sit"
        assert outcome[0].results == [Reference(("outer", "concepts"))]

    def test_failures_of_titles_of_one_key(self) -> None:
        numbers = Inputs[int]()
        hospital = Key[str]()
        titles = (
            constant({"North": [1], "South": [9]})
            .each(TotalBelow(5))
            .each(Function(str))
        )
        extras = constant({"North": 1})
        hospitals = Section.by_key(
            "hospitals",
            hospital,
            [
                Result("count", constant({"North": 2, "South": 3})[hospital]),
                Section("extra", [Result("extra", extras[hospital])]),
            ],
            titles=titles,
        )
        failed = failures(hospitals)
        outline = Outline([hospitals])
        run = Run(
            Plan(numbers, {**outline.steps(), **create_targets(failed)}),
            1,
            OnFailure.Record,
            outline=outline,
        )
        outcome = run.outcome(failed)

        assert isinstance(outcome, list)
        assert len(outcome) == 1
        assert outcome[0].keys == ("South",)
        assert outcome[0].results == [Reference(("hospitals",))]

    def test_failures_of_section_without_keys(self) -> None:
        numbers = Inputs[int]()
        hospital = Key[str]()
        counts = numbers.then(Raises()).then(Function(lambda number: {"a": number}))
        hospitals = Section.by_key(
            "hospitals", hospital, [Result("count", counts[hospital])]
        )
        failed = failures(hospitals)
        outline = Outline([hospitals])
        run = Run(
            Plan(numbers, {**outline.steps(), **create_targets(failed)}),
            1,
            OnFailure.Record,
            outline=outline,
        )
        outcome = run.outcome(failed)

        assert isinstance(outcome, list)
        assert len(outcome) == 1
        assert outcome[0].results == [Reference(("hospitals", "count"))]

    def test_failures_inside_by_key(self) -> None:
        numbers = Inputs[Numbers]()
        concept = Key[int]()
        inside = Result("total", numbers.then(ByConcept()).each(Total())[concept])
        concepts = Section.by_key("concepts", concept, [inside])
        outline = Outline(
            [concepts, Result("failed", failures(inside).then(Function(len)))]
        )

        with pytest.raises(
            ValueError,
            match=re.escape(
                "the failures of Result('total') cannot be taken, because it is "
                "inside section by key ('concepts',); take the failures of that "
                "section"
            ),
        ):
            outline.check(Plan(numbers, outline.steps()))


class TestOutline(unittest.TestCase):
    def test_invalid_init(self) -> None:
        result = Result("count", constant(1))

        with pytest.raises(
            ValueError, match=re.escape("name 'count' is already taken in the outline")
        ):
            Outline([result, Result("count", constant(2))])

        with pytest.raises(
            ValueError,
            match=re.escape("name 'count' is already taken in section ('a', 'b')"),
        ):
            Outline(
                [Section("a", [Section("b", [result, Result("count", constant(2))])])]
            )

        with pytest.raises(
            ValueError, match=re.escape("Result('count') is in the outline twice")
        ):
            Outline([result, Section("section", [result])])

        part = Key[str]()

        with pytest.raises(
            ValueError,
            match=re.escape("no result in section ('parts',) is indexed with its key"),
        ):
            Outline([Section.by_key("parts", part, [Section("empty", [])])])

        with pytest.raises(
            ValueError,
            match=re.escape("no result in section ('parts',) is indexed with its key"),
        ):
            Outline(
                [Section.by_key("parts", part, [Result("count", constant({"a": 1}))])]
            )

    def test_invalid_indexing(self) -> None:
        hospital = Key[str]()
        ward = Key[int]()
        per_hospital = constant({"North": 3})
        pairs = constant({1: {1: 11}})

        with pytest.raises(
            ValueError,
            match=re.escape(
                "result ('leaked',) is indexed with the key of section "
                "('hospitals',) but not inside it"
            ),
        ):
            Outline(
                [
                    Section.by_key(
                        "hospitals", hospital, [Result("count", per_hospital[hospital])]
                    ),
                    Result("leaked", per_hospital[hospital]),
                ]
            )

        with pytest.raises(
            ValueError,
            match=re.escape(
                "result ('wards', 'pair') is indexed with the key of a section but "
                "not inside it"
            ),
        ):
            Outline(
                [
                    Section.by_key(
                        "wards", ward, [Result("pair", pairs[ward][Key[int]()])]
                    )
                ]
            )

        with pytest.raises(
            ValueError,
            match=re.escape(
                "the titles of section ('wards',) are indexed with the key of "
                "section ('hospitals',) but not inside it"
            ),
        ):
            Outline(
                [
                    Section.by_key(
                        "hospitals", hospital, [Result("count", per_hospital[hospital])]
                    ),
                    Section.by_key(
                        "wards",
                        ward,
                        [Result("same", pairs[ward][ward])],
                        titles=constant({"North": {1: "One"}})[hospital],
                    ),
                ]
            )

        with pytest.raises(
            ValueError,
            match=re.escape(
                "section ('wards', 'again') takes the key of a section around it"
            ),
        ):
            Outline(
                [
                    Section.by_key(
                        "wards",
                        ward,
                        [
                            Section.by_key(
                                "again", ward, [Result("same", pairs[ward][ward])]
                            )
                        ],
                    )
                ]
            )

    def test_steps(self) -> None:
        titles = constant({"a": "A"})
        first, second = constant({"a": 1}), constant(2)
        part = Key[str]()
        section = Section.by_key(
            "parts", part, [Result("first", first[part])], titles=titles
        )

        again = Result("again", second)
        outline = Outline([section, Result("second", second), Section("more", [again])])

        assert outline.steps() == {
            titles: "the titles of section ('parts',)",
            first: "result ('parts', 'first')",
            second: "result ('second',)",
        }

    def test_invalid_keys(self) -> None:
        numbers = Inputs[Numbers]()
        kinds = combine({Kind.Low: numbers.then(Total())})
        stored = "has the key <Kind.Low: 'low'>, which a report cannot store"

        with pytest.raises(ValueError, match=re.escape(f"Result('kinds') {stored}")):
            create_entries(numbers, [], Outline([Result("kinds", kinds)]), [1])

    def test_read(self) -> None:
        numbers = Inputs[Numbers]()
        total = numbers.then(Total())
        inside = Result("total", total)
        outline = Outline([Section("sizes", [inside]), Result("again", total)])
        records = create_entries(numbers, [], outline, [1, 2])[1]

        assert outline.read(records, total) == 3

    def test_read_grouped(self) -> None:
        record = Inputs[MedRecord]()
        counts = record.then(Query(BY_SEX.count()))
        by_ward = record.then(Query(BY_SEX_AND_WARD.count()))
        named = combine({"grouped": counts, "plain": constant({"all": 3})})
        sex = Key[Value]()
        name = Key[str]()
        outline = Outline(
            [
                Result("counts", counts),
                Section.by_key("by sex", sex, [Result("by ward", by_ward[sex])]),
                Section.by_key("by name", name, [Result("named", named[name])]),
            ]
        )
        records = create_patient_entries(record, outline)[1]

        read_counts = outline.read(records, counts)
        read_by_ward = outline.read(records, by_ward)
        read_named = outline.read(records, named)

        assert isinstance(read_counts, GroupedValue)
        assert read_counts == GroupedValue({"f": 2, "m": 1})
        assert isinstance(read_by_ward, GroupedValue)
        assert all(isinstance(inner, GroupedValue) for inner in read_by_ward.values())
        assert read_by_ward == {"f": {"North": 1, "South": 1}, "m": {"North": 1}}
        assert type(read_named) is dict
        assert isinstance(read_named["grouped"], GroupedValue)
        assert type(read_named["plain"]) is dict
        assert read_named == {"grouped": {"f": 2, "m": 1}, "plain": {"all": 3}}

    def test_read_grouped_taken_apart(self) -> None:
        record = Inputs[MedRecord]()
        by_ward = record.then(Query(BY_SEX_AND_WARD.count()))
        sex = Key[Value]()
        ward = Key[Value]()
        outline = Outline(
            [
                Section.by_key(
                    "by ward",
                    ward,
                    [
                        Section.by_key(
                            "by sex", sex, [Result("count", by_ward[sex][ward])]
                        )
                    ],
                )
            ]
        )
        entries, records = create_patient_entries(record, outline)
        section = entries[0]
        count = outline.read(records, by_ward)

        assert isinstance(section, SectionEntry)

        counted = create_result_at(section, "North", "by sex", "f", "count")
        levels = counted.record.result

        assert counted.keys == ("f", "North")
        assert counted.result == 1
        assert isinstance(levels, KeyedResults)
        assert levels.grouped
        assert all(
            isinstance(keyed.result, KeyedResults) and keyed.result.grouped
            for keyed in levels.results
        )
        assert isinstance(count, GroupedValue)
        assert all(isinstance(inner, GroupedValue) for inner in count.values())
        assert count == {"f": {"North": 1, "South": 1}, "m": {"North": 1}}

    def test_read_as_computed(self) -> None:
        numbers = Inputs[Numbers]()
        grouped_inside = numbers.then(GroupedInside())
        grouped_outside = numbers.then(GroupedOutside())
        inside_part = Key[str]()
        outside_part = Key[str]()
        members = [
            Section.by_key(
                "inside", inside_part, [Result("total", grouped_inside[inside_part])]
            ),
            Section.by_key(
                "outside",
                outside_part,
                [Result("total", grouped_outside[outside_part])],
            ),
        ]
        outline = Outline(members)
        entries, records = create_entries(numbers, members, outline, [1, 2])
        inside, outside = entries
        read_inside = outline.read(records, grouped_inside)
        read_outside = outline.read(records, grouped_outside)

        assert isinstance(inside, SectionEntry)
        assert isinstance(outside, SectionEntry)
        assert create_result_at(inside, "a", "total").result == KeyedResults(
            [KeyedResult("x", 3)], grouped=True
        )
        assert create_result_at(outside, "a", "total").result == KeyedResults(
            [KeyedResult("x", 3)]
        )
        assert type(read_inside) is dict
        assert isinstance(read_inside["a"], GroupedValue)
        assert read_inside == {"a": {"x": 3}}
        assert isinstance(read_outside, GroupedValue)
        assert type(read_outside["a"]) is dict
        assert read_outside == {"a": {"x": 3}}

    def test_own_by_key(self) -> None:
        numbers = Inputs[Numbers]()
        tally = numbers.then(
            Function(lambda value: Tally({"low": min(value), "high": max(value)}))
        )
        parted = numbers.then(Function(lambda value: Tally({"all": sum(value)})))
        added = tally.each(Add(1))
        part = Key[str]()
        members = [
            Result("tally", tally),
            Result("added", added),
            Section.by_key("by part", part, [Result("part", parted[part])]),
        ]
        outline = Outline(members)
        entries, records = create_entries(numbers, members, outline, [1, 2])
        entry = entries[0]
        section = entries[2]

        assert isinstance(entry, ResultEntry)
        assert isinstance(section, SectionEntry)
        assert create_keyed_results(entry) == [
            KeyedResult("low", 1),
            KeyedResult("high", 2),
        ]
        assert entry.result == KeyedResults(
            [KeyedResult("low", 1), KeyedResult("high", 2)]
        )
        assert [inside.name for inside in section.entries] == ["all"]
        assert outline.read(records, tally) == {"low": 1, "high": 2}
        assert outline.read(records, added) == {"low": 2, "high": 3}
        assert outline.read(records, parted) == {"all": 3}

    def test_tally(self) -> None:
        tally = Tally({"low": 1})

        assert tally["low"] == 1
        assert tally.get("low") == 1
        assert tally.get("high") is None
        assert list(tally) == ["low"]
        assert len(tally) == 1
        assert "low" in tally
        assert list(tally.keys()) == ["low"]
        assert list(tally.values()) == [1]
        assert list(tally.items()) == [("low", 1)]

    def test_invalid_read(self) -> None:
        numbers = Inputs[Numbers]()
        total = numbers.then(Total())
        outline = Outline([Result("total", total)])

        with pytest.raises(
            ValueError, match=re.escape("the step is not reported in this evaluation")
        ):
            outline.read([], numbers.then(Total()))

        with pytest.raises(
            NoResultError, match=re.escape("'total' is not in the report")
        ):
            outline.read([], total)


if __name__ == "__main__":
    unittest.main()
