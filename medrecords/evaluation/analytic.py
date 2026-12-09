"""Analytic base class and the kinds of value a report holds."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import (
    TYPE_CHECKING,
    Any,
    Callable,
    Generic,
    Mapping,
    Optional,
    Sequence,
    TypeAlias,
    TypeVar,
    Union,
)

from medrecords.evaluation.by_key import ByKey
from medrecords.evaluation.entry import Failure
from medrecords.evaluation.values.chart import Counts, Curve, Intervals, Matrix, Scatter
from medrecords.evaluation.values.distribution import Histogram
from medrecords.evaluation.values.measurement import Assessment, Measurement
from medrecords.evaluation.values.plot import Plot
from medrecords.evaluation.values.table import Table
from medrecords.evaluation.values.text import Text

if TYPE_CHECKING:
    from graphrecords import Value


#: A type alias for the value kinds a report can hold.
ReportValue: TypeAlias = Union[
    "Value",
    Table,
    Text,
    Plot,
    Measurement,
    Assessment,
    Histogram,
    Counts,
    Scatter,
    Curve,
    Intervals,
    Matrix,
    Failure,
]

#: A type alias for what a result can report: one report value, or one per key.
Shown: TypeAlias = Union[ReportValue, ByKey[Any, ReportValue]]

#: A type alias for a value read back from a report: a report value, or the
#: values by key, one level per level of keys.
RecordedValue: TypeAlias = Union[ReportValue, ByKey["Value", "RecordedValue"]]

#: A type alias for one parameter: a value or a sequence of values.
Detail: TypeAlias = Union["Value", Sequence["Value"]]

InputType = TypeVar("InputType", contravariant=True)

ResultType = TypeVar("ResultType", covariant=True)


class Analytic(ABC, Generic[InputType, ResultType]):
    """One computation from one value to one value.

    The values can be of any type. To be reported, the computed value has to be
    a report value, or report values by key.
    """

    @abstractmethod
    def compute(self, value: InputType, /) -> ResultType:
        """Computes the value of the analytic.

        An exception raised here is the failure of the step that computes the
        analytic.

        Args:
            value (InputType): The value the analytic is computed on.

        Returns:
            ResultType: The computed value.
        """

    @property
    def name(self) -> str:
        """The name the analytic is recorded under in a report.

        Returns:
            str: The module and qualified name of the class of the analytic.
        """
        kind = type(self)

        return f"{kind.__module__}.{kind.__qualname__}"

    def parameters(self) -> Mapping[str, Detail]:
        """Records what the analytic was configured with.

        Returns:
            Mapping[str, Detail]: The parameters by name; empty unless overridden.
        """
        return {}


class Function(Analytic[InputType, ResultType]):
    """A plain function as an analytic."""

    _function: Callable[[InputType], ResultType]
    _name: Optional[str]

    def __init__(
        self, function: Callable[[InputType], ResultType], name: Optional[str] = None
    ) -> None:
        """Initializes an analytic from a function.

        Args:
            function (Callable[[InputType], ResultType]): The function that
                computes the value.
            name (Optional[str]): The name the analytic is recorded under in
                a report, or None to record it under the module and qualified
                name of the function. Defaults to None.
        """
        self._function = function
        self._name = name

    @property
    def name(self) -> str:
        """The name the analytic is recorded under in a report.

        Returns:
            str: The name the function was given, or else the module and
                qualified name of the function, or for a callable that has
                none, those of this class.
        """
        if self._name is not None:
            return self._name

        module = getattr(self._function, "__module__", None)
        qualified_name = getattr(self._function, "__qualname__", None)

        if module is None or qualified_name is None:
            return super().name

        return f"{module}.{qualified_name}"

    def compute(self, value: InputType, /) -> ResultType:
        """Calls the function.

        Args:
            value (InputType): The value the function is called with.

        Returns:
            ResultType: What the function returned.
        """
        return self._function(value)
