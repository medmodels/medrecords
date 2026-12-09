import json
import re
import unittest
from datetime import timedelta

import pytest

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
    StepRecord,
    StepRun,
)
from medrecords.evaluation.query.grouped import GroupedValue
from medrecords.evaluation.values._json import JsonObject
from medrecords.evaluation.values.chart import Arrangement
from medrecords.evaluation.values.measurement import Measurement
from medrecords.evaluation.values.reference import Reference
from medrecords.evaluation.values.table import Table
from medrecords.evaluation.values.text import Text

from ._fixtures import (
    SINCE,
    SINCE_DOCUMENT,
    create_failure,
    create_keyed_entry,
    create_keyed_record,
    create_measurement_document,
    create_result_at,
    create_result_entry,
    create_result_record,
    create_result_records,
    create_section_entry,
    create_steps,
)


def create_object(content: object) -> JsonObject:
    return JsonObject(json.loads(json.dumps(content)), "report")


class TestFailure(unittest.TestCase):
    def test_init(self) -> None:
        failure = create_failure()

        assert failure.exception_type == "builtins.ValueError"
        assert failure.message == "sit"
        assert failure.traceback == "Traceback\nValueError: sit\n"

    def test_from_exception(self) -> None:
        try:
            msg = "sit"
            raise ValueError(msg)
        except ValueError as error:
            failure = Failure._from_exception(error)

        assert failure.exception_type == "builtins.ValueError"
        assert failure.message == "sit"
        assert failure.traceback.startswith("Traceback")
        assert failure.traceback.endswith("ValueError: sit\n")

    def test_from_document(self) -> None:
        document = create_object(create_failure()._to_document())

        assert Failure._from_document(document) == create_failure()

    def test_to_document(self) -> None:
        assert create_failure()._to_document() == {
            "kind": "failure",
            "exception_type": "builtins.ValueError",
            "message": "sit",
            "traceback": "Traceback\nValueError: sit\n",
        }

    def test_eq(self) -> None:
        assert create_failure() == create_failure()
        assert create_failure() != Failure("builtins.ValueError", "amet", "")
        assert create_failure() != "sit"

    def test_repr(self) -> None:
        assert repr(create_failure()) == "Failure(builtins.ValueError: sit)"


class TestNotComputed(unittest.TestCase):
    def test_init(self) -> None:
        assert NotComputed(2).step == 2
        assert NotComputed(2).keys == ()
        assert NotComputed(2, ("real", 1)).keys == ("real", 1)

    def test_from_document(self) -> None:
        document = create_object({"step": 2, "keys": ["real", SINCE_DOCUMENT]})

        assert NotComputed._from_document(document) == NotComputed(2, ("real", SINCE))

    def test_to_document(self) -> None:
        assert NotComputed(2, ("real", SINCE))._to_document() == {
            "kind": "not_computed",
            "step": 2,
            "keys": ["real", SINCE_DOCUMENT],
        }

    def test_eq(self) -> None:
        assert NotComputed(2, ("real",)) == NotComputed(2, ("real",))
        assert NotComputed(2, ("real",)) != NotComputed(1, ("real",))
        assert NotComputed(2, ("real",)) != NotComputed(2)
        assert NotComputed(2) != 2

    def test_hash(self) -> None:
        assert hash(NotComputed(2, ("real",))) == hash(NotComputed(2, ("real",)))
        assert len({NotComputed(2), NotComputed(2), NotComputed(1)}) == 2

    def test_repr(self) -> None:
        assert repr(NotComputed(2, ("real",))) == "NotComputed(step=2, keys=('real',))"


class TestStepRun(unittest.TestCase):
    def test_init(self) -> None:
        run = StepRun(("real",), timedelta(seconds=1), create_failure())

        assert run.keys == ("real",)
        assert run.duration == timedelta(seconds=1)
        assert run.failure == create_failure()

    def test_from_document(self) -> None:
        completed = create_object({"keys": [], "duration": 1.5, "failure": None})
        failed = create_object(
            {
                "keys": ["real"],
                "duration": 1.5,
                "failure": create_failure()._to_document(),
            }
        )

        assert StepRun._from_document(completed) == StepRun(
            (), timedelta(seconds=1.5), None
        )
        assert StepRun._from_document(failed) == StepRun(
            ("real",), timedelta(seconds=1.5), create_failure()
        )

    def test_to_document(self) -> None:
        assert StepRun((), timedelta(seconds=1.5), None)._to_document() == {
            "keys": [],
            "duration": 1.5,
            "failure": None,
        }
        assert StepRun(
            ("real",), timedelta(seconds=1.5), create_failure()
        )._to_document() == {
            "keys": ["real"],
            "duration": 1.5,
            "failure": create_failure()._to_document(),
        }

    def test_eq(self) -> None:
        run = StepRun((), timedelta(seconds=1), None)

        assert run == StepRun((), timedelta(seconds=1), None)
        assert run != StepRun(("real",), timedelta(seconds=1), None)
        assert run == StepRun((), timedelta(seconds=2), None)
        assert run != StepRun((), timedelta(seconds=1), create_failure())
        assert run != "run"

    def test_repr(self) -> None:
        assert repr(StepRun(("real",), timedelta(seconds=1), None)) == (
            "StepRun(('real',), completed in 0:00:01)"
        )
        assert repr(StepRun((), timedelta(seconds=1), create_failure())) == (
            "StepRun((), failed in 0:00:01)"
        )


class TestStepRecord(unittest.TestCase):
    def test_init(self) -> None:
        step = create_steps()[1]

        assert step.analytic == "lorem.Count"
        assert step.parameters == {}
        assert step.inputs == [0]
        assert step.runs == [
            StepRun(("real",), timedelta(seconds=0.5), None),
            StepRun(("synthetic",), timedelta(seconds=0.25), create_failure()),
        ]
        assert create_steps()[0].parameters == {"seed": 7}

    def test_failure(self) -> None:
        step = create_steps()[1]

        assert step.failure(("synthetic",)) == create_failure()

        with pytest.raises(
            ValueError, match=re.escape("lorem.Count did not fail under ('real',)")
        ):
            step.failure(("real",))

    def test_parameters(self) -> None:
        step = StepRecord("lorem.Draw", {"groups": ["sit"]}, [], [])

        step.parameters["groups"] = []

        assert step.parameters == {"groups": ["sit"]}

    def test_inputs(self) -> None:
        step = create_steps()[1]

        step.inputs.append(1)

        assert step.inputs == [0]

    def test_runs(self) -> None:
        step = create_steps()[0]

        step.runs.clear()

        assert len(step.runs) == 1

    def test_from_document(self) -> None:
        for step in create_steps():
            assert StepRecord._from_document(create_object(step._to_document())) == step

    def test_to_document(self) -> None:
        assert create_steps()[0]._to_document() == {
            "analytic": "lorem.Draw",
            "parameters": {"seed": 7},
            "inputs": [],
            "runs": [{"keys": [], "duration": 1.0, "failure": None}],
        }

    def test_eq(self) -> None:
        step = create_steps()[0]

        assert step == create_steps()[0]
        assert step != StepRecord("lorem.Other", {"seed": 7}, [], step.runs)
        assert step != StepRecord("lorem.Draw", {}, [], step.runs)
        assert step != StepRecord("lorem.Draw", {"seed": 7}, [1], step.runs)
        assert step != StepRecord("lorem.Draw", {"seed": 7}, [], [])
        assert step != "lorem.Draw"

    def test_repr(self) -> None:
        assert repr(create_steps()[1]) == "StepRecord('lorem.Count', runs=2)"


class TestKeyedResult(unittest.TestCase):
    def test_init(self) -> None:
        inner = KeyedResults([KeyedResult("x", 1)])

        assert KeyedResult("real", 3).key == "real"
        assert KeyedResult("real", 3).result == 3
        assert KeyedResult("real", NotComputed(1)).result == NotComputed(1)
        assert KeyedResult("real", inner).result == inner

    def test_from_document(self) -> None:
        document = create_object({"key": SINCE_DOCUMENT, "result": 3})
        nested = create_object(
            {
                "key": "real",
                "result": {"kind": "by_key", "grouped": True, "results": []},
            }
        )

        assert KeyedResult._from_document(document) == KeyedResult(SINCE, 3)
        assert KeyedResult._from_document(nested) == KeyedResult(
            "real", KeyedResults([], grouped=True)
        )

    def test_to_document(self) -> None:
        assert KeyedResult(SINCE, NotComputed(1))._to_document() == {
            "key": SINCE_DOCUMENT,
            "result": {"kind": "not_computed", "step": 1, "keys": []},
        }

    def test_eq(self) -> None:
        assert KeyedResult("real", 3) == KeyedResult("real", 3)
        assert KeyedResult("real", 3) != KeyedResult("control", 3)
        assert KeyedResult("real", 3) != KeyedResult("real", 4)
        assert KeyedResult("real", 3) != ("real", 3)

    def test_repr(self) -> None:
        assert repr(KeyedResult("real", 3)) == "KeyedResult('real', 3)"


class TestKeyedResults(unittest.TestCase):
    def test_init(self) -> None:
        results = KeyedResults([KeyedResult("real", 3)], grouped=True)

        assert results.grouped
        assert results.results == [KeyedResult("real", 3)]
        assert not KeyedResults([]).grouped

    def test_results(self) -> None:
        results = KeyedResults([KeyedResult("real", 3)])

        results.results.clear()

        assert results.results == [KeyedResult("real", 3)]

    def test_from_document(self) -> None:
        results = KeyedResults(
            [KeyedResult("f", KeyedResults([KeyedResult("x", 1)]))], grouped=True
        )

        assert (
            KeyedResults._from_document(create_object(results._to_document()))
            == results
        )

    def test_invalid_from_document(self) -> None:
        document = {"kind": "by_key", "grouped": 1, "results": []}

        with pytest.raises(
            ValueError, match=re.escape("expected a boolean at report.grouped")
        ):
            KeyedResults._from_document(create_object(document))

    def test_to_document(self) -> None:
        assert KeyedResults([KeyedResult("real", 3)], grouped=True)._to_document() == {
            "kind": "by_key",
            "grouped": True,
            "results": [{"key": "real", "result": 3}],
        }

    def test_eq(self) -> None:
        results = KeyedResults([KeyedResult("real", 3)], grouped=True)

        assert results == KeyedResults([KeyedResult("real", 3)], grouped=True)
        assert results != KeyedResults([KeyedResult("real", 3)])
        assert results != KeyedResults([], grouped=True)
        assert results != [KeyedResult("real", 3)]

    def test_repr(self) -> None:
        assert repr(KeyedResults([KeyedResult("real", 3)], grouped=True)) == (
            "KeyedResults([KeyedResult('real', 3)], grouped=True)"
        )


class TestResultRecord(unittest.TestCase):
    def test_init(self) -> None:
        record = create_result_record()
        keyed = create_keyed_record()

        assert record.path == ("dolor", "amet")
        assert record.title == "Amet"
        assert record.description == "Lorem ipsum."
        assert record.steps == [0]
        assert record.result == 15
        assert record.arrangement is None
        assert record.rows is None
        assert keyed.arrangement is Arrangement.Panels
        assert keyed.rows == 5
        assert keyed.result == KeyedResults(
            [
                KeyedResult("real", 3),
                KeyedResult("synthetic", NotComputed(1, ("synthetic",))),
            ],
            grouped=True,
        )

    def test_description(self) -> None:
        pieces = ["See ", Reference(("amet",), "the table")]
        record = ResultRecord(("text",), None, pieces, [], "sed")
        section = SectionEntry("dolor", "Dolor", pieces, [])

        pieces.append(".")
        description = record.description

        assert isinstance(description, list)

        description.clear()

        assert record.description == ["See ", Reference(("amet",), "the table")]
        assert section.description == ["See ", Reference(("amet",), "the table")]

    def test_steps(self) -> None:
        record = create_result_record()

        record.steps.append(1)

        assert record.steps == [0]

    def test_from_document(self) -> None:
        values = [
            1.5,
            SINCE,
            Table(["a"], [[1]]),
            Text(["Lorem ipsum."]),
            Measurement.from_proportion(1, 4),
            create_failure(),
            NotComputed(1, ("real",)),
        ]

        for value in values:
            record = ResultRecord(("amet",), "Amet", None, [1], value)

            assert (
                ResultRecord._from_document(create_object(record._to_document()))
                == record
            )

        written = ResultRecord(
            (SINCE, 1),
            None,
            ["See ", Reference(("dolor", 1), "the table"), "."],
            [1],
            2,
        )
        keyed = create_keyed_record()

        assert (
            ResultRecord._from_document(create_object(written._to_document()))
            == written
        )
        assert ResultRecord._from_document(create_object(keyed._to_document())) == keyed

    def test_invalid_from_document(self) -> None:
        unknown = {**create_result_record()._to_document(), "result": {"kind": "lorem"}}
        undescribed = {**create_result_record()._to_document(), "description": 1}

        with pytest.raises(
            ValueError, match=re.escape("expected a value at report.result")
        ):
            ResultRecord._from_document(create_object(unknown))

        with pytest.raises(
            ValueError,
            match=re.escape("expected a string or an array at report.description"),
        ):
            ResultRecord._from_document(create_object(undescribed))

    def test_to_document(self) -> None:
        assert create_result_record()._to_document() == {
            "path": ["dolor", "amet"],
            "title": "Amet",
            "description": "Lorem ipsum.",
            "steps": [0],
            "arrangement": None,
            "rows": None,
            "result": 15,
        }
        assert create_keyed_record()._to_document() == {
            "path": ["dolor", "by cohort"],
            "title": "By cohort",
            "description": None,
            "steps": [1],
            "arrangement": "panels",
            "rows": 5,
            "result": {
                "kind": "by_key",
                "grouped": True,
                "results": [
                    {"key": "real", "result": 3},
                    {
                        "key": "synthetic",
                        "result": {
                            "kind": "not_computed",
                            "step": 1,
                            "keys": ["synthetic"],
                        },
                    },
                ],
            },
        }
        assert (
            ResultRecord(
                ("share",), None, None, [], Measurement.from_proportion(1, 4)
            )._to_document()["result"]
            == create_measurement_document()
        )
        assert ResultRecord(
            ("share",), None, ["See ", Reference(("dolor",))], [], 1
        )._to_document()["description"] == [
            "See ",
            {"kind": "path", "names": ["dolor"], "text": None},
        ]

    def test_eq(self) -> None:
        record = create_result_record()

        assert record == create_result_record()
        assert record != ResultRecord(("elit",), "Amet", "Lorem ipsum.", [0], 15)
        assert record != ResultRecord(
            ("dolor", "amet"), "Elit", "Lorem ipsum.", [0], 15
        )
        assert record != ResultRecord(("dolor", "amet"), "Amet", None, [0], 15)
        assert record != ResultRecord(("dolor", "amet"), "Amet", "Lorem ipsum.", [], 15)
        assert record != ResultRecord(
            ("dolor", "amet"), "Amet", "Lorem ipsum.", [0], 25
        )
        assert record != ResultRecord(
            ("dolor", "amet"),
            "Amet",
            "Lorem ipsum.",
            [0],
            15,
            arrangement=Arrangement.Overlay,
        )
        assert record != ResultRecord(
            ("dolor", "amet"), "Amet", "Lorem ipsum.", [0], 15, rows=1
        )
        assert record != 15

    def test_repr(self) -> None:
        assert repr(create_result_record()) == "ResultRecord(('dolor', 'amet'), 15)"


class TestResultEntry(unittest.TestCase):
    def test_init(self) -> None:
        record = create_keyed_record()
        entry = ResultEntry(record, ["real"])

        assert entry.record is record
        assert entry.keys == ("real",)
        assert entry.name == "by cohort"
        assert entry.title == "By cohort"
        assert entry.description is None
        assert entry.steps == [1]
        assert entry.arrangement is Arrangement.Panels
        assert entry.rows == 5
        assert entry.result == 3
        assert create_result_entry().keys == ()
        assert create_result_entry().description == "Lorem ipsum."

    def test_result(self) -> None:
        nested = ResultRecord(
            ("nested",),
            None,
            None,
            [],
            KeyedResults(
                [
                    KeyedResult("a", KeyedResults([])),
                    KeyedResult("b", KeyedResults([KeyedResult("x", 1)])),
                ]
            ),
        )

        assert create_keyed_entry().result == create_keyed_record().result
        assert ResultEntry(nested, ["b"]).result == KeyedResults([KeyedResult("x", 1)])
        assert ResultEntry(nested, ["b", "x"]).result == 1
        assert ResultEntry(nested, ["a"]).result == KeyedResults([])

    def test_invalid_result(self) -> None:
        with pytest.raises(KeyError, match=re.escape("cannot find a result under 'x'")):
            _ = ResultEntry(create_keyed_record(), ["x"]).result

        with pytest.raises(KeyError, match=re.escape("3 has no results by key")):
            _ = ResultEntry(create_keyed_record(), ["real", "x"]).result

    def test_value(self) -> None:
        plain = ResultRecord(
            ("by cohort",), None, None, [], KeyedResults([KeyedResult("real", 3)])
        )
        nested = ResultRecord(
            ("nested",),
            None,
            None,
            [],
            KeyedResults(
                [
                    KeyedResult("a", KeyedResults([], grouped=True)),
                    KeyedResult("b", KeyedResults([KeyedResult("x", 1)])),
                ],
                grouped=True,
            ),
        )
        value = ResultEntry(nested).value()

        assert create_result_entry().value() == 15
        assert ResultEntry(create_keyed_record(), ["real"]).value() == 3
        assert type(ResultEntry(plain).value()) is dict
        assert ResultEntry(plain).value() == {"real": 3}
        assert isinstance(value, GroupedValue)
        assert isinstance(value["a"], GroupedValue)
        assert type(value["b"]) is dict
        assert value == {"a": {}, "b": {"x": 1}}

    def test_invalid_value(self) -> None:
        not_computed = ResultRecord(("amet",), "Amet", None, [0], NotComputed(0))

        with pytest.raises(NoResultError, match=re.escape("'amet' was not computed")):
            ResultEntry(not_computed).value()

        with pytest.raises(
            NoResultError,
            match=re.escape("'by cohort' was not computed under 'synthetic'"),
        ):
            create_keyed_entry().value()

        with pytest.raises(
            NoResultError,
            match=re.escape("'by cohort' was not computed under 'synthetic'"),
        ):
            ResultEntry(create_keyed_record(), ["synthetic"]).value()

    def test_from_document(self) -> None:
        record = create_keyed_record()
        entry = ResultEntry(record, ["real"])
        found = ResultEntry._from_document(
            create_object(entry._to_document()), {record.path: record}, ("dolor",)
        )

        assert found == entry
        assert found.record is record

    def test_invalid_from_document(self) -> None:
        record = create_keyed_record()

        with pytest.raises(
            ValueError,
            match=re.escape("no result is recorded for the entry at report"),
        ):
            ResultEntry._from_document(
                create_object(ResultEntry(record)._to_document()),
                {record.path: record},
                (),
            )

    def test_to_document(self) -> None:
        assert create_result_entry()._to_document() == {
            "kind": "result",
            "name": "amet",
            "keys": [],
        }
        assert ResultEntry(create_keyed_record(), [SINCE])._to_document() == {
            "kind": "result",
            "name": "by cohort",
            "keys": [SINCE_DOCUMENT],
        }

    def test_eq(self) -> None:
        entry = ResultEntry(create_keyed_record(), ["real"])

        assert entry == ResultEntry(create_keyed_record(), ["real"])
        assert entry != ResultEntry(create_keyed_record(), ["synthetic"])
        assert entry != ResultEntry(create_result_record(), ["real"])
        assert entry != 3

    def test_repr(self) -> None:
        assert repr(ResultEntry(create_keyed_record(), ["real"])) == (
            "ResultEntry('by cohort', keys=('real',))"
        )


class TestGroupEntry(unittest.TestCase):
    def test_init(self) -> None:
        section = create_section_entry()

        assert section.name == "dolor"
        assert section.title == "Dolor"
        assert section.description == "Sit amet."
        assert section.layout is Layout.Headed
        assert not section.by_key
        assert len(section.entries) == 3
        concepts = section.entry("concepts")

        assert isinstance(concepts, SectionEntry)
        assert concepts.layout is Layout.Appendix
        assert concepts.by_key

    def test_entries(self) -> None:
        section = create_section_entry()

        section.entries.clear()

        assert len(section.entries) == 3

    def test_entry(self) -> None:
        section = create_section_entry()
        concepts = section.entry("concepts")

        assert section.entry() is section
        assert section.entry("amet") == create_result_entry()
        assert isinstance(concepts, SectionEntry)
        assert [section.name for section in concepts.entries] == [5491, 5492]
        assert section.entry("concepts", 5491).title == "Appendectomy"
        assert create_result_at(section, "concepts", 5492, "count").value() == 4

    def test_invalid_entry(self) -> None:
        with pytest.raises(KeyError, match=re.escape("cannot find entry 'elit'")):
            create_section_entry().entry("elit")

        with pytest.raises(KeyError, match=re.escape("cannot find entry 'count'")):
            create_section_entry().entry("amet", "count")

    def test_from_document(self) -> None:
        section = create_section_entry()
        records = {record.path: record for record in create_result_records([section])}
        written = SectionEntry("dolor", "Dolor", ["See ", Reference(("amet",))], [])

        assert (
            SectionEntry._from_document(
                create_object(section._to_document()), records, (), of_key=False
            )
            == section
        )
        assert (
            SectionEntry._from_document(
                create_object(written._to_document()), {}, (), of_key=False
            )
            == written
        )

    def test_invalid_from_document(self) -> None:
        unknown = {
            **SectionEntry("dolor", "Dolor", None, [])._to_document(),
            "entries": [{"kind": "lorem"}],
        }

        with pytest.raises(
            ValueError, match=re.escape("expected an entry at report.entries[0]")
        ):
            SectionEntry._from_document(create_object(unknown), {}, (), of_key=False)

    def test_to_document(self) -> None:
        assert SectionEntry(
            "dolor",
            "Dolor",
            None,
            [create_result_entry()],
            layout=Layout.Hidden,
            by_key=True,
        )._to_document() == {
            "kind": "section",
            "name": "dolor",
            "title": "Dolor",
            "description": None,
            "layout": "hidden",
            "by_key": True,
            "entries": [create_result_entry()._to_document()],
        }

    def test_eq(self) -> None:
        section = SectionEntry("dolor", "Dolor", "Sit.", [create_result_entry()])

        assert section == SectionEntry(
            "dolor", "Dolor", "Sit.", [create_result_entry()]
        )
        assert section != SectionEntry("elit", "Dolor", "Sit.", [create_result_entry()])
        assert section != SectionEntry("dolor", "Elit", "Sit.", [create_result_entry()])
        assert section != SectionEntry("dolor", "Dolor", None, [create_result_entry()])
        assert section != SectionEntry("dolor", "Dolor", "Sit.", [])
        assert section != SectionEntry(
            "dolor", "Dolor", "Sit.", [create_result_entry()], layout=Layout.Inline
        )
        assert section != SectionEntry(
            "dolor", "Dolor", "Sit.", [create_result_entry()], by_key=True
        )
        assert section != "dolor"

    def test_repr(self) -> None:
        assert repr(create_section_entry()) == "SectionEntry('dolor', entries=3)"


if __name__ == "__main__":
    unittest.main()
