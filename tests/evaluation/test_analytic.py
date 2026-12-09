import unittest
from functools import partial

from medrecords.evaluation.analytic import Function

from ._fixtures import Add, Total


class TestAnalytic(unittest.TestCase):
    def test_compute(self) -> None:
        assert Add(2).compute(1) == 3

    def test_name(self) -> None:
        assert Add(2).name == "tests.evaluation._fixtures.Add"

    def test_parameters(self) -> None:
        assert Total().parameters() == {}
        assert Add(2).parameters() == {"amount": 2}


class TestFunction(unittest.TestCase):
    def test_name(self) -> None:
        assert Function(len).name == "builtins.len"
        assert Function(len, "length").name == "length"
        assert Function[int, int](lambda value: value).name == (
            "tests.evaluation.test_analytic.TestFunction.test_name.<locals>.<lambda>"
        )
        assert Function(partial(round, ndigits=1)).name == (
            "medrecords.evaluation.analytic.Function"
        )

    def test_compute(self) -> None:
        assert Function(len).compute([1, 2, 3]) == 3
        assert Function[int, int](lambda value: value * 2).compute(2) == 4


if __name__ == "__main__":
    unittest.main()
