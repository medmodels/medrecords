import unittest

import pytest

from medrecords.evaluation.query.grouped import GroupedValue

from .._fixtures import Tally


class TestGroupedValue(unittest.TestCase):
    def test_read(self) -> None:
        counts = GroupedValue({"f": 2, "m": 1})

        assert counts["f"] == 2
        assert counts.get("f") == 2
        assert counts.get("x") is None
        assert counts.get("x", 0) == 0
        assert list(counts) == ["f", "m"]
        assert len(counts) == 2
        assert "m" in counts
        assert "x" not in counts
        assert list(counts.keys()) == ["f", "m"]
        assert list(counts.values()) == [2, 1]
        assert list(counts.items()) == [("f", 2), ("m", 1)]

    def test_invalid_read(self) -> None:
        with pytest.raises(KeyError, match="'x'"):
            GroupedValue({"f": 2})["x"]

    def test_eq(self) -> None:
        nested = GroupedValue({"f": GroupedValue({30: 1})})
        plain = {"f": {30: 1}}

        assert nested == GroupedValue({"f": GroupedValue({30: 1})})
        assert nested == plain
        assert plain == nested
        assert nested != GroupedValue({"f": GroupedValue({30: 2})})
        assert nested != {"m": {30: 1}}
        assert nested != [("f", {30: 1})]

    def test_eq_by_key(self) -> None:
        counts = GroupedValue({"f": 2, "m": 1})

        assert counts == Tally({"f": 2, "m": 1})
        assert counts != Tally({"f": 2})

    def test_repr(self) -> None:
        assert repr(GroupedValue({"f": 2})) == "GroupedValue({'f': 2})"


if __name__ == "__main__":
    unittest.main()
