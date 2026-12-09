import re
import unittest
from datetime import datetime, timedelta, timezone
from typing import Dict

import pytest

from medrecords.evaluation._json import copy_details, decode_details, encode_details
from medrecords.evaluation.values._json import Json, JsonObject

from ._fixtures import create_details

SINCE = datetime(2026, 9, 2, tzinfo=timezone.utc)
SINCE_DOCUMENT: Dict[str, Json] = {
    "kind": "datetime",
    "year": 2026,
    "month": 9,
    "day": 2,
    "hour": 0,
    "minute": 0,
    "second": 0,
    "microsecond": 0,
    "offset": 0,
}
WINDOW = timedelta(days=1, seconds=2, microseconds=3)
WINDOW_DOCUMENT: Dict[str, Json] = {
    "kind": "timedelta",
    "days": 1,
    "seconds": 2,
    "microseconds": 3,
}
INFINITY_DOCUMENT: Dict[str, Json] = {"kind": "float", "value": "inf"}


class TestCodec(unittest.TestCase):
    def test_decode_details(self) -> None:
        document: Dict[str, Json] = {
            "parameters": {
                "limit": 3,
                "groups": ["sit", "elit"],
                "since": SINCE_DOCUMENT,
                "window": WINDOW_DOCUMENT,
                "label": None,
            }
        }

        assert decode_details(JsonObject(document, "report"), "parameters") == {
            "limit": 3,
            "groups": ["sit", "elit"],
            "since": SINCE,
            "window": WINDOW,
            "label": None,
        }

    def test_invalid_decode_details(self) -> None:
        unknown: Dict[str, Json] = {"parameters": {"limit": {"kind": "lorem"}}}
        unknown_item: Dict[str, Json] = {"parameters": {"groups": [{"kind": "lorem"}]}}

        with pytest.raises(
            ValueError, match=re.escape("expected a value at report.parameters.limit")
        ):
            decode_details(JsonObject(unknown, "report"), "parameters")

        with pytest.raises(
            ValueError,
            match=re.escape("expected a value at report.parameters.groups[0]"),
        ):
            decode_details(JsonObject(unknown_item, "report"), "parameters")

    def test_copy_details(self) -> None:
        details = create_details()

        copied = copy_details(details)

        assert copied == details
        assert copied["groups"] is not details["groups"]
        assert copied["limit"] is details["limit"]

    def test_encode_details(self) -> None:
        assert encode_details(create_details()) == {
            "limit": 3,
            "groups": ["sit", "elit"],
            "since": SINCE_DOCUMENT,
            "window": {"kind": "timedelta", "days": 1, "seconds": 0, "microseconds": 0},
            "label": None,
        }


if __name__ == "__main__":
    unittest.main()
