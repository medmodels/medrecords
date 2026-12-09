import unittest
from typing import BinaryIO, Dict, Literal, Optional

from medrecords.evaluation.values._json import JsonObject
from medrecords.evaluation.values.plot import Plot


class SavingFigure:
    def __init__(self) -> None:
        self.format = ""
        self.bbox_inches = ""
        self.metadata: Dict[str, Optional[str]] = {}

    def savefig(
        self,
        target: BinaryIO,
        *,
        format: str,
        bbox_inches: Literal["tight"],
        metadata: Dict[str, Optional[str]],
    ) -> None:
        self.format = format
        self.bbox_inches = bbox_inches
        self.metadata = metadata
        target.write(b"<svg/>")


class TestPlot(unittest.TestCase):
    def test_init(self) -> None:
        assert Plot("<svg/>").svg == "<svg/>"

    def test_from_figure(self) -> None:
        figure = SavingFigure()

        plot = Plot.from_figure(figure)

        assert plot == Plot("<svg/>")
        assert figure.format == "svg"
        assert figure.bbox_inches == "tight"
        assert figure.metadata == {"Date": None}

    def test_eq(self) -> None:
        assert Plot("<svg/>") == Plot("<svg/>")
        assert Plot("<svg/>") != Plot("<svg></svg>")
        assert Plot("<svg/>") != "<svg/>"

    def test_repr(self) -> None:
        assert repr(Plot("<svg/>")) == "Plot(6 characters of SVG)"

    def test_from_document(self) -> None:
        assert Plot._from_document(JsonObject({"svg": "<svg/>"}, "report")) == Plot(
            "<svg/>"
        )

    def test_to_document(self) -> None:
        assert Plot("<svg/>")._to_document() == {"kind": "plot", "svg": "<svg/>"}


if __name__ == "__main__":
    unittest.main()
