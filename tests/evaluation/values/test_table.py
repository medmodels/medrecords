import math
import re
import unittest
from datetime import date, datetime, timedelta
from typing import Dict

import polars as pl
import pytest

from medrecords.evaluation.values._json import Json, JsonObject
from medrecords.evaluation.values.measurement import Measurement, Unit
from medrecords.evaluation.values.reference import Reference
from medrecords.evaluation.values.table import Table

from .._fixtures import (
    INFINITY_DOCUMENT,
    SINCE,
    SINCE_DOCUMENT,
    create_measurement_document,
)


def create_table_document() -> Dict[str, Json]:
    return {"headings": ["a"], "rows": [[1]], "units": [None]}


class TestTable(unittest.TestCase):
    def test_init(self) -> None:
        table = Table(["amet", "elit"], [[1, "sed"], [None, 2.5]])

        assert table.headings == ["amet", "elit"]
        assert table.rows == [[1, "sed"], [None, 2.5]]
        assert Table(["entry"], [[Reference(("sit", 1))]]).rows == [
            [Reference(("sit", 1))]
        ]
        assert table.units == {}
        assert Table(["amet"], [[0.5]], units={"amet": Unit.Share}).units == {
            "amet": Unit.Share
        }
        assert Table(["amet", 2024], [[1, 0.5]], units={2024: Unit.Share}).units == {
            2024: Unit.Share
        }

    def test_invalid_init(self) -> None:
        with pytest.raises(ValueError, match="one cell per heading"):
            Table(["amet"], [[1, 2]])

        with pytest.raises(ValueError, match="every heading must be different"):
            Table(["amet", "amet"], [[1, 2]])

        with pytest.raises(ValueError, match="given for the heading 'elit', which"):
            Table(["amet"], [[1]], units={"elit": Unit.Share})

        with pytest.raises(
            ValueError,
            match=re.escape(
                "expected the unit <Unit.Share: 'share'> of the column 'amet' for "
                "every measurement in it, got <Unit.Points: 'points'>"
            ),
        ):
            Table(
                ["amet"],
                [[0.5], [Measurement(0.1, unit=Unit.Points)]],
                units={"amet": Unit.Share},
            )

    def test_from_polars(self) -> None:
        dataframe = pl.DataFrame(
            {
                "amet": [1, 2],
                "elit": ["sed", None],
                "dolor": [1.5, 2.5],
                "sit": [True, False],
                "consectetur": [datetime(2026, 9, 2), None],
                "adipiscing": [timedelta(seconds=1), timedelta(days=1)],
            }
        )

        table = Table.from_polars(dataframe)

        assert table.headings == [
            "amet",
            "elit",
            "dolor",
            "sit",
            "consectetur",
            "adipiscing",
        ]
        assert table.rows == [
            [1, "sed", 1.5, True, datetime(2026, 9, 2), timedelta(seconds=1)],
            [2, None, 2.5, False, None, timedelta(days=1)],
        ]
        assert Table.from_polars(table.to_polars()) == table
        assert Table.from_polars(pl.DataFrame({"amet": []})) == Table(["amet"], [])
        assert Table.from_polars(
            pl.DataFrame({"amet": [0.5]}), units={"amet": Unit.Share}
        ) == Table(["amet"], [[0.5]], units={"amet": Unit.Share})

    def test_invalid_from_polars(self) -> None:
        with pytest.raises(TypeError, match=r"column 'amet' contains datetime\.date"):
            Table.from_polars(pl.DataFrame({"amet": [date(2026, 9, 2)]}))

        with pytest.raises(TypeError, match=r"column 'amet' contains \[1\]"):
            Table.from_polars(pl.DataFrame({"amet": [[1]]}))

    def test_invalid_to_polars(self) -> None:
        with pytest.raises(TypeError, match="unexpected value"):
            Table(["amet"], [[1], ["sed"]]).to_polars()

    def test_to_polars(self) -> None:
        dataframe = Table(["amet", "elit"], [[1, "sed"], [2, None]]).to_polars()

        assert dataframe.columns == ["amet", "elit"]
        assert dataframe["amet"].to_list() == [1, 2]
        assert dataframe["elit"].to_list() == ["sed", None]
        assert Table([2024, "amet"], [[1, 2]]).to_polars().columns == ["2024", "amet"]
        assert Table(["entry"], [[Reference(("sit", 1))], ["elit"]]).to_polars()[
            "entry"
        ].to_list() == ["sit / 1", "elit"]
        assert Table(["amet"], [[Measurement(0.5, 0.25, 0.75)], [1.5]]).to_polars()[
            "amet"
        ].to_list() == [0.5, 1.5]

    def test_to_polars_integers_and_floats(self) -> None:
        dataframe = Table(["amet", "elit"], [[1, True], [0.5, False]]).to_polars()

        assert dataframe["amet"].to_list() == [1.0, 0.5]
        assert dataframe["amet"].dtype == pl.Float64
        assert dataframe["elit"].to_list() == [True, False]

    def test_headings(self) -> None:
        table = Table(["amet"], [[1]])

        table.headings.append("elit")

        assert table.headings == ["amet"]

    def test_rows(self) -> None:
        table = Table(["amet"], [[1]])

        table.rows.append([2])
        table.rows[0].append(3)

        assert table.rows == [[1]]

    def test_units(self) -> None:
        table = Table(["amet", "elit"], [[0.5, 0.1]], units={"elit": Unit.Points})

        table.units["amet"] = Unit.Share

        assert table.units == {"elit": Unit.Points}

    def test_eq(self) -> None:
        table = Table(["amet"], [[1], [2]])

        assert table == Table(["amet"], [[1], [2]])
        assert table != Table(["amet"], [[1]])
        assert table != Table(["elit"], [[1], [2]])
        assert table != Table(["amet"], [[1], [2]], units={"amet": Unit.Share})
        assert table != "amet"

    def test_repr(self) -> None:
        assert repr(Table(["amet"], [[1]])) == "Table(headings=['amet'], rows=[[1]])"
        assert repr(Table(["amet"], [[1]], units={"amet": Unit.Share})) == (
            "Table(headings=['amet'], rows=[[1]], units={'amet': <Unit.Share: 'share'>})"
        )

    def test_from_document(self) -> None:
        document: Dict[str, Json] = {
            "headings": ["a", 2024],
            "rows": [
                [1, "sit"],
                [
                    {
                        "kind": "path",
                        "names": ["elit", 2, SINCE_DOCUMENT],
                        "text": None,
                    },
                    {"kind": "path", "names": ["elit"], "text": "lorem"},
                ],
                [SINCE_DOCUMENT, create_measurement_document()],
            ],
            "units": [None, "share"],
        }

        assert Table._from_document(JsonObject(document, "report")) == Table(
            ["a", 2024],
            [
                [1, "sit"],
                [Reference(("elit", 2, SINCE)), Reference(("elit",), "lorem")],
                [SINCE, Measurement.from_proportion(1, 4)],
            ],
            units={2024: Unit.Share},
        )

    def test_invalid_from_document(self) -> None:
        unlabelled: Dict[str, Json] = {**create_table_document(), "headings": [1.5]}
        flat: Dict[str, Json] = {**create_table_document(), "rows": [1]}
        wide: Dict[str, Json] = {**create_table_document(), "rows": [[1, 2]]}
        unitless: Dict[str, Json] = {**create_table_document(), "units": ["lorem"]}
        uneven: Dict[str, Json] = {**create_table_document(), "units": []}
        nameless: Dict[str, Json] = {
            **create_table_document(),
            "rows": [[{"kind": "path"}]],
        }
        unnamed: Dict[str, Json] = {
            **create_table_document(),
            "rows": [[{"kind": "path", "names": [{"kind": "lorem"}]}]],
        }
        unmeasured: Dict[str, Json] = {
            **create_table_document(),
            "rows": [[{"kind": "measurement"}]],
        }

        with pytest.raises(
            ValueError, match=re.escape("expected an identifier at report.headings[0]")
        ):
            Table._from_document(JsonObject(unlabelled, "report"))

        with pytest.raises(
            ValueError, match=re.escape("expected 'names' at report.rows")
        ):
            Table._from_document(JsonObject(nameless, "report"))

        with pytest.raises(
            ValueError, match=re.escape("expected a value at report.rows.names[0]")
        ):
            Table._from_document(JsonObject(unnamed, "report"))

        with pytest.raises(
            ValueError, match=re.escape("expected 'value' at report.rows")
        ):
            Table._from_document(JsonObject(unmeasured, "report"))

        with pytest.raises(
            ValueError, match=re.escape("expected an array at report.rows")
        ):
            Table._from_document(JsonObject(flat, "report"))

        with pytest.raises(
            ValueError,
            match=re.escape("every row must hold one cell per heading at report"),
        ):
            Table._from_document(JsonObject(wide, "report"))

        with pytest.raises(
            ValueError, match=re.escape("expected a value of Unit at report.units[0]")
        ):
            Table._from_document(JsonObject(unitless, "report"))

        with pytest.raises(
            ValueError,
            match=re.escape("expected one unit per heading at report.units"),
        ):
            Table._from_document(JsonObject(uneven, "report"))

    def test_to_document(self) -> None:
        table = Table(
            ["a", 2024],
            [
                [1, "sit"],
                [Reference(("elit", SINCE), "lorem"), math.inf],
                [None, Measurement.from_proportion(1, 4)],
            ],
            units={2024: Unit.Share},
        )

        assert table._to_document() == {
            "kind": "table",
            "headings": ["a", 2024],
            "rows": [
                [1, "sit"],
                [
                    {
                        "kind": "path",
                        "names": ["elit", SINCE_DOCUMENT],
                        "text": "lorem",
                    },
                    INFINITY_DOCUMENT,
                ],
                [None, create_measurement_document()],
            ],
            "units": [None, "share"],
        }


if __name__ == "__main__":
    unittest.main()
