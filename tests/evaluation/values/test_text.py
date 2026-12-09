import re
import unittest

import pytest

from medrecords.evaluation.values._json import JsonObject
from medrecords.evaluation.values.reference import Reference
from medrecords.evaluation.values.text import Text


class TestText(unittest.TestCase):
    def test_init(self) -> None:
        assert Text(["Lorem ipsum.", "Dolor sit."]).paragraphs == [
            "Lorem ipsum.",
            "Dolor sit.",
        ]
        assert Text([("Lorem ", Reference(("sit",)), ".")]).paragraphs == [
            ["Lorem ", Reference(("sit",)), "."]
        ]
        assert Text([]).paragraphs == []

    def test_paragraphs(self) -> None:
        pieces = ["Lorem ", Reference(("sit",))]
        text = Text(["Lorem ipsum.", pieces])

        pieces.append(".")
        text.paragraphs.append("Dolor sit.")

        assert text.paragraphs == ["Lorem ipsum.", ["Lorem ", Reference(("sit",))]]

    def test_eq(self) -> None:
        assert Text(["Lorem ipsum."]) == Text(["Lorem ipsum."])
        assert Text([["Lorem ", Reference(("sit",))]]) == Text(
            [("Lorem ", Reference(("sit",)))]
        )
        assert Text(["Lorem ipsum."]) != Text(["Dolor sit."])
        assert Text([["Lorem ", Reference(("sit",))]]) != Text(
            [["Lorem ", Reference(("sit",), "amet")]]
        )
        assert Text(["Lorem ipsum."]) != ["Lorem ipsum."]

    def test_repr(self) -> None:
        assert repr(Text(["Lorem ipsum.", "Dolor sit."])) == "Text(2 paragraphs)"

    def test_from_document(self) -> None:
        assert Text._from_document(
            JsonObject(
                {
                    "paragraphs": [
                        "Lorem ipsum.",
                        [
                            "Dolor ",
                            {"kind": "path", "names": ["sit", 1], "text": "amet"},
                            ".",
                        ],
                    ]
                },
                "report",
            )
        ) == Text(["Lorem ipsum.", ["Dolor ", Reference(("sit", 1), "amet"), "."]])

    def test_invalid_from_document(self) -> None:
        with pytest.raises(
            ValueError,
            match=re.escape("expected a string or an array at report.paragraphs[0]"),
        ):
            Text._from_document(JsonObject({"paragraphs": [1]}, "report"))

        with pytest.raises(
            ValueError,
            match=re.escape("expected an object at report.paragraphs[0][1]"),
        ):
            Text._from_document(JsonObject({"paragraphs": [["Lorem", 1]]}, "report"))

        with pytest.raises(
            ValueError,
            match=re.escape(
                "expected a string or a reference at report.paragraphs[0][0]"
            ),
        ):
            Text._from_document(
                JsonObject({"paragraphs": [[{"kind": "lorem"}]]}, "report")
            )

    def test_to_document(self) -> None:
        assert Text(["Lorem ipsum."])._to_document() == {
            "kind": "text",
            "paragraphs": ["Lorem ipsum."],
        }
        assert Text([["Dolor ", Reference(("sit",))]])._to_document() == {
            "kind": "text",
            "paragraphs": [
                ["Dolor ", {"kind": "path", "names": ["sit"], "text": None}]
            ],
        }


if __name__ == "__main__":
    unittest.main()
