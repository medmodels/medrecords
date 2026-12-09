import math
import unittest
from datetime import datetime, timedelta, timezone

import pytest

from medrecords.evaluation.expect import Expect, ExpectSequence


class TestExpect(unittest.TestCase):
    def test_compute(self) -> None:
        moment = datetime(2026, 9, 3, tzinfo=timezone.utc)
        truth = True

        assert Expect(int).compute(3) == 3
        assert Expect(str).compute("lorem") == "lorem"
        assert Expect(bool).compute(truth) is True
        assert Expect(datetime).compute(moment) == moment
        assert Expect(timedelta).compute(timedelta(days=2)) == timedelta(days=2)
        assert math.isclose(Expect(float).compute(1.5), 1.5)
        assert Expect(float).compute(3) == 3

    def test_invalid_compute(self) -> None:
        truth = True

        with pytest.raises(TypeError, match=r"expected int, got 1\.5"):
            Expect(int).compute(1.5)

        with pytest.raises(TypeError, match="expected int, got True"):
            Expect(int).compute(truth)

        with pytest.raises(TypeError, match="expected float, got True"):
            Expect(float).compute(truth)

        with pytest.raises(TypeError, match="expected bool, got 1"):
            Expect(bool).compute(1)

        with pytest.raises(TypeError, match="expected float, got None"):
            Expect(float).compute(None)

        with pytest.raises(TypeError, match="expected str, got 1"):
            Expect(str).compute(1)

    def test_parameters(self) -> None:
        assert Expect(float).parameters() == {"kind": "float"}


class TestExpectSequence(unittest.TestCase):
    def test_compute(self) -> None:
        assert ExpectSequence(float).compute([1, 2.5]) == [1, 2.5]
        assert ExpectSequence(str).compute([]) == []

    def test_invalid_compute(self) -> None:
        with pytest.raises(TypeError, match="expected float at index 1, got 'lorem'"):
            ExpectSequence(float).compute([1, "lorem"])

    def test_parameters(self) -> None:
        assert ExpectSequence(int).parameters() == {"kind": "int"}


if __name__ == "__main__":
    unittest.main()
