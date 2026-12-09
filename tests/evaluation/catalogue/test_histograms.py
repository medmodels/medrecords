import unittest
from typing import Dict, List

import pytest

from medrecords.evaluation.catalogue.histograms import HistogramOf, SharedHistograms
from medrecords.evaluation.values.axis import Axis, Scale
from medrecords.evaluation.values.distribution import Bins, Distribution, Histogram
from medrecords.evaluation.values.measurement import Unit


class TestHistogramOf(unittest.TestCase):
    def test_compute(self) -> None:
        histogram = HistogramOf("age", count_label="patients").compute([1, 2, 2, 3])

        assert histogram == Distribution([1, 2, 2, 3]).histogram(
            "age", count_label="patients"
        )

    def test_init(self) -> None:
        histogram = HistogramOf(
            "share of visits", unit=Unit.Share, bins=Bins(count=2)
        ).compute([0.2, 0.4])

        assert histogram == Distribution([0.2, 0.4]).histogram(
            "share of visits", unit=Unit.Share, bins=Bins(count=2)
        )
        assert histogram.axis == Axis("share of visits", unit=Unit.Share)
        assert histogram.count_label is None

    def test_invalid_compute(self) -> None:
        with pytest.raises(ValueError, match="must hold at least one value"):
            HistogramOf("age").compute([])

    def test_parameters(self) -> None:
        assert HistogramOf("age").parameters() == {}
        assert HistogramOf("age", bins=Bins(count=4)).parameters() == {
            "bins": Bins(count=4).describe()
        }


class TestSharedHistograms(unittest.TestCase):
    def test_compute(self) -> None:
        values: Dict[str, List[float]] = {
            "real": [1, 2],
            "control": [],
            "synthetic": [2, 3],
        }
        histograms = SharedHistograms("age", count_label="patients").compute(values)

        assert list(histograms) == ["real", "control", "synthetic"]
        assert (
            histograms["real"]
            == Distribution.shared_histograms(
                [Distribution([1, 2]), Distribution([2, 3])],
                "age",
                count_label="patients",
            )[0]
        )
        assert histograms["synthetic"].counts == [0, 1, 1]
        assert histograms["control"] == Histogram(
            [0.5, 1.5, 2.5, 3.5], [0, 0, 0], axis=Axis("age"), count_label="patients"
        )

    def test_init(self) -> None:
        values: Dict[str, List[float]] = {"real": [0.2, 0.4], "synthetic": [0.3]}
        histograms = SharedHistograms(
            "share of visits",
            unit=Unit.Share,
            bins=Bins(count=2, scale=Scale.Linear),
        ).compute(values)

        assert histograms["real"].axis == Axis("share of visits", unit=Unit.Share)
        assert histograms["real"].edges == histograms["synthetic"].edges
        assert histograms["real"].count_label is None

    def test_invalid_compute(self) -> None:
        empty: Dict[str, List[float]] = {"real": [], "synthetic": []}

        with pytest.raises(ValueError, match="a value under at least one key"):
            SharedHistograms("age").compute(empty)

    def test_parameters(self) -> None:
        assert SharedHistograms("age").parameters() == {}
        assert SharedHistograms("age", bins=Bins(count=4)).parameters() == {
            "bins": Bins(count=4).describe()
        }


if __name__ == "__main__":
    unittest.main()
