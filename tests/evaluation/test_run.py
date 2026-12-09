import re
import unittest
from typing import Dict, List, Mapping, Sequence, Tuple

import pytest

from medrecords.evaluation._run import (
    OnFailure,
    Partial,
    Plan,
    ProgressArguments,
    Run,
    Scope,
    cause_of,
)
from medrecords.evaluation.analytic import Analytic, Function
from medrecords.evaluation.entry import NotComputed
from medrecords.evaluation.outline import Outline, Result, failures, reference
from medrecords.evaluation.step import Inputs, Step, combine, constant

from ._fixtures import (
    Add,
    Halves,
    Raises,
    Total,
    TotalBelow,
    Undescribed,
    create_targets,
)


class Heavy:
    alive = 0
    most_alive = 0

    def __init__(self) -> None:
        Heavy.alive += 1
        Heavy.most_alive = max(Heavy.most_alive, Heavy.alive)

    def __del__(self) -> None:
        Heavy.alive -= 1


class Samples(Analytic[int, Heavy]):
    def compute(self, value: int, /) -> Heavy:
        return Heavy()


class Score(Analytic[Heavy, float]):
    def compute(self, value: Heavy, /) -> float:
        return 0.5


class Mean(Analytic[Sequence[float], float]):
    def compute(self, value: Sequence[float], /) -> float:
        return sum(value) / len(value)


class Counting(Analytic[int, int]):
    def __init__(self) -> None:
        self.calls = 0

    def compute(self, value: int, /) -> int:
        self.calls += 1

        return value


class Spread(Analytic[int, Mapping[str, int]]):
    def compute(self, value: int, /) -> Mapping[str, int]:
        return {"a": value, "b": value + 1}


def create_sections(
    cohorts: Step[int], quantities: int
) -> Tuple[List[Step[float]], List[Step[float]]]:
    reported: List[Step[float]] = []
    means: List[Step[float]] = []

    for _ in range(4):
        scores: List[Step[float]] = []

        for _ in range(quantities):
            samples = cohorts.then(Samples())
            scores.append(samples.then(Score()))
            reported.append(samples.then(Score()))

        means.append(combine(scores).then(Mean()))

    return reported, means


def create_most_alive(quantities: int) -> int:
    numbers = Inputs[int]()
    reported, means = create_sections(numbers.then(Add(1)), quantities)
    Heavy.alive = Heavy.most_alive = 0

    Run(Plan(numbers, create_targets(*means, *reported)), 1, OnFailure.Record)

    return Heavy.most_alive


class TestCauseOf(unittest.TestCase):
    def test_cause_of(self) -> None:
        assert cause_of(NotComputed(1)) == NotComputed(1)
        assert cause_of(Partial({"a": 1, "b": NotComputed(2, ("b",))})) == NotComputed(
            2, ("b",)
        )
        assert cause_of(
            Partial({"a": 1, "b": Partial({"c": NotComputed(3, ("b", "c"))})})
        ) == NotComputed(3, ("b", "c"))


class TestPlan(unittest.TestCase):
    def test_init(self) -> None:
        numbers = Inputs[int]()
        added = numbers.then(Add(1))
        plan = Plan(numbers, create_targets(added, added))

        assert plan.targets == [added]
        assert plan.steps == [numbers, added]
        assert plan.registered == [numbers, added]
        assert plan.analytics == [added]

    def test_invalid_init(self) -> None:
        numbers = Inputs[Sequence[int]]()
        leaked: List[Step[Sequence[int]]] = []

        def leaking(half: Step[Sequence[int]]) -> Step[int]:
            leaked.append(half)

            return half.then(Total())

        totals = numbers.then(Halves()).each(leaking)

        with pytest.raises(
            ValueError,
            match=re.escape("lorem reads a step made inside an each outside it"),
        ):
            Plan(numbers, {leaked[0].then(Total()): "lorem"})

        with pytest.raises(
            ValueError,
            match=re.escape("ipsum reads a step made inside an each outside it"),
        ):
            Plan(numbers, {totals: "lorem", leaked[0].then(Total()): "ipsum"})

        with pytest.raises(
            ValueError,
            match=re.escape("lorem comes from other inputs than the ones it is"),
        ):
            Plan(Inputs[Sequence[int]](), {numbers.then(Total()): "lorem"})

    def test_reads(self) -> None:
        numbers = Inputs[int]()
        added = numbers.then(Add(1))
        tolerated = added.or_failure()
        joined = combine(numbers, tolerated)
        plan = Plan(numbers, create_targets(joined))

        assert plan.sources(joined) == [numbers, tolerated]
        assert plan.made_from(tolerated) == [added]
        assert plan.made_from(joined) == [added]
        assert plan.made_from(numbers) == []

    def test_failures(self) -> None:
        numbers = Inputs[int]()
        added = numbers.then(Add(1))
        failed = failures(Result("added", added))
        counted = failed.then(Function(len))
        plan = Plan(numbers, create_targets(counted))

        assert plan.sources(failed) == [added]
        assert plan.made_from(failed) == []
        assert plan.computed_from(counted) == []

    def test_analytic(self) -> None:
        numbers = Inputs[int]()
        analytic = Add(1)
        added = numbers.then(analytic)
        plan = Plan(numbers, create_targets(added))

        assert plan.analytic_of(added) is analytic
        assert plan.made_from(added) == [added]
        assert plan.computed_from(added) == []

    def test_each(self) -> None:
        numbers = Inputs[Sequence[int]]()
        halves = numbers.then(Halves())
        totals = halves.each(Total())
        plan = Plan(numbers, create_targets(totals))
        total = plan.analytics[1]

        assert plan.steps == [numbers, halves, totals]
        assert len(plan.registered) == 5
        assert plan.made_from(totals) == [total]
        assert plan.computed_from(total) == [halves]
        assert plan.enclosing_items(totals) == frozenset()
        assert len(plan.enclosing_items(total)) == 1

    def test_sources(self) -> None:
        numbers = Inputs[Sequence[int]]()
        halves = numbers.then(Halves())
        limit = numbers.then(Total())
        outside = halves.each(
            lambda half: combine(half.then(Total()), limit).then(Function(sum))
        )
        plan = Plan(numbers, create_targets(outside))

        assert plan.sources(outside) == [halves, limit]
        assert plan.sources(halves) == [numbers]

    def test_readers(self) -> None:
        numbers = Inputs[int]()
        first, second = numbers.then(Add(1)), numbers.then(Add(2))
        plan = Plan(numbers, create_targets(second, first))

        assert plan.readers(numbers) == [second, first]
        assert plan.readers(first) == []

    def test_made_from(self) -> None:
        numbers = Inputs[Sequence[int]]()
        halves = numbers.then(Halves())
        limit = numbers.then(Total())
        inner: List[Step[int]] = []

        def joined(half: Step[Sequence[int]]) -> Step[Tuple[int, int]]:
            inner.append(half.then(Total()))

            return combine(limit, inner[0])

        totals = halves.each(Total())
        pairs = halves.each(joined)
        tolerated = combine(limit, numbers).or_failure()
        counted = combine(limit, constant(1), limit.then(Function(str))).then(
            Function(len)
        )
        placed = reference(Result("limit", limit))
        plan = Plan(numbers, create_targets(totals, pairs, tolerated, counted, placed))
        total = plan.analytics[1]

        assert plan.made_from(totals) == [total]
        assert plan.made_from(pairs) == [limit, inner[0]]
        assert plan.computed_from(inner[0]) == [halves]
        assert plan.made_from(tolerated) == [limit]
        assert plan.made_from(placed) == []
        assert plan.computed_from(counted) == [limit, plan.analytics[-2]]


class TestRun(unittest.TestCase):
    def test_init(self) -> None:
        numbers = Inputs[int]()
        added = numbers.then(Add(1))
        plan = Plan(numbers, create_targets(added))
        run = Run(plan, 1, OnFailure.Record)

        assert run.plan is plan
        assert run.inputs == 1
        assert run.outcome(added) == 2

    def test_order(self) -> None:
        numbers = Inputs[int]()
        first = numbers.then(Add(1))
        second = numbers.then(Add(2))
        after_first = first.then(Add(10))
        both = combine(after_first, second).then(Function(sum, "sum"))
        last = second.then(Add(20))
        order: List[Tuple[str, int, int]] = []

        def record(arguments: ProgressArguments) -> None:
            order.append(
                (
                    arguments["finished"].analytic,
                    arguments["completed"],
                    arguments["total"],
                )
            )

        run = Run(
            Plan(numbers, create_targets(both, last, first)),
            1,
            OnFailure.Record,
            on_progress=record,
        )

        assert [run.outcome(step) for step in (first, both, last)] == [2, 15, 23]
        assert [completed for _, completed, _ in order] == [1, 2, 3, 4, 5]
        assert [total for _, _, total in order] == [5, 5, 5, 5, 5]
        assert [
            parameters["amount"] if parameters else None
            for parameters in (step.parameters for step in run.steps())
        ] == [1, 10, 2, None, 20]
        assert [step.inputs for step in run.steps()] == [[], [0], [], [1, 2], [2]]
        assert order[3][0] == "sum"
        assert order[4][0].endswith("._fixtures.Add")

    def test_progress_with_skipped_steps(self) -> None:
        numbers = Inputs[Sequence[int]]()
        failing = numbers.then(Raises())
        after = failing.then(Add(1))
        per_half = numbers.then(Halves()).each(TotalBelow(5))
        empty = numbers.then(Function(lambda _: {})).each(Total())
        seen: List[ProgressArguments] = []

        Run(
            Plan(numbers, create_targets(after, per_half, empty)),
            [1, 2, 3, 4],
            OnFailure.Record,
            on_progress=seen.append,
        )

        assert [arguments["keys"] for arguments in seen] == [
            (),
            (),
            ("low",),
            ("high",),
            (),
            (),
            (),
        ]
        assert [len(arguments["finished"].runs) for arguments in seen] == [
            1,
            1,
            1,
            1,
            1,
            0,
            0,
        ]
        assert [arguments["completed"] for arguments in seen] == [1, 2, 3, 3, 4, 5, 6]
        assert {arguments["total"] for arguments in seen} == {6}

    def test_dropped_values(self) -> None:
        assert create_most_alive(5) <= 2
        assert create_most_alive(20) <= 2

    def test_outline(self) -> None:
        numbers = Inputs[int]()
        result = Result("count", numbers.then(Add(1)))
        outline = Outline([result])
        plan = Plan(numbers, outline.steps())

        assert Run(plan, 1, OnFailure.Record, outline=outline).outline is outline

    def test_invalid_outline(self) -> None:
        numbers = Inputs[int]()

        with pytest.raises(
            ValueError,
            match=re.escape("a step that reads an outline is computed outside"),
        ):
            numbers.compute(reference(Result("count", numbers)), 1)

    def test_exception(self) -> None:
        numbers = Inputs[Sequence[int]]()
        failing = numbers.then(Raises())
        totals = numbers.then(Halves()).each(TotalBelow(5))
        plan = Plan(numbers, create_targets(failing, totals))
        run = Run(plan, [1, 2, 3, 4], OnFailure.Record, keep_exceptions=True)
        outcome = run.outcome(totals)

        assert run.outcome(failing) == NotComputed(0)
        assert str(run.exception(NotComputed(0))) == "sit"
        assert isinstance(outcome, Partial)
        assert str(run.exception(cause_of(outcome))) == "7 is not below 5"

        with pytest.raises(KeyError):
            Run(plan, [1, 2, 3, 4], OnFailure.Record).exception(NotComputed(0))

    def test_made_from(self) -> None:
        numbers = Inputs[int]()
        first, second = numbers.then(Add(1)), numbers.then(Add(2))
        joined = combine(first, second)
        run = Run(
            Plan(numbers, create_targets(joined, first.or_failure())),
            1,
            OnFailure.Record,
        )

        assert run.made_from(first) == [0]
        assert run.made_from(joined) == [0, 1]
        assert run.made_from(numbers) == []
        assert run.name(1).endswith("._fixtures.Add")

    def test_failure(self) -> None:
        numbers = Inputs[int]()
        failing = numbers.then(Raises())
        after = failing.then(Add(1))
        tolerated = after.or_failure()
        seen: List[ProgressArguments] = []
        run = Run(
            Plan(numbers, create_targets(after, tolerated)),
            1,
            OnFailure.Record,
            on_progress=seen.append,
        )

        assert run.outcome(after) == NotComputed(0)
        assert run.failure(NotComputed(0)).message == "sit"
        assert run.outcome(tolerated) == run.failure(NotComputed(0))
        assert [len(step.runs) for step in run.steps()] == [1, 0]
        assert run.steps()[0].runs[0].failure == run.failure(NotComputed(0))
        assert seen[0]["finished"] == run.steps()[0]
        assert seen[0]["keys"] == ()

    def test_raised_failure(self) -> None:
        numbers = Inputs[int]()

        with pytest.raises(ValueError, match="sit"):
            Run(
                Plan(numbers, create_targets(numbers.then(Raises()))),
                1,
                OnFailure.Raise,
            )

    def test_undescribed(self) -> None:
        numbers = Inputs[int]()
        undescribed = numbers.then(Undescribed())
        run = Run(Plan(numbers, create_targets(undescribed)), 1, OnFailure.Record)

        assert run.outcome(undescribed) == NotComputed(0)
        assert run.failure(NotComputed(0)).message == "amet"
        assert run.steps()[0].parameters == {}
        assert Undescribed().compute(1) == 1

    def test_compute(self) -> None:
        numbers = Inputs[int]()
        added = numbers.then(Add(1))
        run = Run(Plan(numbers, create_targets(added)), 1, OnFailure.Record)

        assert run.compute(added, Add(5), 1, ("real",)) == 6
        assert [one.keys for one in run.steps()[0].runs] == [(), ("real",)]


class TestScope(unittest.TestCase):
    def test_each(self) -> None:
        numbers = Inputs[Sequence[int]]()
        totals = numbers.then(Halves()).each(TotalBelow(5))
        tolerated = totals.or_failure()
        after = totals.then(Function(len))
        run = Run(
            Plan(numbers, create_targets(totals, tolerated, after)),
            [1, 2, 3, 4],
            OnFailure.Record,
        )
        outcome = run.outcome(totals)

        assert isinstance(outcome, Partial)
        assert outcome.outcomes == {"low": 3, "high": NotComputed(1, ("high",))}
        assert run.outcome(after) == NotComputed(1, ("high",))
        assert run.outcome(tolerated) == run.failure(NotComputed(1, ("high",)))
        assert Run(
            Plan(numbers, create_targets(totals)), [1, 2], OnFailure.Record
        ).outcome(totals) == {"low": 1, "high": 2}

    def test_each_inside_each(self) -> None:
        numbers = Inputs[int]()
        counting = Counting()
        outer_only: Dict[str, Step[int]] = {}

        def inner(outer: Step[int]) -> Step[Mapping[str, int]]:
            outer_only["step"] = outer.then(counting)

            return outer.then(Spread()).each(
                lambda item: combine(item, outer_only["step"]).then(Function(sum))
            )

        nested = numbers.then(Spread()).each(inner)
        run = Run(Plan(numbers, create_targets(nested)), 1, OnFailure.Record)

        assert run.outcome(nested) == {"a": {"a": 2, "b": 3}, "b": {"a": 4, "b": 5}}
        assert counting.calls == 2
        assert [one.keys for one in run.steps()[-1].runs] == [
            ("a", "a"),
            ("a", "b"),
            ("b", "a"),
            ("b", "b"),
        ]

    def test_each_after_each(self) -> None:
        numbers = Inputs[Sequence[int]]()
        halves = numbers.then(Halves())
        twice = halves.each(TotalBelow(5)).each(Add(1))
        three_times = twice.each(Add(2))
        after = three_times.then(Function(len))
        run = Run(
            Plan(numbers, create_targets(twice, three_times, after)),
            [1, 2, 3, 4],
            OnFailure.Record,
        )
        cause = NotComputed(1, ("high",))
        twice_outcome = run.outcome(twice)
        three_times_outcome = run.outcome(three_times)

        assert isinstance(twice_outcome, Partial)
        assert twice_outcome.outcomes == {"low": 4, "high": cause}
        assert isinstance(three_times_outcome, Partial)
        assert three_times_outcome.outcomes == {"low": 6, "high": cause}
        assert run.outcome(after) == cause

    def test_each_after_each_as_one_each(self) -> None:
        numbers = Inputs[Sequence[int]]()
        halves = numbers.then(Halves())
        chained = halves.each(TotalBelow(5)).each(Add(1))
        numbers_at_once = Inputs[Sequence[int]]()
        at_once = numbers_at_once.then(Halves()).each(
            lambda half: half.then(TotalBelow(5)).then(Add(1))
        )
        chained_outcome = Run(
            Plan(numbers, create_targets(chained)), [1, 2, 3, 4], OnFailure.Record
        ).outcome(chained)
        at_once_outcome = Run(
            Plan(numbers_at_once, create_targets(at_once)),
            [1, 2, 3, 4],
            OnFailure.Record,
        ).outcome(at_once)

        assert isinstance(chained_outcome, Partial)
        assert isinstance(at_once_outcome, Partial)
        assert chained_outcome.outcomes == at_once_outcome.outcomes

    def test_each_after_nested_each(self) -> None:
        numbers = Inputs[Mapping[str, Sequence[int]]]()
        nested = numbers.each(lambda part: part.then(Halves()).each(TotalBelow(5)))
        added = nested.each(lambda inner: inner.each(Add(1)))
        after = added.then(Function(len))
        run = Run(
            Plan(numbers, create_targets(added, after)),
            {"a": [1, 2], "b": [3, 6]},
            OnFailure.Record,
        )
        cause = NotComputed(1, ("b", "high"))
        outcome = run.outcome(added)

        assert isinstance(outcome, Partial)
        assert outcome.outcomes["a"] == {"low": 2, "high": 3}

        inner = outcome.outcomes["b"]

        assert isinstance(inner, Partial)
        assert inner.outcomes == {"low": 4, "high": cause}
        assert run.outcome(after) == cause

    def test_each_without_mapping(self) -> None:
        numbers = Inputs[int]()
        added = numbers.then(Raises()).then(Spread()).each(Add(1))
        run = Run(Plan(numbers, create_targets(added)), 1, OnFailure.Record)

        assert run.outcome(added) == NotComputed(0)

    def test_run(self) -> None:
        numbers = Inputs[int]()
        run = Run(Plan(numbers, create_targets(numbers)), 1, OnFailure.Record)

        assert Scope(run, {}).run is run


if __name__ == "__main__":
    unittest.main()
