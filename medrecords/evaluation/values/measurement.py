"""Measurements and assessments of single values."""

from __future__ import annotations

import math
from enum import Enum
from statistics import NormalDist
from typing import TYPE_CHECKING, Optional

from medrecords.evaluation.values._json import JsonObject, encode_float, encode_value

if TYPE_CHECKING:
    from graphrecords import Value

    from medrecords.evaluation.values._json import (
        AssessmentDocument,
        MeasurementDocument,
    )


class Unit(Enum):
    """Enumeration of the units of a number.

    A typeset report prints a share in percent and points in percentage points.
    The numbers themselves are fractions. Durations and datetimes have no unit.
    """

    Share = "share"
    Points = "points"


class Measurement:
    """A number with the uncertainty of its estimation.

    The uncertainty is an interval, a p-value, or both. An interval can say
    the confidence level it has. A counted share can also have its counts.
    """

    _value: float
    _lower: Optional[float]
    _upper: Optional[float]
    _p_value: Optional[float]
    _unit: Optional[Unit]
    _count: Optional[int]
    _total: Optional[int]
    _confidence: Optional[float]

    def __init__(
        self,
        value: float,
        lower: Optional[float] = None,
        upper: Optional[float] = None,
        p_value: Optional[float] = None,
        *,
        unit: Optional[Unit] = None,
        count: Optional[int] = None,
        total: Optional[int] = None,
        confidence: Optional[float] = None,
    ) -> None:
        """Initializes a measurement.

        Args:
            value (float): The estimate.
            lower (Optional[float]): The lower end of its interval. Defaults to
                None.
            upper (Optional[float]): The upper end of its interval. Defaults to
                None.
            p_value (Optional[float]): The p-value of the test it came from.
                Defaults to None.
            unit (Optional[Unit]): What the estimate and its interval measure,
                or None for a plain number. Defaults to None.
            count (Optional[int]): The count of a share, given together with
                the total. Defaults to None.
            total (Optional[int]): The total the count is out of, given
                together with the count. Defaults to None.
            confidence (Optional[float]): The confidence level of the interval,
                such as 0.95, or None for a range that is not an interval at a
                level. Defaults to None.

        Raises:
            ValueError: If only one of the count and the total is given.
        """
        self._value = float(value)
        self._lower = None if lower is None else float(lower)
        self._upper = None if upper is None else float(upper)
        self._p_value = None if p_value is None else float(p_value)
        self._unit = unit
        self._count = count
        self._total = total
        self._confidence = confidence

        if (count is None) != (total is None):
            msg = "the count and the total of a measurement must be given together"
            raise ValueError(msg)

    @classmethod
    def from_proportion(
        cls, successes: int, total: int, confidence: float = 0.95
    ) -> Measurement:
        """Estimates a share with a Wilson score interval.

        The measurement has the share unit and the counts. The interval starts
        at zero if there are no successes and ends at one if there are no
        failures.

        Args:
            successes (int): How many of the trials succeeded.
            total (int): How many trials there were.
            confidence (float): The confidence level of the interval. Defaults
                to 0.95.

        Returns:
            Measurement: The share with its interval and its counts.

        Raises:
            ValueError: If there are no trials, more successes than trials, or
                the confidence level is not strictly between 0 and 1.
        """
        if total < 1:
            msg = "a proportion needs at least one trial"
            raise ValueError(msg)

        if not 0 <= successes <= total:
            msg = f"expected between 0 and {total} successes, got {successes}"
            raise ValueError(msg)

        if not 0 < confidence < 1:
            msg = f"expected a confidence level between 0 and 1, got {confidence}"
            raise ValueError(msg)

        z = NormalDist().inv_cdf(1 - (1 - confidence) / 2)
        share = successes / total
        denominator = 1 + z * z / total
        centre = (share + z * z / (2 * total)) / denominator
        half = (
            z * math.sqrt(share * (1 - share) / total + z * z / (4 * total * total))
        ) / denominator
        return cls(
            share,
            lower=0.0 if successes == 0 else centre - half,
            upper=1.0 if successes == total else centre + half,
            unit=Unit.Share,
            count=successes,
            total=total,
            confidence=confidence,
        )

    @property
    def value(self) -> float:
        """The estimate.

        Returns:
            float: The estimate.
        """
        return self._value

    @property
    def lower(self) -> Optional[float]:
        """The lower end of the interval.

        Returns:
            Optional[float]: The lower end, or None.
        """
        return self._lower

    @property
    def upper(self) -> Optional[float]:
        """The upper end of the interval.

        Returns:
            Optional[float]: The upper end, or None.
        """
        return self._upper

    @property
    def p_value(self) -> Optional[float]:
        """The p-value of the test the measurement came from.

        Returns:
            Optional[float]: The p-value, or None.
        """
        return self._p_value

    @property
    def unit(self) -> Optional[Unit]:
        """What the estimate and its interval measure.

        Returns:
            Optional[Unit]: The unit, or None for a plain number.
        """
        return self._unit

    @property
    def count(self) -> Optional[int]:
        """The count of a share.

        Returns:
            Optional[int]: The count, or None for a measurement without counts.
        """
        return self._count

    @property
    def total(self) -> Optional[int]:
        """The total the count of a share is out of.

        Returns:
            Optional[int]: The total, or None for a measurement without counts.
        """
        return self._total

    @property
    def confidence(self) -> Optional[float]:
        """The confidence level of the interval.

        Returns:
            Optional[float]: The level, or None for a range that is not an
                interval at a level.
        """
        return self._confidence

    def _to_document(self) -> MeasurementDocument:
        return {
            "kind": "measurement",
            "value": encode_float(self._value),
            "lower": None if self._lower is None else encode_float(self._lower),
            "upper": None if self._upper is None else encode_float(self._upper),
            "p_value": None if self._p_value is None else encode_float(self._p_value),
            "unit": None if self._unit is None else self._unit.value,
            "count": self._count,
            "total": self._total,
            "confidence": self._confidence,
        }

    @classmethod
    def _from_document(cls, document: JsonObject) -> Measurement:
        try:
            return cls(
                document.number("value"),
                document.optional_number("lower"),
                document.optional_number("upper"),
                document.optional_number("p_value"),
                unit=document.optional_member("unit", Unit),
                count=document.optional_integer("count"),
                total=document.optional_integer("total"),
                confidence=document.optional_number("confidence"),
            )
        except ValueError as error:
            msg = f"{error} at {document.path}"
            raise ValueError(msg) from error

    def __eq__(self, other: object) -> bool:
        """Compares the Measurement with another one by its numbers, unit and counts.

        Args:
            other (object): The object to compare against.

        Returns:
            bool: True if both have the same numbers, unit, counts and level, otherwise
                False.
        """
        if not isinstance(other, Measurement):
            return NotImplemented

        return (
            self._value == other._value
            and self._lower == other._lower
            and self._upper == other._upper
            and self._p_value == other._p_value
            and self._unit == other._unit
            and self._count == other._count
            and self._total == other._total
            and self._confidence == other._confidence
        )

    def __repr__(self) -> str:
        """Returns the string representation of the Measurement.

        Returns:
            str: The numbers of the Measurement, and its unit and its counts
                when it has them.
        """
        parts = [
            repr(self._value),
            f"lower={self._lower!r}",
            f"upper={self._upper!r}",
            f"p_value={self._p_value!r}",
        ]

        if self._unit is not None:
            parts.append(f"unit={self._unit!r}")

        if self._count is not None:
            parts.extend((f"count={self._count!r}", f"total={self._total!r}"))

        if self._confidence is not None:
            parts.append(f"confidence={self._confidence!r}")

        return f"Measurement({', '.join(parts)})"


class Assessment:
    """A value checked against a requirement, with the verdict of the check.

    A typeset report prints the verdict as "passed" or "failed" and the
    requirement after "required:". An assessment with its own labels for the
    verdicts, such as "within limit" and "over limit", is printed with those
    labels and with its requirement alone, such as "at most 0.5 pp".
    """

    _value: Value
    _requirement: str
    _passed: bool
    _unit: Optional[Unit]
    _passed_label: Optional[str]
    _failed_label: Optional[str]

    def __init__(
        self,
        value: Value,
        requirement: str,
        *,
        passed: bool,
        unit: Optional[Unit] = None,
        passed_label: Optional[str] = None,
        failed_label: Optional[str] = None,
    ) -> None:
        """Initializes an assessment.

        Args:
            value (Value): The value that was found.
            requirement (str): The condition the value must meet, such as
                "at least 99.0%".
            passed (bool): Whether the value met the requirement.
            unit (Optional[Unit]): What a numeric value measures, or None for a
                plain value. Defaults to None.
            passed_label (Optional[str]): The verdict of a value that met the
                requirement, given together with the failed label, or None for
                "passed". Defaults to None.
            failed_label (Optional[str]): The verdict of a value that did not
                meet the requirement, given together with the passed label, or
                None for "failed". Defaults to None.

        Raises:
            ValueError: If only one of the passed and the failed label is given.
        """
        self._value = value
        self._requirement = requirement
        self._passed = passed
        self._unit = unit
        self._passed_label = passed_label
        self._failed_label = failed_label

        if (passed_label is None) != (failed_label is None):
            msg = "the passed and the failed label of an assessment must be given together"
            raise ValueError(msg)

    @property
    def value(self) -> Value:
        """The value that was found.

        Returns:
            Value: The value.
        """
        return self._value

    @property
    def requirement(self) -> str:
        """What was required of the value.

        Returns:
            str: The requirement label.
        """
        return self._requirement

    @property
    def passed(self) -> bool:
        """Whether the value met the requirement.

        Returns:
            bool: True if the assessment passed, otherwise False.
        """
        return self._passed

    @property
    def unit(self) -> Optional[Unit]:
        """What the assessed value measures.

        Returns:
            Optional[Unit]: The unit, or None for a plain value.
        """
        return self._unit

    @property
    def passed_label(self) -> Optional[str]:
        """The verdict of a value that met the requirement.

        Returns:
            Optional[str]: The passed label, or None for "passed".
        """
        return self._passed_label

    @property
    def failed_label(self) -> Optional[str]:
        """The verdict of a value that did not meet the requirement.

        Returns:
            Optional[str]: The failed label, or None for "failed".
        """
        return self._failed_label

    def _to_document(self) -> AssessmentDocument:
        return {
            "kind": "assessment",
            "value": encode_value(self._value),
            "requirement": self._requirement,
            "passed": self._passed,
            "unit": None if self._unit is None else self._unit.value,
            "passed_label": self._passed_label,
            "failed_label": self._failed_label,
        }

    @classmethod
    def _from_document(cls, document: JsonObject) -> Assessment:
        try:
            return cls(
                JsonObject._decoded_value(
                    document.content("value"), f"{document.path}.value"
                ),
                document.string("requirement"),
                passed=document.boolean("passed"),
                unit=document.optional_member("unit", Unit),
                passed_label=document.optional_string("passed_label"),
                failed_label=document.optional_string("failed_label"),
            )
        except ValueError as error:
            msg = f"{error} at {document.path}"
            raise ValueError(msg) from error

    def __eq__(self, other: object) -> bool:
        """Compares the Assessment with another one by its contents.

        Args:
            other (object): The object to compare against.

        Returns:
            bool: True if both have the same value, requirement label, verdict,
                unit and labels of the verdict, otherwise False.
        """
        if not isinstance(other, Assessment):
            return NotImplemented

        return (
            self._value == other._value
            and self._requirement == other._requirement
            and self._passed == other._passed
            and self._unit == other._unit
            and self._passed_label == other._passed_label
            and self._failed_label == other._failed_label
        )

    def __repr__(self) -> str:
        """Returns the string representation of the Assessment.

        Returns:
            str: The value, requirement label and verdict of the Assessment, and
                its unit and the labels of its verdict when it has them.
        """
        parts = [
            repr(self._value),
            repr(self._requirement),
            f"passed={self._passed!r}",
        ]

        if self._unit is not None:
            parts.append(f"unit={self._unit!r}")

        if self._passed_label is not None:
            parts.extend(
                (
                    f"passed_label={self._passed_label!r}",
                    f"failed_label={self._failed_label!r}",
                )
            )

        return f"Assessment({', '.join(parts)})"
