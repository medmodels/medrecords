import math
import re
import unittest
from typing import Dict

import pytest

from medrecords.evaluation.values._json import Json, JsonObject
from medrecords.evaluation.values.axis import (
    Axis,
    ReferenceDiagonal,
    ReferenceValue,
    Scale,
)
from medrecords.evaluation.values.measurement import Unit

from .._fixtures import (
    INFINITY_DOCUMENT,
    create_reference_diagonal,
    create_reference_diagonal_document,
    create_reference_value_document,
)


class TestAxis(unittest.TestCase):
    def test_init(self) -> None:
        axis = Axis("lorem", scale=Scale.Logarithmic, unit=Unit.Share)

        assert axis.label == "lorem"
        assert axis.scale is Scale.Logarithmic
        assert axis.unit is Unit.Share

        bare = Axis("ipsum")

        assert bare.scale is Scale.Linear
        assert bare.unit is None

    def test_label(self) -> None:
        assert Axis("lorem").label == "lorem"

    def test_scale(self) -> None:
        assert Axis("lorem", scale=Scale.Logarithmic).scale is Scale.Logarithmic

    def test_unit(self) -> None:
        assert Axis("lorem", unit=Unit.Points).unit is Unit.Points

    def test_eq(self) -> None:
        assert Axis("lorem") == Axis("lorem")
        assert Axis("lorem") != Axis("ipsum")
        assert Axis("lorem") != Axis("lorem", scale=Scale.Logarithmic)
        assert Axis("lorem") != Axis("lorem", unit=Unit.Share)
        assert Axis("lorem") != "lorem"

    def test_repr(self) -> None:
        assert repr(Axis("lorem")) == "Axis('lorem', scale=<Scale.Linear: 'linear'>)"
        assert repr(Axis("lorem", unit=Unit.Share)) == (
            "Axis('lorem', scale=<Scale.Linear: 'linear'>, unit=<Unit.Share: 'share'>)"
        )

    def test_from_document(self) -> None:
        document: Dict[str, Json] = {
            "label": "lorem",
            "scale": "logarithmic",
            "unit": "share",
        }

        assert Axis._from_document(JsonObject(document, "report")) == Axis(
            "lorem", scale=Scale.Logarithmic, unit=Unit.Share
        )

    def test_invalid_from_document(self) -> None:
        unscaled: Dict[str, Json] = {"label": "lorem", "scale": 1, "unit": None}

        with pytest.raises(
            ValueError, match=re.escape("expected a value of Scale at report.scale")
        ):
            Axis._from_document(JsonObject(unscaled, "report"))

    def test_to_document(self) -> None:
        assert Axis("lorem")._to_document() == {
            "label": "lorem",
            "scale": "linear",
            "unit": None,
        }
        assert Axis(
            "lorem", scale=Scale.Logarithmic, unit=Unit.Points
        )._to_document() == {
            "label": "lorem",
            "scale": "logarithmic",
            "unit": "points",
        }


class TestReferenceValue(unittest.TestCase):
    def test_init(self) -> None:
        reference = ReferenceValue(1, label="lorem", band=(0, 2))

        assert math.isclose(reference.value, 1.0)
        assert reference.label == "lorem"
        assert reference.band == (0.0, 2.0)

        bare = ReferenceValue(0.5)

        assert bare.label is None
        assert bare.band is None

    def test_invalid_init(self) -> None:
        with pytest.raises(ValueError, match="band of a reference must be finite"):
            ReferenceValue(math.inf)

        with pytest.raises(ValueError, match="band of a reference must be finite"):
            ReferenceValue(1.0, band=(0.0, math.nan))

    def test_value(self) -> None:
        assert math.isclose(ReferenceValue(0.5).value, 0.5)

    def test_label(self) -> None:
        assert ReferenceValue(0.5, label="lorem").label == "lorem"

    def test_band(self) -> None:
        assert ReferenceValue(0.5, band=(0.25, 0.75)).band == (0.25, 0.75)

    def test_eq(self) -> None:
        assert ReferenceValue(1) == ReferenceValue(1.0)
        assert ReferenceValue(1) != ReferenceValue(2)
        assert ReferenceValue(1) != ReferenceValue(1, label="lorem")
        assert ReferenceValue(1) != ReferenceValue(1, band=(0, 2))
        assert ReferenceValue(1) != ReferenceDiagonal()
        assert ReferenceValue(1) != 1

    def test_repr(self) -> None:
        assert repr(ReferenceValue(1)) == "ReferenceValue(1.0)"
        assert repr(ReferenceValue(1, label="lorem", band=(0, 2))) == (
            "ReferenceValue(1.0, label='lorem', band=(0.0, 2.0))"
        )

    def test_from_document(self) -> None:
        assert ReferenceValue._from_document(
            JsonObject(create_reference_value_document(), "report")
        ) == ReferenceValue(0.5, label="lorem", band=(0.25, 0.75))

        bare: Dict[str, Json] = {
            **create_reference_value_document(),
            "label": None,
            "band": None,
        }

        assert ReferenceValue._from_document(
            JsonObject(bare, "report")
        ) == ReferenceValue(0.5)

    def test_invalid_from_document(self) -> None:
        wide: Dict[str, Json] = {
            **create_reference_value_document(),
            "band": [0.25, 0.5, 0.75],
        }
        infinite: Dict[str, Json] = {
            **create_reference_value_document(),
            "value": INFINITY_DOCUMENT,
        }

        with pytest.raises(
            ValueError, match=re.escape("expected 2 numbers at report.band")
        ):
            ReferenceValue._from_document(JsonObject(wide, "report"))

        with pytest.raises(
            ValueError,
            match=re.escape("band of a reference must be finite at report"),
        ):
            ReferenceValue._from_document(JsonObject(infinite, "report"))

    def test_to_document(self) -> None:
        assert (
            ReferenceValue(0.5, label="lorem", band=(0.25, 0.75))._to_document()
            == create_reference_value_document()
        )
        assert ReferenceValue(0.5)._to_document() == {
            "value": 0.5,
            "label": None,
            "band": None,
        }


class TestReferenceDiagonal(unittest.TestCase):
    def test_init(self) -> None:
        reference = create_reference_diagonal()

        assert reference.label == "lorem"
        assert reference.band == [(0.0, 0.0, 0.5), (1.0, 0.5, 1.0)]

        bare = ReferenceDiagonal()

        assert bare.label is None
        assert bare.band is None

        band = reference.band

        assert band is not None

        band.append((2.0, 1.0, 2.0))

        assert reference.band == [(0.0, 0.0, 0.5), (1.0, 0.5, 1.0)]

    def test_invalid_init(self) -> None:
        with pytest.raises(ValueError, match="band of a reference must be finite"):
            ReferenceDiagonal(band=[(0.0, math.nan, 1.0)])

        with pytest.raises(ValueError, match="band of a reference must ascend"):
            ReferenceDiagonal(band=[(1.0, 0.0, 1.0), (0.5, 0.0, 1.0)])

    def test_label(self) -> None:
        assert create_reference_diagonal().label == "lorem"

    def test_band(self) -> None:
        assert create_reference_diagonal().band == [(0.0, 0.0, 0.5), (1.0, 0.5, 1.0)]

    def test_eq(self) -> None:
        assert create_reference_diagonal() == create_reference_diagonal()
        assert ReferenceDiagonal() != ReferenceDiagonal(label="lorem")
        assert ReferenceDiagonal() != ReferenceDiagonal(band=[(0, 0, 1)])
        assert ReferenceDiagonal() != ReferenceValue(1)
        assert ReferenceDiagonal() != "lorem"

    def test_repr(self) -> None:
        assert repr(ReferenceDiagonal()) == "ReferenceDiagonal()"
        assert repr(create_reference_diagonal()) == (
            "ReferenceDiagonal(label='lorem', band of 2 positions)"
        )

    def test_from_document(self) -> None:
        assert (
            ReferenceDiagonal._from_document(
                JsonObject(create_reference_diagonal_document(), "report")
            )
            == create_reference_diagonal()
        )

        bare: Dict[str, Json] = {"label": None, "band": None}

        assert ReferenceDiagonal._from_document(JsonObject(bare, "report")) == (
            ReferenceDiagonal()
        )

    def test_invalid_from_document(self) -> None:
        short: Dict[str, Json] = {
            **create_reference_diagonal_document(),
            "band": [[0.0, 1.0]],
        }
        descending: Dict[str, Json] = {
            **create_reference_diagonal_document(),
            "band": [[1.0, 0.0, 1.0], [0.0, 0.0, 1.0]],
        }

        with pytest.raises(
            ValueError, match=re.escape("expected 3 numbers at report.band[0]")
        ):
            ReferenceDiagonal._from_document(JsonObject(short, "report"))

        with pytest.raises(
            ValueError,
            match=re.escape("band of a reference must ascend at report"),
        ):
            ReferenceDiagonal._from_document(JsonObject(descending, "report"))

    def test_to_document(self) -> None:
        assert (
            create_reference_diagonal()._to_document()
            == create_reference_diagonal_document()
        )
        assert ReferenceDiagonal()._to_document() == {"label": None, "band": None}


if __name__ == "__main__":
    unittest.main()
