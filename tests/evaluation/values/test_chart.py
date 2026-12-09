import math
import re
import unittest
from typing import Dict

import polars as pl
import pytest

from medrecords.evaluation.values._json import Json, JsonObject
from medrecords.evaluation.values.axis import (
    Axis,
    ReferenceDiagonal,
    ReferenceValue,
    Scale,
)
from medrecords.evaluation.values.chart import (
    Counts,
    Curve,
    Intervals,
    Matrix,
    Scatter,
)
from medrecords.evaluation.values.measurement import Measurement, Unit
from medrecords.evaluation.values.table import Table

from .._fixtures import (
    SINCE,
    SINCE_DOCUMENT,
    create_reference_diagonal,
    create_reference_diagonal_document,
    create_reference_value_document,
)


def create_counts() -> Counts:
    return Counts({"dolor": 2, "elit": 1, None: 1}, 5)


def create_scatter() -> Scatter:
    return Scatter(
        [(0.1, 0.2), (0.5, 0.4), (1.0, 0.9)],
        x=Axis("lorem", scale=Scale.Logarithmic, unit=Unit.Share),
        y=Axis("ipsum", scale=Scale.Logarithmic, unit=Unit.Share),
        labels={1: "lorem"},
        reference=create_reference_diagonal(),
    )


def create_curve() -> Curve:
    return Curve(
        [(0.1, 0.2), (0.5, 0.4), (1.0, 0.9)],
        x=Axis("lorem", scale=Scale.Logarithmic),
        y=Axis("ipsum", scale=Scale.Logarithmic),
        band=[(0.1, 0.3), (0.3, 0.5), (0.8, 1.0)],
        reference=create_reference_diagonal(),
    )


def create_intervals() -> Intervals:
    return Intervals(
        {
            "dolor": Measurement(1.5, 1.0, 2.0),
            "elit": Measurement(0.5, lower=0.25),
            "sed": Measurement(1.0),
        },
        axis=Axis("lorem", scale=Scale.Logarithmic),
        reference=ReferenceValue(1, label="ipsum"),
    )


def create_counts_document() -> Dict[str, Json]:
    return {
        "counts": [{"value": "sit", "count": 2}],
        "total": 2,
        "value_label": None,
        "count_label": None,
        "remainder_label": None,
    }


def create_scatter_document() -> Dict[str, Json]:
    return {
        "points": [[0.1, 0.2], [0.5, 0.4]],
        "x": {"label": "lorem", "scale": "logarithmic", "unit": "share"},
        "y": {"label": "ipsum", "scale": "linear", "unit": "share"},
        "labels": [{"index": 1, "label": "lorem"}],
        "reference": create_reference_diagonal_document(),
    }


def create_curve_document() -> Dict[str, Json]:
    return {
        "points": [[0.1, 0.2], [0.5, 0.4]],
        "band": [[0.1, 0.3], [0.3, 0.5]],
        "x": {"label": "lorem", "scale": "logarithmic", "unit": None},
        "y": {"label": "ipsum", "scale": "linear", "unit": None},
        "reference": create_reference_diagonal_document(),
    }


def create_intervals_document() -> Dict[str, Json]:
    return {
        "rows": [
            {
                "label": "dolor",
                "measurement": {
                    "kind": "measurement",
                    "value": 0.5,
                    "lower": 0.25,
                    "upper": 0.75,
                    "p_value": 0.01,
                    "unit": "share",
                    "count": None,
                    "total": None,
                    "confidence": None,
                },
            },
            {
                "label": "elit",
                "measurement": {
                    "kind": "measurement",
                    "value": 0.125,
                    "lower": None,
                    "upper": None,
                    "p_value": None,
                    "unit": "share",
                    "count": None,
                    "total": None,
                    "confidence": None,
                },
            },
        ],
        "axis": {"label": "lorem", "scale": "logarithmic", "unit": "share"},
        "reference": create_reference_value_document(),
    }


def create_matrix() -> Matrix:
    return Matrix(
        ["lorem", "ipsum"],
        ["dolor", "sit", "amet"],
        [[1, 0.5, None], [0.25, 2, 0]],
        row_label="sed",
        column_label="elit",
        unit=Unit.Share,
    )


def create_matrix_document() -> Dict[str, Json]:
    return {
        "row_labels": ["lorem", "ipsum"],
        "column_labels": ["dolor", "sit", "amet"],
        "cells": [[1.0, 0.5, None], [0.25, 2.0, 0.0]],
        "row_label": "sed",
        "column_label": "elit",
        "unit": "share",
    }


class TestCounts(unittest.TestCase):
    def test_init(self) -> None:
        counts = create_counts()

        assert counts.by_value == {"dolor": 2, "elit": 1, None: 1}
        assert counts.total == 5
        assert Counts({"dolor": 2}).total == 2
        assert Counts({}).total == 0
        assert counts.value_label is None
        assert counts.count_label is None
        assert counts.remainder_label is None

        counts.by_value["sit"] = 3

        assert counts.by_value == {"dolor": 2, "elit": 1, None: 1}

    def test_invalid_init(self) -> None:
        with pytest.raises(ValueError, match="every count must be zero or more"):
            Counts({"dolor": -1})

        with pytest.raises(ValueError, match="at least the sum of the counts"):
            Counts({"dolor": 2, "elit": 1}, 2)

    def test_by_value(self) -> None:
        assert create_counts().by_value == {"dolor": 2, "elit": 1, None: 1}

    def test_total(self) -> None:
        assert create_counts().total == 5

    def test_value_label(self) -> None:
        assert Counts({}, value_label="diagnosis").value_label == "diagnosis"

    def test_count_label(self) -> None:
        assert Counts({}, count_label="patients").count_label == "patients"

    def test_remainder_label(self) -> None:
        assert Counts({}, remainder_label="rarer").remainder_label == "rarer"

    def test_to_table(self) -> None:
        assert create_counts().to_table() == Table(
            ["value", "count", "share"],
            [["dolor", 2, 0.4], ["elit", 1, 0.2], [None, 1, 0.2]],
            units={"share": Unit.Share},
        )
        assert Counts({"dolor": 0}).to_table() == Table(
            ["value", "count", "share"],
            [["dolor", 0, None]],
            units={"share": Unit.Share},
        )

    def test_to_polars(self) -> None:
        dataframe = create_counts().to_polars()

        assert dataframe.columns == ["value", "count", "share"]
        assert dataframe.rows() == [("dolor", 2, 0.4), ("elit", 1, 0.2), (None, 1, 0.2)]

    def test_eq(self) -> None:
        counts = create_counts()

        assert counts == Counts({"dolor": 2, "elit": 1, None: 1}, 5)
        assert counts != Counts({"elit": 1, "dolor": 2, None: 1}, 5)
        assert counts != Counts({"dolor": 2, "elit": 1, None: 1}, 6)
        assert counts != Counts({"dolor": 2, "elit": 1}, 5)
        assert Counts({}) != Counts({}, value_label="diagnosis")
        assert Counts({}) != Counts({}, count_label="patients")
        assert Counts({}) != Counts({}, remainder_label="rarer")
        assert counts != {"dolor": 2, "elit": 1, None: 1}

    def test_repr(self) -> None:
        assert repr(create_counts()) == "Counts(3 values of 5)"

    def test_from_document(self) -> None:
        document: Dict[str, Json] = {
            **create_counts_document(),
            "counts": [
                {"value": "sit", "count": 2},
                {"value": SINCE_DOCUMENT, "count": 1},
            ],
            "total": 4,
            "value_label": "diagnosis",
            "count_label": "patients",
            "remainder_label": "rarer",
        }

        assert Counts._from_document(JsonObject(document, "report")) == Counts(
            {"sit": 2, SINCE: 1},
            4,
            value_label="diagnosis",
            count_label="patients",
            remainder_label="rarer",
        )
        assert Counts._from_document(
            JsonObject(create_counts_document(), "report")
        ) == Counts({"sit": 2})

    def test_invalid_from_document(self) -> None:
        unvalued: Dict[str, Json] = {
            **create_counts_document(),
            "counts": [{"count": 1}],
            "total": 1,
        }
        exceeded: Dict[str, Json] = {**create_counts_document(), "total": 1}

        with pytest.raises(
            ValueError, match=re.escape("expected 'value' at report.counts[0]")
        ):
            Counts._from_document(JsonObject(unvalued, "report"))

        with pytest.raises(
            ValueError,
            match=re.escape(
                "the total must be at least the sum of the counts at report"
            ),
        ):
            Counts._from_document(JsonObject(exceeded, "report"))

    def test_to_document(self) -> None:
        assert create_counts()._to_document() == {
            "kind": "counts",
            "counts": [
                {"value": "dolor", "count": 2},
                {"value": "elit", "count": 1},
                {"value": None, "count": 1},
            ],
            "total": 5,
            "value_label": None,
            "count_label": None,
            "remainder_label": None,
        }
        assert Counts(
            {SINCE: 1},
            value_label="diagnosis",
            count_label="patients",
            remainder_label="rarer",
        )._to_document() == {
            "kind": "counts",
            "counts": [{"value": SINCE_DOCUMENT, "count": 1}],
            "total": 1,
            "value_label": "diagnosis",
            "count_label": "patients",
            "remainder_label": "rarer",
        }


class TestScatter(unittest.TestCase):
    def test_init(self) -> None:
        scatter = create_scatter()

        assert scatter.points == [(0.1, 0.2), (0.5, 0.4), (1.0, 0.9)]
        assert scatter.x == Axis("lorem", scale=Scale.Logarithmic, unit=Unit.Share)
        assert scatter.y == Axis("ipsum", scale=Scale.Logarithmic, unit=Unit.Share)
        assert scatter.labels == {1: "lorem"}
        assert scatter.reference == create_reference_diagonal()

        bare = Scatter([(1, 2)], x=Axis("x"), y=Axis("y"))

        assert bare.points == [(1.0, 2.0)]
        assert bare.labels == {}
        assert bare.reference is None

        scatter.points.append((2.0, 2.0))
        scatter.labels[0] = "ipsum"

        assert len(scatter.points) == 3
        assert scatter.labels == {1: "lorem"}

    def test_invalid_init(self) -> None:
        with pytest.raises(ValueError, match="every coordinate of a scatter"):
            Scatter([(math.nan, 1.0)], x=Axis("x"), y=Axis("y"))

        with pytest.raises(ValueError, match="every coordinate of a scatter"):
            Scatter([(1.0, math.inf)], x=Axis("x"), y=Axis("y"))

        with pytest.raises(ValueError, match="refers to point 1, which"):
            Scatter([(1.0, 1.0)], x=Axis("x"), y=Axis("y"), labels={1: "lorem"})

        with pytest.raises(ValueError, match="refers to point -1, which"):
            Scatter([(1.0, 1.0)], x=Axis("x"), y=Axis("y"), labels={-1: "lorem"})

        with pytest.raises(
            ValueError,
            match=re.escape(
                "expected both axes in the same unit for a diagonal, got "
                "<Unit.Share: 'share'> and None"
            ),
        ):
            Scatter(
                [(1.0, 1.0)],
                x=Axis("x", unit=Unit.Share),
                y=Axis("y"),
                reference=ReferenceDiagonal(),
            )

    def test_points(self) -> None:
        assert create_scatter().points[0] == (0.1, 0.2)

    def test_x(self) -> None:
        assert create_scatter().x.label == "lorem"

    def test_y(self) -> None:
        assert create_scatter().y.label == "ipsum"

    def test_labels(self) -> None:
        assert create_scatter().labels == {1: "lorem"}

    def test_reference(self) -> None:
        assert create_scatter().reference == create_reference_diagonal()

    def test_to_polars(self) -> None:
        dataframe = create_scatter().to_polars()

        assert dataframe.columns == ["x", "y", "label"]
        assert dataframe.rows() == [
            (0.1, 0.2, None),
            (0.5, 0.4, "lorem"),
            (1.0, 0.9, None),
        ]
        assert Scatter([(1, 2)], x=Axis("x"), y=Axis("y")).to_polars().rows() == [
            (1.0, 2.0, None)
        ]
        assert Scatter([], x=Axis("x"), y=Axis("y")).to_polars().schema == {
            "x": pl.Float64,
            "y": pl.Float64,
            "label": pl.String,
        }

    def test_eq(self) -> None:
        scatter = create_scatter()
        bare = Scatter([(1.0, 1.0)], x=Axis("x"), y=Axis("y"))

        assert scatter == create_scatter()
        assert bare != Scatter([], x=Axis("x"), y=Axis("y"))
        assert bare != Scatter([(1.0, 1.0)], x=Axis("a"), y=Axis("y"))
        assert bare != Scatter([(1.0, 1.0)], x=Axis("x"), y=Axis("a"))
        assert bare != Scatter(
            [(1.0, 1.0)], x=Axis("x"), y=Axis("y"), labels={0: "lorem"}
        )
        assert bare != Scatter(
            [(1.0, 1.0)], x=Axis("x"), y=Axis("y"), reference=ReferenceDiagonal()
        )
        assert scatter != [(0.1, 0.2)]

    def test_repr(self) -> None:
        assert repr(create_scatter()) == "Scatter(3 points, 1 labelled)"

    def test_from_document(self) -> None:
        assert Scatter._from_document(
            JsonObject(create_scatter_document(), "report")
        ) == Scatter(
            [(0.1, 0.2), (0.5, 0.4)],
            x=Axis("lorem", scale=Scale.Logarithmic, unit=Unit.Share),
            y=Axis("ipsum", unit=Unit.Share),
            labels={1: "lorem"},
            reference=create_reference_diagonal(),
        )

        bare: Dict[str, Json] = {
            **create_scatter_document(),
            "reference": None,
        }
        scatter = Scatter._from_document(JsonObject(bare, "report"))

        assert scatter.reference is None

    def test_invalid_from_document(self) -> None:
        short: Dict[str, Json] = {**create_scatter_document(), "points": [[0.1]]}
        unlabelled: Dict[str, Json] = {
            **create_scatter_document(),
            "labels": [{"index": 2, "label": "lorem"}],
        }
        unscaled: Dict[str, Json] = {
            **create_scatter_document(),
            "y": {"label": "ipsum", "scale": 1, "unit": None},
        }

        with pytest.raises(
            ValueError, match=re.escape("expected 2 numbers at report.points[0]")
        ):
            Scatter._from_document(JsonObject(short, "report"))

        with pytest.raises(
            ValueError,
            match=re.escape("refers to point 2, which the scatter does not have"),
        ):
            Scatter._from_document(JsonObject(unlabelled, "report"))

        with pytest.raises(
            ValueError, match=re.escape("expected a value of Scale at report.y.scale")
        ):
            Scatter._from_document(JsonObject(unscaled, "report"))

    def test_to_document(self) -> None:
        assert Scatter(
            [(0.1, 0.2), (0.5, 0.4)],
            x=Axis("lorem", scale=Scale.Logarithmic, unit=Unit.Share),
            y=Axis("ipsum", unit=Unit.Share),
            labels={1: "lorem"},
            reference=create_reference_diagonal(),
        )._to_document() == {"kind": "scatter", **create_scatter_document()}

        bare = Scatter([], x=Axis("x"), y=Axis("y"))._to_document()

        assert bare["reference"] is None


class TestCurve(unittest.TestCase):
    def test_init(self) -> None:
        curve = create_curve()

        assert curve.points == [(0.1, 0.2), (0.5, 0.4), (1.0, 0.9)]
        assert curve.x == Axis("lorem", scale=Scale.Logarithmic)
        assert curve.y == Axis("ipsum", scale=Scale.Logarithmic)
        assert curve.band == [(0.1, 0.3), (0.3, 0.5), (0.8, 1.0)]
        assert curve.reference == create_reference_diagonal()

        bare = Curve([(1, 2)], x=Axis("x"), y=Axis("y"))

        assert bare.points == [(1.0, 2.0)]
        assert bare.band is None
        assert bare.reference is None

        band = curve.band

        assert band is not None

        curve.points.append((2.0, 2.0))
        band.append((1.0, 3.0))

        assert len(curve.points) == 3
        assert curve.band == [(0.1, 0.3), (0.3, 0.5), (0.8, 1.0)]

    def test_invalid_init(self) -> None:
        with pytest.raises(ValueError, match="band end of a curve must be finite"):
            Curve([(math.nan, 1.0)], x=Axis("x"), y=Axis("y"))

        with pytest.raises(ValueError, match="band end of a curve must be finite"):
            Curve([(1.0, math.inf)], x=Axis("x"), y=Axis("y"))

        with pytest.raises(ValueError, match="band end of a curve must be finite"):
            Curve([(1.0, 1.0)], x=Axis("x"), y=Axis("y"), band=[(0.0, math.inf)])

        with pytest.raises(ValueError, match="must hold one range per point"):
            Curve([(1.0, 1.0)], x=Axis("x"), y=Axis("y"), band=[])

        with pytest.raises(ValueError, match="a curve with a band must ascend"):
            Curve(
                [(1.0, 1.0), (0.5, 2.0)],
                x=Axis("x"),
                y=Axis("y"),
                band=[(0.5, 1.5), (1.5, 2.5)],
            )

        with pytest.raises(
            ValueError,
            match=re.escape(
                "expected both axes in the same unit for a diagonal, got None and "
                "<Unit.Points: 'points'>"
            ),
        ):
            Curve(
                [(1.0, 1.0)],
                x=Axis("x"),
                y=Axis("y", unit=Unit.Points),
                reference=ReferenceDiagonal(),
            )

    def test_points(self) -> None:
        assert create_curve().points[0] == (0.1, 0.2)

    def test_x(self) -> None:
        assert create_curve().x.label == "lorem"

    def test_y(self) -> None:
        assert create_curve().y.label == "ipsum"

    def test_band(self) -> None:
        assert create_curve().band == [(0.1, 0.3), (0.3, 0.5), (0.8, 1.0)]

    def test_reference(self) -> None:
        assert create_curve().reference == create_reference_diagonal()

    def test_to_polars(self) -> None:
        dataframe = create_curve().to_polars()

        assert dataframe.columns == ["x", "y", "lower", "upper"]
        assert dataframe.rows() == [
            (0.1, 0.2, 0.1, 0.3),
            (0.5, 0.4, 0.3, 0.5),
            (1.0, 0.9, 0.8, 1.0),
        ]
        assert Curve([(1, 2)], x=Axis("x"), y=Axis("y")).to_polars().rows() == [
            (1.0, 2.0, None, None)
        ]
        assert Curve([], x=Axis("x"), y=Axis("y")).to_polars().schema == {
            "x": pl.Float64,
            "y": pl.Float64,
            "lower": pl.Float64,
            "upper": pl.Float64,
        }

    def test_eq(self) -> None:
        curve = create_curve()
        bare = Curve([(1.0, 1.0)], x=Axis("x"), y=Axis("y"))

        assert curve == create_curve()
        assert bare != Curve([], x=Axis("x"), y=Axis("y"))
        assert bare != Curve([(1.0, 1.0)], x=Axis("lorem"), y=Axis("y"))
        assert bare != Curve([(1.0, 1.0)], x=Axis("x"), y=Axis("lorem"))
        assert bare != Curve([(1.0, 1.0)], x=Axis("x"), y=Axis("y"), band=[(0, 2)])
        assert bare != Curve(
            [(1.0, 1.0)], x=Axis("x"), y=Axis("y"), reference=ReferenceDiagonal()
        )
        assert curve != [(0.1, 0.2)]

    def test_repr(self) -> None:
        assert repr(create_curve()) == "Curve(3 points)"

    def test_from_document(self) -> None:
        assert Curve._from_document(
            JsonObject(create_curve_document(), "report")
        ) == Curve(
            [(0.1, 0.2), (0.5, 0.4)],
            x=Axis("lorem", scale=Scale.Logarithmic),
            y=Axis("ipsum"),
            band=[(0.1, 0.3), (0.3, 0.5)],
            reference=create_reference_diagonal(),
        )

        bare: Dict[str, Json] = {
            **create_curve_document(),
            "band": None,
            "reference": None,
        }
        curve = Curve._from_document(JsonObject(bare, "report"))

        assert curve.band is None
        assert curve.reference is None

    def test_invalid_from_document(self) -> None:
        short: Dict[str, Json] = {**create_curve_document(), "points": [[0.1]]}
        infinite: Dict[str, Json] = {
            **create_curve_document(),
            "points": [[0.1, 0.2], [0.1, {"kind": "float", "value": "inf"}]],
        }
        unscaled: Dict[str, Json] = {
            **create_curve_document(),
            "y": {"label": "ipsum", "scale": 1, "unit": None},
        }
        bandless: Dict[str, Json] = {**create_curve_document(), "band": [[0.1]]}

        with pytest.raises(
            ValueError, match=re.escape("expected 2 numbers at report.points[0]")
        ):
            Curve._from_document(JsonObject(short, "report"))

        with pytest.raises(
            ValueError,
            match=re.escape("band end of a curve must be finite at report"),
        ):
            Curve._from_document(JsonObject(infinite, "report"))

        with pytest.raises(
            ValueError, match=re.escape("expected a value of Scale at report.y.scale")
        ):
            Curve._from_document(JsonObject(unscaled, "report"))

        with pytest.raises(
            ValueError, match=re.escape("expected 2 numbers at report.band[0]")
        ):
            Curve._from_document(JsonObject(bandless, "report"))

    def test_to_document(self) -> None:
        assert Curve(
            [(0.1, 0.2), (0.5, 0.4)],
            x=Axis("lorem", scale=Scale.Logarithmic),
            y=Axis("ipsum"),
            band=[(0.1, 0.3), (0.3, 0.5)],
            reference=create_reference_diagonal(),
        )._to_document() == {"kind": "curve", **create_curve_document()}

        bare = Curve([], x=Axis("x"), y=Axis("y"))._to_document()

        assert bare["band"] is None
        assert bare["reference"] is None


class TestIntervals(unittest.TestCase):
    def test_init(self) -> None:
        intervals = create_intervals()

        assert intervals.rows == {
            "dolor": Measurement(1.5, 1.0, 2.0),
            "elit": Measurement(0.5, lower=0.25),
            "sed": Measurement(1.0),
        }
        assert list(intervals.rows) == ["dolor", "elit", "sed"]
        assert intervals.axis == Axis("lorem", scale=Scale.Logarithmic)
        assert intervals.reference == ReferenceValue(1, label="ipsum")

        bare = Intervals({}, axis=Axis("x"))

        assert bare.rows == {}
        assert bare.reference is None

        intervals.rows["amet"] = Measurement(2.0)

        assert len(intervals.rows) == 3

    def test_invalid_init(self) -> None:
        with pytest.raises(
            ValueError,
            match=re.escape(
                "expected the unit <Unit.Share: 'share'> of the axis for the "
                "measurement of 'elit', got None"
            ),
        ):
            Intervals(
                {"dolor": Measurement(0.5, unit=Unit.Share), "elit": Measurement(0.5)},
                axis=Axis("x", unit=Unit.Share),
            )

        with pytest.raises(
            ValueError,
            match=re.escape(
                "expected the unit None of the axis for the measurement of "
                "'dolor', got <Unit.Share: 'share'>"
            ),
        ):
            Intervals({"dolor": Measurement(0.5, unit=Unit.Share)}, axis=Axis("x"))

        with pytest.raises(ValueError, match="of intervals must be finite"):
            Intervals({"dolor": Measurement(math.nan)}, axis=Axis("x"))

        with pytest.raises(ValueError, match="of intervals must be finite"):
            Intervals({"dolor": Measurement(1.0, upper=math.inf)}, axis=Axis("x"))

    def test_rows(self) -> None:
        assert create_intervals().rows["dolor"] == Measurement(1.5, 1.0, 2.0)

    def test_axis(self) -> None:
        assert create_intervals().axis == Axis("lorem", scale=Scale.Logarithmic)

    def test_reference(self) -> None:
        assert create_intervals().reference == ReferenceValue(1, label="ipsum")

    def test_to_polars(self) -> None:
        dataframe = create_intervals().to_polars()

        assert dataframe.columns == ["label", "value", "lower", "upper"]
        assert dataframe.rows() == [
            ("dolor", 1.5, 1.0, 2.0),
            ("elit", 0.5, 0.25, None),
            ("sed", 1.0, None, None),
        ]
        assert Intervals({}, axis=Axis("x")).to_polars().schema == {
            "label": pl.String,
            "value": pl.Float64,
            "lower": pl.Float64,
            "upper": pl.Float64,
        }

    def test_eq(self) -> None:
        intervals = create_intervals()

        assert intervals == create_intervals()
        assert Intervals(
            {"dolor": Measurement(1.0), "elit": Measurement(2.0)}, axis=Axis("x")
        ) != Intervals(
            {"elit": Measurement(2.0), "dolor": Measurement(1.0)}, axis=Axis("x")
        )
        assert Intervals({}, axis=Axis("x")) != Intervals(
            {"dolor": Measurement(1.0)}, axis=Axis("x")
        )
        assert Intervals({}, axis=Axis("x")) != Intervals({}, axis=Axis("lorem"))
        assert Intervals({}, axis=Axis("x")) != Intervals(
            {}, axis=Axis("x"), reference=ReferenceValue(0)
        )
        assert intervals != {"dolor": Measurement(1.5, 1.0, 2.0)}

    def test_repr(self) -> None:
        assert repr(create_intervals()) == "Intervals(3 rows)"

    def test_from_document(self) -> None:
        assert Intervals._from_document(
            JsonObject(create_intervals_document(), "report")
        ) == Intervals(
            {
                "dolor": Measurement(0.5, 0.25, 0.75, 0.01, unit=Unit.Share),
                "elit": Measurement(0.125, unit=Unit.Share),
            },
            axis=Axis("lorem", scale=Scale.Logarithmic, unit=Unit.Share),
            reference=ReferenceValue(0.5, label="lorem", band=(0.25, 0.75)),
        )

        bare: Dict[str, Json] = {**create_intervals_document(), "reference": None}

        assert Intervals._from_document(JsonObject(bare, "report")).reference is None

    def test_invalid_from_document(self) -> None:
        valueless: Dict[str, Json] = {
            **create_intervals_document(),
            "rows": [{"measurement": {"kind": "measurement"}}],
        }
        mixed: Dict[str, Json] = {
            **create_intervals_document(),
            "rows": [
                {
                    "label": label,
                    "measurement": {
                        "kind": "measurement",
                        "value": 0.5,
                        "lower": None,
                        "upper": None,
                        "p_value": None,
                        "unit": unit,
                        "count": None,
                        "total": None,
                        "confidence": None,
                    },
                }
                for label, unit in (("dolor", "share"), ("elit", None))
            ],
        }
        unscaled: Dict[str, Json] = {
            **create_intervals_document(),
            "axis": {"label": "lorem", "scale": 1, "unit": "share"},
        }

        with pytest.raises(
            ValueError,
            match=re.escape("expected 'value' at report.rows[0].measurement"),
        ):
            Intervals._from_document(JsonObject(valueless, "report"))

        with pytest.raises(
            ValueError,
            match=re.escape("got None at report"),
        ):
            Intervals._from_document(JsonObject(mixed, "report"))

        with pytest.raises(
            ValueError,
            match=re.escape("expected a value of Scale at report.axis.scale"),
        ):
            Intervals._from_document(JsonObject(unscaled, "report"))

    def test_to_document(self) -> None:
        assert Intervals(
            {
                "dolor": Measurement(0.5, 0.25, 0.75, 0.01, unit=Unit.Share),
                "elit": Measurement(0.125, unit=Unit.Share),
            },
            axis=Axis("lorem", scale=Scale.Logarithmic, unit=Unit.Share),
            reference=ReferenceValue(0.5, label="lorem", band=(0.25, 0.75)),
        )._to_document() == {"kind": "intervals", **create_intervals_document()}
        assert Intervals({}, axis=Axis("x"))._to_document()["reference"] is None


class TestMatrix(unittest.TestCase):
    def test_init(self) -> None:
        matrix = create_matrix()

        assert matrix.row_labels == ["lorem", "ipsum"]
        assert matrix.column_labels == ["dolor", "sit", "amet"]
        assert matrix.cells == [[1.0, 0.5, None], [0.25, 2.0, 0.0]]
        assert matrix.row_label == "sed"
        assert matrix.column_label == "elit"
        assert matrix.unit is Unit.Share

        bare = Matrix([], [], [])

        assert bare.cells == []
        assert bare.row_label is None
        assert bare.column_label is None
        assert bare.unit is None

        matrix.row_labels.append("sed")
        matrix.column_labels.append("sed")
        matrix.cells[0].append(1.0)

        assert matrix == create_matrix()

    def test_invalid_init(self) -> None:
        with pytest.raises(ValueError, match="one cell per row label and column label"):
            Matrix(["lorem"], ["dolor"], [])

        with pytest.raises(ValueError, match="one cell per row label and column label"):
            Matrix(["lorem"], ["dolor"], [[1.0, 2.0]])

        with pytest.raises(ValueError, match="every number of a matrix must be finite"):
            Matrix(["lorem"], ["dolor"], [[math.inf]])

    def test_row_labels(self) -> None:
        assert create_matrix().row_labels == ["lorem", "ipsum"]

    def test_column_labels(self) -> None:
        assert create_matrix().column_labels == ["dolor", "sit", "amet"]

    def test_cells(self) -> None:
        assert create_matrix().cells[1] == [0.25, 2.0, 0.0]

    def test_row_label(self) -> None:
        assert create_matrix().row_label == "sed"

    def test_column_label(self) -> None:
        assert create_matrix().column_label == "elit"

    def test_unit(self) -> None:
        assert create_matrix().unit is Unit.Share

    def test_to_polars(self) -> None:
        dataframe = create_matrix().to_polars()

        assert dataframe.columns == ["label", "dolor", "sit", "amet"]
        assert dataframe.rows() == [
            ("lorem", 1.0, 0.5, None),
            ("ipsum", 0.25, 2.0, 0.0),
        ]
        assert Matrix([], ["dolor"], []).to_polars().schema == {
            "label": pl.String,
            "dolor": pl.Float64,
        }

    def test_eq(self) -> None:
        matrix = Matrix(["lorem"], ["dolor"], [[1.0]])

        assert create_matrix() == create_matrix()
        assert matrix != Matrix(["ipsum"], ["dolor"], [[1.0]])
        assert matrix != Matrix(["lorem"], ["sit"], [[1.0]])
        assert matrix != Matrix(["lorem"], ["dolor"], [[None]])
        assert matrix != Matrix(["lorem"], ["dolor"], [[1.0]], row_label="sed")
        assert matrix != Matrix(["lorem"], ["dolor"], [[1.0]], column_label="sed")
        assert matrix != Matrix(["lorem"], ["dolor"], [[1.0]], unit=Unit.Points)
        assert matrix != [[1.0]]

    def test_repr(self) -> None:
        assert repr(create_matrix()) == "Matrix(2 rows, 3 columns)"

    def test_from_document(self) -> None:
        assert (
            Matrix._from_document(JsonObject(create_matrix_document(), "report"))
            == create_matrix()
        )

    def test_invalid_from_document(self) -> None:
        flat: Dict[str, Json] = {**create_matrix_document(), "cells": [1.0]}
        short: Dict[str, Json] = {**create_matrix_document(), "cells": [[1.0]]}
        unlabelled: Dict[str, Json] = {**create_matrix_document(), "row_labels": [1]}
        unnamed: Dict[str, Json] = {**create_matrix_document(), "column_labels": [1]}

        with pytest.raises(
            ValueError, match=re.escape("expected an array at report.cells[0]")
        ):
            Matrix._from_document(JsonObject(flat, "report"))

        with pytest.raises(
            ValueError,
            match=re.escape("one cell per row label and column label at report"),
        ):
            Matrix._from_document(JsonObject(short, "report"))

        with pytest.raises(
            ValueError, match=re.escape("expected a string at report.row_labels")
        ):
            Matrix._from_document(JsonObject(unlabelled, "report"))

        with pytest.raises(
            ValueError, match=re.escape("expected a string at report.column_labels")
        ):
            Matrix._from_document(JsonObject(unnamed, "report"))

    def test_to_document(self) -> None:
        assert create_matrix()._to_document() == {
            "kind": "matrix",
            **create_matrix_document(),
        }
        assert Matrix([], [], [])._to_document()["unit"] is None


if __name__ == "__main__":
    unittest.main()
