"""References to the members of an outline."""

from __future__ import annotations

from typing import TYPE_CHECKING, Optional, Tuple, TypeAlias

from medrecords.evaluation.values._json import JsonObject, encode_value

if TYPE_CHECKING:
    from graphrecords import Value

    from medrecords.evaluation.values._json import PathDocument


#: A type alias for the names leading from the report root to an entry.
EntryPath: TypeAlias = Tuple["Value", ...]


class Reference:
    """Where a member of an outline stands in the report, as a value.

    In a text or a table cell it refers to that member: a typeset report prints
    the words of the reference, or names the member and prints its page, and
    another output makes a link.
    """

    _path: EntryPath
    _text: Optional[str]

    def __init__(self, path: EntryPath, text: Optional[str] = None) -> None:
        """Initializes a reference.

        Args:
            path (EntryPath): The names from the report root to the member.
            text (Optional[str]): The words an output prints for the reference,
                or None to let every output name the member. Defaults to None.
        """
        self._path = path
        self._text = text

    @property
    def path(self) -> EntryPath:
        """The names leading from the report root to the member.

        Returns:
            EntryPath: The path.
        """
        return self._path

    @property
    def text(self) -> Optional[str]:
        """The words an output prints for the reference.

        Returns:
            Optional[str]: The words, or None to let every output name the
                member.
        """
        return self._text

    def at(self, key: Value, text: Optional[str] = None) -> Reference:
        """Refers to the section of one key of a section by key.

        Args:
            key (Value): The key of the section.
            text (Optional[str]): The words an output prints for the reference,
                or None to let every output name the section. Defaults to None.

        Returns:
            Reference: The reference to that section.
        """
        return Reference((*self._path, key), text)

    def _to_document(self) -> PathDocument:
        return {
            "kind": "path",
            "names": [encode_value(name) for name in self._path],
            "text": self._text,
        }

    @classmethod
    def _from_document(cls, document: JsonObject) -> Reference:
        return cls(
            tuple(
                JsonObject._decoded_value(name, f"{document.path}.names[{index}]")
                for index, name in enumerate(document.sequence("names"))
            ),
            document.optional_string("text"),
        )

    def __eq__(self, other: object) -> bool:
        """Compares the Reference with another one by its path and words.

        Args:
            other (object): The object to compare against.

        Returns:
            bool: True if both have the same path and words, otherwise False.
        """
        if not isinstance(other, Reference):
            return NotImplemented

        return self._path == other._path and self._text == other._text

    def __repr__(self) -> str:
        """Returns the string representation of the Reference.

        Returns:
            str: The path of the Reference, and its words when it has them.
        """
        if self._text is None:
            return f"Reference({self._path!r})"

        return f"Reference({self._path!r}, {self._text!r})"
