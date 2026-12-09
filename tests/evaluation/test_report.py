import json
import re
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from medrecords.evaluation.entry import NotComputed, ResultEntry, SectionEntry
from medrecords.evaluation.report import Report

from ._fixtures import (
    create_failure,
    create_report,
    create_result_at,
    create_result_entry,
    create_result_record,
    create_section_entry,
    create_steps,
    write_json,
)

STARTED = datetime(2026, 9, 2, 10, 0, tzinfo=timezone.utc)


def create_bare_report() -> Report:
    return Report(
        "lorem", None, [], [], [], STARTED, timedelta(seconds=2), version="0.4.0"
    )


class TestReport(unittest.TestCase):
    def test_init(self) -> None:
        report = create_report()
        bare = create_bare_report()

        assert report.name == "lorem"
        assert report.kind == "Sample report"
        assert report.description == "Ipsum dolor."
        assert report.parameters == {"seed": 7, "records": ["real", "synthetic"]}
        assert report.keys == ["real", "synthetic"]
        assert report.steps == create_steps()
        assert report.started_at == STARTED
        assert report.duration == timedelta(seconds=2)
        assert report.version == "0.4.0"
        assert [entry.name for entry in report.entries] == ["table", "dolor"]
        assert [result.path for result in report.results] == [
            ("table",),
            ("dolor", "amet"),
            ("dolor", "by cohort"),
            ("dolor", "concepts", "count"),
        ]
        assert bare.kind is None
        assert bare.description is None
        assert bare.parameters == {}
        assert bare.keys == []

    def test_copies(self) -> None:
        report = create_report()

        report.parameters["seed"] = 8
        report.keys.clear()
        report.steps.clear()
        report.entries.clear()
        report.results.clear()

        assert report == create_report()

    def test_entry(self) -> None:
        report = create_report()
        concepts = report.entry("dolor", "concepts")

        assert report.entry("dolor") == create_section_entry()
        assert isinstance(concepts, SectionEntry)
        assert [section.name for section in concepts.entries] == [5491, 5492]
        assert create_result_at(report, "dolor", "concepts", 5492, "count").value() == 4

    def test_invalid_records(self) -> None:
        entries = [create_result_entry()]
        placed = [SectionEntry("dolor", "Dolor", None, entries)]

        with pytest.raises(
            ValueError,
            match=re.escape(
                "the record of ResultEntry('amet', keys=()) is not one of the report"
            ),
        ):
            Report(
                "lorem",
                None,
                placed,
                [create_result_record()],
                [],
                STARTED,
                timedelta(seconds=2),
                version="0.4.0",
            )

        with pytest.raises(
            ValueError,
            match=re.escape(
                "ResultEntry('amet', keys=()) stands at ('amet',), but its record at "
                "('dolor', 'amet')"
            ),
        ):
            Report(
                "lorem",
                None,
                entries,
                [entries[0].record],
                [],
                STARTED,
                timedelta(seconds=2),
                version="0.4.0",
            )

    def test_duplicate_record_paths(self) -> None:
        entries = [SectionEntry("dolor", "Dolor", None, [create_result_entry()])]
        record = entries[0].entries[0]

        assert isinstance(record, ResultEntry)

        with pytest.raises(
            ValueError,
            match=re.escape(
                "two results of the report are recorded at ('dolor', 'amet')"
            ),
        ):
            Report(
                "lorem",
                None,
                entries,
                [record.record, create_result_record()],
                [],
                STARTED,
                timedelta(seconds=2),
                version="0.4.0",
            )

        document = json.loads(create_report().to_json_string())
        document["results"].append(document["results"][0])

        with pytest.raises(
            ValueError, match=re.escape("two results of the report are recorded at")
        ):
            Report.from_json_string(json.dumps(document))

    def test_missing_keys(self) -> None:
        document = json.loads(create_report().to_json_string())
        concepts = document["entries"][1]["entries"][2]
        concepts["entries"][0]["entries"][0]["keys"] = [5493]

        with pytest.raises(
            ValueError,
            match=re.escape(
                "ResultEntry('count', keys=(5493,)) shows no part of its record: "
                "cannot find a result under 5493"
            ),
        ):
            Report.from_json_string(json.dumps(document))

    def test_invalid_entry(self) -> None:
        with pytest.raises(KeyError, match=re.escape("cannot find entry 'amet'")):
            create_report().entry("amet")

    def test_failure(self) -> None:
        assert create_report().failure(NotComputed(1, ("synthetic",))) == (
            create_failure()
        )

    def test_invalid_failure(self) -> None:
        with pytest.raises(
            ValueError,
            match=re.escape("lorem.Count did not fail under ('real',)"),
        ):
            create_report().failure(NotComputed(1, ("real",)))

    def test_json(self) -> None:
        report = create_report()

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "report.json"

            report.to_json(path)

            assert Report.from_json(path) == report
            assert json.loads(path.read_text(encoding="utf-8"))["medrecords"] == "0.4.0"

        stored = Report.from_json_string(report.to_json_string())
        counts = [
            create_result_at(stored, "dolor", "concepts", key, "count").record
            for key in (5491, 5492)
        ]

        assert stored == report
        assert counts[0] is counts[1]
        assert counts[0] is stored.results[3]
        assert Report.from_json_string(create_bare_report().to_json_string()) == (
            create_bare_report()
        )

    def test_invalid_from_json(self) -> None:
        document = json.loads(create_report().to_json_string())
        del document["steps"]

        with (
            tempfile.TemporaryDirectory() as directory,
            pytest.raises(ValueError, match=re.escape("expected 'steps' at report")),
        ):
            Report.from_json(write_json(directory, document))

    def test_to_document(self) -> None:
        document = create_bare_report()._to_document()

        assert document == {
            "medrecords": "0.4.0",
            "name": "lorem",
            "kind": None,
            "description": None,
            "parameters": {},
            "keys": [],
            "started_at": document["started_at"],
            "duration": 2.0,
            "steps": [],
            "results": [],
            "entries": [],
        }

    def test_eq(self) -> None:
        report = create_bare_report()

        assert report == create_bare_report()
        assert report == Report(
            "lorem",
            None,
            [],
            [],
            [],
            datetime(2027, 1, 1),
            timedelta(0),
            version="0.4.0",
        )
        assert report != Report(
            "elit", None, [], [], [], STARTED, timedelta(seconds=2), version="0.4.0"
        )
        assert report != Report(
            "lorem", None, [], [], [], STARTED, timedelta(seconds=2), version="0.5.0"
        )
        assert report != Report(
            "lorem",
            None,
            [],
            [],
            [],
            STARTED,
            timedelta(seconds=2),
            version="0.4.0",
            kind="Sample report",
        )
        assert report != Report(
            "lorem",
            None,
            [],
            [],
            [],
            STARTED,
            timedelta(seconds=2),
            version="0.4.0",
            parameters={"seed": 7},
        )
        assert report != Report(
            "lorem",
            None,
            [],
            [],
            [],
            STARTED,
            timedelta(seconds=2),
            version="0.4.0",
            keys=["real"],
        )
        assert report != Report(
            "lorem",
            None,
            [],
            [],
            create_steps(),
            STARTED,
            timedelta(seconds=2),
            version="0.4.0",
        )
        assert report != Report(
            "lorem",
            None,
            [],
            [create_result_record()],
            [],
            STARTED,
            timedelta(seconds=2),
            version="0.4.0",
        )
        assert report != "lorem"

    def test_repr(self) -> None:
        assert repr(create_report()) == "Report('lorem', entries=2)"


if __name__ == "__main__":
    unittest.main()
