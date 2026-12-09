"""Distributions of numeric values and their histograms."""

from __future__ import annotations

import math
import sys
from bisect import bisect_left, bisect_right
from decimal import Decimal
from fractions import Fraction
from itertools import pairwise
from numbers import Integral
from statistics import mean, stdev
from typing import (
    TYPE_CHECKING,
    Final,
    Iterable,
    List,
    Optional,
    Sequence,
    Tuple,
)

import polars as pl

from medrecords.evaluation.values._json import JsonObject, encode_float
from medrecords.evaluation.values.axis import Axis, Scale

if TYPE_CHECKING:
    from medrecords.evaluation.values._json import (
        HistogramDocument,
        StatisticsDocument,
    )
    from medrecords.evaluation.values.measurement import Unit


class Bin:
    """A bin of a histogram with its edges and the number of values in it."""

    _lower: float
    _upper: float
    _count: int

    def __init__(self, lower: float, upper: float, count: int) -> None:
        """Initializes a bin.

        Args:
            lower (float): The lower edge.
            upper (float): The upper edge.
            count (int): The number of values in the bin.
        """
        self._lower = lower
        self._upper = upper
        self._count = count

    @property
    def lower(self) -> float:
        """The lower edge of the Bin.

        Returns:
            float: The lower edge.
        """
        return self._lower

    @property
    def upper(self) -> float:
        """The upper edge of the Bin.

        Returns:
            float: The upper edge.
        """
        return self._upper

    @property
    def count(self) -> int:
        """The number of values in the Bin.

        Returns:
            int: The count.
        """
        return self._count

    def __eq__(self, other: object) -> bool:
        """Compares the Bin with another one by its edges and count.

        Args:
            other (object): The object to compare against.

        Returns:
            bool: True if both have the same edges and count, otherwise False.
        """
        if not isinstance(other, Bin):
            return NotImplemented

        return (
            self._lower == other._lower
            and self._upper == other._upper
            and self._count == other._count
        )

    def __repr__(self) -> str:
        """Returns the string representation of the Bin.

        Returns:
            str: The edges and count of the Bin.
        """
        return (
            f"Bin(lower={self._lower!r}, upper={self._upper!r}, count={self._count!r})"
        )


class Statistics:
    """The summary statistics of numeric values."""

    _count: int
    _mean: float
    _standard_deviation: Optional[float]
    _minimum: float
    _lower_quartile: float
    _median: float
    _upper_quartile: float
    _maximum: float

    def __init__(
        self,
        *,
        count: int,
        mean: float,
        standard_deviation: Optional[float],
        minimum: float,
        lower_quartile: float,
        median: float,
        upper_quartile: float,
        maximum: float,
    ) -> None:
        """Initializes summary statistics.

        Args:
            count (int): The number of values.
            mean (float): The arithmetic mean.
            standard_deviation (Optional[float]): The sample standard
                deviation, or None for a single value.
            minimum (float): The smallest value.
            lower_quartile (float): The value a quarter of the values lie below.
            median (float): The value half of the values lie below.
            upper_quartile (float): The value three quarters of the values lie
                below.
            maximum (float): The largest value.
        """
        self._count = count
        self._mean = mean
        self._standard_deviation = standard_deviation
        self._minimum = minimum
        self._lower_quartile = lower_quartile
        self._median = median
        self._upper_quartile = upper_quartile
        self._maximum = maximum

    @property
    def count(self) -> int:
        """The number of values.

        Returns:
            int: The count.
        """
        return self._count

    @property
    def mean(self) -> float:
        """The arithmetic mean of the values.

        Returns:
            float: The mean.
        """
        return self._mean

    @property
    def standard_deviation(self) -> Optional[float]:
        """The sample standard deviation of the values.

        Returns:
            Optional[float]: The standard deviation, or None for a single value.
        """
        return self._standard_deviation

    @property
    def minimum(self) -> float:
        """The smallest value.

        Returns:
            float: The minimum.
        """
        return self._minimum

    @property
    def lower_quartile(self) -> float:
        """The value a quarter of the values lie below.

        Returns:
            float: The lower quartile.
        """
        return self._lower_quartile

    @property
    def median(self) -> float:
        """The value half of the values lie below.

        Returns:
            float: The median.
        """
        return self._median

    @property
    def upper_quartile(self) -> float:
        """The value three quarters of the values lie below.

        Returns:
            float: The upper quartile.
        """
        return self._upper_quartile

    @property
    def maximum(self) -> float:
        """The largest value.

        Returns:
            float: The maximum.
        """
        return self._maximum

    def _to_document(self) -> StatisticsDocument:
        return {
            "count": self._count,
            "mean": encode_float(self._mean),
            "standard_deviation": None
            if self._standard_deviation is None
            else encode_float(self._standard_deviation),
            "minimum": encode_float(self._minimum),
            "lower_quartile": encode_float(self._lower_quartile),
            "median": encode_float(self._median),
            "upper_quartile": encode_float(self._upper_quartile),
            "maximum": encode_float(self._maximum),
        }

    @classmethod
    def _from_document(cls, document: JsonObject) -> Statistics:
        return cls(
            count=document.integer("count"),
            mean=document.number("mean"),
            standard_deviation=document.optional_number("standard_deviation"),
            minimum=document.number("minimum"),
            lower_quartile=document.number("lower_quartile"),
            median=document.number("median"),
            upper_quartile=document.number("upper_quartile"),
            maximum=document.number("maximum"),
        )

    def __eq__(self, other: object) -> bool:
        """Compares the Statistics with another one by every number.

        Args:
            other (object): The object to compare against.

        Returns:
            bool: True if all numbers are equal, otherwise False.
        """
        if not isinstance(other, Statistics):
            return NotImplemented

        return (
            self._count == other._count
            and self._mean == other._mean
            and self._standard_deviation == other._standard_deviation
            and self._minimum == other._minimum
            and self._lower_quartile == other._lower_quartile
            and self._median == other._median
            and self._upper_quartile == other._upper_quartile
            and self._maximum == other._maximum
        )

    def __repr__(self) -> str:
        """Returns the string representation of the Statistics.

        Returns:
            str: The count, mean and standard deviation.
        """
        return (
            f"Statistics(count={self._count!r}, mean={self._mean!r}, "
            f"standard_deviation={self._standard_deviation!r})"
        )


#: The share of each distribution's values a shared histogram may leave below its
#: first edge, and again above its last, unless the bins ask for another share.
_OUTSIDE_SHARE: Final[float] = 0.005

#: A bar is visible if its count is at least this share of the count of the
#: tallest bar of its distribution.
_VISIBLE_SHARE: Final[float] = 0.02

#: A distribution shown on fewer visible bars than this is crowded.
_FEWEST_VISIBLE_BARS: Final[int] = 5

#: A distribution with more of its values than this share in one bar is crowded.
_MOST_IN_ONE_BAR: Final[float] = 0.4

#: Whole numbers get one bin each if their range covers at most this many
#: numbers per bin asked for.
_WHOLE_NUMBERS_PER_BIN: Final[int] = 4

#: The factor between the edges of logarithmic whole number bins; every power of
#: it is odd, so every edge lies halfway between whole numbers.
_WHOLE_NUMBER_RATIO: Final[int] = 3

#: The leading digits of the round numbers the outer edges of logarithmic bins fall on.
_ROUND_STEPS: Final[Tuple[int, ...]] = (1, 2, 5)

#: Whole numbers are binned as such only below this magnitude, where the points
#: halfway between them can still be represented as floats.
_LARGEST_WHOLE_NUMBER: Final[float] = 2.0**52


def _rounded_width(span: float) -> Fraction:
    exponent = math.floor(math.log10(span))
    fraction = span / 10.0**exponent

    if fraction <= 1:
        step = 1
    elif fraction <= 2:
        step = 2
    elif fraction <= 5:
        step = 5
    else:
        step = 10

    return step * Fraction(10) ** exponent


class Bins:
    """Settings for the bins of a histogram.

    Every setting that is None is chosen by the binning rule of
    Distribution.shared_histograms.
    """

    _count: Optional[int]
    _scale: Optional[Scale]
    _outside_share: Optional[float]

    def __init__(
        self,
        *,
        count: Optional[int] = None,
        scale: Optional[Scale] = None,
        outside_share: Optional[float] = None,
    ) -> None:
        """Initializes bin settings.

        Args:
            count (Optional[int]): The number of bins to aim for, or None to
                choose it. Defaults to None.
            scale (Optional[Scale]): The scale of the value axis, or None to
                choose it from the values. Defaults to None.
            outside_share (Optional[float]): The share of each distribution's
                values the axis may leave below its first edge, and again above
                its last, or None for 0.5 percent. Defaults to None.

        Raises:
            ValueError: If fewer than one bin is asked for, or the outside share
                is not at least 0 and below 0.5.
        """
        if count is not None and count < 1:
            msg = "a histogram needs at least one bin"
            raise ValueError(msg)

        if outside_share is not None and not 0 <= outside_share < 0.5:
            msg = f"expected an outside share from 0 to below 0.5, got {outside_share}"
            raise ValueError(msg)

        self._count = count
        self._scale = scale
        self._outside_share = outside_share

    @property
    def count(self) -> Optional[int]:
        """The number of bins to aim for.

        Returns:
            Optional[int]: The number of bins, or None to choose it.
        """
        return self._count

    @property
    def scale(self) -> Optional[Scale]:
        """The scale of the value axis.

        Returns:
            Optional[Scale]: The scale, or None to choose it from the values.
        """
        return self._scale

    @property
    def outside_share(self) -> Optional[float]:
        """The share of each distribution's values the axis may leave out per side.

        Returns:
            Optional[float]: The share, or None for 0.5 percent.
        """
        return self._outside_share

    def describe(self) -> str:
        """Describes the settings that are set, for the parameters of a report.

        Returns:
            str: The settings, or "chosen from the values" when none is set.
        """
        parts: List[str] = []

        if self._count is not None:
            parts.append(
                f"about {self._count} bars, or one per value for integers that span "
                f"at most {_WHOLE_NUMBERS_PER_BIN * self._count} numbers"
            )

        if self._scale is not None:
            parts.append(f"{self._scale.value} scale")

        if self._outside_share is not None:
            parts.append(
                f"at most {(Decimal(repr(self._outside_share)) * 100).normalize():f}% "
                "of the values outside the axis at each end"
            )

        if not parts:
            return "chosen from the values"

        return "; ".join(parts)

    def __eq__(self, other: object) -> bool:
        """Compares the Bins with another one by their settings.

        Args:
            other (object): The object to compare against.

        Returns:
            bool: True if both have the same settings, otherwise False.
        """
        if not isinstance(other, Bins):
            return NotImplemented

        return (
            self._count == other._count
            and self._scale == other._scale
            and self._outside_share == other._outside_share
        )

    def __hash__(self) -> int:
        """Hashes the Bins by their settings.

        Returns:
            int: The hash.
        """
        return hash((self._count, self._scale, self._outside_share))

    def __repr__(self) -> str:
        """Returns the string representation of the Bins.

        Returns:
            str: The settings of the Bins.
        """
        return (
            f"Bins(count={self._count!r}, scale={self._scale!r}, "
            f"outside_share={self._outside_share!r})"
        )


class Distribution:
    """Numeric values with their summary statistics, counted into histograms.

    A distribution is not a report value; an analytic reports its histogram.
    """

    _values: List[float]

    def __init__(self, values: Iterable[float]) -> None:
        """Initializes a distribution from its values.

        Args:
            values (Iterable[float]): The values, at least one, all finite.

        Raises:
            ValueError: If there is no value, or a value is not finite.
        """
        self._values = list(values)

        if not self._values:
            msg = "a distribution must hold at least one value"
            raise ValueError(msg)

        if not all(math.isfinite(value) for value in self._values):
            msg = "every value of a distribution must be finite"
            raise ValueError(msg)

    @property
    def values(self) -> List[float]:
        """The values of the Distribution.

        Returns:
            List[float]: Every value, in the order given.
        """
        return list(self._values)

    @property
    def whole_numbers(self) -> bool:
        """Whether every value is an integer.

        Returns:
            bool: True if every value was given as an integer, otherwise False.
        """
        return all(isinstance(value, Integral) for value in self._values)

    @property
    def count(self) -> int:
        """The number of values.

        Returns:
            int: The number of values.
        """
        return len(self._values)

    @property
    def mean(self) -> float:
        """The arithmetic mean of the values.

        Returns:
            float: The mean.
        """
        return mean(self._values)

    @property
    def standard_deviation(self) -> Optional[float]:
        """The sample standard deviation of the values.

        Returns:
            Optional[float]: The standard deviation, or None for a single value.
        """
        if len(self._values) == 1:
            return None

        return stdev(self._values)

    @property
    def minimum(self) -> float:
        """The smallest value.

        Returns:
            float: The minimum.
        """
        return min(self._values)

    @property
    def lower_quartile(self) -> float:
        """The value a quarter of the values lie below, interpolated linearly.

        Returns:
            float: The lower quartile.
        """
        return self._quantile(0.25)

    @property
    def median(self) -> float:
        """The value half of the values lie below.

        Returns:
            float: The median.
        """
        return self._quantile(0.5)

    @property
    def upper_quartile(self) -> float:
        """The value three quarters of the values lie below, interpolated linearly.

        Returns:
            float: The upper quartile.
        """
        return self._quantile(0.75)

    @property
    def maximum(self) -> float:
        """The largest value.

        Returns:
            float: The maximum.
        """
        return max(self._values)

    @property
    def statistics(self) -> Statistics:
        """The summary statistics of the values.

        Returns:
            Statistics: The count, mean, standard deviation, minimum, quartiles
                and maximum.
        """
        ordered = sorted(self._values)

        return Statistics(
            count=len(ordered),
            mean=mean(ordered),
            standard_deviation=self.standard_deviation,
            minimum=ordered[0],
            lower_quartile=self._interpolated(ordered, 0.25),
            median=self._interpolated(ordered, 0.5),
            upper_quartile=self._interpolated(ordered, 0.75),
            maximum=ordered[-1],
        )

    def histogram(
        self,
        label: str,
        *,
        unit: Optional[Unit] = None,
        count_label: Optional[str] = None,
        bins: Optional[Bins] = None,
    ) -> Histogram:
        """Counts the values in the bins the binning rule chooses.

        Args:
            label (str): What the values measure, as the caption of the value
                axis, such as "age in years".
            unit (Optional[Unit]): What the values measure, or None for plain
                numbers. Defaults to None.
            count_label (Optional[str]): The plural noun for one value on the
                share axis and in the legend, such as "patients", or None for
                "values". Defaults to None.
            bins (Optional[Bins]): The bin settings, or None to choose every
                setting. Defaults to None.

        Returns:
            Histogram: The counts per bin, the counts outside the edges, and the
                statistics of the values, on an axis with the label, the unit
                and the scale the binning rule chooses.
        """
        return Distribution.shared_histograms(
            [self], label, unit=unit, count_label=count_label, bins=bins
        )[0]

    @classmethod
    def shared_histograms(
        cls,
        distributions: Sequence[Distribution],
        label: str,
        *,
        unit: Optional[Unit] = None,
        count_label: Optional[str] = None,
        bins: Optional[Bins] = None,
    ) -> List[Histogram]:
        """Counts the values of several distributions in the same bins.

        At most the outside share of the values of each distribution lies below
        the first edge, and the same share above the last edge. For whole
        numbers, no value lies below the first edge.

        Whole numbers get one bin per number if their range covers at most four
        times the bin count. A wider range gets bins of a rounded whole width,
        with zero in a bin of width one if no value is negative, or, on a
        logarithmic axis, bins whose upper edge is three times as far from zero
        as their lower edge. Other values get bins of a rounded width of 1, 2 or
        5 times a power of ten, or, on a logarithmic axis, bins of equal ratio
        over the positive values, between outer edges at 1, 2 or 5 times a
        power of ten.

        Unless the bins set a scale, the axis is logarithmic only if the linear
        axis crowds one of the distributions and the logarithmic axis puts a
        smaller share of the values of the most crowded distribution into one
        bar, or the same share on more visible bars. A distribution is crowded
        if it is shown on fewer than five bars that reach 2 percent of its
        tallest bar, or if more than 40 percent of its values are in one bar.

        Every setting the bins do not give is chosen: the bin count by Sturges'
        rule on the largest distribution, the scale by the rule above, and an
        outside share of 0.5 percent.

        Args:
            distributions (Sequence[Distribution]): The distributions, at least
                one.
            label (str): What the values measure, as the caption of the shared
                value axis, such as "age in years".
            unit (Optional[Unit]): What the values measure, or None for plain
                numbers. Defaults to None.
            count_label (Optional[str]): The plural noun for one value on the
                share axis and in the legend, such as "patients", or None for
                "values". Defaults to None.
            bins (Optional[Bins]): The bin settings, or None to choose every
                setting. Defaults to None.

        Returns:
            List[Histogram]: One histogram per distribution, in the order given,
                over the shared edges and axis, each with its own outside
                counts and statistics.

        Raises:
            ValueError: If there is no distribution.
        """
        if not distributions:
            msg = "shared histograms need at least one distribution"
            raise ValueError(msg)

        asked = Bins() if bins is None else bins
        largest = max(len(distribution._values) for distribution in distributions)
        count = asked._count or math.ceil(math.log2(largest)) + 1
        outside_share = asked._outside_share

        if outside_share is None:
            outside_share = _OUTSIDE_SHARE

        ordered = [sorted(distribution._values) for distribution in distributions]
        whole = all(distribution.whole_numbers for distribution in distributions)
        edges, chosen = cls._shared_edges(
            ordered, count, asked._scale, outside_share, whole=whole
        )
        axis = Axis(label, scale=chosen, unit=unit)

        return [
            Histogram._from_distribution(distribution, edges, axis, count_label)
            for distribution in distributions
        ]

    @classmethod
    def _shared_edges(
        cls,
        ordered: Sequence[Sequence[float]],
        count: int,
        scale: Optional[Scale],
        outside_share: float,
        *,
        whole: bool,
    ) -> Tuple[List[float], Scale]:
        """Chooses the edges and the scale shared histograms are counted over.

        Args:
            ordered (Sequence[Sequence[float]]): The values of every
                distribution, sorted, at least one each.
            count (int): The number of bins to aim for.
            scale (Optional[Scale]): The declared scale, or None to choose one.
            outside_share (float): The share of each distribution's values the
                axis may leave out on each side.
            whole (bool): Whether every value is an integer.

        Returns:
            Tuple[List[float], Scale]: The edges, from the lowest to the
                highest, and the scale they are drawn on.
        """
        if whole and all(
            abs(value) < _LARGEST_WHOLE_NUMBER for values in ordered for value in values
        ):
            low = min(values[0] for values in ordered)
            high = max(cls._high_value(values, outside_share) for values in ordered)
            logarithmic = cls._logarithmic_whole_number_edges(low, high)

            if high - low + 1 <= _WHOLE_NUMBERS_PER_BIN * count:
                if scale is Scale.Logarithmic and logarithmic is not None:
                    return logarithmic, Scale.Logarithmic

                return cls._whole_number_edges(low, high), Scale.Linear

            linear = cls._wide_whole_number_edges(low, high, count)
        else:
            low = min(cls._low_value(values, outside_share) for values in ordered)
            high = max(cls._high_value(values, outside_share) for values in ordered)
            linear = cls._linear_edges(low, high, count)
            logarithmic = cls._logarithmic_edges(ordered, count, outside_share)

        if scale is Scale.Linear or logarithmic is None:
            return linear, Scale.Linear

        if scale is Scale.Logarithmic:
            return logarithmic, Scale.Logarithmic

        linear_bars, linear_share = cls._crowding(ordered, linear)

        if linear_bars >= _FEWEST_VISIBLE_BARS and linear_share <= _MOST_IN_ONE_BAR:
            return linear, Scale.Linear

        logarithmic_bars, logarithmic_share = cls._crowding(ordered, logarithmic)

        if (logarithmic_share, -logarithmic_bars) < (linear_share, -linear_bars):
            return logarithmic, Scale.Logarithmic

        return linear, Scale.Linear

    @staticmethod
    def _low_value(ordered: Sequence[float], outside_share: float) -> float:
        """Finds the value the axis starts at for one distribution.

        Args:
            ordered (Sequence[float]): The values, sorted, at least one.
            outside_share (float): The share of values that may lie below it.

        Returns:
            float: The value at the position of the outside share.
        """
        return ordered[math.floor(outside_share * (len(ordered) - 1))]

    @staticmethod
    def _high_value(ordered: Sequence[float], outside_share: float) -> float:
        """Finds the value the axis ends at for one distribution.

        Args:
            ordered (Sequence[float]): The values, sorted, at least one.
            outside_share (float): The share of values that may lie above it.

        Returns:
            float: The value at the position of one minus the outside share.
        """
        return ordered[math.ceil((1 - outside_share) * (len(ordered) - 1))]

    @staticmethod
    def _whole_number_edges(low: float, high: float) -> List[float]:
        """Chooses one bin per whole number.

        Args:
            low (float): The smallest whole number.
            high (float): The largest whole number.

        Returns:
            List[float]: The edges halfway between the whole numbers.
        """
        return [number - 0.5 for number in range(int(low), int(high) + 2)]

    @staticmethod
    def _wide_whole_number_edges(low: float, high: float, count: int) -> List[float]:
        """Chooses bins of a common rounded whole width of at least two.

        If no number is negative, zero gets a bin of its own.

        Args:
            low (float): The smallest whole number.
            high (float): The largest whole number on the axis.
            count (int): The number of bins to aim for.

        Returns:
            List[float]: The edges halfway between whole numbers.
        """
        if low < 0:
            width = max(2, int(_rounded_width((high - low + 1) / count)))
            first = math.floor(low / width) * width - 0.5
        else:
            start = max(low, 1)
            width = max(2, int(_rounded_width((high - start + 1) / count)))
            first = math.floor((start - 1) / width) * width + 0.5

        edges = [first]

        while edges[-1] < high + 0.5:
            edges.append(edges[-1] + width)

        if low == 0:
            return [-0.5, *edges]

        return edges

    @staticmethod
    def _logarithmic_whole_number_edges(
        low: float, high: float
    ) -> Optional[List[float]]:
        """Chooses whole number bins whose edges grow by a factor of three.

        Args:
            low (float): The smallest whole number.
            high (float): The largest whole number on the axis.

        Returns:
            Optional[List[float]]: The edges, halfway between whole numbers, or
                None if a number is negative or no bin can be made.
        """
        if low < 0:
            return None

        start = max(low, 1) - 0.5
        first = 0.5

        while first * _WHOLE_NUMBER_RATIO <= start:
            first *= _WHOLE_NUMBER_RATIO

        edges = [first]

        while edges[-1] < high + 0.5:
            edges.append(edges[-1] * _WHOLE_NUMBER_RATIO)

        return edges if len(edges) > 1 else None

    @staticmethod
    def _linear_edges(low: float, high: float, count: int) -> List[float]:
        """Chooses edges of one rounded width over a range.

        Args:
            low (float): The value the axis starts at.
            high (float): The value the axis ends at.
            count (int): The number of bins to aim for.

        Returns:
            List[float]: The edges, from the lowest to the highest, or the two
                edges of one bin around the value if low equals high.
        """
        if low == high:
            span = abs(low) / 10
            width = _rounded_width(span) if span > 0 else Fraction(1)

            return [float(Fraction(low) - width / 2), float(Fraction(low) + width / 2)]

        width = _rounded_width((high - low) / count)
        start = Fraction(low) // width * width
        edges = [float(start)]

        while edges[-1] <= high:
            edges.append(float(start + len(edges) * width))

        return edges

    @classmethod
    def _logarithmic_edges(
        cls, ordered: Sequence[Sequence[float]], count: int, outside_share: float
    ) -> Optional[List[float]]:
        """Chooses logarithmic edges between round outer edges over positive values.

        The outer edges are 1, 2 or 5 times a power of ten: the largest such
        number at or below the lowest positive value on the axis, and the
        smallest at or above the highest value on the axis. Between them every
        bin spans the same ratio. The values on the axis get about the bin
        count of bins, or, if they span less than one decade, every decade gets
        about the bin count of bins.

        Args:
            ordered (Sequence[Sequence[float]]): The values of every
                distribution, sorted.
            count (int): The number of bins to aim for.
            outside_share (float): The share of each distribution's values
                the axis may leave out on each side.

        Returns:
            Optional[List[float]]: The edges, or None if there are fewer than
                two different positive values or the axis would cover a single
                value.
        """
        positives = [[value for value in values if value > 0] for values in ordered]
        present = [values for values in positives if values]

        if not present or min(values[0] for values in present) == max(
            values[-1] for values in present
        ):
            return None

        low = min(cls._low_value(values, outside_share) for values in present)
        high = max(cls._high_value(values, outside_share) for values in ordered)

        if high <= low:
            return None

        first = max(number for number in cls._round_numbers(low) if number <= low)
        last = min(number for number in cls._round_numbers(high) if number >= high)
        start = math.log10(float(first))
        decades = math.log10(float(last)) - start
        bin_count = max(1, round(count * decades / max(math.log10(high / low), 1)))
        inner = [
            10 ** (start + step * decades / bin_count) for step in range(1, bin_count)
        ]

        return [float(first), *inner, float(last)]

    @staticmethod
    def _round_numbers(value: float) -> List[Fraction]:
        """Lists the numbers 1, 2 and 5 times a power of ten around a value.

        Args:
            value (float): A positive value.

        Returns:
            List[Fraction]: The round numbers from a tenth of the power of ten
                of the value up to fifty times that power, as exact fractions.
        """
        exponent = math.floor(math.log10(value))

        return [
            step * Fraction(10) ** power
            for power in range(exponent - 1, exponent + 2)
            for step in _ROUND_STEPS
        ]

    @staticmethod
    def _crowding(
        ordered: Sequence[Sequence[float]], edges: Sequence[float]
    ) -> Tuple[int, float]:
        """Measures how crowded the distributions look on a set of edges.

        The bars of a distribution are its bins and, on each side, a bar for
        the values outside the edges if there are any. A bar is visible if its
        count is at least 2 percent of the count of the tallest bar of the
        distribution.

        Args:
            ordered (Sequence[Sequence[float]]): The values of every
                distribution, sorted, at least one each.
            edges (Sequence[float]): The edges.

        Returns:
            Tuple[int, float]: The fewest visible bars of a distribution, and
                the largest share of a distribution's values in one bar.
        """
        fewest = sys.maxsize
        most = 0.0

        for values in ordered:
            counts, below, above = Histogram._counted(values, edges)
            bars = [count for count in (below, *counts, above) if count > 0]
            tallest = max(bars)
            visible = sum(1 for count in bars if count >= _VISIBLE_SHARE * tallest)
            fewest = min(fewest, visible)
            most = max(most, tallest / len(values))

        return fewest, most

    def _quantile(self, fraction: float) -> float:
        return self._interpolated(sorted(self._values), fraction)

    @staticmethod
    def _interpolated(ordered: Sequence[float], fraction: float) -> float:
        """Interpolates the value a fraction of sorted values lie below.

        Args:
            ordered (Sequence[float]): The values, sorted, at least one.
            fraction (float): The fraction, between 0 and 1.

        Returns:
            float: The interpolated quantile.
        """
        position = fraction * (len(ordered) - 1)
        lower = math.floor(position)
        upper = math.ceil(position)

        if ordered[lower] == ordered[upper]:
            return ordered[lower]

        weight = position - lower
        return ordered[lower] * (1 - weight) + ordered[upper] * weight

    def __eq__(self, other: object) -> bool:
        """Compares the Distribution with another one by its values.

        Args:
            other (object): The object to compare against.

        Returns:
            bool: True if both have the same values in the same order, otherwise
                False.
        """
        if not isinstance(other, Distribution):
            return NotImplemented

        return self._values == other._values

    def __repr__(self) -> str:
        """Returns the string representation of the Distribution.

        Returns:
            str: The number of values of the Distribution.
        """
        return f"Distribution({len(self._values)} values)"


class Histogram:
    """Counts of numeric values in bins over fixed edges, without the values.

    Every bin counts the values from its lower edge up to, but excluding, its
    upper edge; the last bin includes its upper edge. Values below the first
    edge and above the last edge are counted separately. The statistics describe
    every value, including those outside the edges. A histogram with counts but
    without statistics withholds them.
    """

    _edges: List[float]
    _counts: List[int]
    _below_count: int
    _above_count: int
    _statistics: Optional[Statistics]
    _axis: Axis
    _whole_numbers: bool
    _count_label: Optional[str]

    def __init__(
        self,
        edges: Iterable[float],
        counts: Iterable[int],
        *,
        axis: Axis,
        below_count: int = 0,
        above_count: int = 0,
        statistics: Optional[Statistics] = None,
        whole_numbers: bool = False,
        count_label: Optional[str] = None,
    ) -> None:
        """Initializes a histogram from its edges and counts.

        Args:
            edges (Iterable[float]): The bin edges, at least two, finite and
                increasing; above zero on a logarithmic axis.
            counts (Iterable[int]): One count per bin, so one fewer than the
                edges.
            axis (Axis): The value axis, which says what the values measure.
            below_count (int): The number of values below the first edge.
                Defaults to 0.
            above_count (int): The number of values above the last edge.
                Defaults to 0.
            statistics (Optional[Statistics]): The statistics of every value
                counted, or None when there is no value or they are withheld.
                Defaults to None.
            whole_numbers (bool): Whether every counted value is an integer.
                Defaults to False.
            count_label (Optional[str]): The plural noun for one counted value
                on the share axis and in the legend, such as "intervals", or
                None for "values". Defaults to None.

        Raises:
            ValueError: If the counts are not one per bin, a count is negative,
                or the axis is logarithmic and the first edge is not above
                zero.
        """
        self._edges = self._checked_edges(edges)
        self._counts = list(counts)
        self._below_count = below_count
        self._above_count = above_count
        self._statistics = statistics
        self._axis = axis
        self._whole_numbers = whole_numbers
        self._count_label = count_label

        if len(self._counts) != len(self._edges) - 1:
            msg = "a histogram needs one count per bin"
            raise ValueError(msg)

        if any(count < 0 for count in (*self._counts, below_count, above_count)):
            msg = "every count of a histogram must be zero or more"
            raise ValueError(msg)

        if axis.scale is Scale.Logarithmic and self._edges[0] <= 0:
            msg = "the edges of a logarithmic histogram must be above zero"
            raise ValueError(msg)

    @classmethod
    def from_values(
        cls,
        values: Iterable[float],
        edges: Iterable[float],
        *,
        axis: Axis,
        count_label: Optional[str] = None,
    ) -> Histogram:
        """Counts values into bins over given edges.

        Args:
            values (Iterable[float]): The values to count, all finite.
            edges (Iterable[float]): The bin edges, at least two, finite and
                increasing; above zero on a logarithmic axis.
            axis (Axis): The value axis, which says what the values measure.
            count_label (Optional[str]): The plural noun for one value, or None
                for "values". Defaults to None.

        Returns:
            Histogram: The counts per bin, the counts outside the edges, and the
                statistics of the values, or no statistics if there are no
                values.
        """
        materialized = list(values)

        if not materialized:
            bounds = cls._checked_edges(edges)

            return cls(
                bounds, [0] * (len(bounds) - 1), axis=axis, count_label=count_label
            )

        return cls._from_distribution(
            Distribution(materialized), edges, axis, count_label
        )

    @classmethod
    def _from_distribution(
        cls,
        distribution: Distribution,
        edges: Iterable[float],
        axis: Axis,
        count_label: Optional[str],
    ) -> Histogram:
        """Counts the values of a distribution into bins over given edges.

        Args:
            distribution (Distribution): The values to count, with their
                statistics.
            edges (Iterable[float]): The bin edges, at least two, finite and
                increasing.
            axis (Axis): The value axis.
            count_label (Optional[str]): The plural noun for one value, or None
                for "values".

        Returns:
            Histogram: The counts per bin, the counts outside the edges, and the
                statistics of the distribution.
        """
        bounds = cls._checked_edges(edges)
        counts, below_count, above_count = cls._counted(
            sorted(distribution._values), bounds
        )

        return cls(
            bounds,
            counts,
            axis=axis,
            below_count=below_count,
            above_count=above_count,
            statistics=distribution.statistics,
            whole_numbers=distribution.whole_numbers,
            count_label=count_label,
        )

    @staticmethod
    def _counted(
        ordered: Sequence[float], edges: Sequence[float]
    ) -> Tuple[List[int], int, int]:
        """Counts sorted values into bins over edges.

        Args:
            ordered (Sequence[float]): The values, sorted.
            edges (Sequence[float]): The bin edges, at least two, increasing.

        Returns:
            Tuple[List[int], int, int]: The count per bin, the count below the
                first edge and the count above the last.
        """
        positions = [bisect_left(ordered, edge) for edge in edges[:-1]]
        positions.append(bisect_right(ordered, edges[-1]))
        counts = [upper - lower for lower, upper in pairwise(positions)]

        return counts, positions[0], len(ordered) - positions[-1]

    @staticmethod
    def _checked_edges(edges: Iterable[float]) -> List[float]:
        """Checks bin edges and returns them as floats.

        Args:
            edges (Iterable[float]): The bin edges.

        Returns:
            List[float]: The edges, from the lowest to the highest.

        Raises:
            ValueError: If there are fewer than two edges, an edge is not finite,
                or an edge is not above the one before.
        """
        bounds = [float(edge) for edge in edges]

        if len(bounds) < 2:
            msg = "a histogram needs at least two edges"
            raise ValueError(msg)

        if not all(math.isfinite(edge) for edge in bounds):
            msg = "every edge of a histogram must be finite"
            raise ValueError(msg)

        if any(lower >= upper for lower, upper in pairwise(bounds)):
            msg = "the edges of a histogram must be increasing"
            raise ValueError(msg)

        return bounds

    @property
    def edges(self) -> List[float]:
        """The bin edges of the Histogram.

        Returns:
            List[float]: The edges, from the lowest to the highest.
        """
        return list(self._edges)

    @property
    def counts(self) -> List[int]:
        """The counts per bin of the Histogram.

        Returns:
            List[int]: One count per bin, from the lowest bin to the highest.
        """
        return list(self._counts)

    @property
    def below_count(self) -> int:
        """The number of values below the first edge.

        Returns:
            int: The count below the edges.
        """
        return self._below_count

    @property
    def above_count(self) -> int:
        """The number of values above the last edge.

        Returns:
            int: The count above the edges.
        """
        return self._above_count

    @property
    def statistics(self) -> Optional[Statistics]:
        """The statistics of every counted value, including those outside the edges.

        Returns:
            Optional[Statistics]: The statistics, or None if there are no values
                or the statistics are withheld.
        """
        return self._statistics

    @property
    def axis(self) -> Axis:
        """The value axis of the Histogram.

        Returns:
            Axis: The axis, with what the values measure and how it is spaced.
        """
        return self._axis

    @property
    def whole_numbers(self) -> bool:
        """Whether every counted value is an integer.

        Returns:
            bool: True if every counted value is an integer, otherwise False.
        """
        return self._whole_numbers

    @property
    def count_label(self) -> Optional[str]:
        """The plural noun for one counted value.

        Returns:
            Optional[str]: The noun of the share axis and the legend, or None.
        """
        return self._count_label

    @property
    def count(self) -> int:
        """The number of counted values, including those outside the edges.

        Returns:
            int: The number of values.
        """
        return sum(self._counts) + self._below_count + self._above_count

    @property
    def bins(self) -> List[Bin]:
        """The bins of the Histogram.

        Returns:
            List[Bin]: One bin per count, from the lowest edge to the highest.
        """
        return [
            Bin(lower, upper, count)
            for (lower, upper), count in zip(
                pairwise(self._edges), self._counts, strict=True
            )
        ]

    def to_polars(self) -> pl.DataFrame:
        """Converts the bins to a Polars DataFrame.

        Returns:
            pl.DataFrame: One row per bin with its lower edge, upper edge and
                count.
        """
        return pl.DataFrame(
            {
                "lower": self._edges[:-1],
                "upper": self._edges[1:],
                "count": self._counts,
            }
        )

    def _to_document(self) -> HistogramDocument:
        return {
            "kind": "histogram",
            "edges": list(self._edges),
            "counts": list(self._counts),
            "below_count": self._below_count,
            "above_count": self._above_count,
            "statistics": None
            if self._statistics is None
            else self._statistics._to_document(),
            "axis": self._axis._to_document(),
            "whole_numbers": self._whole_numbers,
            "count_label": self._count_label,
        }

    @classmethod
    def _from_document(cls, document: JsonObject) -> Histogram:
        edges = [
            JsonObject._decoded_number(edge, f"{document.path}.edges")
            for edge in document.sequence("edges")
        ]
        counts = [
            JsonObject._decoded_integer(count, f"{document.path}.counts")
            for count in document.sequence("counts")
        ]
        statistics = document.optional_document("statistics")

        try:
            return cls(
                edges,
                counts,
                axis=Axis._from_document(document.document("axis")),
                below_count=document.integer("below_count"),
                above_count=document.integer("above_count"),
                statistics=None
                if statistics is None
                else Statistics._from_document(statistics),
                whole_numbers=document.boolean("whole_numbers"),
                count_label=document.optional_string("count_label"),
            )
        except ValueError as error:
            msg = f"{error} at {document.path}"
            raise ValueError(msg) from error

    def __eq__(self, other: object) -> bool:
        """Compares the Histogram with another one by its contents.

        Args:
            other (object): The object to compare against.

        Returns:
            bool: True if both have the same edges, counts, outside counts,
                statistics, axis, whole numbers flag and count label, otherwise
                False.
        """
        if not isinstance(other, Histogram):
            return NotImplemented

        return (
            self._edges == other._edges
            and self._counts == other._counts
            and self._below_count == other._below_count
            and self._above_count == other._above_count
            and self._statistics == other._statistics
            and self._axis == other._axis
            and self._whole_numbers == other._whole_numbers
            and self._count_label == other._count_label
        )

    def __repr__(self) -> str:
        """Returns the string representation of the Histogram.

        Returns:
            str: The number of bins and values of the Histogram.
        """
        return f"Histogram({len(self._counts)} bins, {self.count} values)"
