import unittest

import pytest
from graphrecords import (
    Drop,
    EdgeDirection,
    MissingAttributeError,
    edges,
    nodes,
)

from medrecords.evaluation.entry import NotComputed
from medrecords.evaluation.evaluation import Evaluation
from medrecords.evaluation.outline import Result
from medrecords.evaluation.query.grouped import GroupedValue
from medrecords.evaluation.query.query import Query
from medrecords.evaluation.step import Inputs
from medrecords.medrecord import MedRecord

from .._fixtures import create_result_at

PATIENTS = nodes().filter(nodes().in_group("Patient"))
AGED = PATIENTS.filter(PATIENTS.has_attribute("age"))
AGES = AGED.attribute("age")
SEXED = AGED.filter(AGED.has_attribute("sex"))
BY_SEX = SEXED.group_by(SEXED.attribute("sex"))


def create_medrecord() -> MedRecord:
    return (
        MedRecord()
        .add_nodes_in_group(
            [
                ("lorem", {"age": 30, "sex": "f"}),
                ("ipsum", {"age": 50, "sex": "m"}),
                ("dolor", {"age": 70, "sex": "f"}),
                ("sit", {"sex": "m"}),
                ("amet", {"age": 20}),
            ],
            "Patient",
        )
        .add_nodes([("elit", {})])
        .add_edges_in_group([("lorem", "elit", {}), ("lorem", "ipsum", {})], "Link")
    )


class TestQuery(unittest.TestCase):
    def test_compute(self) -> None:
        medrecord = create_medrecord()

        assert Query(PATIENTS.count()).compute(medrecord) == 5
        assert Query(AGES.mean()).compute(medrecord) == pytest.approx(42.5)
        assert Query(AGES.discard_index()).compute(medrecord) == [30, 50, 70, 20]
        assert Query(AGES).compute(medrecord) == [
            ("lorem", 30),
            ("ipsum", 50),
            ("dolor", 70),
            ("amet", 20),
        ]
        assert Query(PATIENTS).compute(medrecord) == [
            "lorem",
            "ipsum",
            "dolor",
            "sit",
            "amet",
        ]
        assert Query(AGED.count() / PATIENTS.count()).compute(
            medrecord
        ) == pytest.approx(0.8)

    def test_compute_single(self) -> None:
        empty = AGED.filter(AGES > 100).attribute("age")

        assert Query(empty.mean()).compute(create_medrecord()) is None

    def test_compute_grouped(self) -> None:
        medrecord = create_medrecord()
        twice = BY_SEX.group_by(SEXED.attribute("age"))
        by_patient = PATIENTS.group_by(PATIENTS.index())
        links = by_patient.edges(EdgeDirection.Outgoing)

        assert Query(BY_SEX.count()).compute(medrecord) == {"f": 2, "m": 1}
        assert Query(BY_SEX.attribute("age").discard_index()).compute(medrecord) == {
            "f": [30, 70],
            "m": [50],
        }
        assert Query(twice.count()).compute(medrecord) == {
            "f": {30: 1, 70: 1},
            "m": {50: 1},
        }
        assert Query(twice.group_by(SEXED.index()).count()).compute(medrecord) == {
            "f": {30: {"lorem": 1}, 70: {"dolor": 1}},
            "m": {50: {"ipsum": 1}},
        }
        assert Query(
            links.filter(edges().in_group("Link")).count().ungroup_keyed()
        ).compute(medrecord) == [
            ("lorem", 2),
            ("ipsum", 0),
            ("dolor", 0),
            ("sit", 0),
            ("amet", 0),
        ]

    def test_compute_grouped_value(self) -> None:
        medrecord = create_medrecord()
        counts = Query(BY_SEX.count()).compute(medrecord)
        thrice = Query(
            BY_SEX.group_by(SEXED.attribute("age")).group_by(SEXED.index()).count()
        ).compute(medrecord)

        assert isinstance(counts, GroupedValue)
        assert isinstance(thrice, GroupedValue)
        assert isinstance(thrice["f"], GroupedValue)
        assert isinstance(thrice["f"][30], GroupedValue)
        assert thrice["f"][30]["lorem"] == 1

    def test_invalid_compute(self) -> None:
        medrecord = create_medrecord()
        by_sex = PATIENTS.group_by(PATIENTS.attribute("sex"))

        with pytest.raises(MissingAttributeError, match='element `"sit"`'):
            Query(PATIENTS.attribute("age").mean()).compute(medrecord)

        with pytest.raises(MissingAttributeError, match='element `"sit"`'):
            Query(PATIENTS.attribute("age")).compute(medrecord)

        with pytest.raises(MissingAttributeError, match='element `"sit"`'):
            Query(PATIENTS.attribute("age").discard_index()).compute(medrecord)

        with pytest.raises(MissingAttributeError, match='element `"amet"`'):
            Query(by_sex.count()).compute(medrecord)

        with pytest.raises(MissingAttributeError, match='element `"sit"`'):
            Query(by_sex.on_key_error(Drop()).attribute("age").mean()).compute(
                medrecord
            )

    def test_compute_without_failures(self) -> None:
        by_sex = PATIENTS.group_by(PATIENTS.attribute("sex")).on_key_error(Drop())

        assert Query(by_sex.count()).compute(create_medrecord()) == {"f": 2, "m": 2}

    def test_failed_step(self) -> None:
        record = Inputs[MedRecord]()
        count = record.then(Query(PATIENTS.attribute("age").mean()))
        report = Evaluation("lorem", record, [Result("mean", count)]).report(
            create_medrecord()
        )
        cause = create_result_at(report, "mean").result

        assert isinstance(cause, NotComputed)
        assert (
            report.failure(cause).exception_type == "graphrecords.MissingAttributeError"
        )

    def test_parameters(self) -> None:
        assert Query(PATIENTS.count()).parameters() == {
            "query": PATIENTS.count().explain()
        }


if __name__ == "__main__":
    unittest.main()
