"""Analytics for any input: counts by value, ranked."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Mapping, Optional

from medrecords.evaluation.analytic import Analytic
from medrecords.evaluation.by_key import ByKey
from medrecords.evaluation.values.chart import Counts

if TYPE_CHECKING:
    from medrecords.evaluation.analytic import Detail


class RankedCounts(Analytic[ByKey[Any, int], Counts]):
    """Lists how often every value occurs, most frequent first.

    Values that occur equally often are ordered by their text, so a limit always
    lists the same values. The total is the sum of every count, so the values a
    limit leaves out are the remainder.
    """

    _value_label: str
    _count_label: Optional[str]
    _limit: Optional[int]

    def __init__(
        self,
        value_label: str,
        *,
        count_label: Optional[str] = None,
        limit: Optional[int] = None,
    ) -> None:
        """Initializes ranked counts.

        Args:
            value_label (str): What the counted values are, as the caption of
                the category axis, such as "diagnosis".
            count_label (Optional[str]): The plural noun for the counted values
                on the share axis and in the legend, such as "patients", or
                None for "values". Defaults to None.
            limit (Optional[int]): The most values to list, or None for all of
                them. Defaults to None.

        Raises:
            ValueError: If the limit is smaller than one.
        """
        if limit is not None and limit < 1:
            msg = f"expected a limit of at least one, got {limit}"
            raise ValueError(msg)

        self._value_label = value_label
        self._count_label = count_label
        self._limit = limit

    def compute(self, counts: ByKey[Any, int], /) -> Counts:
        """Ranks the counts.

        Args:
            counts (ByKey[Any, int]): How often every value occurs, by the
                value.

        Returns:
            Counts: How often every listed value occurs, most frequent first,
                with the sum of every count as the total.
        """
        ranked = sorted(counts.items(), key=lambda pair: (-pair[1], str(pair[0])))

        return Counts(
            dict(ranked[: self._limit]),
            sum(counts.values()),
            value_label=self._value_label,
            count_label=self._count_label,
            remainder_label=None if self._limit is None else "less frequent values",
        )

    def parameters(self) -> Mapping[str, Detail]:
        """Records the limit when it is set.

        Returns:
            Mapping[str, Detail]: The limit, or nothing when there is none.
        """
        if self._limit is None:
            return {}

        return {"limit": self._limit}
