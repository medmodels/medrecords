"""Typesetting of reports to PDF through Typst."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import (
    TYPE_CHECKING,
    Dict,
    Final,
    List,
    Literal,
    Optional,
    Sequence,
    TypedDict,
    Union,
)

import typst

from medrecords.evaluation.entry import (
    Failure,
    KeyedResults,
    Layout,
    NotComputed,
    ResultEntry,
    SectionEntry,
    _encode_result,
)

if TYPE_CHECKING:
    import os

    from medrecords.evaluation._json import NotComputedDocument, ResultDocument
    from medrecords.evaluation.analytic import ReportValue
    from medrecords.evaluation.entry import Entry
    from medrecords.evaluation.report import Report


class Company(TypedDict):
    """The company block a template prints on the cover and in the footer."""

    name: str
    street: str
    city: str
    web: str
    mail: str


class _PrintedFailureDocument(TypedDict):
    """A failure as passed to a template, with the analytic that raised."""

    kind: Literal["failure"]
    exception_type: str
    message: str
    traceback: str
    cause: Optional[str]


class _Options(TypedDict):
    """The settings a template reads from ``sys.inputs.options``."""

    cover: bool
    contents: bool
    section_breaks: bool
    failure_details: bool
    run_details: bool
    company: Optional[Company]


#: The company block a document prints unless another one is given.
_DEFAULT_COMPANY: Final[Company] = {
    "name": "MedModels GmbH",
    "street": "Prinz-Eugen-Straße 17",
    "city": "13347 Berlin",
    "web": "medmodels.de",
    "mail": "info@medmodels.de",
}

#: The directory of the bundled template, its logo and its fonts.
_TEMPLATE: Final[Path] = Path(__file__).parent / "template"

#: The logo a document prints unless another logo or None is given.
_DEFAULT_LOGO: Final[Path] = _TEMPLATE / "logo.svg"

#: The local directory the Typst packages of the bundled template are loaded from.
_PACKAGES: Final[Path] = _TEMPLATE / "packages"


class Document:
    """A typeset rendering of a report."""

    _report: Report
    _template: Optional[Path]
    _logo: Optional[Path]
    _company: Optional[Company]
    _cover: bool
    _contents: bool
    _section_breaks: bool
    _failure_details: bool
    _run_details: bool

    def __init__(
        self,
        report: Report,
        *,
        template: Optional[Union[str, os.PathLike[str]]] = None,
        logo: Optional[Union[str, os.PathLike[str]]] = _DEFAULT_LOGO,
        company: Optional[Company] = _DEFAULT_COMPANY,
        cover: bool = True,
        contents: bool = True,
        section_breaks: bool = True,
        failure_details: bool = True,
        run_details: bool = False,
    ) -> None:
        """Initializes a document of a report.

        Args:
            report (Report): The report to typeset.
            template (Optional[Union[str, os.PathLike[str]]]): The Typst file to
                compile, compiled with its parent directory as root, or None for
                the bundled template. Defaults to None.
            logo (Optional[Union[str, os.PathLike[str]]]): The SVG file to print
                as the logo, or None for a document without one. Defaults to the
                logo of the bundled template.
            company (Optional[Company]): The company block to print on the cover
                and in the footer, or None for none. Defaults to the MedModels
                one.
            cover (bool): Whether to start with a cover page with the logo, the
                company, the kind, the title, the description, the parameters of
                the report, the date of the run and the medrecords version.
                Without a cover page, the first page starts with them. Defaults
                to True.
            contents (bool): Whether to print the contents, listing the headings
                of the outer three levels with their pages. Defaults to True.
            section_breaks (bool): Whether to start a new page for every
                top-level section. Defaults to True.
            failure_details (bool): Whether to print the analytic that raised
                and the exception type and message of every failure, or only
                that the result was not computed. Defaults to True.
            run_details (bool): Whether to add an appendix with the start time and
                duration of the run, the time each step took and the parameters
                of every step that has any. Defaults to False.
        """
        self._report = report
        self._template = None if template is None else Path(template)
        self._logo = None if logo is None else Path(logo)
        self._company = copy.copy(company)
        self._cover = cover
        self._contents = contents
        self._section_breaks = section_breaks
        self._failure_details = failure_details
        self._run_details = run_details

    def to_pdf(self, path: Union[str, os.PathLike[str]]) -> None:
        """Typesets the document to a PDF.

        A template reads the report in its JSON form from ``sys.inputs.report``,
        changed in what follows. Hidden sections are left out. A result without a
        value is a failure with the analytic that raised as ``cause``. If the
        template does not compile, the Typst error is raised.

        Args:
            path (Union[str, os.PathLike[str]]): The path of the PDF to write.
        """
        inputs = {
            "report": json.dumps(_printed_report(self._report), allow_nan=False),
            "logo": self._logo_text(),
            "options": json.dumps(self._options()),
        }

        if self._template is None:
            typst.compile(
                _TEMPLATE / "report.typ",
                output=Path(path),
                font_paths=[_TEMPLATE],
                ignore_system_fonts=True,
                sys_inputs=inputs,
                package_path=_PACKAGES,
            )
        else:
            typst.compile(
                self._template,
                output=Path(path),
                root=self._template.parent,
                font_paths=[_TEMPLATE],
                sys_inputs=inputs,
                package_path=_PACKAGES,
            )

    def _logo_text(self) -> str:
        if self._logo is None:
            return ""

        return self._logo.read_text(encoding="utf-8")

    def _options(self) -> _Options:
        return {
            "cover": self._cover,
            "contents": self._contents,
            "section_breaks": self._section_breaks,
            "failure_details": self._failure_details,
            "run_details": self._run_details,
            "company": self._company,
        }

    def __repr__(self) -> str:
        """Returns the string representation of the Document.

        Returns:
            str: The name of the report the document typesets.
        """
        return f"Document({self._report.name!r})"


def _printed_report(report: Report) -> Dict[str, object]:
    printed: Dict[str, object] = {
        **report._to_document(),
        "entries": _printed_entries(_shown(report.entries), report),
    }

    del printed["results"]

    return printed


def _shown(entries: Sequence[Entry]) -> List[Entry]:
    return [
        entry
        for entry in entries
        if isinstance(entry, ResultEntry) or entry.layout is not Layout.Hidden
    ]


def _printed_entries(
    entries: Sequence[Entry], report: Report
) -> List[Dict[str, object]]:
    return [_printed_entry(entry, report) for entry in entries]


def _printed_entry(entry: Entry, report: Report) -> Dict[str, object]:
    if isinstance(entry, SectionEntry):
        entries = _printed_entries(_shown(entry.entries), report)

        return {**entry._to_document(), "entries": entries}

    return {
        **entry.record._to_document(),
        **entry._to_document(),
        "result": _printed_result(entry.result, report),
    }


def _printed_result(
    result: Union[ReportValue, NotComputed, KeyedResults], report: Report
) -> object:
    if not isinstance(result, KeyedResults):
        return _printed_value(result, report)

    results = [
        {**keyed._to_document(), "result": _printed_result(keyed.result, report)}
        for keyed in result.results
    ]

    return {**result._to_document(), "results": results}


def _printed_value(
    value: Union[ReportValue, NotComputed], report: Report
) -> Union[ResultDocument, NotComputedDocument, _PrintedFailureDocument]:
    if isinstance(value, NotComputed):
        failure = report.failure(value)
        cause = report.steps[value.step].analytic

        return {**failure._to_document(), "cause": cause}

    if isinstance(value, Failure):
        return {**value._to_document(), "cause": None}

    return _encode_result(value)
