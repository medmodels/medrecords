"""The protocol of values by key."""

from __future__ import annotations

from typing import (
    ItemsView,
    Iterator,
    KeysView,
    Optional,
    Protocol,
    TypeVar,
    ValuesView,
    runtime_checkable,
)

KeyType = TypeVar("KeyType")

ItemType = TypeVar("ItemType", covariant=True)


@runtime_checkable
class ByKey(Protocol[KeyType, ItemType]):
    """Protocol for values by key that can be read like a mapping."""

    def __getitem__(self, key: KeyType, /) -> ItemType:
        """Gives the value of a key.

        Args:
            key (KeyType): The key.

        Returns:
            ItemType: The value of the key.
        """
        ...

    def get(self, key: KeyType, /) -> Optional[ItemType]:
        """Gives the value of a key, or None if the key has no value.

        Args:
            key (KeyType): The key.

        Returns:
            Optional[ItemType]: The value of the key, or None.
        """
        ...

    def __iter__(self) -> Iterator[KeyType]:
        """Iterates over the keys.

        Returns:
            Iterator[KeyType]: The keys, in their order.
        """
        ...

    def __len__(self) -> int:
        """Counts the keys.

        Returns:
            int: The number of keys.
        """
        ...

    def __contains__(self, key: object, /) -> bool:
        """Tells whether a key has a value.

        Args:
            key (object): The key.

        Returns:
            bool: True if the key has a value, otherwise False.
        """
        ...

    def keys(self) -> KeysView[KeyType]:
        """Gives the keys.

        Returns:
            KeysView[KeyType]: The keys, in their order.
        """
        ...

    def values(self) -> ValuesView[ItemType]:
        """Gives the values.

        Returns:
            ValuesView[ItemType]: The values, in the order of the keys.
        """
        ...

    def items(self) -> ItemsView[KeyType, ItemType]:
        """Gives the keys with their values.

        Returns:
            ItemsView[KeyType, ItemType]: Every key with its value, in the order
                of the keys.
        """
        ...
