"""Texts of paragraphs, which can refer to the members of an outline."""

from __future__ import annotations

from typing import TYPE_CHECKING, Iterable, List, Sequence, TypeAlias, Union

from medrecords.evaluation.values._json import JsonObject
from medrecords.evaluation.values.reference import Reference

if TYPE_CHECKING:
    from medrecords.evaluation.values._json import (
        Json,
        ParagraphDocument,
        TextDocument,
    )

#: A type alias for a paragraph: a string, or strings and references, in the
#: order they are read.
Paragraph: TypeAlias = Union[str, Sequence[Union[str, Reference]]]


def _copy_paragraph(paragraph: Paragraph) -> Paragraph:
    if isinstance(paragraph, str):
        return paragraph

    return list(paragraph)


def _encode_paragraph(paragraph: Paragraph) -> ParagraphDocument:
    if isinstance(paragraph, str):
        return paragraph

    return [
        piece if isinstance(piece, str) else piece._to_document() for piece in paragraph
    ]


def _decoded_paragraph(content: Json, path: str) -> Paragraph:
    if isinstance(content, str):
        return content

    if not isinstance(content, list):
        msg = f"expected a string or an array at {path}"
        raise ValueError(msg)

    pieces: List[Union[str, Reference]] = []

    for index, piece in enumerate(content):
        if isinstance(piece, str):
            pieces.append(piece)
            continue

        document = JsonObject(piece, f"{path}[{index}]")

        if document.string("kind") != "path":
            msg = f"expected a string or a reference at {document.path}"
            raise ValueError(msg)

        pieces.append(Reference._from_document(document))

    return pieces


class Text:
    """A report value made of paragraphs.

    A paragraph is a string, or strings and references to members of the
    outline, which every output prints in their place in the paragraph.
    """

    _paragraphs: List[Paragraph]

    def __init__(self, paragraphs: Iterable[Paragraph]) -> None:
        """Initializes a text from its paragraphs.

        Args:
            paragraphs (Iterable[Paragraph]): The paragraphs, in order.
        """
        self._paragraphs = [_copy_paragraph(paragraph) for paragraph in paragraphs]

    @property
    def paragraphs(self) -> List[Paragraph]:
        """The paragraphs of the Text.

        Returns:
            List[Paragraph]: Every paragraph, in order.
        """
        return [_copy_paragraph(paragraph) for paragraph in self._paragraphs]

    def _to_document(self) -> TextDocument:
        return {
            "kind": "text",
            "paragraphs": [
                _encode_paragraph(paragraph) for paragraph in self._paragraphs
            ],
        }

    @classmethod
    def _from_document(cls, document: JsonObject) -> Text:
        return cls(
            _decoded_paragraph(paragraph, f"{document.path}.paragraphs[{index}]")
            for index, paragraph in enumerate(document.sequence("paragraphs"))
        )

    def __eq__(self, other: object) -> bool:
        """Compares the Text with another one by its paragraphs.

        Args:
            other (object): The object to compare against.

        Returns:
            bool: True if both have the same paragraphs, otherwise False.
        """
        if not isinstance(other, Text):
            return NotImplemented

        return self._paragraphs == other._paragraphs

    def __repr__(self) -> str:
        """Returns the string representation of the Text.

        Returns:
            str: The number of paragraphs of the Text.
        """
        return f"Text({len(self._paragraphs)} paragraphs)"
