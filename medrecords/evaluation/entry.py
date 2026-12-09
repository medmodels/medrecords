"""The entries of a report and the records of the steps of a run."""

from __future__ import annotations

from enum import Enum
from traceback import format_exception
from typing import (
    TYPE_CHECKING,
    Callable,
    Dict,
    Final,
    List,
    Mapping,
    Optional,
    Sequence,
    Tuple,
    TypeAlias,
    Union,
)

from medrecords.evaluation._json import (
    FailureDocument,
    KeyedResultDocument,
    KeyedResultsDocument,
    NotComputedDocument,
    ResultDocument,
    ResultEntryDocument,
    ResultRecordDocument,
    SectionDocument,
    StepDocument,
    StepRunDocument,
    copy_details,
    decode_details,
    encode_details,
)
from medrecords.evaluation.query.grouped import GroupedValue
from medrecords.evaluation.values._json import Json, JsonObject, encode_value
from medrecords.evaluation.values.chart import (
    Arrangement,
    Counts,
    Curve,
    Intervals,
    Matrix,
    Scatter,
)
from medrecords.evaluation.values.distribution import Histogram
from medrecords.evaluation.values.measurement import Assessment, Measurement
from medrecords.evaluation.values.plot import Plot
from medrecords.evaluation.values.table import Table
from medrecords.evaluation.values.text import (
    Text,
    _copy_paragraph,
    _decoded_paragraph,
    _encode_paragraph,
)

if TYPE_CHECKING:
    from datetime import timedelta

    from graphrecords import Value

    from medrecords.evaluation.analytic import Detail, RecordedValue, ReportValue
    from medrecords.evaluation.values._json import ParagraphDocument
    from medrecords.evaluation.values.reference import EntryPath
    from medrecords.evaluation.values.text import Paragraph


#: A type alias for the keys of the eaches a step is computed under, from the
#: outermost each inwards; empty for a step outside every each.
Keys: TypeAlias = Tuple["Value", ...]


class NoResultError(LookupError):
    """Raised when a result that has no value is read."""


class Layout(Enum):
    """Enumeration of how an output sets a section.

    A headed section has a heading of its own. An inline section has no heading,
    and its entries are set as part of its parent section; it still keeps their
    names apart. An appendix section is detail that an output keeps away from the
    main flow and refers to. A hidden section is in the data of the report and
    shown by no output.
    """

    Headed = "headed"
    Inline = "inline"
    Appendix = "appendix"
    Hidden = "hidden"


#: How each kind of report value is read back from its JSON form.
_DECODERS: Final[Dict[str, Callable[[JsonObject], ReportValue]]] = {
    "table": Table._from_document,
    "text": Text._from_document,
    "plot": Plot._from_document,
    "measurement": Measurement._from_document,
    "assessment": Assessment._from_document,
    "histogram": Histogram._from_document,
    "counts": Counts._from_document,
    "scatter": Scatter._from_document,
    "curve": Curve._from_document,
    "intervals": Intervals._from_document,
    "matrix": Matrix._from_document,
}


def _decoded_result(content: Json, path: str) -> Union[ReportValue, NotComputed]:
    if not isinstance(content, dict):
        return JsonObject._decoded_value(content, path)

    document = JsonObject(content, path)
    kind = document.string("kind")

    if kind == "not_computed":
        return NotComputed._from_document(document)

    if kind == "failure":
        return Failure._from_document(document)

    decoder = _DECODERS.get(kind)

    if decoder is None:
        return JsonObject._decoded_value(content, path)

    return decoder(document)


def _encode_result(
    result: Union[ReportValue, NotComputed],
) -> Union[ResultDocument, NotComputedDocument]:
    if isinstance(
        result,
        (
            Table,
            Text,
            Plot,
            Measurement,
            Assessment,
            Histogram,
            Counts,
            Scatter,
            Curve,
            Intervals,
            Matrix,
            Failure,
            NotComputed,
        ),
    ):
        return result._to_document()

    return encode_value(result)


def _optional_paragraph(paragraph: Optional[Paragraph]) -> Optional[Paragraph]:
    return None if paragraph is None else _copy_paragraph(paragraph)


def _encode_description(
    description: Optional[Paragraph],
) -> Optional[ParagraphDocument]:
    return None if description is None else _encode_paragraph(description)


def _decoded_description(document: JsonObject) -> Optional[Paragraph]:
    content = document.content("description")

    if content is None:
        return None

    return _decoded_paragraph(content, f"{document.path}.description")


def _decoded_keys(document: JsonObject) -> Keys:
    return tuple(
        JsonObject._decoded_value(key, f"{document.path}.keys[{index}]")
        for index, key in enumerate(document.sequence("keys"))
    )


class Failure:
    """The exception a failed analytic raised."""

    _exception_type: str
    _message: str
    _traceback: str

    def __init__(self, exception_type: str, message: str, traceback: str) -> None:
        """Initializes a failure.

        Args:
            exception_type (str): The qualified name of the exception class.
            message (str): The message of the exception.
            traceback (str): The formatted traceback.
        """
        self._exception_type = exception_type
        self._message = message
        self._traceback = traceback

    @classmethod
    def _from_exception(cls, error: BaseException) -> Failure:
        exception_type = type(error)

        return cls(
            f"{exception_type.__module__}.{exception_type.__qualname__}",
            str(error),
            "".join(format_exception(exception_type, error, error.__traceback__)),
        )

    @classmethod
    def _from_document(cls, document: JsonObject) -> Failure:
        return cls(
            document.string("exception_type"),
            document.string("message"),
            document.string("traceback"),
        )

    def _to_document(self) -> FailureDocument:
        return {
            "kind": "failure",
            "exception_type": self._exception_type,
            "message": self._message,
            "traceback": self._traceback,
        }

    @property
    def exception_type(self) -> str:
        """The qualified name of the exception class.

        Returns:
            str: The module and qualified name of the exception class.
        """
        return self._exception_type

    @property
    def message(self) -> str:
        """The message of the exception.

        Returns:
            str: The message of the exception.
        """
        return self._message

    @property
    def traceback(self) -> str:
        """The formatted traceback of the exception.

        Returns:
            str: The formatted traceback.
        """
        return self._traceback

    def __eq__(self, other: object) -> bool:
        """Compares the Failure with another one by its contents.

        Args:
            other (object): The object to compare against.

        Returns:
            bool: True if both have the same exception type, message and
                traceback, otherwise False.
        """
        if not isinstance(other, Failure):
            return NotImplemented

        return (
            self._exception_type == other._exception_type
            and self._message == other._message
            and self._traceback == other._traceback
        )

    def __repr__(self) -> str:
        """Returns the string representation of the Failure.

        Returns:
            str: The exception type and message of the Failure.
        """
        return f"Failure({self._exception_type}: {self._message})"


class NotComputed:
    """A result without a value, with the computation that failed as its cause.

    The cause is the run of a step that raised: the index of the step among the
    steps of the report, and the keys the step was computed under, which are
    empty for a step outside every each.
    """

    _step: int
    _keys: Keys

    def __init__(self, step: int, keys: Keys = ()) -> None:
        """Initializes a result without a value.

        Args:
            step (int): The index of the step that raised.
            keys (Keys): The keys the step was computed under when it
                raised, from the outermost each inwards. Defaults to no keys.
        """
        self._step = step
        self._keys = keys

    @classmethod
    def _from_document(cls, document: JsonObject) -> NotComputed:
        return cls(document.integer("step"), _decoded_keys(document))

    def _to_document(self) -> NotComputedDocument:
        return {
            "kind": "not_computed",
            "step": self._step,
            "keys": [encode_value(key) for key in self._keys],
        }

    @property
    def step(self) -> int:
        """The index of the step that raised.

        Returns:
            int: The index among the steps of the report.
        """
        return self._step

    @property
    def keys(self) -> Keys:
        """The keys the step was computed under when it raised.

        Returns:
            Keys: The keys, from the outermost each inwards.
        """
        return self._keys

    def __eq__(self, other: object) -> bool:
        """Compares the NotComputed with another one by its cause.

        Args:
            other (object): The object to compare against.

        Returns:
            bool: True if both name the same step and keys, otherwise False.
        """
        if not isinstance(other, NotComputed):
            return NotImplemented

        return self._step == other._step and self._keys == other._keys

    def __hash__(self) -> int:
        """Hashes the NotComputed by its cause.

        Returns:
            int: The hash.
        """
        return hash((self._step, self._keys))

    def __repr__(self) -> str:
        """Returns the string representation of the NotComputed.

        Returns:
            str: The step and the keys of the cause.
        """
        return f"NotComputed(step={self._step}, keys={self._keys!r})"


class StepRun:
    """One computation of a step: once, or once under the keys of an each."""

    _keys: Keys
    _duration: timedelta
    _failure: Optional[Failure]

    def __init__(
        self, keys: Keys, duration: timedelta, failure: Optional[Failure]
    ) -> None:
        """Initializes the run of a step.

        Args:
            keys (Keys): The keys the step was computed under, from the
                outermost each inwards; empty for a step outside every each.
            duration (timedelta): How long the computation took.
            failure (Optional[Failure]): The failure it ended with, or None if
                it completed.
        """
        self._keys = keys
        self._duration = duration
        self._failure = failure

    @classmethod
    def _from_document(cls, document: JsonObject) -> StepRun:
        failure = document.optional_document("failure")

        return cls(
            _decoded_keys(document),
            JsonObject._decoded_duration(
                document.number("duration"), f"{document.path}.duration"
            ),
            None if failure is None else Failure._from_document(failure),
        )

    def _to_document(self) -> StepRunDocument:
        failure = self._failure

        return {
            "keys": [encode_value(key) for key in self._keys],
            "duration": self._duration.total_seconds(),
            "failure": None if failure is None else failure._to_document(),
        }

    @property
    def keys(self) -> Keys:
        """The keys the step was computed under.

        Returns:
            Keys: The keys, from the outermost each inwards.
        """
        return self._keys

    @property
    def duration(self) -> timedelta:
        """How long the computation took.

        Returns:
            timedelta: The duration.
        """
        return self._duration

    @property
    def failure(self) -> Optional[Failure]:
        """How the computation ended.

        Returns:
            Optional[Failure]: The failure, or None if the computation completed.
        """
        return self._failure

    def __eq__(self, other: object) -> bool:
        """Compares the StepRun with another one by what was computed.

        Args:
            other (object): The object to compare against.

        Returns:
            bool: True if both have the same keys and failure, otherwise False.
                How long a computation took is not compared.
        """
        if not isinstance(other, StepRun):
            return NotImplemented

        return self._keys == other._keys and self._failure == other._failure

    def __repr__(self) -> str:
        """Returns the string representation of the StepRun.

        Returns:
            str: The keys, how the computation ended and how long it took.
        """
        ending = "completed" if self._failure is None else "failed"
        return f"StepRun({self._keys!r}, {ending} in {self._duration})"


class StepRecord:
    """The record of one step that computes an analytic, reported or not."""

    _analytic: str
    _parameters: Dict[str, Detail]
    _inputs: List[int]
    _runs: List[StepRun]

    def __init__(
        self,
        analytic: str,
        parameters: Mapping[str, Detail],
        inputs: Sequence[int],
        runs: Sequence[StepRun],
    ) -> None:
        """Initializes the record of a step.

        Args:
            analytic (str): The module and name of the class of the analytic,
                or the name a function was given.
            parameters (Mapping[str, Detail]): What the analytic was configured
                with.
            inputs (Sequence[int]): The steps whose values the analytic was
                computed from, by their index among the steps of the report.
                Empty for a step computed from the inputs of the evaluation or
                from given values only.
            runs (Sequence[StepRun]): Every computation of the step, in the
                order they ran: one for a step outside every each, one per key
                for a step inside one, and none for a step that did not run
                because a step it reads had no value.
        """
        self._analytic = analytic
        self._parameters = copy_details(parameters)
        self._inputs = list(inputs)
        self._runs = list(runs)

    @classmethod
    def _from_document(cls, document: JsonObject) -> StepRecord:
        return cls(
            document.string("analytic"),
            decode_details(document, "parameters"),
            [
                JsonObject._decoded_integer(index, f"{document.path}.inputs")
                for index in document.sequence("inputs")
            ],
            [
                StepRun._from_document(
                    JsonObject(run, f"{document.path}.runs[{index}]")
                )
                for index, run in enumerate(document.sequence("runs"))
            ],
        )

    def _to_document(self) -> StepDocument:
        return {
            "analytic": self._analytic,
            "parameters": encode_details(self._parameters),
            "inputs": list(self._inputs),
            "runs": [run._to_document() for run in self._runs],
        }

    @property
    def analytic(self) -> str:
        """The analytic the step computes.

        Returns:
            str: The module and name of the class of the analytic, or the name
                a function was given.
        """
        return self._analytic

    @property
    def parameters(self) -> Dict[str, Detail]:
        """What the analytic was configured with.

        Returns:
            Dict[str, Detail]: The parameters by name.
        """
        return copy_details(self._parameters)

    @property
    def inputs(self) -> List[int]:
        """The steps whose values the analytic was computed from.

        Returns:
            List[int]: The indices of those steps among the steps of the report.
        """
        return list(self._inputs)

    @property
    def runs(self) -> List[StepRun]:
        """Every computation of the step.

        Returns:
            List[StepRun]: The runs, in the order they ran.
        """
        return list(self._runs)

    def failure(self, keys: Keys) -> Failure:
        """Gives the failure of the computation of the step under keys.

        Args:
            keys (Keys): The keys the step was computed under.

        Returns:
            Failure: What the step raised under the keys.

        Raises:
            ValueError: If the step did not fail under the keys.
        """
        for run in self._runs:
            if run.keys == keys and run.failure is not None:
                return run.failure

        msg = f"{self._analytic} did not fail under {keys!r}"
        raise ValueError(msg)

    def __eq__(self, other: object) -> bool:
        """Compares the StepRecord with another one by its contents.

        Args:
            other (object): The object to compare against.

        Returns:
            bool: True if both have the same analytic, parameters, inputs and
                runs, otherwise False.
        """
        if not isinstance(other, StepRecord):
            return NotImplemented

        return (
            self._analytic == other._analytic
            and self._parameters == other._parameters
            and self._inputs == other._inputs
            and self._runs == other._runs
        )

    def __repr__(self) -> str:
        """Returns the string representation of the StepRecord.

        Returns:
            str: The analytic and the number of runs of the step.
        """
        return f"StepRecord({self._analytic!r}, runs={len(self._runs)})"


class KeyedResult:
    """The result under one key."""

    _key: Value
    _result: Union[ReportValue, NotComputed, KeyedResults]

    def __init__(
        self, key: Value, result: Union[ReportValue, NotComputed, KeyedResults]
    ) -> None:
        """Initializes a keyed result.

        Args:
            key (Value): The key.
            result (Union[ReportValue, NotComputed, KeyedResults]): The value
                under the key, the cause it has none, or the results of the
                next level of keys.
        """
        self._key = key
        self._result = result

    @classmethod
    def _from_document(cls, document: JsonObject) -> KeyedResult:
        return cls(
            JsonObject._decoded_value(document.content("key"), f"{document.path}.key"),
            _decoded_recorded(document.content("result"), f"{document.path}.result"),
        )

    def _to_document(self) -> KeyedResultDocument:
        return {
            "key": encode_value(self._key),
            "result": _encode_recorded(self._result),
        }

    @property
    def key(self) -> Value:
        """The key of the result.

        Returns:
            Value: The key.
        """
        return self._key

    @property
    def result(self) -> Union[ReportValue, NotComputed, KeyedResults]:
        """The result under the key.

        Returns:
            Union[ReportValue, NotComputed, KeyedResults]: The value, the
                cause it has none, or the results of the next level of keys.
        """
        return self._result

    def __eq__(self, other: object) -> bool:
        """Compares the KeyedResult with another one by its contents.

        Args:
            other (object): The object to compare against.

        Returns:
            bool: True if both have the same key and result, otherwise False.
        """
        if not isinstance(other, KeyedResult):
            return NotImplemented

        return self._key == other._key and self._result == other._result

    def __repr__(self) -> str:
        """Returns the string representation of the KeyedResult.

        Returns:
            str: The key and the result.
        """
        return f"KeyedResult({self._key!r}, {self._result!r})"


class KeyedResults:
    """The results of one level of keys, one per key."""

    _grouped: bool
    _results: List[KeyedResult]

    def __init__(
        self, results: Sequence[KeyedResult], *, grouped: bool = False
    ) -> None:
        """Initializes the results of a level of keys.

        Args:
            results (Sequence[KeyedResult]): The result of every key, in the
                order of the keys.
            grouped (bool): Whether the level was a level of a grouped value.
                Defaults to False.
        """
        self._grouped = grouped
        self._results = list(results)

    @classmethod
    def _from_document(cls, document: JsonObject) -> KeyedResults:
        return cls(
            [
                KeyedResult._from_document(
                    JsonObject(keyed, f"{document.path}.results[{index}]")
                )
                for index, keyed in enumerate(document.sequence("results"))
            ],
            grouped=document.boolean("grouped"),
        )

    def _to_document(self) -> KeyedResultsDocument:
        return {
            "kind": "by_key",
            "grouped": self._grouped,
            "results": [keyed._to_document() for keyed in self._results],
        }

    @property
    def grouped(self) -> bool:
        """Whether the level was a level of a grouped value.

        Returns:
            bool: True if the level is read back as a grouped value, otherwise
                False.
        """
        return self._grouped

    @property
    def results(self) -> List[KeyedResult]:
        """The result of every key.

        Returns:
            List[KeyedResult]: The results, in the order of the keys.
        """
        return list(self._results)

    def __eq__(self, other: object) -> bool:
        """Compares the KeyedResults with others by their contents.

        Args:
            other (object): The object to compare against.

        Returns:
            bool: True if both are grouped alike and have the same results,
                otherwise False.
        """
        if not isinstance(other, KeyedResults):
            return NotImplemented

        return self._grouped == other._grouped and self._results == other._results

    def __repr__(self) -> str:
        """Returns the string representation of the KeyedResults.

        Returns:
            str: The results, and whether the level was grouped.
        """
        return f"KeyedResults({self._results!r}, grouped={self._grouped!r})"


def _decoded_recorded(
    content: Json, path: str
) -> Union[ReportValue, NotComputed, KeyedResults]:
    if isinstance(content, dict) and content.get("kind") == "by_key":
        return KeyedResults._from_document(JsonObject(content, path))

    return _decoded_result(content, path)


def _encode_recorded(
    result: Union[ReportValue, NotComputed, KeyedResults],
) -> Union[ResultDocument, NotComputedDocument, KeyedResultsDocument]:
    if isinstance(result, KeyedResults):
        return result._to_document()

    return _encode_result(result)


def _under(
    result: Union[ReportValue, NotComputed, KeyedResults], keys: Sequence[Value]
) -> Union[ReportValue, NotComputed, KeyedResults]:
    for key in keys:
        if not isinstance(result, KeyedResults):
            msg = f"{result!r} has no results by key"
            raise KeyError(msg)

        result = next(
            (keyed._result for keyed in result._results if keyed._key == key), None
        )

        if result is None:
            msg = f"cannot find a result under {key!r}"
            raise KeyError(msg)

    return result


def _read_value(
    result: Union[ReportValue, NotComputed, KeyedResults],
    name: Value,
    keys: Tuple[Value, ...],
) -> RecordedValue:
    if isinstance(result, NotComputed):
        under = f" under {', '.join(map(repr, keys))}" if keys else ""
        msg = f"{name!r} was not computed{under}"
        raise NoResultError(msg)

    if not isinstance(result, KeyedResults):
        return result

    values = {
        keyed._key: _read_value(keyed._result, name, (*keys, keyed._key))
        for keyed in result._results
    }

    return GroupedValue(values) if result._grouped else values


class ResultRecord:
    """The record of a result: its place in the outline and its whole value.

    The value is recorded once, as the step gave it, whatever sections by key
    show it in parts.
    """

    _path: EntryPath
    _title: Optional[str]
    _description: Optional[Paragraph]
    _steps: List[int]
    _result: Union[ReportValue, NotComputed, KeyedResults]
    _arrangement: Optional[Arrangement]
    _rows: Optional[int]

    def __init__(
        self,
        path: Sequence[Value],
        title: Optional[str],
        description: Optional[Paragraph],
        steps: Sequence[int],
        result: Union[ReportValue, NotComputed, KeyedResults],
        *,
        arrangement: Optional[Arrangement] = None,
        rows: Optional[int] = None,
    ) -> None:
        """Initializes the record of a result.

        Args:
            path (Sequence[Value]): The names of the members of the outline from
                the outermost section down to the result.
            title (Optional[str]): The caption of the result, or None for none.
            description (Optional[Paragraph]): The text that explains the
                result, or None.
            steps (Sequence[int]): The steps whose analytics made the value, by
                their index among the steps of the report: one for the value of
                an analytic, several for a value joined of several, and none for
                a given value.
            result (Union[ReportValue, NotComputed, KeyedResults]): The value,
                the cause it has none, or the results by key, one level per
                level of keys of the value.
            arrangement (Optional[Arrangement]): How an output draws the results
                of several keys, or None to let every output choose. Defaults
                to None.
            rows (Optional[int]): How many rows, from the first, an output
                shows of a table, of counts or of intervals, or None for every
                row. Defaults to None.
        """
        self._path = tuple(path)
        self._title = title
        self._description = _optional_paragraph(description)
        self._steps = list(steps)
        self._result = result
        self._arrangement = arrangement
        self._rows = rows

    @classmethod
    def _from_document(cls, document: JsonObject) -> ResultRecord:
        return cls(
            [
                JsonObject._decoded_value(name, f"{document.path}.path[{index}]")
                for index, name in enumerate(document.sequence("path"))
            ],
            document.optional_string("title"),
            _decoded_description(document),
            [
                JsonObject._decoded_integer(index, f"{document.path}.steps")
                for index in document.sequence("steps")
            ],
            _decoded_recorded(document.content("result"), f"{document.path}.result"),
            arrangement=document.optional_member("arrangement", Arrangement),
            rows=document.optional_integer("rows"),
        )

    def _to_document(self) -> ResultRecordDocument:
        arrangement = self._arrangement

        return {
            "path": [encode_value(name) for name in self._path],
            "title": self._title,
            "description": _encode_description(self._description),
            "steps": list(self._steps),
            "arrangement": None if arrangement is None else arrangement.value,
            "rows": self._rows,
            "result": _encode_recorded(self._result),
        }

    @property
    def path(self) -> EntryPath:
        """The names that lead to the result in the outline.

        Returns:
            EntryPath: The names of the members from the outermost section down
                to the result, without keys.
        """
        return self._path

    @property
    def title(self) -> Optional[str]:
        """The caption of the result.

        Returns:
            Optional[str]: The title, or None for a result without a caption.
        """
        return self._title

    @property
    def description(self) -> Optional[Paragraph]:
        """The text that explains the result.

        Returns:
            Optional[Paragraph]: The description, or None.
        """
        return _optional_paragraph(self._description)

    @property
    def steps(self) -> List[int]:
        """The steps whose analytics made the value.

        Returns:
            List[int]: Their indices among the steps of the report: one for the
                value of an analytic, several for a value joined of several,
                and none for a given value.
        """
        return list(self._steps)

    @property
    def arrangement(self) -> Optional[Arrangement]:
        """How an output draws the results of several keys.

        Returns:
            Optional[Arrangement]: The arrangement, or None to let every output
                choose.
        """
        return self._arrangement

    @property
    def rows(self) -> Optional[int]:
        """How many rows, from the first, an output shows.

        Returns:
            Optional[int]: The number of rows, or None for every row.
        """
        return self._rows

    @property
    def result(self) -> Union[ReportValue, NotComputed, KeyedResults]:
        """The whole result as it is recorded.

        Returns:
            Union[ReportValue, NotComputed, KeyedResults]: The value, the
                cause it has none, or the results by key, one level per level
                of keys of the value.
        """
        return self._result

    def __eq__(self, other: object) -> bool:
        """Compares the ResultRecord with another one by its contents.

        Args:
            other (object): The object to compare against.

        Returns:
            bool: True if both have the same path, title, description, steps,
                result, arrangement and rows, otherwise False.
        """
        if not isinstance(other, ResultRecord):
            return NotImplemented

        return (
            self._path == other._path
            and self._title == other._title
            and self._description == other._description
            and self._steps == other._steps
            and self._result == other._result
            and self._arrangement == other._arrangement
            and self._rows == other._rows
        )

    def __repr__(self) -> str:
        """Returns the string representation of the ResultRecord.

        Returns:
            str: The path and the result.
        """
        return f"ResultRecord({self._path!r}, {self._result!r})"


class ResultEntry:
    """A result where a section shows it: its record and the keys of the part.

    Inside sections by key, the entry shows the part of the result under the
    keys of those sections, in the order of the levels of keys of the value.
    Every entry of one result holds the same record.
    """

    _record: ResultRecord
    _keys: Tuple[Value, ...]

    def __init__(self, record: ResultRecord, keys: Sequence[Value] = ()) -> None:
        """Initializes a result entry.

        Args:
            record (ResultRecord): The record of the result.
            keys (Sequence[Value]): The keys of the part of the result the entry
                shows, from the outermost level of keys of the value. Defaults
                to no keys, for the whole result.
        """
        self._record = record
        self._keys = tuple(keys)

    @classmethod
    def _from_document(
        cls,
        document: JsonObject,
        records: Mapping[EntryPath, ResultRecord],
        path: EntryPath,
    ) -> ResultEntry:
        name = JsonObject._decoded_value(
            document.content("name"), f"{document.path}.name"
        )
        record = records.get((*path, name))

        if record is None:
            msg = f"no result is recorded for the entry at {document.path}"
            raise ValueError(msg)

        return cls(
            record,
            [
                JsonObject._decoded_value(key, f"{document.path}.keys[{index}]")
                for index, key in enumerate(document.sequence("keys"))
            ],
        )

    def _to_document(self) -> ResultEntryDocument:
        return {
            "kind": "result",
            "name": encode_value(self.name),
            "keys": [encode_value(key) for key in self._keys],
        }

    @property
    def record(self) -> ResultRecord:
        """The record of the result.

        Returns:
            ResultRecord: The record, which every entry of the result shares.
        """
        return self._record

    @property
    def keys(self) -> Tuple[Value, ...]:
        """The keys of the part of the result the entry shows.

        Returns:
            Tuple[Value, ...]: The keys, from the outermost level of keys of the value.
        """
        return self._keys

    @property
    def name(self) -> Value:
        """The name the result is reported under.

        Returns:
            Value: The name in its section.
        """
        return self._record._path[-1]

    @property
    def title(self) -> Optional[str]:
        """The caption of the result.

        Returns:
            Optional[str]: The title, or None for a result without a caption.
        """
        return self._record.title

    @property
    def description(self) -> Optional[Paragraph]:
        """The text that explains the result.

        Returns:
            Optional[Paragraph]: The description, or None.
        """
        return self._record.description

    @property
    def steps(self) -> List[int]:
        """The steps whose analytics made the value.

        Returns:
            List[int]: Their indices among the steps of the report.
        """
        return self._record.steps

    @property
    def arrangement(self) -> Optional[Arrangement]:
        """How an output draws the results of several keys.

        Returns:
            Optional[Arrangement]: The arrangement, or None to let every output
                choose.
        """
        return self._record.arrangement

    @property
    def rows(self) -> Optional[int]:
        """How many rows, from the first, an output shows.

        Returns:
            Optional[int]: The number of rows, or None for every row.
        """
        return self._record.rows

    @property
    def result(self) -> Union[ReportValue, NotComputed, KeyedResults]:
        """The part of the result the entry shows.

        A KeyError is raised if the record has no result under the keys.

        Returns:
            Union[ReportValue, NotComputed, KeyedResults]: The value, the
                cause it has none, or the results by key.
        """
        return _under(self._record._result, self._keys)

    def value(self) -> RecordedValue:
        """Reads the value of the part of the result the entry shows.

        A KeyError is raised if the record has no result under the keys, and a
        NoResultError if the result, or the result under some keys, was not
        computed.

        Returns:
            RecordedValue: The value, or the values by key in the order of the
                keys, every level of keys that was a grouped value as a grouped
                value.
        """
        return _read_value(self.result, self.name, self._keys)

    def __eq__(self, other: object) -> bool:
        """Compares the ResultEntry with another one by its contents.

        Args:
            other (object): The object to compare against.

        Returns:
            bool: True if both have equal records and the same keys, otherwise
                False.
        """
        if not isinstance(other, ResultEntry):
            return NotImplemented

        return self._record == other._record and self._keys == other._keys

    def __repr__(self) -> str:
        """Returns the string representation of the ResultEntry.

        Returns:
            str: The name and the keys.
        """
        return f"ResultEntry({self.name!r}, keys={self._keys!r})"


class SectionEntry:
    """A section of a report, with its entries in the order of the outline.

    The entries of a section by key are sections, one per key, each named by its
    key and holding what the members gave for that key.
    """

    _name: Value
    _title: str
    _description: Optional[Paragraph]
    _entries: List[Entry]
    _layout: Layout
    _by_key: bool

    def __init__(
        self,
        name: Value,
        title: str,
        description: Optional[Paragraph],
        entries: Sequence[Entry],
        *,
        layout: Layout = Layout.Headed,
        by_key: bool = False,
    ) -> None:
        """Initializes a section entry.

        Args:
            name (Value): The name of the section among the members of its parent.
            title (str): The heading of the section.
            description (Optional[Paragraph]): The text under the heading, if
                any.
            entries (Sequence[Entry]): The entries of the section, in the order of
                the outline.
            layout (Layout): How an output sets the section. Defaults to
                Layout.Headed.
            by_key (bool): Whether every entry is the section of one key.
                Defaults to False.
        """
        self._name = name
        self._title = title
        self._description = _optional_paragraph(description)
        self._entries = list(entries)
        self._layout = layout
        self._by_key = by_key

    @classmethod
    def _from_document(
        cls,
        document: JsonObject,
        records: Mapping[EntryPath, ResultRecord],
        parent: EntryPath,
        *,
        of_key: bool,
    ) -> SectionEntry:
        name = JsonObject._decoded_value(
            document.content("name"), f"{document.path}.name"
        )
        by_key = document.boolean("by_key")
        path = parent if of_key else (*parent, name)

        return cls(
            name,
            document.string("title"),
            _decoded_description(document),
            cls._entries_from_document(document, records, path, by_key=by_key),
            layout=document.member("layout", Layout),
            by_key=by_key,
        )

    @staticmethod
    def _entries_from_document(
        document: JsonObject,
        records: Mapping[EntryPath, ResultRecord],
        path: EntryPath,
        *,
        by_key: bool,
    ) -> List[Entry]:
        entries: List[Entry] = []

        for index, item in enumerate(document.sequence("entries")):
            entry = JsonObject(item, f"{document.path}.entries[{index}]")
            kind = entry.string("kind")

            if kind == "result":
                entries.append(ResultEntry._from_document(entry, records, path))
            elif kind == "section":
                entries.append(
                    SectionEntry._from_document(entry, records, path, of_key=by_key)
                )
            else:
                msg = f"expected an entry at {entry.path}"
                raise ValueError(msg)

        return entries

    def _to_document(self) -> SectionDocument:
        return {
            "kind": "section",
            "name": encode_value(self._name),
            "title": self._title,
            "description": _encode_description(self._description),
            "layout": self._layout.value,
            "by_key": self._by_key,
            "entries": [entry._to_document() for entry in self._entries],
        }

    @property
    def name(self) -> Value:
        """The name of the section among the members of its parent.

        Returns:
            Value: The name.
        """
        return self._name

    @property
    def title(self) -> str:
        """The heading of the section.

        Returns:
            str: The title.
        """
        return self._title

    @property
    def description(self) -> Optional[Paragraph]:
        """The text under the heading.

        Returns:
            Optional[Paragraph]: The description, or None for none.
        """
        return _optional_paragraph(self._description)

    @property
    def layout(self) -> Layout:
        """How an output sets the section.

        Returns:
            Layout: The layout.
        """
        return self._layout

    @property
    def by_key(self) -> bool:
        """Whether the entries of the section are the sections of its keys.

        Returns:
            bool: True if every entry is the section of one key.
        """
        return self._by_key

    @property
    def entries(self) -> List[Entry]:
        """The entries of the section.

        Returns:
            List[Entry]: Every entry, in the order of the outline.
        """
        return list(self._entries)

    def entry(self, *path: Value) -> Entry:
        """Reads an entry below this section by the names that lead to it.

        In a section by key, the name of the section of a key is the key. A
        KeyError is raised if a name on the path names no entry.

        Args:
            *path (Value): The names from this section down to the entry.

        Returns:
            Entry: The entry.
        """
        return entry_at([self], self._name, *path)

    def __eq__(self, other: object) -> bool:
        """Compares the SectionEntry with another one by its contents.

        Args:
            other (object): The object to compare against.

        Returns:
            bool: True if both have the same name, title, description, layout,
                by-key flag and entries, otherwise False.
        """
        if not isinstance(other, SectionEntry):
            return NotImplemented

        return (
            self._name == other._name
            and self._title == other._title
            and self._description == other._description
            and self._layout == other._layout
            and self._by_key == other._by_key
            and self._entries == other._entries
        )

    def __repr__(self) -> str:
        """Returns the string representation of the SectionEntry.

        Returns:
            str: The name and the number of entries of the section.
        """
        return f"SectionEntry({self._name!r}, entries={len(self._entries)})"


#: A type alias for one entry of a report.
Entry: TypeAlias = Union[ResultEntry, SectionEntry]


def entry_at(entries: Sequence[Entry], name: Value, *path: Value) -> Entry:
    """Finds an entry by the names that lead to it.

    Args:
        entries (Sequence[Entry]): The entries to look in.
        name (Value): The name of the entry among them.
        *path (Value): The names from that entry down to the one to find.

    Returns:
        Entry: The entry.

    Raises:
        KeyError: If a name on the path names no entry.
    """
    named = [entry for entry in entries if entry.name == name]

    if not named:
        msg = f"cannot find entry {name!r}"
        raise KeyError(msg)

    if not path:
        return named[0]

    inside = named[0]._entries if isinstance(named[0], SectionEntry) else []

    return entry_at(inside, *path)
