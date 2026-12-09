"""The report of an evaluation run: the outline with its results, and the steps."""

from __future__ import annotations

import json
from pathlib import Path
from typing import (
    TYPE_CHECKING,
    Dict,
    List,
    Mapping,
    Optional,
    Sequence,
    Set,
    Union,
)

from medrecords.evaluation._json import (
    ReportDocument,
    copy_details,
    decode_details,
    encode_details,
)
from medrecords.evaluation.entry import (
    Entry,
    Failure,
    NotComputed,
    ResultRecord,
    SectionEntry,
    StepRecord,
    _under,
    entry_at,
)
from medrecords.evaluation.values._json import (
    JsonObject,
    encode_datetime,
    encode_value,
)

if TYPE_CHECKING:
    import os
    from datetime import datetime, timedelta

    from graphrecords import Value

    from medrecords.evaluation.analytic import Detail
    from medrecords.evaluation.values.reference import EntryPath


def _check_paths(results: Sequence[ResultRecord]) -> None:
    paths: Set[EntryPath] = set()

    for result in results:
        if result.path in paths:
            msg = f"two results of the report are recorded at {result.path!r}"
            raise ValueError(msg)

        paths.add(result.path)


class Report:
    """The report of one run.

    A report holds the record of every result of the evaluation, the outline
    with an entry where a section shows a result, the steps that computed an
    analytic, and the medrecords version of the run. Every output reads the
    report.
    """

    _name: str
    _kind: Optional[str]
    _parameters: Dict[str, Detail]
    _keys: List[Value]
    _description: Optional[str]
    _entries: List[Entry]
    _results: List[ResultRecord]
    _steps: List[StepRecord]
    _started_at: datetime
    _duration: timedelta
    _version: str

    def __init__(
        self,
        name: str,
        description: Optional[str],
        entries: Sequence[Entry],
        results: Sequence[ResultRecord],
        steps: Sequence[StepRecord],
        started_at: datetime,
        duration: timedelta,
        *,
        version: str,
        kind: Optional[str] = None,
        parameters: Optional[Mapping[str, Detail]] = None,
        keys: Sequence[Value] = (),
    ) -> None:
        """Initializes a report.

        A ValueError is raised if two records of the report have the same path,
        the record of a result entry is not one of the records of the report,
        its path is not where the entry stands, or it has no result under the
        keys of the entry.

        Args:
            name (str): The name of the evaluation that ran.
            description (Optional[str]): The text under the name, if any.
            entries (Sequence[Entry]): The entries of the members of the
                evaluation, in the order of its outline.
            results (Sequence[ResultRecord]): The record of every result of the
                evaluation, in the order of its outline.
            steps (Sequence[StepRecord]): The steps of the evaluation that
                compute an analytic, every step after the steps it reads.
            started_at (datetime): When the run started.
            duration (timedelta): How long the run took.
            version (str): The medrecords version of the run.
            kind (Optional[str]): The kind of report, which an output shows
                above the name, or None for none. Defaults to None.
            parameters (Optional[Mapping[str, Detail]]): What the evaluation was
                configured with. Defaults to None.
            keys (Sequence[Value]): The keys that name the same series in every
                result, in the order an output gives them its colours. Defaults
                to no keys.
        """
        self._name = name
        self._kind = kind
        self._parameters = {} if parameters is None else copy_details(parameters)
        self._keys = list(keys)
        self._description = description
        self._entries = list(entries)
        self._results = list(results)
        self._steps = list(steps)
        self._started_at = started_at
        self._duration = duration
        self._version = version

        _check_paths(self._results)
        self._check_records(self._entries, (), of_key=False)

    def _check_records(
        self, entries: Sequence[Entry], path: EntryPath, *, of_key: bool
    ) -> None:
        for entry in entries:
            if isinstance(entry, SectionEntry):
                inside = path if of_key else (*path, entry.name)
                self._check_records(entry.entries, inside, of_key=entry.by_key)
                continue

            record = entry.record

            if not any(record is result for result in self._results):
                msg = f"the record of {entry!r} is not one of the report"
                raise ValueError(msg)

            place = (*path, entry.name)

            if record.path != place:
                msg = (
                    f"{entry!r} stands at {place!r}, but its record at {record.path!r}"
                )
                raise ValueError(msg)

            try:
                _under(record.result, entry.keys)
            except KeyError as error:
                msg = f"{entry!r} shows no part of its record: {error.args[0]}"
                raise ValueError(msg) from error

    @classmethod
    def from_json(cls, path: Union[str, os.PathLike[str]]) -> Report:
        """Reads a report from a JSON file written by to_json.

        Args:
            path (Union[str, os.PathLike[str]]): The path of the file to read.

        Returns:
            Report: The report stored in the file.
        """
        return cls.from_json_string(Path(path).read_text(encoding="utf-8"))

    @classmethod
    def from_json_string(cls, text: str) -> Report:
        """Reads a report from JSON text given by to_json_string.

        Args:
            text (str): The JSON text.

        Returns:
            Report: The report the text holds.
        """
        return cls._from_document(JsonObject(json.loads(text), "report"))

    @classmethod
    def _from_document(cls, document: JsonObject) -> Report:
        results = [
            ResultRecord._from_document(
                JsonObject(result, f"{document.path}.results[{index}]")
            )
            for index, result in enumerate(document.sequence("results"))
        ]
        _check_paths(results)
        records = {result.path: result for result in results}

        return cls(
            document.string("name"),
            document.optional_string("description"),
            SectionEntry._entries_from_document(document, records, (), by_key=False),
            results,
            [
                StepRecord._from_document(
                    JsonObject(step, f"{document.path}.steps[{index}]")
                )
                for index, step in enumerate(document.sequence("steps"))
            ],
            JsonObject._decoded_datetime(document.document("started_at")),
            JsonObject._decoded_duration(
                document.number("duration"), "report.duration"
            ),
            version=document.string("medrecords"),
            kind=document.optional_string("kind"),
            parameters=decode_details(document, "parameters"),
            keys=[
                JsonObject._decoded_value(key, f"{document.path}.keys[{index}]")
                for index, key in enumerate(document.sequence("keys"))
            ],
        )

    def to_json(self, path: Union[str, os.PathLike[str]]) -> None:
        """Writes the report to a JSON file.

        Args:
            path (Union[str, os.PathLike[str]]): The path of the file to write.
        """
        Path(path).write_text(self.to_json_string(), encoding="utf-8")

    def to_json_string(self) -> str:
        """Gives the report as JSON text.

        Returns:
            str: The JSON text, which from_json_string reads back.
        """
        return json.dumps(self._to_document(), indent=2, allow_nan=False)

    def _to_document(self) -> ReportDocument:
        return {
            "medrecords": self._version,
            "name": self.name,
            "kind": self._kind,
            "description": self.description,
            "parameters": encode_details(self._parameters),
            "keys": [encode_value(key) for key in self._keys],
            "started_at": encode_datetime(self._started_at),
            "duration": self._duration.total_seconds(),
            "steps": [step._to_document() for step in self._steps],
            "results": [result._to_document() for result in self._results],
            "entries": [entry._to_document() for entry in self.entries],
        }

    @property
    def name(self) -> str:
        """The name of the evaluation that ran.

        Returns:
            str: The name of the report.
        """
        return self._name

    @property
    def kind(self) -> Optional[str]:
        """The kind of report.

        Returns:
            Optional[str]: The kind, or None for none.
        """
        return self._kind

    @property
    def description(self) -> Optional[str]:
        """The text under the name of the report.

        Returns:
            Optional[str]: The description, or None for none.
        """
        return self._description

    @property
    def parameters(self) -> Dict[str, Detail]:
        """What the evaluation was configured with.

        Returns:
            Dict[str, Detail]: The parameters by name.
        """
        return copy_details(self._parameters)

    @property
    def keys(self) -> List[Value]:
        """The keys that name the same series in every result.

        Returns:
            List[Value]: The keys, in the order of the colours.
        """
        return list(self._keys)

    @property
    def entries(self) -> List[Entry]:
        """The entries of the members of the evaluation.

        Returns:
            List[Entry]: The entries, in the order of the outline.
        """
        return list(self._entries)

    @property
    def results(self) -> List[ResultRecord]:
        """The record of every result of the evaluation.

        Returns:
            List[ResultRecord]: The records, in the order of the outline. The
                entries of a result hold its record.
        """
        return list(self._results)

    @property
    def steps(self) -> List[StepRecord]:
        """The steps of the evaluation that compute an analytic.

        Returns:
            List[StepRecord]: The steps, every step after the steps it reads. A
                result and the cause of a result without a value name a step by
                its position here.
        """
        return list(self._steps)

    @property
    def started_at(self) -> datetime:
        """When the run started.

        Returns:
            datetime: The start of the run, in local time with its offset from
                UTC when a run recorded it.
        """
        return self._started_at

    @property
    def duration(self) -> timedelta:
        """How long the run took.

        Returns:
            timedelta: From the start of the run to the end of its last step.
        """
        return self._duration

    @property
    def version(self) -> str:
        """The medrecords version of the run.

        Returns:
            str: The version.
        """
        return self._version

    def entry(self, name: Value, *path: Value) -> Entry:
        """Reads an entry of the report by the names that lead to it.

        In a section by key, the name of the section of a key is the key. The
        sections of the keys, and the entries of any section, are listed by the
        entries of its entry. A KeyError is raised if a name on the path names no
        entry.

        Args:
            name (Value): The name of a member of the evaluation.
            *path (Value): The names from that member down to the entry.

        Returns:
            Entry: The entry.
        """
        return entry_at(self._entries, name, *path)

    def failure(self, cause: NotComputed) -> Failure:
        """Reads the failure that left a result without a value.

        A ValueError is raised if the report holds no such failure.

        Args:
            cause (NotComputed): The cause a result of this report names.

        Returns:
            Failure: What the step raised.
        """
        return self._steps[cause.step].failure(cause.keys)

    def __eq__(self, other: object) -> bool:
        """Compares the Report with another one by its contents.

        Args:
            other (object): The object to compare against.

        Returns:
            bool: True if both have the same name, description, entries, results, kind,
                parameters, keys and version, and steps that differ at most in
                how long they took. When a run started and how long it took is
                not compared.
        """
        if not isinstance(other, Report):
            return NotImplemented

        return (
            self._name == other._name
            and self._description == other._description
            and self._entries == other._entries
            and self._results == other._results
            and self._steps == other._steps
            and self._kind == other._kind
            and self._parameters == other._parameters
            and self._keys == other._keys
            and self._version == other._version
        )

    def __repr__(self) -> str:
        """Returns the string representation of the Report.

        Returns:
            str: The name and the number of entries in the report.
        """
        return f"Report({self.name!r}, entries={len(self.entries)})"
