"""Document types for the JSON form of a report, its entries and its steps."""

from __future__ import annotations

from typing import (
    TYPE_CHECKING,
    Dict,
    List,
    Literal,
    Mapping,
    Optional,
    Sequence,
    TypeAlias,
    TypedDict,
    Union,
)

from medrecords.evaluation.values._json import (
    AssessmentDocument,
    CountsDocument,
    CurveDocument,
    DateTimeDocument,
    HistogramDocument,
    IntervalsDocument,
    JsonObject,
    MatrixDocument,
    MeasurementDocument,
    ParagraphDocument,
    PlotDocument,
    ScatterDocument,
    TableDocument,
    TextDocument,
    ValueDocument,
    encode_value,
)

if TYPE_CHECKING:
    from medrecords.evaluation.analytic import Detail

#: A type alias for one parameter in its JSON form.
DetailDocument: TypeAlias = Union[ValueDocument, List[ValueDocument]]


class FailureDocument(TypedDict):
    """A failure in its JSON form."""

    kind: Literal["failure"]
    exception_type: str
    message: str
    traceback: str


#: A type alias for a report value in its JSON form.
ResultDocument: TypeAlias = Union[
    ValueDocument,
    TableDocument,
    TextDocument,
    PlotDocument,
    MeasurementDocument,
    AssessmentDocument,
    HistogramDocument,
    CountsDocument,
    ScatterDocument,
    CurveDocument,
    IntervalsDocument,
    MatrixDocument,
    FailureDocument,
]


class NotComputedDocument(TypedDict):
    """A result without a value in its JSON form, with the run that failed."""

    kind: Literal["not_computed"]
    step: int
    keys: List[ValueDocument]


class KeyedResultDocument(TypedDict):
    """The result under one key, in its JSON form."""

    key: ValueDocument
    result: Union[ResultDocument, NotComputedDocument, "KeyedResultsDocument"]


class KeyedResultsDocument(TypedDict):
    """The results of one level of keys, in their JSON form."""

    kind: Literal["by_key"]
    grouped: bool
    results: List[KeyedResultDocument]


class ResultRecordDocument(TypedDict):
    """The record of a result in its JSON form."""

    path: List[ValueDocument]
    title: Optional[str]
    description: Optional[ParagraphDocument]
    steps: List[int]
    arrangement: Optional[str]
    rows: Optional[int]
    result: Union[ResultDocument, NotComputedDocument, KeyedResultsDocument]


class ResultEntryDocument(TypedDict):
    """Where a result is shown, in its JSON form."""

    kind: Literal["result"]
    name: ValueDocument
    keys: List[ValueDocument]


class SectionDocument(TypedDict):
    """A section of a report in its JSON form."""

    kind: Literal["section"]
    name: ValueDocument
    title: str
    description: Optional[ParagraphDocument]
    layout: str
    by_key: bool
    entries: List[Union[ResultEntryDocument, "SectionDocument"]]


class StepRunDocument(TypedDict):
    """One computation of a step in its JSON form."""

    keys: List[ValueDocument]
    duration: float
    failure: Optional[FailureDocument]


class StepDocument(TypedDict):
    """A step of a run in its JSON form."""

    analytic: str
    parameters: Dict[str, DetailDocument]
    inputs: List[int]
    runs: List[StepRunDocument]


class ReportDocument(TypedDict):
    """A whole report in its JSON form."""

    medrecords: str
    name: str
    kind: Optional[str]
    description: Optional[str]
    parameters: Dict[str, DetailDocument]
    keys: List[ValueDocument]
    started_at: DateTimeDocument
    duration: float
    steps: List[StepDocument]
    results: List[ResultRecordDocument]
    entries: List[Union[ResultEntryDocument, SectionDocument]]


def decode_details(document: JsonObject, key: str) -> Dict[str, Detail]:
    """Reads parameters back from their JSON form.

    Args:
        document (JsonObject): The object that contains the details.
        key (str): The key of the details.

    Returns:
        Dict[str, Detail]: The details by name.
    """
    details = document.document(key)
    decoded: Dict[str, Detail] = {}

    for name, content in details.items():
        path = f"{details.path}.{name}"

        if isinstance(content, list):
            decoded[name] = [
                JsonObject._decoded_value(item, f"{path}[{index}]")
                for index, item in enumerate(content)
            ]
        else:
            decoded[name] = JsonObject._decoded_value(content, path)

    return decoded


def copy_details(details: Mapping[str, Detail]) -> Dict[str, Detail]:
    """Copies parameters, so that the copy shares no list with the caller.

    Args:
        details (Mapping[str, Detail]): The details by name.

    Returns:
        Dict[str, Detail]: The details, with every sequence copied to a new list.
    """
    return {
        name: list(detail)
        if isinstance(detail, Sequence) and not isinstance(detail, str)
        else detail
        for name, detail in details.items()
    }


def encode_details(details: Mapping[str, Detail]) -> Dict[str, DetailDocument]:
    """Converts parameters to their JSON form.

    Args:
        details (Mapping[str, Detail]): The details by name.

    Returns:
        Dict[str, DetailDocument]: The details in their JSON form, by name.
    """
    return {
        name: encode_value(detail)
        if isinstance(detail, str) or not isinstance(detail, Sequence)
        else [encode_value(item) for item in detail]
        for name, detail in details.items()
    }
