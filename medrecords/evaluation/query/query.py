"""A query of the MedRecord as an analytic."""

from __future__ import annotations

from typing import (
    TYPE_CHECKING,
    Any,
    Mapping,
    Optional,
    Sequence,
    Tuple,
    TypeAlias,
    TypeVar,
    overload,
)

from graphrecords import GroupedResult, QueryError, ResultView
from graphrecords.querying import IndexPayload
from typing_extensions import TypeVarTuple, Unpack

from medrecords.evaluation.analytic import Analytic
from medrecords.evaluation.query.grouped import GroupedValue

if TYPE_CHECKING:
    from graphrecords import Value
    from graphrecords.querying import (
        Bare,
        Definite,
        Expression,
        Grouped,
        Index,
        Indexed,
        IndexValue,
        Multiple,
        ReturnValue,
        Single,
        Unbound,
        Unit,
    )

    from medrecords.evaluation.analytic import Detail
    from medrecords.medrecord import MedRecord

ResultType = TypeVar("ResultType", covariant=True)

IndexPayloadType = TypeVar("IndexPayloadType", bound=IndexPayload)

PayloadType = TypeVar("PayloadType", bound=IndexPayload)

KeyIndexType = TypeVar("KeyIndexType", bound="Index[Value]")

Levels = TypeVarTuple("Levels")

#: A type alias for what a query gives, as the overloads of Query type it. The
#: query engine gives a result whose shape the expression knows only in its
#: types, so the type of the value read from it is not known to the type checker.
_Given: TypeAlias = Any


class Query(Analytic["MedRecord", ResultType]):
    """A query of the query engine, evaluated on the MedRecord.

    The value is what the query engine gives for the query: a value, which is
    None for a single value when there is none; the list of what a series
    holds; and for a grouped query, grouped any number of times, a grouped
    value that gives for every key what the query gives for it. The type of the
    value is the one the query engine gives, with the type of the keys of every
    level of a grouped query.

    A failure in what the query gives is raised, which makes it the failure of
    the step: of the query as a whole, of an element, or of the key of an
    element. To go on without failing elements or keys, the query says so with
    on_error or on_key_error. A query whose values are failures, such as the
    errors of an expression, is therefore not one a Query takes.
    """

    _expression: Expression[Unbound, Any, Any, Unpack[Tuple[Any, ...]]]

    @overload
    def __init__(
        self: Query[Sequence[IndexPayloadType]],
        expression: Expression[
            Unbound, Indexed[Index[IndexPayloadType], Unit], Multiple[Any]
        ],
    ) -> None: ...

    @overload
    def __init__(
        self: Query[Optional[IndexPayloadType]],
        expression: Expression[Unbound, Indexed[Index[IndexPayloadType], Unit], Single],
    ) -> None: ...

    @overload
    def __init__(
        self: Query[IndexPayloadType],
        expression: Expression[
            Unbound, Indexed[Index[IndexPayloadType], Unit], Definite
        ],
    ) -> None: ...

    @overload
    def __init__(
        self: Query[Sequence[Tuple[IndexPayloadType, PayloadType]]],
        expression: Expression[
            Unbound,
            Indexed[Index[IndexPayloadType], IndexValue[Index[PayloadType]]],
            Multiple[Any],
        ],
    ) -> None: ...

    @overload
    def __init__(
        self: Query[Optional[Tuple[IndexPayloadType, PayloadType]]],
        expression: Expression[
            Unbound,
            Indexed[Index[IndexPayloadType], IndexValue[Index[PayloadType]]],
            Single,
        ],
    ) -> None: ...

    @overload
    def __init__(
        self: Query[Tuple[IndexPayloadType, PayloadType]],
        expression: Expression[
            Unbound,
            Indexed[Index[IndexPayloadType], IndexValue[Index[PayloadType]]],
            Definite,
        ],
    ) -> None: ...

    @overload
    def __init__(
        self: Query[Sequence[Tuple[IndexPayloadType, PayloadType]]],
        expression: Expression[
            Unbound,
            Indexed[Index[IndexPayloadType], ReturnValue[PayloadType]],
            Multiple[Any],
        ],
    ) -> None: ...

    @overload
    def __init__(
        self: Query[Optional[Tuple[IndexPayloadType, PayloadType]]],
        expression: Expression[
            Unbound, Indexed[Index[IndexPayloadType], ReturnValue[PayloadType]], Single
        ],
    ) -> None: ...

    @overload
    def __init__(
        self: Query[Tuple[IndexPayloadType, PayloadType]],
        expression: Expression[
            Unbound,
            Indexed[Index[IndexPayloadType], ReturnValue[PayloadType]],
            Definite,
        ],
    ) -> None: ...

    @overload
    def __init__(
        self: Query[Sequence[PayloadType]],
        expression: Expression[
            Unbound, Bare[IndexValue[Index[PayloadType]]], Multiple[Any]
        ],
    ) -> None: ...

    @overload
    def __init__(
        self: Query[Optional[PayloadType]],
        expression: Expression[Unbound, Bare[IndexValue[Index[PayloadType]]], Single],
    ) -> None: ...

    @overload
    def __init__(
        self: Query[PayloadType],
        expression: Expression[Unbound, Bare[IndexValue[Index[PayloadType]]], Definite],
    ) -> None: ...

    @overload
    def __init__(
        self: Query[Sequence[PayloadType]],
        expression: Expression[Unbound, Bare[ReturnValue[PayloadType]], Multiple[Any]],
    ) -> None: ...

    @overload
    def __init__(
        self: Query[Optional[PayloadType]],
        expression: Expression[Unbound, Bare[ReturnValue[PayloadType]], Single],
    ) -> None: ...

    @overload
    def __init__(
        self: Query[PayloadType],
        expression: Expression[Unbound, Bare[ReturnValue[PayloadType]], Definite],
    ) -> None: ...

    @overload
    def __init__(
        self: Query[
            GroupedValue[Sequence[IndexPayloadType], KeyIndexType, Unpack[Levels]]
        ],
        expression: Expression[
            Unbound,
            Indexed[Index[IndexPayloadType], Unit],
            Multiple[Any],
            Grouped[Any, KeyIndexType],
            Unpack[Levels],
        ],
    ) -> None: ...

    @overload
    def __init__(
        self: Query[
            GroupedValue[Optional[IndexPayloadType], KeyIndexType, Unpack[Levels]]
        ],
        expression: Expression[
            Unbound,
            Indexed[Index[IndexPayloadType], Unit],
            Single,
            Grouped[Any, KeyIndexType],
            Unpack[Levels],
        ],
    ) -> None: ...

    @overload
    def __init__(
        self: Query[GroupedValue[IndexPayloadType, KeyIndexType, Unpack[Levels]]],
        expression: Expression[
            Unbound,
            Indexed[Index[IndexPayloadType], Unit],
            Definite,
            Grouped[Any, KeyIndexType],
            Unpack[Levels],
        ],
    ) -> None: ...

    @overload
    def __init__(
        self: Query[
            GroupedValue[
                Sequence[Tuple[IndexPayloadType, PayloadType]],
                KeyIndexType,
                Unpack[Levels],
            ]
        ],
        expression: Expression[
            Unbound,
            Indexed[Index[IndexPayloadType], IndexValue[Index[PayloadType]]],
            Multiple[Any],
            Grouped[Any, KeyIndexType],
            Unpack[Levels],
        ],
    ) -> None: ...

    @overload
    def __init__(
        self: Query[
            GroupedValue[
                Optional[Tuple[IndexPayloadType, PayloadType]],
                KeyIndexType,
                Unpack[Levels],
            ]
        ],
        expression: Expression[
            Unbound,
            Indexed[Index[IndexPayloadType], IndexValue[Index[PayloadType]]],
            Single,
            Grouped[Any, KeyIndexType],
            Unpack[Levels],
        ],
    ) -> None: ...

    @overload
    def __init__(
        self: Query[
            GroupedValue[
                Tuple[IndexPayloadType, PayloadType], KeyIndexType, Unpack[Levels]
            ]
        ],
        expression: Expression[
            Unbound,
            Indexed[Index[IndexPayloadType], IndexValue[Index[PayloadType]]],
            Definite,
            Grouped[Any, KeyIndexType],
            Unpack[Levels],
        ],
    ) -> None: ...

    @overload
    def __init__(
        self: Query[
            GroupedValue[
                Sequence[Tuple[IndexPayloadType, PayloadType]],
                KeyIndexType,
                Unpack[Levels],
            ]
        ],
        expression: Expression[
            Unbound,
            Indexed[Index[IndexPayloadType], ReturnValue[PayloadType]],
            Multiple[Any],
            Grouped[Any, KeyIndexType],
            Unpack[Levels],
        ],
    ) -> None: ...

    @overload
    def __init__(
        self: Query[
            GroupedValue[
                Optional[Tuple[IndexPayloadType, PayloadType]],
                KeyIndexType,
                Unpack[Levels],
            ]
        ],
        expression: Expression[
            Unbound,
            Indexed[Index[IndexPayloadType], ReturnValue[PayloadType]],
            Single,
            Grouped[Any, KeyIndexType],
            Unpack[Levels],
        ],
    ) -> None: ...

    @overload
    def __init__(
        self: Query[
            GroupedValue[
                Tuple[IndexPayloadType, PayloadType], KeyIndexType, Unpack[Levels]
            ]
        ],
        expression: Expression[
            Unbound,
            Indexed[Index[IndexPayloadType], ReturnValue[PayloadType]],
            Definite,
            Grouped[Any, KeyIndexType],
            Unpack[Levels],
        ],
    ) -> None: ...

    @overload
    def __init__(
        self: Query[GroupedValue[Sequence[PayloadType], KeyIndexType, Unpack[Levels]]],
        expression: Expression[
            Unbound,
            Bare[IndexValue[Index[PayloadType]]],
            Multiple[Any],
            Grouped[Any, KeyIndexType],
            Unpack[Levels],
        ],
    ) -> None: ...

    @overload
    def __init__(
        self: Query[GroupedValue[Optional[PayloadType], KeyIndexType, Unpack[Levels]]],
        expression: Expression[
            Unbound,
            Bare[IndexValue[Index[PayloadType]]],
            Single,
            Grouped[Any, KeyIndexType],
            Unpack[Levels],
        ],
    ) -> None: ...

    @overload
    def __init__(
        self: Query[GroupedValue[PayloadType, KeyIndexType, Unpack[Levels]]],
        expression: Expression[
            Unbound,
            Bare[IndexValue[Index[PayloadType]]],
            Definite,
            Grouped[Any, KeyIndexType],
            Unpack[Levels],
        ],
    ) -> None: ...

    @overload
    def __init__(
        self: Query[GroupedValue[Sequence[PayloadType], KeyIndexType, Unpack[Levels]]],
        expression: Expression[
            Unbound,
            Bare[ReturnValue[PayloadType]],
            Multiple[Any],
            Grouped[Any, KeyIndexType],
            Unpack[Levels],
        ],
    ) -> None: ...

    @overload
    def __init__(
        self: Query[GroupedValue[Optional[PayloadType], KeyIndexType, Unpack[Levels]]],
        expression: Expression[
            Unbound,
            Bare[ReturnValue[PayloadType]],
            Single,
            Grouped[Any, KeyIndexType],
            Unpack[Levels],
        ],
    ) -> None: ...

    @overload
    def __init__(
        self: Query[GroupedValue[PayloadType, KeyIndexType, Unpack[Levels]]],
        expression: Expression[
            Unbound,
            Bare[ReturnValue[PayloadType]],
            Definite,
            Grouped[Any, KeyIndexType],
            Unpack[Levels],
        ],
    ) -> None: ...

    def __init__(
        self, expression: Expression[Unbound, Any, Any, Unpack[Tuple[Any, ...]]]
    ) -> None:
        """Initializes a query.

        Args:
            expression (Expression[Unbound, Any, Any, Unpack[Tuple[Any, ...]]]):
                The query as it is written for the query engine, bound to no
                MedRecord. Keys of a grouped query must be values.
        """
        self._expression = expression

    def compute(self, medrecord: MedRecord, /) -> ResultType:
        """Evaluates the query on the MedRecord.

        Args:
            medrecord (MedRecord): The MedRecord to query.

        Returns:
            ResultType: What the query gives.
        """
        return _given(medrecord.query(self._expression).evaluate())

    def parameters(self) -> Mapping[str, Detail]:
        """Records the query.

        Returns:
            Mapping[str, Detail]: The query, as the query engine explains it.
        """
        return {"query": self._expression.explain()}


def _given(result: object) -> _Given:
    if isinstance(result, GroupedResult):
        for _, failure in result.key_failures:
            raise failure

        return GroupedValue({key: _given(result[key]) for key in result})

    if isinstance(result, ResultView):
        return [_checked(item) for item in result]

    return _checked(result)


def _checked(item: object) -> object:
    if isinstance(item, QueryError):
        raise item

    if isinstance(item, tuple):
        for part in item:
            _checked(part)

    return item
