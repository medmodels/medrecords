"""The axes of charts and the references drawn on them."""

from __future__ import annotations

import math
from enum import Enum
from itertools import pairwise
from typing import TYPE_CHECKING, List, Optional, Sequence, Tuple

from medrecords.evaluation.values.measurement import Unit

if TYPE_CHECKING:
    from medrecords.evaluation.values._json import (
        AxisDocument,
        JsonObject,
        ReferenceDiagonalDocument,
        ReferenceValueDocument,
    )


class Scale(Enum):
    """Enumeration of how a chart spaces a value axis.

    A linear axis spaces equal differences evenly. A logarithmic axis spaces
    equal ratios evenly and marks zero on its own line below the smallest
    positive value; negative values do not belong on a logarithmic axis. A
    histogram on a logarithmic axis counts zero and negative values with the
    other values below its first edge.
    """

    Linear = "linear"
    Logarithmic = "logarithmic"


class Axis:
    """A number axis of a chart, with its label, scale and unit."""

    _label: str
    _scale: Scale
    _unit: Optional[Unit]

    def __init__(
        self,
        label: str,
        *,
        scale: Scale = Scale.Linear,
        unit: Optional[Unit] = None,
    ) -> None:
        """Initializes an axis.

        Args:
            label (str): What the axis measures.
            scale (Scale): How the axis is spaced. Defaults to Scale.Linear.
            unit (Optional[Unit]): What the numbers plotted on the axis measure,
                or None for plain numbers. Defaults to None.
        """
        self._label = label
        self._scale = scale
        self._unit = unit

    @property
    def label(self) -> str:
        """What the axis measures.

        Returns:
            str: The caption of the axis.
        """
        return self._label

    @property
    def scale(self) -> Scale:
        """How the axis is spaced.

        Returns:
            Scale: The scale of the axis.
        """
        return self._scale

    @property
    def unit(self) -> Optional[Unit]:
        """What the numbers plotted on the axis measure.

        Returns:
            Optional[Unit]: The unit, or None for plain numbers.
        """
        return self._unit

    def _to_document(self) -> AxisDocument:
        return {
            "label": self._label,
            "scale": self._scale.value,
            "unit": None if self._unit is None else self._unit.value,
        }

    @classmethod
    def _from_document(cls, document: JsonObject) -> Axis:
        return cls(
            document.string("label"),
            scale=document.member("scale", Scale),
            unit=document.optional_member("unit", Unit),
        )

    def __eq__(self, other: object) -> bool:
        """Compares the Axis with another one by its label, scale and unit.

        Args:
            other (object): The object to compare against.

        Returns:
            bool: True if both have the same label, scale and unit, otherwise
                False.
        """
        if not isinstance(other, Axis):
            return NotImplemented

        return (
            self._label == other._label
            and self._scale == other._scale
            and self._unit == other._unit
        )

    def __repr__(self) -> str:
        """Returns the string representation of the Axis.

        Returns:
            str: The label and scale of the Axis, and its unit when it has one.
        """
        parts = [repr(self._label), f"scale={self._scale!r}"]

        if self._unit is not None:
            parts.append(f"unit={self._unit!r}")

        return f"Axis({', '.join(parts)})"


class ReferenceValue:
    """A value the marks of a chart are read against, drawn as a line."""

    _value: float
    _label: Optional[str]
    _band: Optional[Tuple[float, float]]

    def __init__(
        self,
        value: float,
        *,
        label: Optional[str] = None,
        band: Optional[Tuple[float, float]] = None,
    ) -> None:
        """Initializes a reference at one value of the value axis.

        Args:
            value (float): The value the line is drawn at, such as the value of
                no effect.
            label (Optional[str]): The label of the line, such as "no effect",
                or None for a line without a label. Defaults to None.
            band (Optional[Tuple[float, float]]): The lower and the upper end
                of the range shaded around the line, such as the values chance
                alone explains, or None for no band. Defaults to None.

        Raises:
            ValueError: If the value or an end of the band is not finite.
        """
        self._value = float(value)
        self._label = label
        self._band = None if band is None else (float(band[0]), float(band[1]))

        numbers = (self._value, *(() if self._band is None else self._band))

        if not all(math.isfinite(number) for number in numbers):
            msg = "the value and the band of a reference must be finite"
            raise ValueError(msg)

    @property
    def value(self) -> float:
        """The value the line is drawn at.

        Returns:
            float: The value.
        """
        return self._value

    @property
    def label(self) -> Optional[str]:
        """The label of the line.

        Returns:
            Optional[str]: The label, or None for a line without one.
        """
        return self._label

    @property
    def band(self) -> Optional[Tuple[float, float]]:
        """The range shaded around the line.

        Returns:
            Optional[Tuple[float, float]]: The lower and the upper end of the
                band, or None for no band.
        """
        return self._band

    def _to_document(self) -> ReferenceValueDocument:
        return {
            "value": self._value,
            "label": self._label,
            "band": None if self._band is None else list(self._band),
        }

    @classmethod
    def _from_document(cls, document: JsonObject) -> ReferenceValue:
        band = document.optional_pair("band")

        try:
            return cls(
                document.number("value"),
                label=document.optional_string("label"),
                band=band,
            )
        except ValueError as error:
            msg = f"{error} at {document.path}"
            raise ValueError(msg) from error

    def __eq__(self, other: object) -> bool:
        """Compares the ReferenceValue with another one by its contents.

        Args:
            other (object): The object to compare against.

        Returns:
            bool: True if both have the same value, label and band, otherwise
                False.
        """
        if not isinstance(other, ReferenceValue):
            return NotImplemented

        return (
            self._value == other._value
            and self._label == other._label
            and self._band == other._band
        )

    def __repr__(self) -> str:
        """Returns the string representation of the ReferenceValue.

        Returns:
            str: The value of the ReferenceValue, and its label and band when
                it has them.
        """
        parts = [repr(self._value)]

        if self._label is not None:
            parts.append(f"label={self._label!r}")

        if self._band is not None:
            parts.append(f"band={self._band!r}")

        return f"ReferenceValue({', '.join(parts)})"


class ReferenceDiagonal:
    """The diagonal of a plane, the line its marks are read against."""

    _label: Optional[str]
    _band: Optional[List[Tuple[float, float, float]]]

    def __init__(
        self,
        *,
        label: Optional[str] = None,
        band: Optional[Sequence[Tuple[float, float, float]]] = None,
    ) -> None:
        """Initializes a reference at the diagonal of a plane.

        Args:
            label (Optional[str]): The label of the line, such as "no
                difference", or None for a line without a label. Defaults to
                None.
            band (Optional[Sequence[Tuple[float, float, float]]]): The range
                shaded around the line, as positions on the horizontal axis
                with the lower and the upper end of the band there, in
                ascending order of the positions, or None for no band.
                Defaults to None.

        Raises:
            ValueError: If a number of the band is not finite, or its positions
                are not in ascending order.
        """
        self._label = label
        self._band = (
            None
            if band is None
            else [(float(x), float(lower), float(upper)) for x, lower, upper in band]
        )

        if self._band is None:
            return

        if not all(math.isfinite(number) for step in self._band for number in step):
            msg = "the band of a reference must be finite"
            raise ValueError(msg)

        if any(former[0] > latter[0] for former, latter in pairwise(self._band)):
            msg = "the positions of the band of a reference must ascend"
            raise ValueError(msg)

    @property
    def label(self) -> Optional[str]:
        """The label of the line.

        Returns:
            Optional[str]: The label, or None for a line without one.
        """
        return self._label

    @property
    def band(self) -> Optional[List[Tuple[float, float, float]]]:
        """The range shaded around the line.

        Returns:
            Optional[List[Tuple[float, float, float]]]: The positions on the
                horizontal axis with the lower and the upper end of the band
                there, or None for no band.
        """
        return None if self._band is None else list(self._band)

    def _to_document(self) -> ReferenceDiagonalDocument:
        return {
            "label": self._label,
            "band": None
            if self._band is None
            else [[x, lower, upper] for x, lower, upper in self._band],
        }

    @classmethod
    def _from_document(cls, document: JsonObject) -> ReferenceDiagonal:
        band = None if document.content("band") is None else document.triples("band")

        try:
            return cls(label=document.optional_string("label"), band=band)
        except ValueError as error:
            msg = f"{error} at {document.path}"
            raise ValueError(msg) from error

    def __eq__(self, other: object) -> bool:
        """Compares the ReferenceDiagonal with another one by its contents.

        Args:
            other (object): The object to compare against.

        Returns:
            bool: True if both have the same label and band, otherwise False.
        """
        if not isinstance(other, ReferenceDiagonal):
            return NotImplemented

        return self._label == other._label and self._band == other._band

    def __repr__(self) -> str:
        """Returns the string representation of the ReferenceDiagonal.

        Returns:
            str: The label of the ReferenceDiagonal and the number of positions
                of its band, when it has them.
        """
        parts: List[str] = []

        if self._label is not None:
            parts.append(f"label={self._label!r}")

        if self._band is not None:
            parts.append(f"band of {len(self._band)} positions")

        return f"ReferenceDiagonal({', '.join(parts)})"
