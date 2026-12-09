"""Plots as SVG text."""

from __future__ import annotations

from io import BytesIO
from typing import TYPE_CHECKING, BinaryIO, Dict, Literal, Optional, Protocol

if TYPE_CHECKING:
    from medrecords.evaluation.values._json import JsonObject, PlotDocument


class Figure(Protocol):
    """Protocol for figures that can be saved as SVG."""

    def savefig(
        self,
        file: BinaryIO,
        /,
        *,
        format: str,
        bbox_inches: Literal["tight"],
        metadata: Dict[str, Optional[str]],
    ) -> None:
        """Saves the figure.

        Args:
            file (BinaryIO): The file to write the figure to.
            format (str): The image format.
            bbox_inches (Literal["tight"]): How the bounding box is chosen.
            metadata (Dict[str, Optional[str]]): The metadata to write, by key;
                None leaves a key out.
        """
        ...


class Plot:
    """A plot as SVG text."""

    _svg: str

    def __init__(self, svg: str) -> None:
        """Initializes a plot from SVG text.

        Args:
            svg (str): The plot as SVG text.
        """
        self._svg = svg

    @classmethod
    def from_figure(cls, figure: Figure) -> Plot:
        """Creates a plot from a figure by saving it as SVG.

        The date is left out of the SVG, so the same figure always gives the
        same plot.

        Args:
            figure (Figure): The figure to save, such as a matplotlib figure or a
                seaborn grid.

        Returns:
            Plot: The figure as a plot.
        """
        buffer = BytesIO()
        figure.savefig(
            buffer, format="svg", bbox_inches="tight", metadata={"Date": None}
        )
        return cls(buffer.getvalue().decode())

    @property
    def svg(self) -> str:
        """The plot as SVG text.

        Returns:
            str: The SVG text.
        """
        return self._svg

    def _to_document(self) -> PlotDocument:
        return {"kind": "plot", "svg": self._svg}

    @classmethod
    def _from_document(cls, document: JsonObject) -> Plot:
        return cls(document.string("svg"))

    def __eq__(self, other: object) -> bool:
        """Compares the Plot with another one by its SVG text.

        Args:
            other (object): The object to compare against.

        Returns:
            bool: True if both have the same SVG text, otherwise False.
        """
        if not isinstance(other, Plot):
            return NotImplemented

        return self._svg == other._svg

    def __repr__(self) -> str:
        """Returns the string representation of the Plot.

        Returns:
            str: The length of the SVG text.
        """
        return f"Plot({len(self._svg)} characters of SVG)"
