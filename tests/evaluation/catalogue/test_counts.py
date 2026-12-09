import unittest

import pytest

from medrecords.evaluation.catalogue.counts import RankedCounts
from medrecords.evaluation.values.chart import Counts


class TestRankedCounts(unittest.TestCase):
    def test_compute(self) -> None:
        counts = {"b": 2, "c": 5, "a": 2, 1: 1}

        assert RankedCounts("letter").compute(counts) == Counts(
            {"c": 5, "a": 2, "b": 2, 1: 1}, 10, value_label="letter"
        )
        assert RankedCounts("letter", count_label="patients", limit=2).compute(
            counts
        ) == Counts(
            {"c": 5, "a": 2},
            10,
            value_label="letter",
            count_label="patients",
            remainder_label="less frequent values",
        )

    def test_invalid_init(self) -> None:
        with pytest.raises(ValueError, match="expected a limit of at least one, got 0"):
            RankedCounts("letter", limit=0)

    def test_parameters(self) -> None:
        assert RankedCounts("letter").parameters() == {}
        assert RankedCounts("letter", limit=3).parameters() == {"limit": 3}


if __name__ == "__main__":
    unittest.main()
