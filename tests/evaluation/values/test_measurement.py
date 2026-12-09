import math
import re
import unittest
from datetime import datetime
from typing import Dict

import pytest

from medrecords.evaluation.values._json import Json, JsonObject
from medrecords.evaluation.values.measurement import Assessment, Measurement, Unit

from .._fixtures import (
    INFINITY_DOCUMENT,
    SINCE,
    SINCE_DOCUMENT,
    create_measurement_document,
)


class TestMeasurement(unittest.TestCase):
    def test_init(self) -> None:
        measurement = Measurement(0.87, lower=0.82, upper=0.91, p_value=0.003)

        assert math.isclose(measurement.value, 0.87)
        assert measurement.lower is not None
        assert math.isclose(measurement.lower, 0.82)
        assert measurement.upper is not None
        assert math.isclose(measurement.upper, 0.91)
        assert measurement.p_value is not None
        assert math.isclose(measurement.p_value, 0.003)

        bare = Measurement(3)

        assert bare.value == 3
        assert bare.lower is None
        assert bare.upper is None
        assert bare.p_value is None
        assert bare.unit is None
        assert bare.count is None
        assert bare.total is None
        assert bare.confidence is None
        assert math.isclose(Measurement(1, 0, 2, confidence=0.9).confidence or 0, 0.9)
        assert Measurement(0.5, unit=Unit.Share).unit is Unit.Share

        counted = Measurement(0.25, unit=Unit.Share, count=1, total=4)

        assert counted.count == 1
        assert counted.total == 4

    def test_invalid_init(self) -> None:
        with pytest.raises(
            ValueError, match="total of a measurement must be given together"
        ):
            Measurement(0.25, count=1)

        with pytest.raises(
            ValueError, match="total of a measurement must be given together"
        ):
            Measurement(0.25, total=4)

    def test_from_proportion(self) -> None:
        estimate = Measurement.from_proportion(5, 10)

        assert math.isclose(estimate.value, 0.5)
        assert estimate.unit is Unit.Share
        assert estimate.lower is not None
        assert estimate.upper is not None
        assert math.isclose(estimate.lower, 0.2366, abs_tol=1e-3)
        assert math.isclose(estimate.upper, 0.7634, abs_tol=1e-3)
        assert estimate.p_value is None
        assert estimate.count == 5
        assert estimate.total == 10

        none = Measurement.from_proportion(0, 1)
        every = Measurement.from_proportion(1, 1)

        assert none.value == 0
        assert none.lower == 0
        assert every.value == 1
        assert every.upper == 1
        assert Measurement.from_proportion(0, 500).lower == 0
        assert Measurement.from_proportion(40, 40).upper == 1

        wider = Measurement.from_proportion(5, 10, confidence=0.99)

        assert wider.lower is not None
        assert wider.lower < 0.2366

    def test_invalid_from_proportion(self) -> None:
        with pytest.raises(ValueError, match="at least one trial"):
            Measurement.from_proportion(0, 0)

        with pytest.raises(ValueError, match="between 0 and 1 successes, got 2"):
            Measurement.from_proportion(2, 1)

        with pytest.raises(ValueError, match="between 0 and 1 successes, got -1"):
            Measurement.from_proportion(-1, 1)

        with pytest.raises(ValueError, match="confidence level between 0 and 1"):
            Measurement.from_proportion(1, 2, confidence=1.0)

    def test_unit(self) -> None:
        assert Measurement(1.0).unit is None
        assert Measurement(0.5, unit=Unit.Points).unit is Unit.Points

    def test_eq(self) -> None:
        assert Measurement(1.0, lower=0.5) == Measurement(1.0, lower=0.5)
        assert Measurement(1.0, lower=0.5) != Measurement(1.0, upper=0.5)
        assert Measurement(1.0) != Measurement(1.0, unit=Unit.Share)
        assert Measurement(1.0) != Measurement(1.0, count=1, total=1)
        assert Measurement(1.0) != Measurement(1.0, confidence=0.95)
        assert Measurement(1.0, count=1, total=1) != Measurement(1.0, count=1, total=2)
        assert Measurement(1.0) != "sit"

    def test_repr(self) -> None:
        assert (
            repr(Measurement(1.0, p_value=0.5))
            == "Measurement(1.0, lower=None, upper=None, p_value=0.5)"
        )
        assert repr(Measurement(0.5, unit=Unit.Share)) == (
            "Measurement(0.5, lower=None, upper=None, p_value=None, "
            "unit=<Unit.Share: 'share'>)"
        )
        assert repr(Measurement(0.25, confidence=0.9)) == (
            "Measurement(0.25, lower=None, upper=None, p_value=None, confidence=0.9)"
        )
        assert repr(Measurement(0.25, count=1, total=4)) == (
            "Measurement(0.25, lower=None, upper=None, p_value=None, count=1, total=4)"
        )

    def test_from_document(self) -> None:
        document: Dict[str, Json] = {
            "value": 0.5,
            "lower": None,
            "upper": INFINITY_DOCUMENT,
            "p_value": None,
            "unit": "share",
            "count": None,
            "total": None,
            "confidence": None,
        }

        assert Measurement._from_document(
            JsonObject(document, "report")
        ) == Measurement(0.5, upper=math.inf, unit=Unit.Share)
        assert Measurement._from_document(
            JsonObject(create_measurement_document(), "report")
        ) == Measurement.from_proportion(1, 4)

    def test_invalid_from_document(self) -> None:
        uncounted: Dict[str, Json] = {**create_measurement_document(), "total": None}

        with pytest.raises(ValueError, match=re.escape("given together at report")):
            Measurement._from_document(JsonObject(uncounted, "report"))

    def test_to_document(self) -> None:
        assert Measurement(0.5, upper=math.inf, unit=Unit.Share)._to_document() == {
            "kind": "measurement",
            "value": 0.5,
            "lower": None,
            "upper": INFINITY_DOCUMENT,
            "p_value": None,
            "unit": "share",
            "count": None,
            "total": None,
            "confidence": None,
        }
        assert Measurement(0.5, 0.1, 0.9, 0.01)._to_document() == {
            "kind": "measurement",
            "value": 0.5,
            "lower": 0.1,
            "upper": 0.9,
            "p_value": 0.01,
            "unit": None,
            "count": None,
            "total": None,
            "confidence": None,
        }
        assert (
            Measurement.from_proportion(1, 4)._to_document()
            == create_measurement_document()
        )


class TestAssessment(unittest.TestCase):
    def test_init(self) -> None:
        assessment = Assessment(3, "at least 5", passed=False)

        assert assessment.value == 3
        assert assessment.requirement == "at least 5"
        assert not assessment.passed

        dated = Assessment(datetime(2026, 9, 2), "after 2026-01-01", passed=True)

        assert dated.value == datetime(2026, 9, 2)
        assert dated.passed
        assert dated.unit is None
        assert dated.passed_label is None
        assert dated.failed_label is None

        worded = Assessment(
            0.004,
            "at most 0.5 pp",
            passed=True,
            unit=Unit.Points,
            passed_label="within limit",
            failed_label="over limit",
        )

        assert worded.passed_label == "within limit"
        assert worded.failed_label == "over limit"

    def test_invalid_init(self) -> None:
        with pytest.raises(
            ValueError, match="failed label of an assessment must be given together"
        ):
            Assessment(3, "at least 5", passed=False, passed_label="sit")

        with pytest.raises(
            ValueError, match="failed label of an assessment must be given together"
        ):
            Assessment(3, "at least 5", passed=False, failed_label="sit")

    def test_unit(self) -> None:
        assert Assessment(3, "at least 5", passed=False).unit is None
        assert Assessment(0.5, "at least 50.0%", passed=True, unit=Unit.Share).unit is (
            Unit.Share
        )

    def test_eq(self) -> None:
        assessment = Assessment(3, "at least 5", passed=False)

        assert assessment == Assessment(3, "at least 5", passed=False)
        assert assessment != Assessment(4, "at least 5", passed=False)
        assert assessment != Assessment(3, "at most 5", passed=False)
        assert assessment != Assessment(3, "at least 5", passed=True)
        assert assessment != Assessment(3, "at least 5", passed=False, unit=Unit.Share)
        assert assessment != Assessment(
            3, "at least 5", passed=False, passed_label="sit", failed_label="amet"
        )
        assert Assessment(
            3, "at least 5", passed=False, passed_label="sit", failed_label="amet"
        ) != Assessment(
            3, "at least 5", passed=False, passed_label="sit", failed_label="elit"
        )
        assert assessment != 3

    def test_repr(self) -> None:
        assert (
            repr(Assessment(3, "at least 5", passed=False))
            == "Assessment(3, 'at least 5', passed=False)"
        )
        assert repr(
            Assessment(0.5, "at least 50.0%", passed=True, unit=Unit.Share)
        ) == (
            "Assessment(0.5, 'at least 50.0%', passed=True, unit=<Unit.Share: 'share'>)"
        )
        assert repr(
            Assessment(
                3, "at most 5", passed=True, passed_label="sit", failed_label="amet"
            )
        ) == (
            "Assessment(3, 'at most 5', passed=True, passed_label='sit', "
            "failed_label='amet')"
        )

    def test_from_document(self) -> None:
        document: Dict[str, Json] = {
            "value": SINCE_DOCUMENT,
            "requirement": "after 2026",
            "passed": True,
            "unit": None,
            "passed_label": None,
            "failed_label": None,
        }

        assert Assessment._from_document(JsonObject(document, "report")) == Assessment(
            SINCE, "after 2026", passed=True
        )

        worded: Dict[str, Json] = {
            **document,
            "passed_label": "within limit",
            "failed_label": "over limit",
        }

        assert Assessment._from_document(JsonObject(worded, "report")) == Assessment(
            SINCE,
            "after 2026",
            passed=True,
            passed_label="within limit",
            failed_label="over limit",
        )

    def test_invalid_from_document(self) -> None:
        document: Dict[str, Json] = {
            "value": 3,
            "requirement": "at least 5",
            "passed": False,
            "unit": None,
            "passed_label": "sit",
            "failed_label": None,
        }

        with pytest.raises(ValueError, match=re.escape("given together at report")):
            Assessment._from_document(JsonObject(document, "report"))

    def test_to_document(self) -> None:
        assert Assessment(SINCE, "after 2026", passed=True)._to_document() == {
            "kind": "assessment",
            "value": SINCE_DOCUMENT,
            "requirement": "after 2026",
            "passed": True,
            "unit": None,
            "passed_label": None,
            "failed_label": None,
        }
        assert Assessment(
            0.5, "at least 90%", passed=False, unit=Unit.Share
        )._to_document() == {
            "kind": "assessment",
            "value": 0.5,
            "requirement": "at least 90%",
            "passed": False,
            "unit": "share",
            "passed_label": None,
            "failed_label": None,
        }


if __name__ == "__main__":
    unittest.main()
