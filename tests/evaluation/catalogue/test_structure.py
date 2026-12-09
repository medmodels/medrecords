import unittest

from medrecords.evaluation.catalogue.structure import GroupSizes
from medrecords.medrecord import MedRecord


def create_medrecord() -> MedRecord:
    return (
        MedRecord()
        .add_nodes_in_group([("lorem", {}), ("ipsum", {}), ("dolor", {})], "Sit")
        .add_nodes([("amet", {})])
        .add_edges_in_group([("lorem", "ipsum", {}), ("lorem", "dolor", {})], "Elit")
        .add_edges([("dolor", "amet", {})])
        .add_group("Vacant")
    )


class TestGroupSizes(unittest.TestCase):
    def test_compute(self) -> None:
        table = GroupSizes().compute(create_medrecord())

        assert table.headings == ["group", "nodes", "edges"]
        assert sorted(table.rows, key=str) == [
            ["Elit", 0, 2],
            ["Sit", 3, 0],
            ["Vacant", 0, 0],
        ]


if __name__ == "__main__":
    unittest.main()
