import unittest

from medrecords.evaluation.by_key import ByKey
from medrecords.evaluation.query.grouped import GroupedValue

from ._fixtures import Tally


class TestByKey(unittest.TestCase):
    def test_instance(self) -> None:
        assert isinstance({"f": 2}, ByKey)
        assert isinstance(GroupedValue({"f": 2}), ByKey)
        assert isinstance(Tally({"f": 2}), ByKey)
        assert not isinstance(2, ByKey)
        assert not isinstance("f", ByKey)


if __name__ == "__main__":
    unittest.main()
