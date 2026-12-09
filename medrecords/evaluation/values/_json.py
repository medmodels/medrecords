"""The JSON form of the value kinds: their document types, decoder and encoders."""

from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import (
    TYPE_CHECKING,
    Dict,
    List,
    Literal,
    Optional,
    Tuple,
    Type,
    TypeAlias,
    TypedDict,
    TypeVar,
    Union,
)

if TYPE_CHECKING:
    from graphrecords import Identifier, Value

MemberType = TypeVar("MemberType", bound=Enum)

#: A type alias for any JSON value.
Json: TypeAlias = Union[str, int, float, bool, List["Json"], Dict[str, "Json"], None]


class DateTimeDocument(TypedDict):
    """A datetime in its JSON form, in its parts and its offset from UTC in seconds."""

    kind: Literal["datetime"]
    year: int
    month: int
    day: int
    hour: int
    minute: int
    second: int
    microsecond: int
    offset: Optional[int]


class DurationDocument(TypedDict):
    """A duration in its JSON form, in the parts a duration is built from."""

    kind: Literal["timedelta"]
    days: int
    seconds: int
    microseconds: int


class NonFiniteDocument(TypedDict):
    """A number JSON cannot represent, such as infinity or NaN, as its text."""

    kind: Literal["float"]
    value: str


#: A type alias for a float in its JSON form: the number, or its text if JSON
#: cannot represent it.
FloatDocument: TypeAlias = Union[float, NonFiniteDocument]

#: A type alias for a value in its JSON form.
ValueDocument: TypeAlias = Union[
    str,
    int,
    FloatDocument,
    bool,
    DateTimeDocument,
    DurationDocument,
    None,
]


class PathDocument(TypedDict):
    """A reference to an entry, by its path, in its JSON form."""

    kind: Literal["path"]
    names: List[ValueDocument]
    text: Optional[str]


class MeasurementDocument(TypedDict):
    """A measurement in its JSON form."""

    kind: Literal["measurement"]
    value: FloatDocument
    lower: Optional[FloatDocument]
    upper: Optional[FloatDocument]
    p_value: Optional[FloatDocument]
    unit: Optional[str]
    count: Optional[int]
    total: Optional[int]
    confidence: Optional[float]


#: A type alias for one table cell in its JSON form.
CellDocument: TypeAlias = Union[ValueDocument, PathDocument, MeasurementDocument]


class TableDocument(TypedDict):
    """A table in its JSON form."""

    kind: Literal["table"]
    headings: List[Identifier]
    rows: List[List[CellDocument]]
    units: List[Optional[str]]


#: A type alias for a paragraph in its JSON form: a string, or strings and
#: references.
ParagraphDocument: TypeAlias = Union[str, List[Union[str, PathDocument]]]


class TextDocument(TypedDict):
    """A text in its JSON form."""

    kind: Literal["text"]
    paragraphs: List[ParagraphDocument]


class PlotDocument(TypedDict):
    """A plot in its JSON form."""

    kind: Literal["plot"]
    svg: str


class AssessmentDocument(TypedDict):
    """An assessment in its JSON form."""

    kind: Literal["assessment"]
    value: ValueDocument
    requirement: str
    passed: bool
    unit: Optional[str]
    passed_label: Optional[str]
    failed_label: Optional[str]


class StatisticsDocument(TypedDict):
    """The summary statistics of numeric values, in their JSON form."""

    count: int
    mean: FloatDocument
    standard_deviation: Optional[FloatDocument]
    minimum: FloatDocument
    lower_quartile: FloatDocument
    median: FloatDocument
    upper_quartile: FloatDocument
    maximum: FloatDocument


class HistogramDocument(TypedDict):
    """A histogram in its JSON form."""

    kind: Literal["histogram"]
    edges: List[float]
    counts: List[int]
    below_count: int
    above_count: int
    statistics: Optional[StatisticsDocument]
    axis: AxisDocument
    whole_numbers: bool
    count_label: Optional[str]


class CountDocument(TypedDict):
    """One value of a counts value with how often it occurs, in its JSON form."""

    value: ValueDocument
    count: int


class CountsDocument(TypedDict):
    """A counts value in its JSON form."""

    kind: Literal["counts"]
    counts: List[CountDocument]
    total: int
    value_label: Optional[str]
    count_label: Optional[str]
    remainder_label: Optional[str]


class AxisDocument(TypedDict):
    """A number axis of a chart, in its JSON form."""

    label: str
    scale: str
    unit: Optional[str]


class ReferenceValueDocument(TypedDict):
    """A reference at one value, in its JSON form."""

    value: float
    label: Optional[str]
    band: Optional[List[float]]


class ReferenceDiagonalDocument(TypedDict):
    """A reference at the diagonal of a plane, in its JSON form."""

    label: Optional[str]
    band: Optional[List[List[float]]]


class ScatterLabelDocument(TypedDict):
    """The label of one point of a scatter, in its JSON form."""

    index: int
    label: str


class ScatterDocument(TypedDict):
    """A scatter in its JSON form."""

    kind: Literal["scatter"]
    points: List[List[float]]
    x: AxisDocument
    y: AxisDocument
    labels: List[ScatterLabelDocument]
    reference: Optional[ReferenceDiagonalDocument]


class CurveDocument(TypedDict):
    """A curve in its JSON form."""

    kind: Literal["curve"]
    points: List[List[float]]
    band: Optional[List[List[float]]]
    x: AxisDocument
    y: AxisDocument
    reference: Optional[ReferenceDiagonalDocument]


class IntervalsRowDocument(TypedDict):
    """One row of intervals with its measurement, in its JSON form."""

    label: str
    measurement: MeasurementDocument


class IntervalsDocument(TypedDict):
    """An intervals value in its JSON form."""

    kind: Literal["intervals"]
    rows: List[IntervalsRowDocument]
    axis: AxisDocument
    reference: Optional[ReferenceValueDocument]


class MatrixDocument(TypedDict):
    """A matrix in its JSON form."""

    kind: Literal["matrix"]
    row_labels: List[str]
    column_labels: List[str]
    cells: List[List[Optional[float]]]
    row_label: Optional[str]
    column_label: Optional[str]
    unit: Optional[str]


class JsonObject:
    """A JSON object being read back, with its path in the file."""

    _content: Dict[str, Json]
    _path: str

    def __init__(self, content: Json, path: str) -> None:
        """Initializes a JSON object being read.

        Args:
            content (Json): The content read from the file.
            path (str): The path of the content in the file.

        Raises:
            ValueError: If the content is not an object.
        """
        if not isinstance(content, dict):
            msg = f"expected an object at {path}"
            raise ValueError(msg)

        self._content = content
        self._path = path

    @property
    def path(self) -> str:
        """The path of the object in the file.

        Returns:
            str: The path.
        """
        return self._path

    def items(self) -> List[Tuple[str, Json]]:
        """Reads every key and content of the object.

        Returns:
            List[Tuple[str, Json]]: The pairs, in file order.
        """
        return list(self._content.items())

    def content(self, key: str) -> Json:
        """Reads the content of a key.

        Args:
            key (str): The key to read.

        Returns:
            Json: The content of the key.

        Raises:
            ValueError: If the key is missing.
        """
        if key not in self._content:
            msg = f"expected {key!r} at {self._path}"
            raise ValueError(msg)

        return self._content[key]

    def string(self, key: str) -> str:
        """Reads a key as a string.

        Args:
            key (str): The key to read.

        Returns:
            str: The string.
        """
        return JsonObject._decoded_string(self.content(key), f"{self._path}.{key}")

    def optional_string(self, key: str) -> Optional[str]:
        """Reads a key as a string or null.

        Args:
            key (str): The key to read.

        Returns:
            Optional[str]: The string, or None.
        """
        content = self.content(key)

        if content is None:
            return None

        return JsonObject._decoded_string(content, f"{self._path}.{key}")

    def boolean(self, key: str) -> bool:
        """Reads a key as a boolean.

        Args:
            key (str): The key to read.

        Returns:
            bool: The boolean.
        """
        return JsonObject._decoded_boolean(self.content(key), f"{self._path}.{key}")

    def number(self, key: str) -> float:
        """Reads a key as a number.

        Args:
            key (str): The key to read.

        Returns:
            float: The number.
        """
        return JsonObject._decoded_number(self.content(key), f"{self._path}.{key}")

    def optional_number(self, key: str) -> Optional[float]:
        """Reads a key as a number or null.

        Args:
            key (str): The key to read.

        Returns:
            Optional[float]: The number, or None.
        """
        content = self.content(key)

        if content is None:
            return None

        return JsonObject._decoded_number(content, f"{self._path}.{key}")

    def integer(self, key: str) -> int:
        """Reads a key as an integer.

        Args:
            key (str): The key to read.

        Returns:
            int: The integer.
        """
        return JsonObject._decoded_integer(self.content(key), f"{self._path}.{key}")

    def sequence(self, key: str) -> List[Json]:
        """Reads a key as an array.

        Args:
            key (str): The key to read.

        Returns:
            List[Json]: The items of the array.
        """
        return JsonObject._decoded_sequence(self.content(key), f"{self._path}.{key}")

    def optional_pair(self, key: str) -> Optional[Tuple[float, float]]:
        """Reads a key as an array of two numbers, or as null.

        Args:
            key (str): The key to read.

        Returns:
            Optional[Tuple[float, float]]: The two numbers, or None for null.
        """
        content = self.content(key)

        if content is None:
            return None

        first, second = JsonObject._decoded_numbers(content, f"{self._path}.{key}", 2)

        return first, second

    def pairs(self, key: str) -> List[Tuple[float, float]]:
        """Reads a key as an array of arrays of two numbers.

        Args:
            key (str): The key to read.

        Returns:
            List[Tuple[float, float]]: The pairs, in file order.
        """
        return [(first, second) for first, second in self._decoded_tuples(key, 2)]

    def triples(self, key: str) -> List[Tuple[float, float, float]]:
        """Reads a key as an array of arrays of three numbers.

        Args:
            key (str): The key to read.

        Returns:
            List[Tuple[float, float, float]]: The triples, in file order.
        """
        return [
            (first, second, third)
            for first, second, third in self._decoded_tuples(key, 3)
        ]

    def _decoded_tuples(self, key: str, length: int) -> List[List[float]]:
        return [
            JsonObject._decoded_numbers(item, f"{self._path}.{key}[{index}]", length)
            for index, item in enumerate(self.sequence(key))
        ]

    def document(self, key: str) -> JsonObject:
        """Reads a key as an object.

        Args:
            key (str): The key to read.

        Returns:
            JsonObject: The object.
        """
        return JsonObject(self.content(key), f"{self._path}.{key}")

    def optional_integer(self, key: str) -> Optional[int]:
        """Reads a key as an integer or null.

        Args:
            key (str): The key to read.

        Returns:
            Optional[int]: The integer, or None.
        """
        return None if self.content(key) is None else self.integer(key)

    def optional_document(self, key: str) -> Optional[JsonObject]:
        """Reads a key as an object or null.

        Args:
            key (str): The key to read.

        Returns:
            Optional[JsonObject]: The object, or None.
        """
        content = self.content(key)

        if content is None:
            return None

        return JsonObject(content, f"{self._path}.{key}")

    @staticmethod
    def _decoded_string(content: Json, path: str) -> str:
        if not isinstance(content, str):
            msg = f"expected a string at {path}"
            raise ValueError(msg)

        return content

    @staticmethod
    def _decoded_boolean(content: Json, path: str) -> bool:
        if not isinstance(content, bool):
            msg = f"expected a boolean at {path}"
            raise ValueError(msg)

        return content

    @staticmethod
    def _decoded_identifier(content: Json, path: str) -> Identifier:
        if isinstance(content, bool) or not isinstance(content, (str, int)):
            msg = f"expected an identifier at {path}"
            raise ValueError(msg)

        return content

    @staticmethod
    def _decoded_number(content: Json, path: str) -> float:
        if isinstance(content, dict):
            document = JsonObject(content, path)

            if document.string("kind") == "float":
                return JsonObject._decoded_non_finite(document.string("value"), path)

        if isinstance(content, bool) or not isinstance(content, (int, float)):
            msg = f"expected a number at {path}"
            raise ValueError(msg)

        return content

    @staticmethod
    def _decoded_numbers(content: Json, path: str, length: int) -> List[float]:
        numbers = JsonObject._decoded_sequence(content, path)

        if len(numbers) != length:
            msg = f"expected {length} numbers at {path}"
            raise ValueError(msg)

        return [JsonObject._decoded_number(number, path) for number in numbers]

    @staticmethod
    def _decoded_integer(content: Json, path: str) -> int:
        if not isinstance(content, int) or isinstance(content, bool):
            msg = f"expected an integer at {path}"
            raise ValueError(msg)

        return content

    def member(self, key: str, enumeration: Type[MemberType]) -> MemberType:
        """Reads a key as a member of an enumeration, by its value.

        Args:
            key (str): The key to read.
            enumeration (Type[MemberType]): The enumeration.

        Returns:
            MemberType: The member.
        """
        return JsonObject._decoded_member(
            self.content(key), f"{self._path}.{key}", enumeration
        )

    def optional_member(
        self, key: str, enumeration: Type[MemberType]
    ) -> Optional[MemberType]:
        """Reads a key as a member of an enumeration or null.

        Args:
            key (str): The key to read.
            enumeration (Type[MemberType]): The enumeration.

        Returns:
            Optional[MemberType]: The member, or None.
        """
        return None if self.content(key) is None else self.member(key, enumeration)

    @staticmethod
    def _decoded_member(
        content: Json, path: str, enumeration: Type[MemberType]
    ) -> MemberType:
        try:
            return enumeration(JsonObject._decoded_string(content, path))
        except ValueError as error:
            msg = f"expected a value of {enumeration.__name__} at {path}"
            raise ValueError(msg) from error

    @staticmethod
    def _decoded_datetime(document: JsonObject) -> datetime:
        offset = document.optional_integer("offset")

        try:
            return datetime(
                document.integer("year"),
                document.integer("month"),
                document.integer("day"),
                document.integer("hour"),
                document.integer("minute"),
                document.integer("second"),
                document.integer("microsecond"),
                tzinfo=None if offset is None else timezone(timedelta(seconds=offset)),
            )
        except (OverflowError, ValueError) as error:
            msg = f"{error} at {document.path}"
            raise ValueError(msg) from error

    @staticmethod
    def _decoded_duration(seconds: float, path: str) -> timedelta:
        try:
            return timedelta(seconds=seconds)
        except (OverflowError, ValueError) as error:
            msg = f"{error} at {path}"
            raise ValueError(msg) from error

    @staticmethod
    def _decoded_timedelta(document: JsonObject) -> timedelta:
        try:
            return timedelta(
                days=document.integer("days"),
                seconds=document.integer("seconds"),
                microseconds=document.integer("microseconds"),
            )
        except (OverflowError, ValueError) as error:
            msg = f"{error} at {document.path}"
            raise ValueError(msg) from error

    @staticmethod
    def _decoded_non_finite(text: str, path: str) -> float:
        try:
            return float(text)
        except ValueError as error:
            msg = f"{error} at {path}"
            raise ValueError(msg) from error

    @staticmethod
    def _decoded_sequence(content: Json, path: str) -> List[Json]:
        if not isinstance(content, list):
            msg = f"expected an array at {path}"
            raise ValueError(msg)

        return content

    @staticmethod
    def _decoded_value(content: Json, path: str) -> Value:
        if content is None or isinstance(content, (str, bool, int, float)):
            return content

        document = JsonObject(content, path)
        kind = document.string("kind")

        if kind == "datetime":
            return JsonObject._decoded_datetime(document)

        if kind == "timedelta":
            return JsonObject._decoded_timedelta(document)

        if kind == "float":
            return JsonObject._decoded_non_finite(document.string("value"), path)

        msg = f"expected a value at {path}"
        raise ValueError(msg)


def encode_float(number: float) -> FloatDocument:
    """Converts a float to its JSON form.

    Args:
        number (float): The float to convert.

    Returns:
        FloatDocument: The float itself if it is finite, otherwise its text in
            a tagged object.
    """
    if not math.isfinite(number):
        return {"kind": "float", "value": str(number)}

    return number


def encode_value(value: Value) -> ValueDocument:
    """Converts a value to its JSON form.

    Args:
        value (Value): The value to convert.

    Returns:
        ValueDocument: The value itself if JSON has its type, otherwise a
            tagged object.
    """
    if isinstance(value, datetime):
        return encode_datetime(value)

    if isinstance(value, timedelta):
        return {
            "kind": "timedelta",
            "days": value.days,
            "seconds": value.seconds,
            "microseconds": value.microseconds,
        }

    if isinstance(value, float):
        return encode_float(value)

    return value


def encode_datetime(value: datetime) -> DateTimeDocument:
    """Converts a datetime to its JSON form.

    Args:
        value (datetime): The datetime to convert.

    Returns:
        DateTimeDocument: The parts of the datetime and its offset from UTC.
    """
    offset = value.utcoffset()

    return {
        "kind": "datetime",
        "year": value.year,
        "month": value.month,
        "day": value.day,
        "hour": value.hour,
        "minute": value.minute,
        "second": value.second,
        "microsecond": value.microsecond,
        "offset": None if offset is None else int(offset.total_seconds()),
    }
