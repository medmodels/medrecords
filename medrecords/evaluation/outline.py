"""The outline of an evaluation: what is reported, under which names, in which order."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import (
    TYPE_CHECKING,
    Any,
    Dict,
    Generic,
    Iterator,
    List,
    Mapping,
    Optional,
    Sequence,
    Tuple,
    TypeAlias,
    TypeVar,
    Union,
    overload,
)

from medrecords.evaluation._run import Partial
from medrecords.evaluation.by_key import ByKey
from medrecords.evaluation.entry import (
    Entry,
    Failure,
    KeyedResult,
    KeyedResults,
    Layout,
    NoResultError,
    NotComputed,
    ResultEntry,
    ResultRecord,
    SectionEntry,
    _read_value,
)
from medrecords.evaluation.query.grouped import GroupedValue
from medrecords.evaluation.step import IndexedStep, Key, Step
from medrecords.evaluation.values.chart import (
    Arrangement,
    Counts,
    Curve,
    Intervals,
    Scatter,
)
from medrecords.evaluation.values.distribution import Histogram
from medrecords.evaluation.values.reference import Reference
from medrecords.evaluation.values.table import Table

if TYPE_CHECKING:
    from graphrecords import Value

    from medrecords.evaluation._run import Plan, Run, Scope
    from medrecords.evaluation.entry import Keys
    from medrecords.evaluation.values.reference import EntryPath
    from medrecords.evaluation.values.text import Paragraph

ShownType = TypeVar("ShownType", covariant=True)

PlainType = TypeVar("PlainType")

KeyType = TypeVar("KeyType", bound="Value")

ValueType = TypeVar("ValueType")

#: A type alias for a value as an outline records it or reads it back. A report
#: read from a file holds values without the types of their steps, so the type of
#: such a value is not known to the type checker. That it is a report value is
#: checked where the result is constructed.
_Recorded: TypeAlias = Any

#: A type alias for the headings of the sections of the keys of a section by key:
#: the step of the heading by key, or that step indexed with keys of the sections
#: by key around the section.
Titles: TypeAlias = Union[Step[ByKey[KeyType, str]], IndexedStep[ByKey[KeyType, str]]]

#: A type alias for the value kinds of which an output can show the first rows.
_WithRows: TypeAlias = Union[Table, Counts, Intervals]

#: A type alias for the value kinds an output draws, several keys in one picture.
_Drawn: TypeAlias = Union[Counts, Intervals, Histogram, Scatter, Curve]

RowsType = TypeVar(
    "RowsType",
    bound=Union[_WithRows, ByKey[Any, _WithRows], ByKey[Any, ByKey[Any, _WithRows]]],
)

ArrangedType = TypeVar(
    "ArrangedType",
    bound=Union[ByKey[Any, _Drawn], ByKey[Any, ByKey[Any, _Drawn]]],
)

ArrangedRowsType = TypeVar(
    "ArrangedRowsType",
    bound=Union[
        ByKey[Any, Union[Counts, Intervals]],
        ByKey[Any, ByKey[Any, Union[Counts, Intervals]]],
    ],
)


class Result(Generic[ShownType]):
    """A step reported under a name.

    The value of the step is one report value, or report values by key, which an
    output shows together: the keys are the series of one chart or
    the columns of one table.
    """

    _name: Value
    _step: Step[object]
    _keys: Tuple[Key[Any], ...]
    _title: Optional[str]
    _description: Optional[Description]
    _arrangement: Optional[Arrangement]
    _rows: Optional[int]

    @overload
    def __init__(
        self: Result[PlainType],
        name: Value,
        step: Union[Step[PlainType], IndexedStep[PlainType]],
        title: Optional[str] = None,
        description: Optional[Description] = None,
    ) -> None: ...

    @overload
    def __init__(
        self: Result[RowsType],
        name: Value,
        step: Union[Step[RowsType], IndexedStep[RowsType]],
        title: Optional[str] = None,
        description: Optional[Description] = None,
        *,
        rows: Optional[int],
    ) -> None: ...

    @overload
    def __init__(
        self: Result[ArrangedType],
        name: Value,
        step: Union[Step[ArrangedType], IndexedStep[ArrangedType]],
        title: Optional[str] = None,
        description: Optional[Description] = None,
        *,
        arrangement: Arrangement,
    ) -> None: ...

    @overload
    def __init__(
        self: Result[ArrangedRowsType],
        name: Value,
        step: Union[Step[ArrangedRowsType], IndexedStep[ArrangedRowsType]],
        title: Optional[str] = None,
        description: Optional[Description] = None,
        *,
        arrangement: Arrangement,
        rows: Optional[int],
    ) -> None: ...

    def __init__(
        self,
        name: Value,
        step: Union[Step[object], IndexedStep[object]],
        title: Optional[str] = None,
        description: Optional[Description] = None,
        *,
        arrangement: Optional[Arrangement] = None,
        rows: Optional[int] = None,
    ) -> None:
        """Initializes a result.

        Args:
            name (Value): The name the step is reported under, different from
                the names of the other members of its section.
            step (Union[Step[object], IndexedStep[object]]): The step whose
                value is reported, or inside a section by key, the step
                indexed with keys of the sections by key around the result.
            title (Optional[str]): The caption of the result, or None for none.
                Where an output has to call a result without a caption
                something, it calls it by its name. Defaults to None.
            description (Optional[Description]): The text that explains the
                result, or None for none. Defaults to None.
            arrangement (Optional[Arrangement]): How an output draws the values
                of several keys, for a drawn kind by key, or None to let every
                output choose. Defaults to None.
            rows (Optional[int]): How many rows, from the first, an output shows
                of a table, of counts or of intervals, or None for every row.
                Every row stays in the report. Defaults to None.
        """
        self._name = name
        self._step, self._keys = _located(step)
        self._title = title
        self._description = description
        self._arrangement = arrangement
        self._rows = rows

    def __repr__(self) -> str:
        """Returns the string representation of the Result.

        Returns:
            str: The name of the Result.
        """
        return f"Result({self._name!r})"


class Section(Generic[ShownType]):
    """Results and sections under one name, shown in the order given.

    The layout says how an output sets the section: with a heading of its own,
    inline without one, as an appendix away from the main flow, or hidden, which
    is in the data of the report and shown by no output.
    """

    _name: Value
    _members: List[Member]
    _title: Optional[str]
    _description: Optional[Description]
    _layout: Layout

    def __init__(
        self,
        name: Value,
        members: Sequence[MemberOf[ShownType]],
        title: Optional[str] = None,
        description: Optional[Description] = None,
        *,
        layout: Layout = Layout.Headed,
    ) -> None:
        """Initializes a section.

        Args:
            name (Value): The name of the section, different from the names of
                the other members of its parent.
            members (Sequence[MemberOf[ShownType]]): The results and sections of
                the section, in the order they are shown.
            title (Optional[str]): The heading of the section, or None to use the
                name. Defaults to None.
            description (Optional[Description]): The text under the heading, or
                None for none. Defaults to None.
            layout (Layout): How an output sets the section. Defaults to
                Layout.Headed.
        """
        self._name = name
        self._members = list(members)
        self._title = title
        self._description = description
        self._layout = layout

    @staticmethod
    def by_key(
        name: Value,
        key: Key[KeyType],
        members: Sequence[MemberOf[PlainType]],
        title: Optional[str] = None,
        description: Optional[Description] = None,
        *,
        titles: Optional[Titles[KeyType]] = None,
        layout: Layout = Layout.Headed,
    ) -> Section[PlainType]:
        """Makes a section that holds a section for every key.

        The key of the section is declared on its own line, as
        hospital = Key[str](), and stands for each of the keys in turn. It is
        not a value: it cannot be put into a title or compared. The keys
        themselves are values, such as "North", and name the sections of the
        keys, as in reference(hospitals).at("North").

        A step indexed with the key, as in per_hospital[hospital], shows in the
        section of each key its value for that key. Indexing computes nothing:
        to compute per key, use each on the step before indexing it. A step not
        indexed shows the same value in the section of every key. In a section
        by key inside another one, a step is indexed with both keys in the
        order of the levels of its values by key, as in patients[hospital][ward],
        whatever the order of the sections.

        The keys are the keys the key takes in the results indexed with it, in
        the order they first occur, with the keys of the sections around this
        one fixed first. A result without a value for a key shows nothing in
        the section of that key. A reference or the failures are taken of the
        section, not of a member inside it.

        Args:
            name (Value): The name of the section, different from the names of
                the other members of its parent.
            key (Key[KeyType]): The key of the section, which no section around
                it takes. At least one result in the section is indexed with it.
            members (Sequence[MemberOf[PlainType]]): The results and sections
                of the section of every key, in the order they are shown.
            title (Optional[str]): The heading of the section, or None to use the
                name. Defaults to None.
            description (Optional[Description]): The text under the heading, or
                None for none. Defaults to None.
            titles (Optional[Titles[KeyType]]): The step of the headings of the
                sections of the keys, indexed with keys of the sections by key
                around this one if the headings differ by them, or None to head
                every section by its key. A key without a heading is headed by
                the key. Defaults to None.
            layout (Layout): How an output sets the section. Defaults to
                Layout.Headed.

        Returns:
            Section[PlainType]: The section.
        """
        return _KeyedSection[PlainType](
            name, key, members, title, description, titles=titles, layout=layout
        )

    def __repr__(self) -> str:
        """Returns the string representation of the Section.

        Returns:
            str: The name and the number of members of the Section.
        """
        return f"Section({self._name!r}, members={len(self._members)})"


class _KeyedSection(Section[ShownType]):
    """A section that holds a section for every key its key takes."""

    _key: Key[Any]
    _titles: Optional[Tuple[Step[object], Tuple[Key[Any], ...]]]

    def __init__(
        self,
        name: Value,
        key: Key[Any],
        members: Sequence[Member],
        title: Optional[str],
        description: Optional[Description],
        *,
        titles: Optional[Union[Step[object], IndexedStep[object]]],
        layout: Layout,
    ) -> None:
        self._name = name
        self._key = key
        self._members = list(members)
        self._title = title
        self._description = description
        self._layout = layout
        self._titles = None if titles is None else _located(titles)


def _located(
    step: Union[Step[object], IndexedStep[object]],
) -> Tuple[Step[object], Tuple[Key[Any], ...]]:
    if isinstance(step, IndexedStep):
        return step._step, step._keys

    return step, ()


#: A type alias for a member of an outline whose results are of one type.
MemberOf: TypeAlias = Union[Result[ShownType], Section[ShownType]]

#: A type alias for a member of an outline.
Member: TypeAlias = MemberOf[object]


class Failed:
    """One computation that raised, and the members it left without a value.

    A member is a result, or a section by key whose headings the computation
    left without a value; the section heads its keys by the keys themselves.
    """

    _analytic: str
    _keys: Keys
    _failure: Failure
    _results: List[Reference]

    def __init__(
        self,
        analytic: str,
        keys: Keys,
        failure: Failure,
        results: Sequence[Reference],
    ) -> None:
        """Initializes a failed computation.

        Args:
            analytic (str): The analytic that raised, by the name the report
                records it under.
            keys (Keys): The keys the analytic was computed under when it
                raised, from the outermost each inwards; empty outside an each.
            failure (Failure): What it raised.
            results (Sequence[Reference]): The results it left without a value,
                and the sections by key it left without headings.
        """
        self._analytic = analytic
        self._keys = keys
        self._failure = failure
        self._results = list(results)

    @property
    def analytic(self) -> str:
        """The analytic that raised.

        Returns:
            str: The name the report records it under.
        """
        return self._analytic

    @property
    def keys(self) -> Keys:
        """The keys the analytic was computed under when it raised.

        Returns:
            Keys: The keys, from the outermost each inwards.
        """
        return self._keys

    @property
    def failure(self) -> Failure:
        """What the analytic raised.

        Returns:
            Failure: The failure.
        """
        return self._failure

    @property
    def results(self) -> List[Reference]:
        """The results and sections by key the failure left without a value.

        Returns:
            List[Reference]: The references to the results and sections, in the
                order of the outline.
        """
        return list(self._results)

    def __eq__(self, other: object) -> bool:
        """Compares the Failed with another one by its contents.

        Args:
            other (object): The object to compare against.

        Returns:
            bool: True if both have the same analytic, keys, failure and results,
                otherwise False.
        """
        if not isinstance(other, Failed):
            return NotImplemented

        return (
            self._analytic == other._analytic
            and self._keys == other._keys
            and self._failure == other._failure
            and self._results == other._results
        )

    def __repr__(self) -> str:
        """Returns the string representation of the Failed.

        Returns:
            str: The analytic and the number of results without a value.
        """
        return f"Failed({self._analytic!r}, results={len(self._results)})"


class _OutlineStep(Step[ShownType]):
    """A step whose value comes from members of the outline."""

    _members: Tuple[Member, ...]

    def __init__(self, members: Tuple[Member, ...]) -> None:
        self._members = members


class ReferenceStep(_OutlineStep[Reference]):
    """The step of where a member stands in the outline, as reference makes it.

    It stands in a description, and wherever a step of a reference does, such
    as in a table cell.
    """

    _text: Optional[str]

    def __init__(self, member: Member, text: Optional[str]) -> None:
        """Initializes the step of a reference.

        Args:
            member (Member): The result or section referred to.
            text (Optional[str]): The words every output prints for the
                reference, or None to let every output name the member.
        """
        super().__init__((member,))

        self._text = text

    def _plan(self, plan: Plan) -> None:
        plan.reads(self, [])

    def _compute(self, scope: Scope) -> Reference:
        return scope.run.outline.reference(self._members[0], self._text)


#: A type alias for a text as an outline is written: a string, or strings and the
#: references to members of the outline that ``reference`` makes, in the order
#: they are read.
Description: TypeAlias = Union[str, Sequence[Union[str, ReferenceStep]]]


class _FailuresStep(_OutlineStep[Sequence[Failed]]):
    """What went wrong under members of the outline."""

    def _plan(self, plan: Plan) -> None:
        plan.reads(self, _steps_below(self._members), made_from=[])

    def _compute(self, scope: Scope) -> Sequence[Failed]:
        return scope.run.outline.failed(self._members, scope.run)


def reference(
    member: Union[Result[object], Section[object]], text: Optional[str] = None
) -> ReferenceStep:
    """Makes a step of where a member stands in the outline.

    The reference can stand in a description, in a paragraph of a text and in
    a table cell. Every output refers to the member there: it prints the words
    of the reference, or names the member itself.

    Args:
        member (Union[Result[object], Section[object]]): The result or section.
        text (Optional[str]): The words every output prints for the reference,
            or None to let every output name the member. Defaults to None.

    Returns:
        ReferenceStep: The step of the reference.
    """
    return ReferenceStep(member, text)


def failures(
    *members: Union[Result[object], Section[object]],
) -> Step[Sequence[Failed]]:
    """Makes a step of what went wrong under members of the outline.

    The step is computed when the results under the members are.

    Args:
        *members (Union[Result[object], Section[object]]): The results and sections.

    Returns:
        Step[Sequence[Failed]]: The step of the failed computations: one item
            per computation that raised, with the results under the members
            that it left without a value and the sections by key under them
            that it left without headings.
    """
    return _FailuresStep(members)


def _results_below(members: Sequence[Member]) -> List[Result[object]]:
    found: List[Result[object]] = []

    for member in members:
        if isinstance(member, Result):
            found.append(member)
        else:
            found.extend(_results_below(member._members))

    return found


def _steps_below(members: Sequence[Member]) -> List[Step[object]]:
    found: List[Step[object]] = []

    for member in members:
        if isinstance(member, Result):
            found.append(member._step)
            continue

        if isinstance(member, _KeyedSection) and member._titles is not None:
            found.append(member._titles[0])

        found.extend(_steps_below(member._members))

    return found


class _Absent:
    """Sentinel for a result that has no value under the keys of its sections."""


_ABSENT = _Absent()

#: A type alias for the keys the sections by key around a member stand for, by
#: the key of each section.
_Bound: TypeAlias = Mapping[Key[Any], "Value"]


def _by_key(outcome: object) -> Optional[ByKey[Any, _Recorded]]:
    if isinstance(outcome, Partial):
        return outcome.outcomes

    if isinstance(outcome, ByKey):
        return outcome

    return None


def _shown(outcome: object, keys: Sequence[Key[Any]], bound: _Bound) -> object:
    if not keys or isinstance(outcome, NotComputed):
        return outcome

    layer = _by_key(outcome)

    if layer is None:
        return _ABSENT

    key, inside = keys[0], keys[1:]

    if key in bound:
        value = bound[key]

        return _shown(layer[value], inside, bound) if value in layer else _ABSENT

    shown = {
        value: _shown(inner, inside, {**bound, key: value})
        for value, inner in layer.items()
    }
    present = {value: inner for value, inner in shown.items() if inner is not _ABSENT}

    return present if present or not layer else _ABSENT


def _entry_keys(
    outcome: object, keys: Sequence[Key[Any]], bound: _Bound
) -> List[Value]:
    taken: List[Value] = []

    for key in keys:
        layer = _by_key(outcome)

        if layer is None or key not in bound:
            break

        taken.append(bound[key])
        outcome = layer[bound[key]]

    return taken


def _recorded(result: Result[object], outcome: object, levels: int) -> _Recorded:
    layer = _by_key(outcome)

    if layer is None or levels < 0:
        return outcome

    return KeyedResults(
        [
            KeyedResult(_stored_key(result, key), _recorded(result, inner, levels - 1))
            for key, inner in layer.items()
        ],
        grouped=isinstance(outcome, GroupedValue),
    )


def _keys_taken(
    outcome: object, keys: Sequence[Key[Any]], bound: _Bound, key: Key[Any]
) -> Iterator[Value]:
    layer = _by_key(outcome)

    if layer is None:
        return

    first, inside = keys[0], keys[1:]

    if first in bound:
        value = bound[first]

        if value in layer:
            yield from _keys_taken(layer[value], inside, bound, key)

        return

    for value, inner in layer.items():
        fixed = {**bound, first: value}

        if first is not key:
            yield from _keys_taken(inner, inside, fixed, key)
        elif _shown(inner, inside, fixed) is not _ABSENT:
            yield value


def _shows(
    section: Section[object], outcomes: Mapping[Result[object], object], bound: _Bound
) -> bool:
    below = _results_below(section._members)

    if isinstance(section, _KeyedSection):
        below = [result for result in below if section._key in result._keys]

    return not below or any(
        _shown(outcomes[result], result._keys, bound) is not _ABSENT for result in below
    )


def _check_indexed(
    keys: Sequence[Key[Any]],
    around: Sequence[Key[Any]],
    sections: Mapping[Key[Any], EntryPath],
    indexed: str,
) -> None:
    for key in keys:
        if key in around:
            continue

        where = sections.get(key)
        section = "a section" if where is None else f"section {where!r}"
        msg = f"{indexed} indexed with the key of {section} but not inside it"
        raise ValueError(msg)


def _stored_key(result: Result[object], key: object) -> Value:
    if key is None or isinstance(key, (str, int, float, datetime, timedelta)):
        return key

    msg = f"{result!r} has the key {key!r}, which a report cannot store"
    raise ValueError(msg)


def _causes_of(shown: object) -> List[NotComputed]:
    if isinstance(shown, NotComputed):
        return [shown]

    layer = _by_key(shown)

    if layer is None:
        return []

    return list(
        dict.fromkeys(
            inner for inner in layer.values() if isinstance(inner, NotComputed)
        )
    )


def _keys_of(
    section: _KeyedSection[object],
    outcomes: Mapping[Result[object], object],
    bound: _Bound,
) -> List[Value]:
    return list(
        dict.fromkeys(
            key
            for result in _results_below(section._members)
            if section._key in result._keys
            for key in _keys_taken(outcomes[result], result._keys, bound, section._key)
        )
    )


def _keyless_at(
    outcome: object, keys: Sequence[Key[Any]], bound: _Bound, key: Key[Any]
) -> bool:
    layer = _by_key(outcome)

    if layer is None:
        return False

    first, inside = keys[0], keys[1:]

    if first is key:
        return not layer

    if first in bound:
        value = bound[first]

        return value in layer and _keyless_at(layer[value], inside, bound, key)

    return all(_keyless_at(inner, inside, bound, key) for inner in layer.values())


def _without_keys(
    section: _KeyedSection[object],
    outcomes: Mapping[Result[object], object],
    bound: _Bound,
) -> Dict[Result[object], object]:
    kept: Dict[Result[object], object] = {}

    for result in _results_below(section._members):
        shown = _shown(outcomes[result], result._keys, bound)
        empty = section._key in result._keys and _keyless_at(
            outcomes[result], result._keys, bound, section._key
        )

        kept[result] = (
            outcomes[result] if isinstance(shown, NotComputed) or empty else _ABSENT
        )

    return kept


class Outline:
    """The members of an evaluation, checked, with the place of each."""

    _members: List[Member]
    _paths: Dict[Member, EntryPath]
    _results: List[Result[object]]
    _ancestors: Dict[Member, List[Section[object]]]
    _descriptions: Dict[Member, Optional[Paragraph]]

    def __init__(self, members: Sequence[Member]) -> None:
        """Initializes an outline.

        A ValueError is raised if two members of one section have the same name,
        a result or section is in the outline twice, a section by key takes the
        key of a section around it or holds no result indexed with its key, a
        result or the titles of a section are indexed with the key of a section
        they are not inside, or a description refers to a member that is not
        in the outline or is inside a section by key.

        Args:
            members (Sequence[Member]): The results and sections of the
                evaluation, in the order they are shown.
        """
        self._members = list(members)
        self._paths = {}
        self._results = []
        self._ancestors = {}

        self._place(self._members, (), [])
        self._check_keys()

        self._descriptions = {
            member: self._written(member._description) for member in self._paths
        }

    def _place(
        self,
        members: Sequence[Member],
        path: EntryPath,
        ancestors: List[Section[object]],
    ) -> None:
        names = [member._name for member in members]

        for name in names:
            if names.count(name) > 1:
                where = f"section {path!r}" if path else "the outline"
                msg = f"name {name!r} is already taken in {where}"
                raise ValueError(msg)

        for member in members:
            if member in self._paths:
                msg = f"{member!r} is in the outline twice"
                raise ValueError(msg)

            self._paths[member] = (*path, member._name)
            self._ancestors[member] = ancestors

            if isinstance(member, Result):
                self._results.append(member)
                continue

            self._place(member._members, self._paths[member], [*ancestors, member])

    def _check_keys(self) -> None:
        sections = {
            member._key: path
            for member, path in self._paths.items()
            if isinstance(member, _KeyedSection)
        }

        for member, path in self._paths.items():
            around = [
                ancestor._key
                for ancestor in self._ancestors[member]
                if isinstance(ancestor, _KeyedSection)
            ]

            if isinstance(member, Result):
                _check_indexed(member._keys, around, sections, f"result {path!r} is")
                continue

            if not isinstance(member, _KeyedSection):
                continue

            if member._key in around:
                msg = f"section {path!r} takes the key of a section around it"
                raise ValueError(msg)

            if member._titles is not None:
                _check_indexed(
                    member._titles[1],
                    around,
                    sections,
                    f"the titles of section {path!r} are",
                )

            if not any(
                member._key in result._keys
                for result in _results_below(member._members)
            ):
                msg = f"no result in section {path!r} is indexed with its key"
                raise ValueError(msg)

    def _written(self, description: Optional[Description]) -> Optional[Paragraph]:
        if description is None or isinstance(description, str):
            return description

        return [
            piece if isinstance(piece, str) else self._written_reference(piece)
            for piece in description
        ]

    def _written_reference(self, piece: ReferenceStep) -> Reference:
        target = piece._members[0]

        self._check_taken(target, "reference")

        return self.reference(target, piece._text)

    def _check_taken(self, member: Member, taken: str) -> None:
        if member not in self._paths:
            msg = f"{member!r} is not in the outline"
            raise ValueError(msg)

        keyed = next(
            (
                ancestor
                for ancestor in self._ancestors[member]
                if isinstance(ancestor, _KeyedSection)
            ),
            None,
        )

        if keyed is not None:
            msg = (
                f"the {taken} of {member!r} cannot be taken, because it is inside "
                f"section by key {self._paths[keyed]!r}; take the {taken} of that "
                "section"
            )
            raise ValueError(msg)

    def steps(self) -> Dict[Step[object], str]:
        """Lists the steps the outline needs the values of.

        Returns:
            Dict[Step[object], str]: The steps of the results and of the
                headings of the sections by key, each with the first place it is
                used, to be named in an error.
        """
        places: Dict[Step[object], str] = {}

        for member, path in self._paths.items():
            if isinstance(member, Result):
                places.setdefault(member._step, f"result {path!r}")
            elif isinstance(member, _KeyedSection) and member._titles is not None:
                places.setdefault(member._titles[0], f"the titles of section {path!r}")

        return places

    def check(self, plan: Plan) -> None:
        """Checks the steps of a plan that read the outline.

        A ValueError is raised if a reference or the failures are taken of a
        member that is not in the outline or is inside a section by key.

        Args:
            plan (Plan): The plan of the steps of this outline.
        """
        for step in plan.registered:
            if not isinstance(step, _OutlineStep):
                continue

            taken = "reference" if isinstance(step, ReferenceStep) else "failures"

            for member in step._members:
                self._check_taken(member, taken)

    def reference(self, member: Member, text: Optional[str] = None) -> Reference:
        """Gives where a member stands in the outline.

        Args:
            member (Member): A member of the outline.
            text (Optional[str]): The words an output prints for the reference,
                or None to let every output name the member. Defaults to None.

        Returns:
            Reference: The reference to the member.
        """
        return Reference(self._paths[member], text)

    def records(self, run: Run) -> Dict[Result[object], ResultRecord]:
        """Records the whole value of every result of a run.

        A ValueError is raised if a result has a key that a report cannot
        store.

        Args:
            run (Run): The run that computed the steps of the outline.

        Returns:
            Dict[Result[object], ResultRecord]: The record of every result, in
                the order of the outline.
        """
        return {
            result: ResultRecord(
                self._paths[result],
                result._title,
                self._descriptions[result],
                run.made_from(result._step),
                _recorded(result, run.outcome(result._step), len(result._keys)),
                arrangement=result._arrangement,
                rows=result._rows,
            )
            for result in self._results
        }

    def entries(
        self, run: Run, records: Mapping[Result[object], ResultRecord]
    ) -> List[Entry]:
        """Lays out the results of a run in the order of the outline.

        A section by key holds a section per key. When it has no keys, because
        every result indexed with its key has no value as a whole or no keys at
        its level, it holds the entries of its members directly, those results
        with their whole value, and its entry is not by key.

        Args:
            run (Run): The run that computed the steps of the outline.
            records (Mapping[Result[object], ResultRecord]): The record of
                every result of the run.

        Returns:
            List[Entry]: The entries of the members.
        """
        return self._entries(
            self._members, run, records, self._outcomes(self._members, run), {}
        )

    def failed(self, members: Sequence[Member], run: Run) -> List[Failed]:
        """Lists what went wrong under members of the outline.

        Args:
            members (Sequence[Member]): The members, none of them inside a
                section by key.
            run (Run): The run that computed the steps of the members.

        Returns:
            List[Failed]: One item per computation that raised, with the
                results under the members that it left without a value and the
                sections by key under them that it left without headings.
        """
        outcomes = self._outcomes(members, run)
        found: Dict[NotComputed, List[Reference]] = {}

        for member in members:
            parent = self._paths[member][:-1]

            for cause, path in self._failed_below([member], run, outcomes, {}, parent):
                found.setdefault(cause, []).append(Reference(path))

        return [
            Failed(run.name(cause.step), cause.keys, run.failure(cause), references)
            for cause, references in found.items()
        ]

    def _failed_below(
        self,
        members: Sequence[Member],
        run: Run,
        outcomes: Mapping[Result[object], object],
        bound: _Bound,
        path: EntryPath,
    ) -> Iterator[Tuple[NotComputed, EntryPath]]:
        for member in members:
            here = (*path, member._name)

            if isinstance(member, Result):
                for cause in _causes_of(_shown(outcomes[member], member._keys, bound)):
                    yield cause, here

                continue

            if not _shows(member, outcomes, bound):
                continue

            if not isinstance(member, _KeyedSection):
                yield from self._failed_below(
                    member._members, run, outcomes, bound, here
                )
                continue

            if member._titles is not None:
                step, indexed = member._titles

                for cause in _causes_of(_shown(run.outcome(step), indexed, bound)):
                    yield cause, here

            keys = _keys_of(member, outcomes, bound)

            if not keys:
                yield from self._failed_below(
                    member._members,
                    run,
                    _without_keys(member, outcomes, bound),
                    bound,
                    here,
                )

            for key in keys:
                yield from self._failed_below(
                    member._members,
                    run,
                    outcomes,
                    {**bound, member._key: key},
                    (*here, key),
                )

    @staticmethod
    def _outcomes(members: Sequence[Member], run: Run) -> Dict[Result[object], object]:
        return {result: run.outcome(result._step) for result in _results_below(members)}

    def _entries(
        self,
        members: Sequence[Member],
        run: Run,
        records: Mapping[Result[object], ResultRecord],
        outcomes: Mapping[Result[object], object],
        bound: _Bound,
    ) -> List[Entry]:
        entries: List[Entry] = []

        for member in members:
            if not isinstance(member, Result):
                if _shows(member, outcomes, bound):
                    entries.append(
                        self._section_entry(member, run, records, outcomes, bound)
                    )

                continue

            outcome = outcomes[member]

            if _shown(outcome, member._keys, bound) is not _ABSENT:
                keys = _entry_keys(outcome, member._keys, bound)
                entries.append(ResultEntry(records[member], keys))

        return entries

    def _section_entry(
        self,
        section: Section[object],
        run: Run,
        records: Mapping[Result[object], ResultRecord],
        outcomes: Mapping[Result[object], object],
        bound: _Bound,
    ) -> SectionEntry:
        title = section._title or str(section._name)

        if not isinstance(section, _KeyedSection):
            return SectionEntry(
                section._name,
                title,
                self._descriptions[section],
                self._entries(section._members, run, records, outcomes, bound),
                layout=section._layout,
            )

        own = section._key
        titles: Mapping[Value, str] = {}

        if section._titles is not None:
            step, indexed = section._titles
            headings = _by_key(_shown(run.outcome(step), indexed, bound))

            if headings is not None:
                titles = {
                    key: heading
                    for key, heading in headings.items()
                    if not isinstance(heading, NotComputed)
                }

        keys = _keys_of(section, outcomes, bound)

        if keys:
            entries: List[Entry] = [
                SectionEntry(
                    key,
                    titles.get(key) or str(key),
                    None,
                    self._entries(
                        section._members, run, records, outcomes, {**bound, own: key}
                    ),
                )
                for key in keys
            ]
        else:
            entries = self._entries(
                section._members,
                run,
                records,
                _without_keys(section, outcomes, bound),
                bound,
            )

        return SectionEntry(
            section._name,
            title,
            self._descriptions[section],
            entries,
            layout=section._layout,
            by_key=bool(keys),
        )

    def read(self, results: Sequence[ResultRecord], step: Step[ValueType]) -> ValueType:
        """Reads the value of a reported step back from the records of a report.

        A ValueError is raised if no result of the outline reports the step,
        and a NoResultError if the result, or a part of it, was not computed or
        is not in the records.

        Args:
            results (Sequence[ResultRecord]): The records of a report of this
                outline.
            step (Step[ValueType]): The step.

        Returns:
            ValueType: The value, every level of keys that was a grouped value
                as a grouped value.
        """
        return self._read(results, step)

    def _read(self, results: Sequence[ResultRecord], step: Step[object]) -> _Recorded:
        result = next(
            (result for result in self._results if result._step is step), None
        )

        if result is None:
            msg = "the step is not reported in this evaluation"
            raise ValueError(msg)

        path = self._paths[result]
        record = next((record for record in results if record.path == path), None)

        if record is None:
            msg = f"{result._name!r} is not in the report"
            raise NoResultError(msg)

        return _read_value(record.result, result._name, ())
