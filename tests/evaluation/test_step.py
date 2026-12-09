import math
import re
import unittest
from typing import Mapping, Sequence, Tuple

import pytest

from medrecords.evaluation.analytic import Function
from medrecords.evaluation.entry import Failure
from medrecords.evaluation.evaluation import Evaluation
from medrecords.evaluation.outline import Result, Section
from medrecords.evaluation.step import Inputs, Key, Step, combine, constant

from ._fixtures import (
    Add,
    Halves,
    Raises,
    Ratio,
    Total,
    TotalBelow,
    create_result_at,
)


def create_mean(half: Step[Sequence[int]]) -> Step[float]:
    return combine(half.then(Total()), half.then(Function(len))).then(Ratio())


class TestStep(unittest.TestCase):
    def test_then(self) -> None:
        numbers = Inputs[int]()

        assert numbers.compute(numbers.then(Add(1)).then(Add(2)), 1) == 4

    def test_each(self) -> None:
        numbers = Inputs[Sequence[int]]()
        halves = numbers.then(Halves())

        assert numbers.compute(halves.each(Total()), [1, 2, 3, 4]) == {
            "low": 3,
            "high": 7,
        }
        assert numbers.compute(halves.each(create_mean), [1, 2, 3, 5]) == {
            "low": 1.5,
            "high": 4.0,
        }

    def test_each_inside_each(self) -> None:
        numbers = Inputs[Mapping[str, Sequence[int]]]()
        nested = numbers.each(lambda part: part.then(Halves()).each(Total()))

        assert numbers.compute(nested, {"a": [1, 2], "b": [3, 4]}) == {
            "a": {"low": 1, "high": 2},
            "b": {"low": 3, "high": 4},
        }

    def test_or_failure(self) -> None:
        numbers = Inputs[int]()
        added = numbers.then(Add(1))
        raised = numbers.then(Raises())
        failed = raised.or_failure()

        assert numbers.compute(added.or_failure(), 1) == 2
        assert numbers.compute(failed.then(Function(type)), 1) is Failure

        failure = numbers.compute(failed, 1)
        joined = numbers.compute(combine(added, raised).or_failure(), 1)

        assert isinstance(failure, Failure)
        assert failure.message == "sit"
        assert isinstance(joined, Failure)
        assert joined.message == "sit"

    def test_or_failure_per_key(self) -> None:
        numbers = Inputs[Sequence[int]]()
        checked = numbers.then(Halves()).each(
            lambda half: half.then(TotalBelow(5)).or_failure()
        )
        kinds = checked.then(
            Function(lambda totals: {key: type(total) for key, total in totals.items()})
        )

        assert numbers.compute(kinds, [1, 2, 3, 4]) == {"low": int, "high": Failure}

    def test_getitem(self) -> None:
        hospital = Key[str]()
        ward = Key[int]()
        patients = constant({"North": {1: 2, 2: 3}})
        wards = Section.by_key(
            "wards", ward, [Result("patients", patients[hospital][ward])]
        )
        evaluation = Evaluation(
            "Lorem", Inputs[int](), [Section.by_key("hospitals", hospital, [wards])]
        )
        report = evaluation.report(1)

        assert (
            create_result_at(
                report, "hospitals", "North", "wards", 2, "patients"
            ).value()
            == 3
        )


class TestInputs(unittest.TestCase):
    def test_compute(self) -> None:
        numbers = Inputs[int]()

        assert numbers.compute(numbers, 1) == 1

    def test_invalid_compute(self) -> None:
        numbers = Inputs[int]()

        with pytest.raises(ValueError, match="sit"):
            numbers.compute(numbers.then(Raises()), 1)

        with pytest.raises(ValueError, match="sit"):
            numbers.compute(numbers.then(Raises()).then(Add(1)), 1)

        with pytest.raises(
            ValueError, match=re.escape("the step comes from other inputs")
        ):
            Inputs[int]().compute(numbers.then(Add(1)), 1)


class TestCombine(unittest.TestCase):
    def test_combine(self) -> None:
        numbers = Inputs[int]()
        first, second = numbers.then(Add(1)), numbers.then(Add(2))
        pair: Step[Tuple[int, int]] = combine(first, second)
        eight = combine(first, second, first, second, first, second, first, second)

        assert numbers.compute(pair, 1) == (2, 3)
        assert numbers.compute(combine(first, second, numbers), 1) == (2, 3, 1)
        assert numbers.compute(eight, 1) == (2, 3, 2, 3, 2, 3, 2, 3)
        assert numbers.compute(combine([first, second]), 1) == [2, 3]
        assert numbers.compute(combine({"a": first, "b": second}), 1) == {
            "a": 2,
            "b": 3,
        }
        assert math.isclose(
            numbers.compute(combine(first, second).then(Ratio()), 1), 2 / 3
        )


class TestConstant(unittest.TestCase):
    def test_constant(self) -> None:
        numbers = Inputs[int]()

        assert numbers.compute(constant("sit"), 1) == "sit"
        assert math.isclose(
            numbers.compute(combine(numbers, constant(2)).then(Ratio()), 1), 0.5
        )


if __name__ == "__main__":
    unittest.main()
