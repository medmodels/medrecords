"""Analytics that read a value as the kind of value it is expected to be."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import (
    TYPE_CHECKING,
    Generic,
    List,
    Mapping,
    Sequence,
    Type,
    TypeGuard,
    TypeVar,
)

from medrecords.evaluation.analytic import Analytic

if TYPE_CHECKING:
    from graphrecords import Value

    from medrecords.evaluation.analytic import Detail

KindType = TypeVar("KindType", str, int, float, bool, datetime, timedelta)


def _is_kind(value: Value, kind: Type[KindType]) -> TypeGuard[KindType]:
    if isinstance(value, bool):
        return kind is bool

    if kind is float and isinstance(value, int):
        return True

    return isinstance(value, kind)


class Expect(Analytic["Value", KindType], Generic[KindType]):
    """Reads a value as the kind it is expected to be, or fails.

    An integer is a float as well, and is given unchanged. A boolean is neither
    an integer nor a float. None is of no kind, so a single value of a query
    that has none fails.
    """

    _kind: Type[KindType]

    def __init__(self, kind: Type[KindType]) -> None:
        """Initializes the reading of a value.

        Args:
            kind (Type[KindType]): The kind the value must be: str, int, float,
                bool, datetime or timedelta.
        """
        self._kind = kind

    def compute(self, value: Value, /) -> KindType:
        """Reads the value.

        Args:
            value (Value): The value.

        Returns:
            KindType: The value, as its kind.

        Raises:
            TypeError: If the value is not of the kind.
        """
        if not _is_kind(value, self._kind):
            msg = f"expected {self._kind.__name__}, got {value!r}"
            raise TypeError(msg)

        return value

    def parameters(self) -> Mapping[str, Detail]:
        """Records the kind.

        Returns:
            Mapping[str, Detail]: The name of the kind.
        """
        return {"kind": self._kind.__name__}


class ExpectSequence(
    Analytic[Sequence["Value"], Sequence[KindType]], Generic[KindType]
):
    """Reads every value of a sequence as the kind they are expected to be.

    Every value is read as Expect reads one, and the sequence fails at the first
    value that is not of the kind.
    """

    _kind: Type[KindType]

    def __init__(self, kind: Type[KindType]) -> None:
        """Initializes the reading of a sequence of values.

        Args:
            kind (Type[KindType]): The kind every value must be: str, int,
                float, bool, datetime or timedelta.
        """
        self._kind = kind

    def compute(self, values: Sequence[Value], /) -> Sequence[KindType]:
        """Reads the values.

        Args:
            values (Sequence[Value]): The values.

        Returns:
            Sequence[KindType]: The values in their order, as their kind.

        Raises:
            TypeError: If a value is not of the kind.
        """
        read: List[KindType] = []

        for index, value in enumerate(values):
            if not _is_kind(value, self._kind):
                msg = f"expected {self._kind.__name__} at index {index}, got {value!r}"
                raise TypeError(msg)

            read.append(value)

        return read

    def parameters(self) -> Mapping[str, Detail]:
        """Records the kind.

        Returns:
            Mapping[str, Detail]: The name of the kind.
        """
        return {"kind": self._kind.__name__}
