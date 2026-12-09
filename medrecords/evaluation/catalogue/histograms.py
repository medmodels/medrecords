"""Analytics for any input: histograms of values, alone or by key on shared bins."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Mapping, Optional, Sequence

from medrecords.evaluation.analytic import Analytic
from medrecords.evaluation.by_key import ByKey
from medrecords.evaluation.values.distribution import Bins, Distribution, Histogram

if TYPE_CHECKING:
    from medrecords.evaluation.analytic import Detail
    from medrecords.evaluation.values.measurement import Unit


class HistogramOf(Analytic[Sequence[float], Histogram]):
    """Counts values into the bins the binning rule chooses."""

    _label: str
    _unit: Optional[Unit]
    _count_label: Optional[str]
    _bins: Optional[Bins]

    def __init__(
        self,
        label: str,
        *,
        unit: Optional[Unit] = None,
        count_label: Optional[str] = None,
        bins: Optional[Bins] = None,
    ) -> None:
        """Initializes a histogram of values.

        Args:
            label (str): What the values measure, as the caption of the value
                axis, such as "age in years".
            unit (Optional[Unit]): What the values measure, or None for plain
                numbers. Defaults to None.
            count_label (Optional[str]): The plural noun for one value on the
                share axis and in the legend, such as "patients", or None for
                "values". Defaults to None.
            bins (Optional[Bins]): The bin settings, or None to choose every
                setting from the values. Defaults to None.
        """
        self._label = label
        self._unit = unit
        self._count_label = count_label
        self._bins = bins

    def compute(self, values: Sequence[float], /) -> Histogram:
        """Counts the values.

        Args:
            values (Sequence[float]): The values, at least one, all finite.

        Returns:
            Histogram: The counts per bin, the counts outside the edges, and the
                statistics of the values.
        """
        return Distribution(values).histogram(
            self._label,
            unit=self._unit,
            count_label=self._count_label,
            bins=self._bins,
        )

    def parameters(self) -> Mapping[str, Detail]:
        """Records the bin settings that are set.

        Returns:
            Mapping[str, Detail]: The bin settings, or nothing when none is set.
        """
        if self._bins is None:
            return {}

        return {"bins": self._bins.describe()}


class SharedHistograms(Analytic[ByKey[Any, Sequence[float]], Mapping[Any, Histogram]]):
    """Counts the values of every key into the same bins, for one picture.

    The bins are chosen over the values of every key that has values, as
    Distribution.shared_histograms chooses them. A key without values gets a
    histogram of zero counts over the same bins.
    """

    _label: str
    _unit: Optional[Unit]
    _count_label: Optional[str]
    _bins: Optional[Bins]

    def __init__(
        self,
        label: str,
        *,
        unit: Optional[Unit] = None,
        count_label: Optional[str] = None,
        bins: Optional[Bins] = None,
    ) -> None:
        """Initializes histograms on shared bins.

        Args:
            label (str): What the values measure, as the caption of the shared
                value axis, such as "age in years".
            unit (Optional[Unit]): What the values measure, or None for plain
                numbers. Defaults to None.
            count_label (Optional[str]): The plural noun for one value on the
                share axis and in the legend, such as "patients", or None for
                "values". Defaults to None.
            bins (Optional[Bins]): The bin settings, or None to choose every
                setting from the values. Defaults to None.
        """
        self._label = label
        self._unit = unit
        self._count_label = count_label
        self._bins = bins

    def compute(
        self, values: ByKey[Any, Sequence[float]], /
    ) -> Mapping[Any, Histogram]:
        """Counts the values of every key.

        Args:
            values (ByKey[Any, Sequence[float]]): The values by key, all
                finite.

        Returns:
            Mapping[Any, Histogram]: The histogram of every key, under the same
                keys and in the same order, all over the same edges and axis.

        Raises:
            ValueError: If no key has a value.
        """
        valued = {key: Distribution(own) for key, own in values.items() if own}

        if not valued:
            msg = "expected a value under at least one key"
            raise ValueError(msg)

        histograms = dict(
            zip(
                valued,
                Distribution.shared_histograms(
                    list(valued.values()),
                    self._label,
                    unit=self._unit,
                    count_label=self._count_label,
                    bins=self._bins,
                ),
                strict=True,
            )
        )
        shared = next(iter(histograms.values()))

        return {
            key: histograms[key]
            if key in histograms
            else Histogram.from_values(
                [], shared.edges, axis=shared.axis, count_label=self._count_label
            )
            for key in values
        }

    def parameters(self) -> Mapping[str, Detail]:
        """Records the bin settings that are set.

        Returns:
            Mapping[str, Detail]: The bin settings, or nothing when none is set.
        """
        if self._bins is None:
            return {}

        return {"bins": self._bins.describe()}
