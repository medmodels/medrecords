"""Charts of counts, points, lines, intervals and grids of numbers."""

from __future__ import annotations

import math
from enum import Enum
from itertools import pairwise
from typing import TYPE_CHECKING, Dict, List, Mapping, Optional, Sequence, Tuple

import polars as pl

from medrecords.evaluation.values._json import JsonObject, encode_value
from medrecords.evaluation.values.axis import (
    Axis,
    ReferenceDiagonal,
    ReferenceValue,
)
from medrecords.evaluation.values.measurement import Measurement, Unit
from medrecords.evaluation.values.table import Cell, Table

if TYPE_CHECKING:
    from graphrecords import Value

    from medrecords.evaluation.by_key import ByKey
    from medrecords.evaluation.values._json import (
        CountsDocument,
        CurveDocument,
        IntervalsDocument,
        MatrixDocument,
        ScatterDocument,
    )


class Arrangement(Enum):
    """Enumeration of how a typeset report draws the results of several keys.

    Overlaid results are drawn in one chart. Results in panels are drawn in one
    chart each, side by side on a shared axis. The arrangement is set on the
    result that reports the keys; where none is set, every output chooses.
    """

    Overlay = "overlay"
    Panels = "panels"


class Counts:
    """How often each value occurs, with the total the shares are computed from.

    The total is the number of values counted. It is larger than the sum of the
    counts if only the most frequent values are listed; the values left out
    form the remainder. Values are compared as dictionary keys are. Two Counts
    with the same values in a different order are not equal.
    """

    _counts: Dict[Value, int]
    _total: int
    _value_label: Optional[str]
    _count_label: Optional[str]
    _remainder_label: Optional[str]

    def __init__(
        self,
        counts: ByKey[Value, int],
        total: Optional[int] = None,
        *,
        value_label: Optional[str] = None,
        count_label: Optional[str] = None,
        remainder_label: Optional[str] = None,
    ) -> None:
        """Initializes counts from how often every value occurs, by the value.

        Args:
            counts (ByKey[Value, int]): How often every value occurs, in the
                order they are listed.
            total (Optional[int]): The number of values counted, or None for
                the sum of the counts. Defaults to None.
            value_label (Optional[str]): The caption of the category axis, such
                as "diagnosis", or None for no caption. Defaults to None.
            count_label (Optional[str]): The plural noun for the counted values
                on the share axis and in the legend, such as "patients", or
                None for "values". Defaults to None.
            remainder_label (Optional[str]): The label of the last row, which
                counts the values left out, or None for "other values".
                Defaults to None.

        Raises:
            ValueError: If a count is negative, or the total is below the sum of
                the counts.
        """
        self._counts = dict(counts)
        self._total = sum(self._counts.values()) if total is None else total
        self._value_label = value_label
        self._count_label = count_label
        self._remainder_label = remainder_label

        if any(count < 0 for count in self._counts.values()):
            msg = "every count must be zero or more"
            raise ValueError(msg)

        if self._total < sum(self._counts.values()):
            msg = "the total must be at least the sum of the counts"
            raise ValueError(msg)

    @property
    def by_value(self) -> Dict[Value, int]:
        """How often every value occurs.

        Returns:
            Dict[Value, int]: The count per value, in the order given.
        """
        return dict(self._counts)

    @property
    def total(self) -> int:
        """The number of values counted.

        Returns:
            int: The total the shares are of.
        """
        return self._total

    @property
    def value_label(self) -> Optional[str]:
        """The caption of the category axis.

        Returns:
            Optional[str]: The caption, or None.
        """
        return self._value_label

    @property
    def count_label(self) -> Optional[str]:
        """The plural noun for the counted values.

        Returns:
            Optional[str]: The noun on the share axis and in the legend, or None.
        """
        return self._count_label

    @property
    def remainder_label(self) -> Optional[str]:
        """The label of the row that counts the values left out.

        Returns:
            Optional[str]: The label, or None.
        """
        return self._remainder_label

    def to_table(self) -> Table:
        """Converts the Counts to a table of values, counts and shares.

        Returns:
            Table: One row per value with its count and its share of the total,
                which is None if the total is zero. The share column has the
                share unit.
        """
        rows: List[List[Cell]] = [
            [value, count, None if self._total == 0 else count / self._total]
            for value, count in self._counts.items()
        ]

        return Table(["value", "count", "share"], rows, units={"share": Unit.Share})

    def to_polars(self) -> pl.DataFrame:
        """Converts the Counts to a Polars DataFrame of values, counts and shares.

        Returns:
            pl.DataFrame: One row per value with its count and its share.
        """
        return self.to_table().to_polars()

    def _to_document(self) -> CountsDocument:
        return {
            "kind": "counts",
            "counts": [
                {"value": encode_value(value), "count": count}
                for value, count in self._counts.items()
            ],
            "total": self._total,
            "value_label": self._value_label,
            "count_label": self._count_label,
            "remainder_label": self._remainder_label,
        }

    @classmethod
    def _from_document(cls, document: JsonObject) -> Counts:
        counts: Dict[Value, int] = {}

        for index, item in enumerate(document.sequence("counts")):
            counted = JsonObject(item, f"{document.path}.counts[{index}]")
            value = JsonObject._decoded_value(
                counted.content("value"), f"{counted.path}.value"
            )
            counts[value] = counted.integer("count")

        try:
            return cls(
                counts,
                document.integer("total"),
                value_label=document.optional_string("value_label"),
                count_label=document.optional_string("count_label"),
                remainder_label=document.optional_string("remainder_label"),
            )
        except ValueError as error:
            msg = f"{error} at {document.path}"
            raise ValueError(msg) from error

    def __eq__(self, other: object) -> bool:
        """Compares the Counts with another one by its contents.

        Args:
            other (object): The object to compare against.

        Returns:
            bool: True if both have the same counts in the same order, the same
                total and labels, otherwise False.
        """
        if not isinstance(other, Counts):
            return NotImplemented

        return (
            list(self._counts.items()) == list(other._counts.items())
            and self._total == other._total
            and self._value_label == other._value_label
            and self._count_label == other._count_label
            and self._remainder_label == other._remainder_label
        )

    def __repr__(self) -> str:
        """Returns the string representation of the Counts.

        Returns:
            str: The number of values listed and the total of the Counts.
        """
        return f"Counts({len(self._counts)} values of {self._total})"


def _decoded_diagonal(document: JsonObject) -> Optional[ReferenceDiagonal]:
    reference = document.optional_document("reference")

    return None if reference is None else ReferenceDiagonal._from_document(reference)


class Scatter:
    """Points in a plane, optionally labelled."""

    _points: List[Tuple[float, float]]
    _x: Axis
    _y: Axis
    _labels: Dict[int, str]
    _reference: Optional[ReferenceDiagonal]

    def __init__(
        self,
        points: Sequence[Tuple[float, float]],
        *,
        x: Axis,
        y: Axis,
        labels: Optional[Mapping[int, str]] = None,
        reference: Optional[ReferenceDiagonal] = None,
    ) -> None:
        """Initializes a scatter from its points.

        Args:
            points (Sequence[Tuple[float, float]]): The points, each as its
                horizontal and vertical coordinate, all finite.
            x (Axis): The horizontal axis.
            y (Axis): The vertical axis.
            labels (Optional[Mapping[int, str]]): The labels of the labelled
                points, by the index of the point. A typeset report numbers
                these points and lists their labels by number. Defaults to
                None.
            reference (Optional[ReferenceDiagonal]): The diagonal drawn as a
                reference, or None for none. Defaults to None.

        Raises:
            ValueError: If a coordinate is not finite, a label refers to a point
                that does not exist, or the axes of a scatter with a reference
                have different units.
        """
        self._points = [(float(x), float(y)) for x, y in points]
        self._x = x
        self._y = y
        self._labels = {} if labels is None else dict(labels)
        self._reference = reference

        if not all(
            math.isfinite(first) and math.isfinite(second)
            for first, second in self._points
        ):
            msg = "every coordinate of a scatter must be finite"
            raise ValueError(msg)

        for index in self._labels:
            if not 0 <= index < len(self._points):
                msg = (
                    f"a label refers to point {index}, which the scatter does not have"
                )
                raise ValueError(msg)

        if reference is not None and x.unit != y.unit:
            msg = (
                f"expected both axes in the same unit for a diagonal, got {x.unit!r} and "
                f"{y.unit!r}"
            )
            raise ValueError(msg)

    @property
    def points(self) -> List[Tuple[float, float]]:
        """The points of the Scatter.

        Returns:
            List[Tuple[float, float]]: Every point, in the order given.
        """
        return list(self._points)

    @property
    def x(self) -> Axis:
        """The horizontal axis.

        Returns:
            Axis: The axis the first coordinate of every point is plotted on.
        """
        return self._x

    @property
    def y(self) -> Axis:
        """The vertical axis.

        Returns:
            Axis: The axis the second coordinate of every point is plotted on.
        """
        return self._y

    @property
    def labels(self) -> Dict[int, str]:
        """The labels of the labelled points.

        Returns:
            Dict[int, str]: The label by the index of its point.
        """
        return dict(self._labels)

    @property
    def reference(self) -> Optional[ReferenceDiagonal]:
        """The diagonal drawn as a reference.

        Returns:
            Optional[ReferenceDiagonal]: The reference, or None for none.
        """
        return self._reference

    def to_polars(self) -> pl.DataFrame:
        """Converts the points to a Polars DataFrame.

        Returns:
            pl.DataFrame: One row per point with its two coordinates and its
                label, which is None for a point without one.
        """
        return pl.DataFrame(
            {
                "x": [x for x, _ in self._points],
                "y": [y for _, y in self._points],
                "label": [
                    self._labels.get(index) for index in range(len(self._points))
                ],
            },
            schema={
                "x": pl.Float64,
                "y": pl.Float64,
                "label": pl.String,
            },
        )

    def _to_document(self) -> ScatterDocument:
        return {
            "kind": "scatter",
            "points": [[x, y] for x, y in self._points],
            "x": self._x._to_document(),
            "y": self._y._to_document(),
            "labels": [
                {"index": index, "label": label}
                for index, label in self._labels.items()
            ],
            "reference": None
            if self._reference is None
            else self._reference._to_document(),
        }

    @classmethod
    def _from_document(cls, document: JsonObject) -> Scatter:
        points = document.pairs("points")
        labels: Dict[int, str] = {}

        for index, item in enumerate(document.sequence("labels")):
            label = JsonObject(item, f"{document.path}.labels[{index}]")
            labels[label.integer("index")] = label.string("label")

        try:
            return cls(
                points,
                x=Axis._from_document(document.document("x")),
                y=Axis._from_document(document.document("y")),
                labels=labels,
                reference=_decoded_diagonal(document),
            )
        except ValueError as error:
            msg = f"{error} at {document.path}"
            raise ValueError(msg) from error

    def __eq__(self, other: object) -> bool:
        """Compares the Scatter with another one by its contents.

        Args:
            other (object): The object to compare against.

        Returns:
            bool: True if both have the same points in the same order, the same
                axes, point labels and reference, otherwise False.
        """
        if not isinstance(other, Scatter):
            return NotImplemented

        return (
            self._points == other._points
            and self._x == other._x
            and self._y == other._y
            and self._labels == other._labels
            and self._reference == other._reference
        )

    def __repr__(self) -> str:
        """Returns the string representation of the Scatter.

        Returns:
            str: The number of points and labels of the Scatter.
        """
        return f"Scatter({len(self._points)} points, {len(self._labels)} labelled)"


class Curve:
    """A line in a plane, through its points in the order given."""

    _points: List[Tuple[float, float]]
    _x: Axis
    _y: Axis
    _band: Optional[List[Tuple[float, float]]]
    _reference: Optional[ReferenceDiagonal]

    def __init__(
        self,
        points: Sequence[Tuple[float, float]],
        *,
        x: Axis,
        y: Axis,
        band: Optional[Sequence[Tuple[float, float]]] = None,
        reference: Optional[ReferenceDiagonal] = None,
    ) -> None:
        """Initializes a curve from its points.

        Args:
            points (Sequence[Tuple[float, float]]): The points of the line, in
                order, each as its horizontal and vertical coordinate, all
                finite.
            x (Axis): The horizontal axis.
            y (Axis): The vertical axis.
            band (Optional[Sequence[Tuple[float, float]]]): The range shaded
                around the line, as the lower and the upper end on the vertical
                axis at every point, all finite, or None for no band. The points
                of a curve with a band must be in ascending order of their
                horizontal coordinate. Defaults to None.
            reference (Optional[ReferenceDiagonal]): The diagonal drawn as a
                reference, or None for none. Defaults to None.

        Raises:
            ValueError: If a coordinate or an end of the band is not finite,
                the band does not have one range per point, the points of a
                curve with a band are not in ascending order, or the axes of a
                curve with a reference have different units.
        """
        self._points = [(float(x), float(y)) for x, y in points]
        self._x = x
        self._y = y
        self._band = (
            None
            if band is None
            else [(float(lower), float(upper)) for lower, upper in band]
        )
        self._reference = reference

        pairs = self._points if self._band is None else self._points + self._band

        if not all(math.isfinite(number) for pair in pairs for number in pair):
            msg = "every coordinate and band end of a curve must be finite"
            raise ValueError(msg)

        if self._band is not None and len(self._band) != len(self._points):
            msg = "the band of a curve must hold one range per point"
            raise ValueError(msg)

        if self._band is not None and any(
            former[0] > latter[0] for former, latter in pairwise(self._points)
        ):
            msg = "the points of a curve with a band must ascend"
            raise ValueError(msg)

        if reference is not None and x.unit != y.unit:
            msg = (
                f"expected both axes in the same unit for a diagonal, got {x.unit!r} and "
                f"{y.unit!r}"
            )
            raise ValueError(msg)

    @property
    def points(self) -> List[Tuple[float, float]]:
        """The points of the Curve.

        Returns:
            List[Tuple[float, float]]: Every point, in the order given.
        """
        return list(self._points)

    @property
    def x(self) -> Axis:
        """The horizontal axis.

        Returns:
            Axis: The axis the first coordinate of every point is plotted on.
        """
        return self._x

    @property
    def y(self) -> Axis:
        """The vertical axis.

        Returns:
            Axis: The axis the second coordinate of every point is plotted on.
        """
        return self._y

    @property
    def band(self) -> Optional[List[Tuple[float, float]]]:
        """The range shaded around the line.

        Returns:
            Optional[List[Tuple[float, float]]]: The lower and the upper end of
                the band at every point, or None for no band.
        """
        return None if self._band is None else list(self._band)

    @property
    def reference(self) -> Optional[ReferenceDiagonal]:
        """The diagonal drawn as a reference.

        Returns:
            Optional[ReferenceDiagonal]: The reference, or None for none.
        """
        return self._reference

    def to_polars(self) -> pl.DataFrame:
        """Converts the points to a Polars DataFrame.

        Returns:
            pl.DataFrame: One row per point with its two coordinates and the
                lower and upper end of the band at that point, which are None
                for a curve without a band, in the order given.
        """
        band = self._band or [(None, None)] * len(self._points)

        return pl.DataFrame(
            {
                "x": [x for x, _ in self._points],
                "y": [y for _, y in self._points],
                "lower": [lower for lower, _ in band],
                "upper": [upper for _, upper in band],
            },
            schema={
                "x": pl.Float64,
                "y": pl.Float64,
                "lower": pl.Float64,
                "upper": pl.Float64,
            },
        )

    def _to_document(self) -> CurveDocument:
        return {
            "kind": "curve",
            "points": [[x, y] for x, y in self._points],
            "band": None
            if self._band is None
            else [[lower, upper] for lower, upper in self._band],
            "x": self._x._to_document(),
            "y": self._y._to_document(),
            "reference": None
            if self._reference is None
            else self._reference._to_document(),
        }

    @classmethod
    def _from_document(cls, document: JsonObject) -> Curve:
        band = None if document.content("band") is None else document.pairs("band")

        try:
            return cls(
                document.pairs("points"),
                x=Axis._from_document(document.document("x")),
                y=Axis._from_document(document.document("y")),
                band=band,
                reference=_decoded_diagonal(document),
            )
        except ValueError as error:
            msg = f"{error} at {document.path}"
            raise ValueError(msg) from error

    def __eq__(self, other: object) -> bool:
        """Compares the Curve with another one by its contents.

        Args:
            other (object): The object to compare against.

        Returns:
            bool: True if both have the same points in the same order, the same
                axes, band and reference, otherwise False.
        """
        if not isinstance(other, Curve):
            return NotImplemented

        return (
            self._points == other._points
            and self._x == other._x
            and self._y == other._y
            and self._band == other._band
            and self._reference == other._reference
        )

    def __repr__(self) -> str:
        """Returns the string representation of the Curve.

        Returns:
            str: The number of points of the Curve.
        """
        return f"Curve({len(self._points)} points)"


class Intervals:
    """Measurements on a shared axis, one row per label.

    A row shows the estimate of its measurement, and its interval if the
    measurement has both ends. Two Intervals with the same rows in a different
    order are not equal.
    """

    _rows: Dict[str, Measurement]
    _axis: Axis
    _reference: Optional[ReferenceValue]

    def __init__(
        self,
        rows: Mapping[str, Measurement],
        *,
        axis: Axis,
        reference: Optional[ReferenceValue] = None,
    ) -> None:
        """Initializes intervals from the measurements of their rows.

        Args:
            rows (Mapping[str, Measurement]): The measurement of every row by
                the label of the row, all finite and all in the unit of the
                axis. The rows are drawn from top to bottom in the order given.
            axis (Axis): The shared axis.
            reference (Optional[ReferenceValue]): The value drawn as a
                reference across the rows, such as the value of no effect, or
                None for none. Defaults to None.

        Raises:
            ValueError: If a measurement does not have the unit of the axis,
                or an estimate or an end of an interval is not finite.
        """
        self._rows = dict(rows)
        self._axis = axis
        self._reference = reference

        for label, measurement in self._rows.items():
            if measurement.unit != axis.unit:
                msg = (
                    f"expected the unit {axis.unit!r} of the axis for the measurement "
                    f"of {label!r}, got {measurement.unit!r}"
                )
                raise ValueError(msg)

        numbers = [
            number
            for measurement in self._rows.values()
            for number in (measurement.value, measurement.lower, measurement.upper)
        ]

        if not all(math.isfinite(number) for number in numbers if number is not None):
            msg = "every estimate and interval end of intervals must be finite"
            raise ValueError(msg)

    @property
    def rows(self) -> Dict[str, Measurement]:
        """The measurement of every row of the Intervals.

        Returns:
            Dict[str, Measurement]: The measurement by the label of its row, in
                the order given.
        """
        return dict(self._rows)

    @property
    def axis(self) -> Axis:
        """The shared axis.

        Returns:
            Axis: The axis every measurement is plotted on.
        """
        return self._axis

    @property
    def reference(self) -> Optional[ReferenceValue]:
        """The value drawn as a reference across the rows.

        Returns:
            Optional[ReferenceValue]: The reference, or None for none.
        """
        return self._reference

    def to_polars(self) -> pl.DataFrame:
        """Converts the rows to a Polars DataFrame.

        Returns:
            pl.DataFrame: One row per label with its estimate and the lower and
                upper end of its interval, which are None for a measurement
                without them, in the order given.
        """
        measurements = self._rows.values()

        return pl.DataFrame(
            {
                "label": list(self._rows),
                "value": [measurement.value for measurement in measurements],
                "lower": [measurement.lower for measurement in measurements],
                "upper": [measurement.upper for measurement in measurements],
            },
            schema={
                "label": pl.String,
                "value": pl.Float64,
                "lower": pl.Float64,
                "upper": pl.Float64,
            },
        )

    def _to_document(self) -> IntervalsDocument:
        return {
            "kind": "intervals",
            "rows": [
                {"label": label, "measurement": measurement._to_document()}
                for label, measurement in self._rows.items()
            ],
            "axis": self._axis._to_document(),
            "reference": None
            if self._reference is None
            else self._reference._to_document(),
        }

    @classmethod
    def _from_document(cls, document: JsonObject) -> Intervals:
        rows: Dict[str, Measurement] = {}

        for index, item in enumerate(document.sequence("rows")):
            row = JsonObject(item, f"{document.path}.rows[{index}]")
            rows[row.string("label")] = Measurement._from_document(
                row.document("measurement")
            )

        reference = document.optional_document("reference")

        try:
            return cls(
                rows,
                axis=Axis._from_document(document.document("axis")),
                reference=None
                if reference is None
                else ReferenceValue._from_document(reference),
            )
        except ValueError as error:
            msg = f"{error} at {document.path}"
            raise ValueError(msg) from error

    def __eq__(self, other: object) -> bool:
        """Compares the Intervals with other ones by their contents.

        Args:
            other (object): The object to compare against.

        Returns:
            bool: True if both have the same rows in the same order, the same
                axis and reference, otherwise False.
        """
        if not isinstance(other, Intervals):
            return NotImplemented

        return (
            list(self._rows.items()) == list(other._rows.items())
            and self._axis == other._axis
            and self._reference == other._reference
        )

    def __repr__(self) -> str:
        """Returns the string representation of the Intervals.

        Returns:
            str: The number of rows of the Intervals.
        """
        return f"Intervals({len(self._rows)} rows)"


class Matrix:
    """Numbers in a grid of labelled rows and columns, all in one unit."""

    _row_labels: List[str]
    _column_labels: List[str]
    _cells: List[List[Optional[float]]]
    _row_label: Optional[str]
    _column_label: Optional[str]
    _unit: Optional[Unit]

    def __init__(
        self,
        row_labels: Sequence[str],
        column_labels: Sequence[str],
        cells: Sequence[Sequence[Optional[float]]],
        *,
        row_label: Optional[str] = None,
        column_label: Optional[str] = None,
        unit: Optional[Unit] = None,
    ) -> None:
        """Initializes a matrix from its labels and cells.

        Args:
            row_labels (Sequence[str]): The label of every row.
            column_labels (Sequence[str]): The label of every column.
            cells (Sequence[Sequence[Optional[float]]]): The numbers, one row
                per row label with one cell per column label, all finite, and
                None for an empty cell.
            row_label (Optional[str]): The caption of the rows, or None for no
                caption. Defaults to None.
            column_label (Optional[str]): The caption of the columns, or None
                for no caption. Defaults to None.
            unit (Optional[Unit]): What the numbers measure, or None for plain
                numbers. Defaults to None.

        Raises:
            ValueError: If the cells do not have one row per row label and one
                cell per column label, or a number is not finite.
        """
        self._row_labels = list(row_labels)
        self._column_labels = list(column_labels)
        self._cells = [
            [None if cell is None else float(cell) for cell in row] for row in cells
        ]
        self._row_label = row_label
        self._column_label = column_label
        self._unit = unit

        row_per_label = len(self._cells) == len(self._row_labels)
        cell_per_label = all(
            len(row) == len(self._column_labels) for row in self._cells
        )

        if not (row_per_label and cell_per_label):
            msg = "a matrix must hold one cell per row label and column label"
            raise ValueError(msg)

        numbers = [cell for row in self._cells for cell in row if cell is not None]

        if not all(math.isfinite(number) for number in numbers):
            msg = "every number of a matrix must be finite"
            raise ValueError(msg)

    @property
    def row_labels(self) -> List[str]:
        """The label of every row.

        Returns:
            List[str]: The labels, from the top.
        """
        return list(self._row_labels)

    @property
    def column_labels(self) -> List[str]:
        """The label of every column.

        Returns:
            List[str]: The labels, from the left.
        """
        return list(self._column_labels)

    @property
    def cells(self) -> List[List[Optional[float]]]:
        """The numbers of the Matrix.

        Returns:
            List[List[Optional[float]]]: One row per row label with one cell
                per column label, and None for an empty cell.
        """
        return [list(row) for row in self._cells]

    @property
    def row_label(self) -> Optional[str]:
        """The caption of the rows.

        Returns:
            Optional[str]: The caption of the rows, or None.
        """
        return self._row_label

    @property
    def column_label(self) -> Optional[str]:
        """The caption of the columns.

        Returns:
            Optional[str]: The caption of the columns, or None.
        """
        return self._column_label

    @property
    def unit(self) -> Optional[Unit]:
        """What the numbers measure.

        Returns:
            Optional[Unit]: The unit, or None for plain numbers.
        """
        return self._unit

    def to_polars(self) -> pl.DataFrame:
        """Converts the Matrix to a Polars DataFrame.

        Returns:
            pl.DataFrame: One row per row label, with the label in the column
                "label" and one column of numbers per column label.
        """
        columns = {
            label: [row[position] for row in self._cells]
            for position, label in enumerate(self._column_labels)
        }
        schema = dict.fromkeys(self._column_labels, pl.Float64)

        return pl.DataFrame(
            {"label": self._row_labels, **columns},
            schema={"label": pl.String, **schema},
        )

    def _to_document(self) -> MatrixDocument:
        return {
            "kind": "matrix",
            "row_labels": list(self._row_labels),
            "column_labels": list(self._column_labels),
            "cells": [list(row) for row in self._cells],
            "row_label": self._row_label,
            "column_label": self._column_label,
            "unit": None if self._unit is None else self._unit.value,
        }

    @classmethod
    def _from_document(cls, document: JsonObject) -> Matrix:
        path = document.path
        row_labels = [
            JsonObject._decoded_string(label, f"{path}.row_labels[{index}]")
            for index, label in enumerate(document.sequence("row_labels"))
        ]
        column_labels = [
            JsonObject._decoded_string(label, f"{path}.column_labels[{index}]")
            for index, label in enumerate(document.sequence("column_labels"))
        ]
        cells: List[List[Optional[float]]] = []

        for index, row in enumerate(document.sequence("cells")):
            where = f"{path}.cells[{index}]"

            cells.append(
                [
                    None if cell is None else JsonObject._decoded_number(cell, where)
                    for cell in JsonObject._decoded_sequence(row, where)
                ]
            )

        try:
            return cls(
                row_labels,
                column_labels,
                cells,
                row_label=document.optional_string("row_label"),
                column_label=document.optional_string("column_label"),
                unit=document.optional_member("unit", Unit),
            )
        except ValueError as error:
            msg = f"{error} at {path}"
            raise ValueError(msg) from error

    def __eq__(self, other: object) -> bool:
        """Compares the Matrix with another one by its contents.

        Args:
            other (object): The object to compare against.

        Returns:
            bool: True if both have the same labels, cells, captions and unit,
                otherwise False.
        """
        if not isinstance(other, Matrix):
            return NotImplemented

        return (
            self._row_labels == other._row_labels
            and self._column_labels == other._column_labels
            and self._cells == other._cells
            and self._row_label == other._row_label
            and self._column_label == other._column_label
            and self._unit == other._unit
        )

    def __repr__(self) -> str:
        """Returns the string representation of the Matrix.

        Returns:
            str: The number of rows and columns of the Matrix.
        """
        return (
            f"Matrix({len(self._row_labels)} rows, {len(self._column_labels)} columns)"
        )
