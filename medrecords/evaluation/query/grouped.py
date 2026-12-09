"""The value of a grouped query."""

from __future__ import annotations

from typing import (
    TYPE_CHECKING,
    Any,
    Dict,
    Generic,
    ItemsView,
    Iterator,
    KeysView,
    Mapping,
    Optional,
    TypeAlias,
    TypeVar,
    Union,
    ValuesView,
    overload,
)

from typing_extensions import TypeVarTuple, Unpack

from medrecords.evaluation.by_key import ByKey

if TYPE_CHECKING:
    from graphrecords import Value
    from graphrecords.querying import Grouped, Index

LeafType = TypeVar("LeafType", covariant=True)

KeyIndexType = TypeVar("KeyIndexType", bound="Index[Value]", covariant=True)

InnerKeyIndexType = TypeVar("InnerKeyIndexType", bound="Index[Value]")

KeyType = TypeVar("KeyType", bound="Value")

DefaultType = TypeVar("DefaultType")

Levels = TypeVarTuple("Levels")

InnerLevels = TypeVarTuple("InnerLevels")

#: A type alias for what a grouped value holds for a key. Its type is known
#: only to the overloads, which read it off the levels of the grouped value.
_Held: TypeAlias = Any


class GroupedValue(Generic[LeafType, KeyIndexType, Unpack[Levels]]):
    """The value of a grouped query: what the query gives for every key.

    It is typed as the query engine types a grouped query, one level of keys at
    a time: indexing it with a key of its first level gives the grouped value of
    the next level, or at the last level what the query gives for the key. At
    every level it is a value by key, with the keys of that level, so it is read
    as a mapping is read and taken by every step that takes values by key.

    It compares equal to a grouped value or a mapping with the same keys and
    values.
    """

    _values: Dict[_Held, _Held]

    def __init__(self, values: Mapping[Value, _Held]) -> None:
        """Initializes a grouped value.

        Args:
            values (Mapping[Value, _Held]): What the query gives for every key
                of the first level, in the order of the keys: for a query
                grouped more than once, the grouped value of the next level.
        """
        self._values = dict(values)

    @overload
    def __getitem__(
        self: GroupedValue[LeafType, Index[KeyType]], key: KeyType, /
    ) -> LeafType: ...

    @overload
    def __getitem__(
        self: GroupedValue[
            LeafType,
            Index[KeyType],
            Grouped[Any, InnerKeyIndexType],
            Unpack[InnerLevels],
        ],
        key: KeyType,
        /,
    ) -> GroupedValue[LeafType, InnerKeyIndexType, Unpack[InnerLevels]]: ...

    def __getitem__(self, key: Value, /) -> _Held:
        """Gives the value of a key of the first level.

        Args:
            key (Value): The key.

        Returns:
            _Held: The grouped value of the next level, or at the last level
                what the query gives for the key.
        """
        return self._values[key]

    @overload
    def get(
        self: GroupedValue[LeafType, Index[KeyType]],
        key: KeyType,
        default: DefaultType,
        /,
    ) -> Union[LeafType, DefaultType]: ...

    @overload
    def get(
        self: GroupedValue[LeafType, Index[KeyType]], key: KeyType, /
    ) -> Optional[LeafType]: ...

    @overload
    def get(
        self: GroupedValue[
            LeafType,
            Index[KeyType],
            Grouped[Any, InnerKeyIndexType],
            Unpack[InnerLevels],
        ],
        key: KeyType,
        default: DefaultType,
        /,
    ) -> Union[
        GroupedValue[LeafType, InnerKeyIndexType, Unpack[InnerLevels]], DefaultType
    ]: ...

    @overload
    def get(
        self: GroupedValue[
            LeafType,
            Index[KeyType],
            Grouped[Any, InnerKeyIndexType],
            Unpack[InnerLevels],
        ],
        key: KeyType,
        /,
    ) -> Optional[GroupedValue[LeafType, InnerKeyIndexType, Unpack[InnerLevels]]]: ...

    def get(self, key: Value, default: _Held = None, /) -> _Held:
        """Gives the value of a key of the first level, or a default without one.

        Args:
            key (Value): The key.
            default (_Held): What to give if the key has no value. Defaults to
                None.

        Returns:
            _Held: The grouped value of the next level, or at the last level
                what the query gives for the key, or the default.
        """
        return self._values.get(key, default)

    def __iter__(
        self: GroupedValue[LeafType, Index[KeyType], Unpack[Levels]],
    ) -> Iterator[KeyType]:
        """Iterates over the keys of the first level.

        Returns:
            Iterator[KeyType]: The keys, in their order.
        """
        return iter(self._values)

    def __len__(self) -> int:
        """Counts the keys of the first level.

        Returns:
            int: The number of keys.
        """
        return len(self._values)

    def __contains__(self, key: object, /) -> bool:
        """Tells whether the query gives a value for a key of the first level.

        Args:
            key (object): The key.

        Returns:
            bool: True if the key has a value, otherwise False.
        """
        return key in self._values

    def keys(
        self: GroupedValue[LeafType, Index[KeyType], Unpack[Levels]],
    ) -> KeysView[KeyType]:
        """Gives the keys of the first level.

        Returns:
            KeysView[KeyType]: The keys, in their order.
        """
        return self._values.keys()

    @overload
    def values(
        self: GroupedValue[LeafType, Index[KeyType]],
    ) -> ValuesView[LeafType]: ...

    @overload
    def values(
        self: GroupedValue[
            LeafType,
            Index[KeyType],
            Grouped[Any, InnerKeyIndexType],
            Unpack[InnerLevels],
        ],
    ) -> ValuesView[GroupedValue[LeafType, InnerKeyIndexType, Unpack[InnerLevels]]]: ...

    def values(self) -> ValuesView[_Held]:
        """Gives the values of the keys of the first level.

        Returns:
            ValuesView[_Held]: The values, in the order of the keys.
        """
        return self._values.values()

    @overload
    def items(
        self: GroupedValue[LeafType, Index[KeyType]],
    ) -> ItemsView[KeyType, LeafType]: ...

    @overload
    def items(
        self: GroupedValue[
            LeafType,
            Index[KeyType],
            Grouped[Any, InnerKeyIndexType],
            Unpack[InnerLevels],
        ],
    ) -> ItemsView[
        KeyType, GroupedValue[LeafType, InnerKeyIndexType, Unpack[InnerLevels]]
    ]: ...

    def items(self) -> ItemsView[Value, _Held]:
        """Gives the keys of the first level with their values.

        Returns:
            ItemsView[Value, _Held]: Every key with its value, in the order of
                the keys.
        """
        return self._values.items()

    def __eq__(self, other: object) -> bool:
        """Compares the GroupedValue with other values by key.

        Args:
            other (object): The object to compare against.

        Returns:
            bool: True if both have the same keys with the same values,
                otherwise False.
        """
        if isinstance(other, GroupedValue):
            return self._values == other._values

        if isinstance(other, ByKey):
            return self._values == dict(other.items())

        return NotImplemented

    def __repr__(self) -> str:
        """Returns the string representation of the GroupedValue.

        Returns:
            str: The values by key.
        """
        return f"GroupedValue({self._values!r})"
