"""Analytics for any input: limits on a number, and tables of what did not hold."""

from __future__ import annotations

from decimal import Decimal
from typing import (
    TYPE_CHECKING,
    Any,
    List,
    Mapping,
    Optional,
    Sequence,
    Union,
)

from medrecords.evaluation.analytic import Analytic
from medrecords.evaluation.by_key import ByKey
from medrecords.evaluation.entry import Failure
from medrecords.evaluation.outline import Failed
from medrecords.evaluation.values.measurement import Assessment, Unit
from medrecords.evaluation.values.table import Table

if TYPE_CHECKING:
    from medrecords.evaluation.analytic import Detail
    from medrecords.evaluation.values.table import Cell


def _limit_text(limit: float, unit: Optional[Unit]) -> str:
    if unit is None:
        return f"{Decimal(repr(limit)).normalize():f}"

    percent = f"{(Decimal(repr(limit)) * 100).normalize():f}"

    return f"{percent}%" if unit is Unit.Share else f"{percent} pp"


class AtLeast(Analytic[float, Assessment]):
    """Checks that a number is at least a minimum."""

    _minimum: float
    _unit: Optional[Unit]

    def __init__(self, minimum: float, *, unit: Optional[Unit] = None) -> None:
        """Initializes a check against a minimum.

        Args:
            minimum (float): The smallest acceptable number.
            unit (Optional[Unit]): What the number and the minimum measure, or
                None for plain numbers. Defaults to None.
        """
        self._minimum = minimum
        self._unit = unit

    def compute(self, value: float, /) -> Assessment:
        """Checks the number.

        Args:
            value (float): The number.

        Returns:
            Assessment: The number with the requirement, passed if the number
                is at least the minimum.
        """
        return Assessment(
            value,
            f"at least {_limit_text(self._minimum, self._unit)}",
            passed=value >= self._minimum,
            unit=self._unit,
        )

    def parameters(self) -> Mapping[str, Detail]:
        """Records the minimum.

        Returns:
            Mapping[str, Detail]: The minimum.
        """
        return {"minimum": self._minimum}


class AtMost(Analytic[float, Assessment]):
    """Checks that a number is at most a maximum."""

    _maximum: float
    _unit: Optional[Unit]

    def __init__(self, maximum: float, *, unit: Optional[Unit] = None) -> None:
        """Initializes a check against a maximum.

        Args:
            maximum (float): The largest acceptable number.
            unit (Optional[Unit]): What the number and the maximum measure, or
                None for plain numbers. Defaults to None.
        """
        self._maximum = maximum
        self._unit = unit

    def compute(self, value: float, /) -> Assessment:
        """Checks the number.

        Args:
            value (float): The number.

        Returns:
            Assessment: The number with the requirement, passed if the number
                is at most the maximum.
        """
        return Assessment(
            value,
            f"at most {_limit_text(self._maximum, self._unit)}",
            passed=value <= self._maximum,
            unit=self._unit,
        )

    def parameters(self) -> Mapping[str, Detail]:
        """Records the maximum.

        Returns:
            Mapping[str, Detail]: The maximum.
        """
        return {"maximum": self._maximum}


class FailedChecks(Analytic[ByKey[Any, Union[Assessment, Failure]], Table]):
    """Lists the checks that did not pass or could not be computed."""

    def compute(self, checks: ByKey[Any, Union[Assessment, Failure]], /) -> Table:
        """Lists the checks that did not pass, by key.

        Args:
            checks (ByKey[Any, Union[Assessment, Failure]]): The checks
                by key, each an assessment or the failure of the step that would
                have made it.

        Returns:
            Table: One row per check that did not pass, with its key, value
                and requirement, and one per check that could not be computed,
                with its key and "not computed" as its value.
        """
        rows: List[List[Cell]] = [
            [key, check.value, check.requirement]
            if isinstance(check, Assessment)
            else [key, "not computed", None]
            for key, check in checks.items()
            if not isinstance(check, Assessment) or not check.passed
        ]

        return Table(["check", "value", "required"], rows)


class FailedAnalytics(Analytic[Sequence[Failed], Table]):
    """Lists the results without a value, with what raised and its error."""

    def compute(self, failed: Sequence[Failed], /) -> Table:
        """Lists the results the failed computations left without a value.

        Args:
            failed (Sequence[Failed]): The failed computations, as the failures
                of members of an outline give them.

        Returns:
            Table: One row per result without a value, with the reference to
                the result, the name the analytic that raised is recorded
                under, the exception type and the message.
        """
        rows: List[List[Cell]] = [
            [
                result,
                one.analytic,
                one.failure.exception_type,
                one.failure.message,
            ]
            for one in failed
            for result in one.results
        ]

        return Table(["result", "analytic", "exception type", "message"], rows)
