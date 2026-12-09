import math
import re
import unittest
from typing import Dict, Optional

import pytest

from medrecords.evaluation.values._json import Json, JsonObject
from medrecords.evaluation.values.axis import Axis, Scale
from medrecords.evaluation.values.distribution import (
    Bin,
    Bins,
    Distribution,
    Histogram,
    Statistics,
)
from medrecords.evaluation.values.measurement import Unit

from .._fixtures import INFINITY_DOCUMENT


def create_distribution() -> Distribution:
    return Distribution([4, 1, 3, 2, 10])


def create_statistics(
    count: int = 5,
    mean: float = 4.0,
    standard_deviation: Optional[float] = math.sqrt(12.5),
    minimum: float = 1,
    lower_quartile: float = 2,
    median: float = 3,
    upper_quartile: float = 4,
    maximum: float = 10,
) -> Statistics:
    return Statistics(
        count=count,
        mean=mean,
        standard_deviation=standard_deviation,
        minimum=minimum,
        lower_quartile=lower_quartile,
        median=median,
        upper_quartile=upper_quartile,
        maximum=maximum,
    )


def create_statistics_document() -> Dict[str, Json]:
    return {
        "count": 5,
        "mean": 4.0,
        "standard_deviation": math.sqrt(12.5),
        "minimum": 1,
        "lower_quartile": 2,
        "median": 3,
        "upper_quartile": 4,
        "maximum": 10,
    }


def create_histogram() -> Histogram:
    return Histogram(
        [0.0, 5.0, 10.0],
        [4, 1],
        axis=Axis("age"),
        below_count=1,
        above_count=2,
        statistics=create_statistics(),
    )


def create_histogram_document() -> Dict[str, Json]:
    return {
        "edges": [0.0, 1.0],
        "counts": [3],
        "below_count": 1,
        "above_count": 2,
        "statistics": None,
        "axis": {"label": "age", "scale": "linear", "unit": None},
        "whole_numbers": False,
        "count_label": None,
    }


class TestBin(unittest.TestCase):
    def test_init(self) -> None:
        histogram_bin = Bin(0.0, 5.0, 4)

        assert math.isclose(histogram_bin.lower, 0.0)
        assert math.isclose(histogram_bin.upper, 5.0)
        assert histogram_bin.count == 4

    def test_eq(self) -> None:
        assert Bin(0.0, 5.0, 4) == Bin(0.0, 5.0, 4)
        assert Bin(0.0, 5.0, 4) != Bin(1.0, 5.0, 4)
        assert Bin(0.0, 5.0, 4) != Bin(0.0, 6.0, 4)
        assert Bin(0.0, 5.0, 4) != Bin(0.0, 5.0, 3)
        assert Bin(0.0, 5.0, 4) != "lorem"

    def test_repr(self) -> None:
        assert repr(Bin(0.0, 5.0, 4)) == "Bin(lower=0.0, upper=5.0, count=4)"


class TestStatistics(unittest.TestCase):
    def test_init(self) -> None:
        statistics = create_statistics()

        assert statistics.count == 5
        assert math.isclose(statistics.mean, 4.0)
        assert statistics.standard_deviation == math.sqrt(12.5)
        assert statistics.minimum == 1
        assert statistics.lower_quartile == 2
        assert statistics.median == 3
        assert statistics.upper_quartile == 4
        assert statistics.maximum == 10

    def test_to_document(self) -> None:
        single = Statistics(
            count=1,
            mean=math.inf,
            standard_deviation=None,
            minimum=1,
            lower_quartile=1,
            median=1,
            upper_quartile=1,
            maximum=1,
        )

        assert create_statistics()._to_document() == create_statistics_document()
        assert single._to_document() == {
            "count": 1,
            "mean": INFINITY_DOCUMENT,
            "standard_deviation": None,
            "minimum": 1,
            "lower_quartile": 1,
            "median": 1,
            "upper_quartile": 1,
            "maximum": 1,
        }

    def test_from_document(self) -> None:
        document = JsonObject(create_statistics_document(), "report")

        assert Statistics._from_document(document) == create_statistics()

    def test_eq(self) -> None:
        statistics = create_statistics()

        assert statistics == create_statistics()
        assert statistics != create_statistics(count=6)
        assert statistics != create_statistics(mean=5.0)
        assert statistics != create_statistics(standard_deviation=None)
        assert statistics != create_statistics(minimum=0)
        assert statistics != create_statistics(lower_quartile=1)
        assert statistics != create_statistics(median=2)
        assert statistics != create_statistics(upper_quartile=5)
        assert statistics != create_statistics(maximum=11)
        assert statistics != "lorem"

    def test_repr(self) -> None:
        assert repr(create_statistics()) == (
            f"Statistics(count=5, mean=4.0, standard_deviation={math.sqrt(12.5)!r})"
        )


class TestBins(unittest.TestCase):
    def test_init(self) -> None:
        bins = Bins(count=30, scale=Scale.Logarithmic, outside_share=0.01)

        assert bins.count == 30
        assert bins.scale is Scale.Logarithmic
        assert math.isclose(bins.outside_share or 0.0, 0.01)
        assert Bins().count is None
        assert Bins().scale is None
        assert Bins().outside_share is None
        assert Bins(outside_share=0.0) != Bins()

    def test_invalid_init(self) -> None:
        with pytest.raises(ValueError, match="at least one bin"):
            Bins(count=0)

        with pytest.raises(
            ValueError, match=re.escape("outside share from 0 to below 0.5")
        ):
            Bins(outside_share=0.5)

        with pytest.raises(
            ValueError, match=re.escape("outside share from 0 to below 0.5")
        ):
            Bins(outside_share=-0.1)

    def test_count(self) -> None:
        assert Bins(count=4).count == 4

    def test_scale(self) -> None:
        assert Bins(scale=Scale.Linear).scale is Scale.Linear

    def test_outside_share(self) -> None:
        assert math.isclose(Bins(outside_share=0.1).outside_share or 0.0, 0.1)

    def test_describe(self) -> None:
        assert Bins().describe() == "chosen from the values"
        assert Bins(count=30).describe() == (
            "about 30 bars, or one per value for integers that span at most 120 numbers"
        )
        assert Bins(
            count=4, scale=Scale.Logarithmic, outside_share=0.01
        ).describe() == (
            "about 4 bars, or one per value for integers that span at most 16 "
            "numbers; logarithmic scale; at most 1% of the values outside the axis "
            "at each end"
        )

    def test_eq(self) -> None:
        assert Bins(count=4) == Bins(count=4)
        assert Bins(count=4) != Bins(count=5)
        assert Bins(count=4) != Bins(count=4, scale=Scale.Linear)
        assert Bins(count=4) != Bins(count=4, outside_share=0.1)
        assert Bins(count=4) != 4

    def test_hash(self) -> None:
        assert hash(Bins(count=4)) == hash(Bins(count=4))
        assert len({Bins(), Bins(), Bins(count=2)}) == 2

    def test_repr(self) -> None:
        assert repr(Bins(count=4, scale=Scale.Linear)) == (
            "Bins(count=4, scale=<Scale.Linear: 'linear'>, outside_share=None)"
        )


class TestDistribution(unittest.TestCase):
    def test_init(self) -> None:
        distribution = create_distribution()

        assert distribution.values == [4.0, 1.0, 3.0, 2.0, 10.0]
        assert distribution.count == 5

        distribution.values.append(0.0)

        assert distribution.count == 5

    def test_invalid_init(self) -> None:
        with pytest.raises(ValueError, match="at least one value"):
            Distribution([])

        with pytest.raises(ValueError, match="must be finite"):
            Distribution([1.0, math.nan])

    def test_mean(self) -> None:
        assert math.isclose(create_distribution().mean, 4.0)

    def test_std(self) -> None:
        assert math.isclose(
            create_distribution().standard_deviation or 0.0, math.sqrt(12.5)
        )
        assert Distribution([2.0]).standard_deviation is None

    def test_minimum(self) -> None:
        assert math.isclose(create_distribution().minimum, 1.0)

    def test_lower_quartile(self) -> None:
        assert math.isclose(create_distribution().lower_quartile, 2.0)
        assert math.isclose(Distribution([1.0, 2.0]).lower_quartile, 1.25)

    def test_median(self) -> None:
        assert math.isclose(create_distribution().median, 3.0)
        assert math.isclose(Distribution([1.0, 2.0]).median, 1.5)

    def test_upper_quartile(self) -> None:
        assert math.isclose(create_distribution().upper_quartile, 4.0)
        assert math.isclose(Distribution([1.0, 2.0]).upper_quartile, 1.75)

    def test_maximum(self) -> None:
        assert math.isclose(create_distribution().maximum, 10.0)

    def test_statistics(self) -> None:
        statistics = create_distribution().statistics

        assert statistics == create_statistics()

    def test_histogram(self) -> None:
        histogram = create_distribution().histogram("age")

        assert histogram.edges == [
            0.5,
            1.5,
            2.5,
            3.5,
            4.5,
            5.5,
            6.5,
            7.5,
            8.5,
            9.5,
            10.5,
        ]
        assert histogram.counts == [1, 1, 1, 1, 0, 0, 0, 0, 0, 1]
        assert histogram.axis == Axis("age")
        assert histogram.whole_numbers
        assert histogram.count_label is None
        assert histogram.statistics == create_statistics()
        assert create_distribution().histogram("age", bins=Bins(count=2)).edges == [
            0.5,
            1.5,
            4.5,
            13.5,
        ]

        described = Distribution([0.25, 0.5]).histogram(
            "share of visits", unit=Unit.Share, count_label="patients"
        )

        assert described.axis == Axis("share of visits", unit=Unit.Share)
        assert described.count_label == "patients"

    def test_shared_histograms(self) -> None:
        assert [
            histogram.counts
            for histogram in Distribution.shared_histograms(
                [Distribution([1, 2]), Distribution([2, 3])], "age"
            )
        ] == [[1, 1, 0], [0, 1, 1]]
        assert Distribution.shared_histograms([create_distribution()], "age") == [
            create_distribution().histogram("age")
        ]

        logarithmic = Bins(scale=Scale.Logarithmic)
        assert Distribution.shared_histograms(
            [Distribution([1, 2, 3, 9])], "age", bins=logarithmic
        )[0].edges == [0.5, 1.5, 4.5, 13.5]
        assert Distribution.shared_histograms(
            [Distribution([0, 0])], "age", bins=logarithmic
        )[0].edges == [-0.5, 0.5]

        counted = Distribution.shared_histograms(
            [Distribution(range(21))], "age", bins=Bins(count=2)
        )[0]

        assert counted.axis == Axis("age", scale=Scale.Logarithmic)
        assert counted.edges == [0.5, 1.5, 4.5, 13.5, 40.5]
        assert counted.counts == [1, 3, 9, 7]
        assert counted.below_count == 1

        wide = Distribution.shared_histograms(
            [Distribution(range(21))], "age", bins=Bins(count=2, scale=Scale.Linear)
        )[0]

        assert wide.axis.scale is Scale.Linear
        assert wide.edges == [-0.5, 0.5, 10.5, 20.5]
        assert wide.counts == [1, 10, 10]
        assert wide.below_count == 0
        assert Distribution.shared_histograms(
            [Distribution(range(1, 21))],
            "age",
            bins=Bins(count=2, scale=Scale.Linear),
        )[0].edges == [0.5, 10.5, 20.5]
        assert Distribution.shared_histograms(
            [Distribution(range(-10, 11))], "age", bins=Bins(count=2)
        )[0].edges == [-20.5, -0.5, 19.5]
        assert Distribution.shared_histograms(
            [Distribution(range(37, 200))],
            "age",
            bins=Bins(count=2, scale=Scale.Logarithmic),
        )[0].edges == [13.5, 40.5, 121.5, 364.5]
        assert Distribution.shared_histograms(
            [Distribution([value + 0.5 for value in range(10)])],
            "age",
            bins=Bins(count=5),
        )[0].edges == [0.0, 2.0, 4.0, 6.0, 8.0, 10.0]

        tailed = Distribution(
            [0.1, 0.2, 0.5, 1.5, 3.3, 10.5, 40.5, 100.5, 900.5, 5000.5]
        ).histogram("dose")

        assert tailed.axis.scale is Scale.Logarithmic
        assert tailed.edges == [0.1, 1.0, 10.0, 100.0, 1000.0, 10000.0]
        assert tailed.counts == [3, 2, 2, 2, 1]
        assert Distribution(
            [-1000.5, -10.5, -1.5, -0.5, 0.5, 1.5, 10.5, 1000.5]
        ).histogram("dose").edges == [-2000.0, -1000.0, 0.0, 1000.0, 2000.0]
        assert Distribution([1.5, 2.5, 3.5]).histogram(
            "dose", bins=Bins(count=2, scale=Scale.Logarithmic)
        ).edges == [1.0, 5.0]

        narrow = Distribution([2.0, 9.0]).histogram(
            "dose", bins=Bins(count=10, scale=Scale.Logarithmic)
        )

        assert len(narrow.edges) == 8
        assert math.isclose(narrow.edges[0], 2.0)
        assert math.isclose(narrow.edges[-1], 10.0)
        assert all(
            math.isclose(upper / lower, narrow.edges[1] / narrow.edges[0])
            for lower, upper in zip(narrow.edges[:-1], narrow.edges[1:], strict=True)
        )
        assert Distribution([0.001, 1.0, 1e9]).histogram(
            "dose", bins=Bins(count=12, scale=Scale.Logarithmic)
        ).edges == [10.0**power for power in range(-3, 10)]
        assert (
            Distribution([-1.5, -2.5])
            .histogram("dose", bins=Bins(scale=Scale.Logarithmic))
            .axis.scale
            is Scale.Linear
        )
        assert (
            Distribution([-1.5, 0.5, 0.5])
            .histogram("dose", bins=Bins(scale=Scale.Logarithmic))
            .axis.scale
            is Scale.Linear
        )
        assert Distribution([1.5] * 999 + [1000.5, 0.1]).histogram("dose").edges == [
            1.4,
            1.6,
        ]
        assert Distribution([2.5]).histogram("dose").edges == [2.25, 2.75]
        assert Distribution([-0.5] + [0.0] * 500 + [0.5]).histogram("dose").edges == [
            -0.5,
            0.5,
        ]

        trimmed = Distribution([0.5, 0.25, *[1.5] * 1000, 9.5])

        assert trimmed.histogram("dose").edges == [1.4, 1.6]
        assert trimmed.histogram("dose").below_count == 2
        assert trimmed.histogram("dose").above_count == 1
        assert trimmed.histogram("dose", bins=Bins(outside_share=0.0)).below_count == 0
        assert Distribution.shared_histograms(
            [Distribution([1, 2]), Distribution([1, 2])],
            "age",
            bins=Bins(count=8, outside_share=0.0),
        )[0].edges == [0.5, 1.5, 2.5]
        assert Distribution.shared_histograms(
            [Distribution([1.5]), Distribution([2.5])],
            "dose",
            bins=Bins(outside_share=0.0),
        )[0].edges == [1.0, 2.0, 3.0]

        shared = Distribution.shared_histograms(
            [Distribution([0.25]), Distribution([0.5, 0.75])],
            "share of visits",
            unit=Unit.Share,
            count_label="patients",
        )

        assert [histogram.axis for histogram in shared] == [
            Axis("share of visits", unit=Unit.Share)
        ] * 2
        assert [histogram.count_label for histogram in shared] == ["patients"] * 2
        assert [histogram.count for histogram in shared] == [1, 2]

    def test_invalid_shared_histograms(self) -> None:
        with pytest.raises(ValueError, match="at least one distribution"):
            Distribution.shared_histograms([], "age")

    def test_whole_numbers(self) -> None:
        assert create_distribution().whole_numbers
        assert not Distribution([1, 2.0]).whole_numbers

    def test_eq(self) -> None:
        assert create_distribution() == Distribution([4, 1, 3, 2, 10])
        assert create_distribution() != Distribution([1, 2, 3, 4, 10])
        assert create_distribution() != [4, 1, 3, 2, 10]

    def test_repr(self) -> None:
        assert repr(create_distribution()) == "Distribution(5 values)"


class TestHistogram(unittest.TestCase):
    def test_init(self) -> None:
        histogram = create_histogram()
        empty = Histogram([0, 1], [0], axis=Axis("age"))

        assert histogram.edges == [0.0, 5.0, 10.0]
        assert histogram.counts == [4, 1]
        assert histogram.below_count == 1
        assert histogram.above_count == 2
        assert histogram.statistics == create_statistics()
        assert empty.statistics is None
        assert empty.count == 0
        assert empty.edges == [0.0, 1.0]
        assert histogram.axis == Axis("age")
        assert not histogram.whole_numbers
        assert histogram.count_label is None

        histogram.edges.append(15.0)
        histogram.counts.append(0)

        assert histogram.edges == [0.0, 5.0, 10.0]
        assert histogram.counts == [4, 1]

    def test_invalid_init(self) -> None:
        age = Axis("age")

        with pytest.raises(ValueError, match="at least two edges"):
            Histogram([1.0], [], axis=age)

        with pytest.raises(
            ValueError, match="every edge of a histogram must be finite"
        ):
            Histogram([0.0, math.inf], [1], axis=age)

        with pytest.raises(ValueError, match="edges of a histogram must be increasing"):
            Histogram([0.0, 5.0, 5.0], [1, 1], axis=age)

        with pytest.raises(ValueError, match="one count per bin"):
            Histogram([0.0, 5.0, 10.0], [1], axis=age)

        with pytest.raises(ValueError, match="must be zero or more"):
            Histogram([0.0, 5.0], [-1], axis=age)

        with pytest.raises(ValueError, match="must be zero or more"):
            Histogram([0.0, 5.0], [1], axis=age, below_count=-1)

        with pytest.raises(ValueError, match="must be zero or more"):
            Histogram([0.0, 5.0], [1], axis=age, above_count=-1)

        with pytest.raises(ValueError, match="logarithmic histogram must be above"):
            Histogram([0.0, 5.0], [1], axis=Axis("age", scale=Scale.Logarithmic))

    def test_from_values(self) -> None:
        age = Axis("age")
        dose = Axis("dose in mg", scale=Scale.Logarithmic)

        assert Histogram.from_values(
            [4, 1, 3, 2, 10], [0.0, 5.0, 10.0], axis=age
        ) == Histogram(
            [0.0, 5.0, 10.0],
            [4, 1],
            axis=age,
            statistics=create_statistics(),
            whole_numbers=True,
        )
        assert Histogram.from_values(
            [4, 1, 3, 2, 10], [2.0, 4.0], axis=age
        ) == Histogram(
            [2.0, 4.0],
            [3],
            axis=age,
            below_count=1,
            above_count=1,
            statistics=create_statistics(),
            whole_numbers=True,
        )
        assert Histogram.from_values(
            [0.0, 5.0, 10.0], [0.0, 5.0, 10.0], axis=age
        ).counts == [1, 2]
        assert Histogram.from_values([], [0.0, 5.0, 10.0], axis=age) == Histogram(
            [0.0, 5.0, 10.0], [0, 0], axis=age
        )
        assert Histogram.from_values(
            [2.0, 20.0], [1.0, 10.0, 100.0], axis=dose, count_label="prescriptions"
        ) == Histogram(
            [1.0, 10.0, 100.0],
            [1, 1],
            axis=dose,
            statistics=Distribution([2.0, 20.0]).statistics,
            count_label="prescriptions",
        )
        assert Histogram.from_values(
            [], [1.0, 10.0], axis=dose, count_label="prescriptions"
        ) == Histogram([1.0, 10.0], [0], axis=dose, count_label="prescriptions")

    def test_invalid_from_values(self) -> None:
        age = Axis("age")

        with pytest.raises(ValueError, match="must be finite"):
            Histogram.from_values([math.nan], [0.0, 1.0], axis=age)

        with pytest.raises(ValueError, match="at least two edges"):
            Histogram.from_values([1.0], [0.0], axis=age)

        with pytest.raises(ValueError, match="at least two edges"):
            Histogram.from_values([], [], axis=age)

    def test_edges(self) -> None:
        assert create_histogram().edges == [0.0, 5.0, 10.0]

    def test_counts(self) -> None:
        assert create_histogram().counts == [4, 1]

    def test_below_count(self) -> None:
        assert create_histogram().below_count == 1

    def test_above_count(self) -> None:
        assert create_histogram().above_count == 2

    def test_statistics(self) -> None:
        assert create_histogram().statistics == create_statistics()
        assert Histogram([0.0, 1.0], [0], axis=Axis("age")).statistics is None

    def test_axis(self) -> None:
        axis = Axis("share of visits", scale=Scale.Logarithmic, unit=Unit.Share)

        assert Histogram([0.1, 1.0], [1], axis=axis).axis == axis

    def test_count_label(self) -> None:
        assert (
            Histogram(
                [1.0, 2.0], [1], axis=Axis("days"), count_label="intervals"
            ).count_label
            == "intervals"
        )

    def test_count(self) -> None:
        assert create_histogram().count == 8

    def test_bins(self) -> None:
        assert create_histogram().bins == [Bin(0.0, 5.0, 4), Bin(5.0, 10.0, 1)]

    def test_to_polars(self) -> None:
        dataframe = create_histogram().to_polars()

        assert dataframe.columns == ["lower", "upper", "count"]
        assert dataframe.rows() == [(0.0, 5.0, 4), (5.0, 10.0, 1)]

    def test_eq(self) -> None:
        histogram = create_histogram()
        days = Axis("days")

        assert histogram == create_histogram()
        assert histogram != Histogram(
            [0.0, 5.0, 11.0],
            [4, 1],
            axis=Axis("age"),
            below_count=1,
            above_count=2,
            statistics=create_statistics(),
        )
        assert histogram != Histogram(
            [0.0, 5.0, 10.0],
            [4, 2],
            axis=Axis("age"),
            below_count=1,
            above_count=2,
            statistics=create_statistics(),
        )
        assert histogram != Histogram(
            [0.0, 5.0, 10.0],
            [4, 1],
            axis=Axis("age"),
            below_count=0,
            above_count=2,
            statistics=create_statistics(),
        )
        assert histogram != Histogram(
            [0.0, 5.0, 10.0],
            [4, 1],
            axis=Axis("age"),
            below_count=1,
            above_count=0,
            statistics=create_statistics(),
        )
        assert histogram != Histogram(
            [0.0, 5.0, 10.0], [4, 1], axis=Axis("age"), below_count=1, above_count=2
        )
        assert histogram != Histogram(
            [0.0, 5.0, 10.0],
            [4, 1],
            axis=days,
            below_count=1,
            above_count=2,
            statistics=create_statistics(),
        )
        assert Histogram([1.0, 2.0], [1], axis=days) != Histogram(
            [1.0, 2.0], [1], axis=Axis("days", scale=Scale.Logarithmic)
        )
        assert Histogram([1.0, 2.0], [1], axis=days) != Histogram(
            [1.0, 2.0], [1], axis=days, whole_numbers=True
        )
        assert Histogram([1.0, 2.0], [1], axis=days) != Histogram(
            [1.0, 2.0], [1], axis=days, count_label="intervals"
        )
        assert histogram != [4, 1]

    def test_repr(self) -> None:
        assert repr(create_histogram()) == "Histogram(2 bins, 8 values)"

    def test_from_document(self) -> None:
        described: Dict[str, Json] = {
            **create_histogram_document(),
            "statistics": create_statistics_document(),
        }

        assert Histogram._from_document(
            JsonObject(create_histogram_document(), "report")
        ) == (
            Histogram([0.0, 1.0], [3], axis=Axis("age"), below_count=1, above_count=2)
        )
        assert Histogram._from_document(JsonObject(described, "report")) == Histogram(
            [0.0, 1.0],
            [3],
            axis=Axis("age"),
            below_count=1,
            above_count=2,
            statistics=create_statistics(),
        )

        labelled: Dict[str, Json] = {
            **create_histogram_document(),
            "edges": [1.0, 10.0],
            "axis": {"label": "dose", "scale": "logarithmic", "unit": "share"},
            "whole_numbers": True,
            "count_label": "prescriptions",
        }

        assert Histogram._from_document(JsonObject(labelled, "report")) == Histogram(
            [1.0, 10.0],
            [3],
            axis=Axis("dose", scale=Scale.Logarithmic, unit=Unit.Share),
            below_count=1,
            above_count=2,
            whole_numbers=True,
            count_label="prescriptions",
        )

    def test_invalid_from_document(self) -> None:
        decreasing: Dict[str, Json] = {
            **create_histogram_document(),
            "edges": [1.0, 0.0],
        }
        fractional: Dict[str, Json] = {**create_histogram_document(), "counts": [1.5]}
        unscaled: Dict[str, Json] = {
            **create_histogram_document(),
            "axis": {"label": "age", "scale": "lorem", "unit": None},
        }

        with pytest.raises(
            ValueError,
            match=re.escape("the edges of a histogram must be increasing at report"),
        ):
            Histogram._from_document(JsonObject(decreasing, "report"))

        with pytest.raises(
            ValueError, match=re.escape("expected an integer at report.counts")
        ):
            Histogram._from_document(JsonObject(fractional, "report"))

        with pytest.raises(
            ValueError,
            match=re.escape("expected a value of Scale at report.axis.scale"),
        ):
            Histogram._from_document(JsonObject(unscaled, "report"))

    def test_whole_numbers(self) -> None:
        assert not create_histogram().whole_numbers
        assert Histogram(
            [0.0, 1.0], [1], axis=Axis("age"), whole_numbers=True
        ).whole_numbers

    def test_to_document(self) -> None:
        assert create_histogram()._to_document() == {
            "kind": "histogram",
            "edges": [0.0, 5.0, 10.0],
            "counts": [4, 1],
            "below_count": 1,
            "above_count": 2,
            "statistics": create_statistics_document(),
            "axis": {"label": "age", "scale": "linear", "unit": None},
            "whole_numbers": False,
            "count_label": None,
        }
        assert Histogram(
            [1.0, 10.0],
            [0],
            axis=Axis("dose", scale=Scale.Logarithmic, unit=Unit.Points),
            whole_numbers=True,
            count_label="prescriptions",
        )._to_document() == {
            "kind": "histogram",
            "edges": [1.0, 10.0],
            "counts": [0],
            "below_count": 0,
            "above_count": 0,
            "statistics": None,
            "axis": {"label": "dose", "scale": "logarithmic", "unit": "points"},
            "whole_numbers": True,
            "count_label": "prescriptions",
        }


if __name__ == "__main__":
    unittest.main()
