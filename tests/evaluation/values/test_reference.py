import re
import unittest

import pytest

from medrecords.evaluation.values._json import JsonObject
from medrecords.evaluation.values.reference import Reference

from .._fixtures import SINCE, SINCE_DOCUMENT


class TestReference(unittest.TestCase):
    def test_init(self) -> None:
        assert Reference(("sit", 1)).path == ("sit", 1)
        assert Reference(("sit", 1)).text is None
        assert (
            Reference(("sit", 1), "the table of limits").text == "the table of limits"
        )

    def test_at(self) -> None:
        assert Reference(("sit",)).at(1) == Reference(("sit", 1))
        assert Reference(("sit",), "lorem").at(1) == Reference(("sit", 1))
        assert Reference(("sit",)).at(1, "its page") == Reference(
            ("sit", 1), "its page"
        )

    def test_eq(self) -> None:
        assert Reference(("sit", 1)) == Reference(("sit", 1))
        assert Reference(("sit", 1), "lorem") == Reference(("sit", 1), "lorem")
        assert Reference(("sit", 1)) != Reference(("sit",))
        assert Reference(("sit", 1)) != Reference(("sit", 1), "lorem")
        assert Reference(("sit", 1)) != ("sit", 1)

    def test_repr(self) -> None:
        assert repr(Reference(("sit", 1))) == "Reference(('sit', 1))"
        assert repr(Reference(("sit",), "lorem")) == "Reference(('sit',), 'lorem')"

    def test_to_document(self) -> None:
        assert Reference(("sit", SINCE))._to_document() == {
            "kind": "path",
            "names": ["sit", SINCE_DOCUMENT],
            "text": None,
        }
        assert Reference(("sit",), "lorem")._to_document() == {
            "kind": "path",
            "names": ["sit"],
            "text": "lorem",
        }

    def test_from_document(self) -> None:
        assert Reference._from_document(
            JsonObject({"names": ["sit", SINCE_DOCUMENT], "text": None}, "report")
        ) == Reference(("sit", SINCE))
        assert Reference._from_document(
            JsonObject({"names": ["sit", 1], "text": "lorem"}, "report")
        ) == Reference(("sit", 1), "lorem")

    def test_invalid_from_document(self) -> None:
        with pytest.raises(ValueError, match=re.escape("expected 'text' at report")):
            Reference._from_document(JsonObject({"names": ["sit"]}, "report"))

        with pytest.raises(
            ValueError, match=re.escape("expected a string at report.text")
        ):
            Reference._from_document(
                JsonObject({"names": ["sit"], "text": 1}, "report")
            )


if __name__ == "__main__":
    unittest.main()
