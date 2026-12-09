import unittest

from medrecords.evaluation.catalogue.checks import (
    AtLeast,
    AtMost,
    FailedAnalytics,
    FailedChecks,
)
from medrecords.evaluation.outline import Failed
from medrecords.evaluation.values.measurement import Assessment, Unit
from medrecords.evaluation.values.reference import Reference
from medrecords.evaluation.values.table import Table

from .._fixtures import create_failure


class TestAtLeast(unittest.TestCase):
    def test_compute(self) -> None:
        assert AtLeast(5).compute(5) == Assessment(5, "at least 5", passed=True)
        assert AtLeast(5).compute(4.5) == Assessment(4.5, "at least 5", passed=False)
        assert AtLeast(0.99, unit=Unit.Share).compute(0.995) == Assessment(
            0.995, "at least 99%", passed=True, unit=Unit.Share
        )
        assert AtLeast(0.005, unit=Unit.Points).compute(0.001) == Assessment(
            0.001, "at least 0.5 pp", passed=False, unit=Unit.Points
        )

    def test_parameters(self) -> None:
        assert AtLeast(0.99).parameters() == {"minimum": 0.99}


class TestAtMost(unittest.TestCase):
    def test_compute(self) -> None:
        assert AtMost(5).compute(5) == Assessment(5, "at most 5", passed=True)
        assert AtMost(2.5).compute(3) == Assessment(3, "at most 2.5", passed=False)
        assert AtMost(0.05, unit=Unit.Share).compute(0.04) == Assessment(
            0.04, "at most 5%", passed=True, unit=Unit.Share
        )

    def test_parameters(self) -> None:
        assert AtMost(5).parameters() == {"maximum": 5}


class TestFailedChecks(unittest.TestCase):
    def test_compute(self) -> None:
        checks = {
            "sit": Assessment(5, "at least 5", passed=True),
            "amet": Assessment(3, "at least 5", passed=False),
            "elit": create_failure(),
            "dolor": Assessment(4, "at least 5", passed=False),
        }

        assert FailedChecks().compute(checks) == Table(
            ["check", "value", "required"],
            [
                ["amet", 3, "at least 5"],
                ["elit", "not computed", None],
                ["dolor", 4, "at least 5"],
            ],
        )
        assert FailedChecks().compute({}) == Table(["check", "value", "required"], [])

    def test_compute_by_any_key(self) -> None:
        checks = {
            2024: Assessment(3, "at least 5", passed=False),
            2025: create_failure(),
        }

        assert FailedChecks().compute(checks) == Table(
            ["check", "value", "required"],
            [[2024, 3, "at least 5"], [2025, "not computed", None]],
        )


class TestFailedAnalytics(unittest.TestCase):
    def test_compute(self) -> None:
        failed = [
            Failed(
                "lorem.Draw",
                (),
                create_failure(),
                [Reference(("sit",)), Reference(("amet", "elit"))],
            )
        ]

        assert FailedAnalytics().compute(failed) == Table(
            ["result", "analytic", "exception type", "message"],
            [
                [Reference(("sit",)), "lorem.Draw", "builtins.ValueError", "sit"],
                [
                    Reference(("amet", "elit")),
                    "lorem.Draw",
                    "builtins.ValueError",
                    "sit",
                ],
            ],
        )
        assert FailedAnalytics().compute([]) == Table(
            ["result", "analytic", "exception type", "message"], []
        )


if __name__ == "__main__":
    unittest.main()
