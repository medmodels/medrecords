"""Tables and their cells."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import (
    TYPE_CHECKING,
    Dict,
    Iterable,
    List,
    Mapping,
    Optional,
    TypeAlias,
    Union,
)

import polars as pl

from medrecords.evaluation.values._json import JsonObject, encode_value
from medrecords.evaluation.values.measurement import Measurement, Unit
from medrecords.evaluation.values.reference import Reference

if TYPE_CHECKING:
    from graphrecords import Identifier, Value

    from medrecords.evaluation.values._json import CellDocument, Json, TableDocument


#: A type alias for one cell of a table: a value, a reference to a member of the
#: outline, or a measurement.
Cell: TypeAlias = Union["Value", Reference, Measurement]


class Table:
    """A report value made of headings and rows of cells.

    A cell is a value, a measurement, or a reference to a member of the
    outline, which a typeset report prints with the page of that member. A
    column can declare the unit of its numbers, which leaves its cells as they
    were given.
    """

    _headings: List[Identifier]
    _rows: List[List[Cell]]
    _units: Dict[Identifier, Unit]

    def __init__(
        self,
        headings: Iterable[Identifier],
        rows: Iterable[Iterable[Cell]],
        *,
        units: Optional[Mapping[Identifier, Unit]] = None,
    ) -> None:
        """Initializes a table from its headings and rows.

        Args:
            headings (Iterable[Identifier]): One heading per position in a row.
            rows (Iterable[Iterable[Cell]]): The rows, each as long as the
                headings.
            units (Optional[Mapping[Identifier, Unit]]): The unit of the numbers
                of a column, by heading, for the columns that have one. A
                measurement in such a column carries the same unit. Defaults to
                None.

        Raises:
            ValueError: If a heading repeats, a row does not have one cell per
                heading, a unit is given for a heading the table does not have,
                or a measurement does not have the unit of its column.
        """
        self._headings = list(headings)
        self._rows = [list(row) for row in rows]
        self._units = {} if units is None else dict(units)

        if len(set(self._headings)) != len(self._headings):
            msg = "every heading must be different"
            raise ValueError(msg)

        for row in self._rows:
            if len(row) != len(self._headings):
                msg = "every row must hold one cell per heading"
                raise ValueError(msg)

        for heading in self._units:
            if heading not in self._headings:
                msg = f"a unit is given for the heading {heading!r}, which the table does not have"
                raise ValueError(msg)

        for heading, unit in self._units.items():
            column = self._headings.index(heading)

            for row in self._rows:
                cell = row[column]

                if isinstance(cell, Measurement) and cell.unit != unit:
                    msg = (
                        f"expected the unit {unit!r} of the column {heading!r} for "
                        f"every measurement in it, got {cell.unit!r}"
                    )
                    raise ValueError(msg)

    @classmethod
    def from_polars(
        cls,
        dataframe: pl.DataFrame,
        *,
        units: Optional[Mapping[Identifier, Unit]] = None,
    ) -> Table:
        """Converts a Polars DataFrame to a table, one heading per column.

        A DataFrame with an unnamed column, or with two columns of the same
        name, is rejected the way a table rejects such headings.

        Args:
            dataframe (pl.DataFrame): The DataFrame to convert.
            units (Optional[Mapping[Identifier, Unit]]): The unit of the numbers
                of a column, by column name, for the columns that have one.
                Defaults to None.

        Returns:
            Table: The DataFrame as a table.

        Raises:
            TypeError: If a cell contains a value a table cannot report, such
                as a date, a list or a decimal.
        """
        rows: List[List[Cell]] = []

        for row in dataframe.iter_rows():
            values: List[Cell] = []

            for heading, cell in zip(dataframe.columns, row, strict=True):
                if cell is not None and not isinstance(
                    cell, (str, int, float, datetime, timedelta)
                ):
                    msg = f"column {heading!r} contains {cell!r}, which a table cannot report"
                    raise TypeError(msg)

                values.append(cell)

            rows.append(values)
        return cls(dataframe.columns, rows, units=units)

    def to_polars(self) -> pl.DataFrame:
        """Converts the table to a Polars DataFrame, one column per heading.

        An integer heading becomes the text of the number, because a column
        name is a string. A reference becomes the names of its path joined with
        " / ", a measurement its estimate. A column with both integers and floats
        becomes a column of floats. Polars rejects a column with values of more
        than one other kind.

        Returns:
            pl.DataFrame: The table as a DataFrame.
        """
        return pl.DataFrame(
            {
                str(heading): self._column(
                    [self._flattened(row[position]) for row in self._rows]
                )
                for position, heading in enumerate(self._headings)
            }
        )

    @staticmethod
    def _column(values: List[Value]) -> List[Value]:
        if not any(isinstance(value, float) for value in values):
            return values

        return [
            float(value)
            if isinstance(value, int) and not isinstance(value, bool)
            else value
            for value in values
        ]

    @staticmethod
    def _flattened(cell: Cell) -> Value:
        if isinstance(cell, Reference):
            return " / ".join(str(name) for name in cell.path)

        if isinstance(cell, Measurement):
            return cell.value

        return cell

    @staticmethod
    def _encode_cell(cell: Cell) -> CellDocument:
        if isinstance(cell, Reference):
            return cell._to_document()

        if isinstance(cell, Measurement):
            return cell._to_document()

        return encode_value(cell)

    @staticmethod
    def _decoded_cell(content: Json, path: str) -> Cell:
        if isinstance(content, dict) and content.get("kind") == "path":
            return Reference._from_document(JsonObject(content, path))

        if isinstance(content, dict) and content.get("kind") == "measurement":
            return Measurement._from_document(JsonObject(content, path))

        return JsonObject._decoded_value(content, path)

    @property
    def headings(self) -> List[Identifier]:
        """The headings of the Table.

        Returns:
            List[Identifier]: One heading per position in a row.
        """
        return list(self._headings)

    @property
    def rows(self) -> List[List[Cell]]:
        """The rows of the Table.

        Returns:
            List[List[Cell]]: Every row, in order.
        """
        return [list(row) for row in self._rows]

    @property
    def units(self) -> Dict[Identifier, Unit]:
        """The units of the columns that declare one.

        Returns:
            Dict[Identifier, Unit]: The unit by heading.
        """
        return dict(self._units)

    def _to_document(self) -> TableDocument:
        return {
            "kind": "table",
            "headings": list(self._headings),
            "rows": [[self._encode_cell(cell) for cell in row] for row in self._rows],
            "units": [
                self._units[heading].value if heading in self._units else None
                for heading in self._headings
            ],
        }

    @classmethod
    def _from_document(cls, document: JsonObject) -> Table:
        path = document.path
        headings = [
            JsonObject._decoded_identifier(heading, f"{path}.headings[{index}]")
            for index, heading in enumerate(document.sequence("headings"))
        ]
        rows = [
            [
                cls._decoded_cell(cell, f"{path}.rows")
                for cell in JsonObject._decoded_sequence(row, f"{path}.rows")
            ]
            for row in document.sequence("rows")
        ]
        units = [
            None
            if content is None
            else JsonObject._decoded_member(content, f"{path}.units[{index}]", Unit)
            for index, content in enumerate(document.sequence("units"))
        ]

        if len(units) != len(headings):
            msg = f"expected one unit per heading at {path}.units"
            raise ValueError(msg)

        try:
            return cls(
                headings,
                rows,
                units={
                    heading: unit
                    for heading, unit in zip(headings, units, strict=True)
                    if unit is not None
                },
            )
        except ValueError as error:
            msg = f"{error} at {path}"
            raise ValueError(msg) from error

    def __eq__(self, other: object) -> bool:
        """Compares the Table with another by headings, rows and units.

        Args:
            other (object): The object to compare against.

        Returns:
            bool: True if both have the same headings, rows and units, otherwise
                False.
        """
        if not isinstance(other, Table):
            return NotImplemented

        return (
            self._headings == other._headings
            and self._rows == other._rows
            and self._units == other._units
        )

    def __repr__(self) -> str:
        """Returns the string representation of the Table.

        Returns:
            str: The headings and rows of the Table, and its units when it
                declares them.
        """
        parts = [f"headings={self._headings!r}", f"rows={self._rows!r}"]

        if self._units:
            parts.append(f"units={self._units!r}")

        return f"Table({', '.join(parts)})"
