"""Steps: values an evaluation computes, and the ways to make one from others."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import (
    TYPE_CHECKING,
    Any,
    Callable,
    ClassVar,
    Generic,
    List,
    Mapping,
    Sequence,
    Tuple,
    TypeAlias,
    TypeVar,
    Union,
    overload,
)

from medrecords.evaluation._run import (
    OnFailure,
    Partial,
    Plan,
    Run,
    Scope,
    cause_of,
)
from medrecords.evaluation.analytic import Analytic
from medrecords.evaluation.entry import Failure, NotComputed

if TYPE_CHECKING:
    from graphrecords import Value

    from medrecords.evaluation.by_key import ByKey

ValueType = TypeVar("ValueType", covariant=True)

InputsType = TypeVar("InputsType")

ResultType = TypeVar("ResultType")

SourceType = TypeVar("SourceType")

KeyType = TypeVar("KeyType", bound="Value")

NameType = TypeVar("NameType")

ItemType = TypeVar("ItemType")

FirstType = TypeVar("FirstType")

SecondType = TypeVar("SecondType")

ThirdType = TypeVar("ThirdType")

FourthType = TypeVar("FourthType")

FifthType = TypeVar("FifthType")

SixthType = TypeVar("SixthType")

SeventhType = TypeVar("SeventhType")

EighthType = TypeVar("EighthType")


class Key(Generic[KeyType]):
    """The key of a section by key, which stands for each of its keys in turn.

    A key is declared on its own line, as hospital = Key[str](), and given to
    Section.by_key. It is not a value: it cannot be put into a title or
    compared. Indexing a step with it, as in per_hospital[hospital], shows the
    value of that step under the key of each section. The type is the type of
    the keys of the values by key the key indexes.
    """


class Step(ABC, Generic[ValueType]):
    """A value an evaluation computes, before it is computed.

    A step is an object: the same expression written twice is two steps and
    two computations. Keep the step in a variable to use it twice. A step is
    indexed only with a key, and it cannot be iterated.
    """

    __iter__: ClassVar[None] = None

    def __getitem__(
        self: Step[ByKey[KeyType, ItemType]], key: Key[KeyType], /
    ) -> IndexedStep[ItemType]:
        """Shows the value of this step under the key of a section by key.

        Indexing computes nothing. A result that shows the indexed step shows,
        in the section of each key, the value of this step for that key.

        Args:
            key (Key[KeyType]): The key of a section by key around the result.

        Returns:
            IndexedStep[ItemType]: The step indexed with the key.
        """
        return IndexedStep(self, (key,))

    def then(self, analytic: Analytic[ValueType, ResultType]) -> Step[ResultType]:
        """Computes an analytic on the value of this step.

        Args:
            analytic (Analytic[ValueType, ResultType]): The analytic to compute.

        Returns:
            Step[ResultType]: The step of the value the analytic computes.
        """
        return _Then(self, analytic)

    @overload
    def each(
        self: Step[ByKey[KeyType, ItemType]],
        what: Analytic[ItemType, ResultType],
        /,
    ) -> Step[Mapping[KeyType, ResultType]]: ...

    @overload
    def each(
        self: Step[ByKey[KeyType, ItemType]],
        what: Callable[[Step[ItemType]], Step[ResultType]],
        /,
    ) -> Step[Mapping[KeyType, ResultType]]: ...

    def each(
        self: Step[ByKey[KeyType, ItemType]],
        what: PerKey[ItemType, ResultType],
        /,
    ) -> Step[Mapping[KeyType, ResultType]]:
        """Computes the same for the value of every key of this step's value.

        A function is called once, with the step that stands for the value of
        one key, and returns the step to compute for it. A step from outside the
        function can be used inside; it is the same value for every key. The
        keys are computed in their order, and a key that fails fails alone.

        Args:
            what (PerKey[ItemType, ResultType]): The analytic to compute on the
                value of every key, or the function that gives the step to
                compute.

        Returns:
            Step[Mapping[KeyType, ResultType]]: The step of the results under
                the same keys.
        """
        item = _Item[ItemType]()
        body = item.then(what) if isinstance(what, Analytic) else what(item)

        return _Each(self, item, body)

    def or_failure(self) -> Step[Union[ValueType, Failure]]:
        """Gives the value of this step, or the failure if it has none.

        A step that reads a step without a value is not computed either. This
        step is the exception: it always has a value, and the analytic that
        takes it sees in its input type that the value can be a failure.

        Returns:
            Step[Union[ValueType, Failure]]: The step of the value or failure.
        """
        return _OrFailure(self)

    @abstractmethod
    def _plan(self, plan: Plan) -> None:
        """Registers the step and the steps it reads with a plan.

        Args:
            plan (Plan): The plan.
        """

    @abstractmethod
    def _compute(self, scope: Scope) -> Union[ValueType, Partial]:
        """Computes the value of the step.

        Args:
            scope (Scope): Where the step is computed, which gives the values of
                the steps it reads.

        Returns:
            Union[ValueType, Partial]: The value, or the partial outcome of an
                each in which a key has no value.
        """


#: A type alias for what each computes for one key: an analytic on the value of
#: the key, or a function from the step of that value to the step to compute.
PerKey: TypeAlias = Union[
    Analytic[ItemType, ResultType], Callable[[Step[ItemType]], Step[ResultType]]
]


class IndexedStep(Generic[ValueType]):
    """A step indexed with the keys of sections by key, which a result shows.

    Nothing is computed on an indexed step: to compute per key, use each on
    the step before indexing it. It is indexed further only with a key, and it
    cannot be iterated.
    """

    _step: Step[object]
    _keys: Tuple[Key[Any], ...]

    __iter__: ClassVar[None] = None

    def __init__(self, step: Step[object], keys: Tuple[Key[Any], ...]) -> None:
        """Initializes an indexed step.

        Args:
            step (Step[object]): The step.
            keys (Tuple[Key[Any], ...]): The keys it is indexed with, in the
                order of the levels of its values by key.
        """
        self._step = step
        self._keys = keys

    def __getitem__(
        self: IndexedStep[ByKey[KeyType, ItemType]], key: Key[KeyType], /
    ) -> IndexedStep[ItemType]:
        """Shows the value one level down, under the key of a section by key.

        Args:
            key (Key[KeyType]): The key of a section by key around the result.

        Returns:
            IndexedStep[ItemType]: The step indexed with one key more.
        """
        return IndexedStep(self._step, (*self._keys, key))


class Inputs(Step[InputsType]):
    """The value an evaluation is run on."""

    def compute(self, step: Step[ResultType], value: InputsType) -> ResultType:
        """Computes one step on a value, outside any evaluation.

        A failure is what it would be in a report: a step that takes the failure
        as its value gets it, and if the step has no value, what the analytic
        that left it without one raised is raised. A ValueError is raised if the
        step is made from other inputs, is made inside an each and used outside
        it, or reads an outline.

        Args:
            step (Step[ResultType]): The step to compute, made from these inputs.
            value (InputsType): The value to compute it on.

        Returns:
            ResultType: The value of the step.
        """
        run = Run(
            Plan(self, {step: "the step"}),
            value,
            OnFailure.Record,
            keep_exceptions=True,
        )
        outcome = run.outcome(step)

        if isinstance(outcome, (NotComputed, Partial)):
            raise run.exception(cause_of(outcome))

        return outcome

    def _plan(self, plan: Plan) -> None:
        plan.inputs(self)

    def _compute(self, scope: Scope) -> InputsType:
        return scope.run.inputs


class _Then(Step[ResultType], Generic[SourceType, ResultType]):
    """The value of an analytic computed on the value of a step."""

    _source: Step[SourceType]
    _analytic: Analytic[SourceType, ResultType]

    def __init__(
        self, source: Step[SourceType], analytic: Analytic[SourceType, ResultType]
    ) -> None:
        self._source = source
        self._analytic = analytic

    def _plan(self, plan: Plan) -> None:
        plan.analytic(self, self._analytic, self._source)

    def _compute(self, scope: Scope) -> ResultType:
        return scope.compute(self, self._analytic, scope.value(self._source))


class _Item(Step[ResultType]):
    """The value of one key, inside the function given to each."""

    def _plan(self, plan: Plan) -> None:
        plan.item(self)

    def _compute(self, scope: Scope) -> Union[ResultType, Partial]:
        return scope.item()


class _Each(Step[Mapping[KeyType, ResultType]], Generic[KeyType, ItemType, ResultType]):
    """The values of a step computed for every key of a value by key."""

    _source: Step[ByKey[KeyType, ItemType]]
    _item: Step[ItemType]
    _body: Step[ResultType]

    def __init__(
        self,
        source: Step[ByKey[KeyType, ItemType]],
        item: Step[ItemType],
        body: Step[ResultType],
    ) -> None:
        self._source = source
        self._item = item
        self._body = body

    def _plan(self, plan: Plan) -> None:
        plan.each(self, self._source, self._item, self._body)

    def _compute(self, scope: Scope) -> Union[Mapping[KeyType, ResultType], Partial]:
        return scope.each(self._source, self._item, self._body)


class _OrFailure(Step[Union[ResultType, Failure]]):
    """The value of a step, or the failure that left it without one."""

    _source: Step[ResultType]

    def __init__(self, source: Step[ResultType]) -> None:
        self._source = source

    def _plan(self, plan: Plan) -> None:
        plan.reads(self, [self._source])

    def _compute(self, scope: Scope) -> Union[ResultType, Failure]:
        return scope.value_or_failure(self._source)


class _Combined(Step[ResultType]):
    """The values of several steps as one tuple, list or mapping."""

    _sources: Sequence[Step[object]]
    _joined: Callable[[List[object]], ResultType]

    def __init__(
        self,
        sources: Sequence[Step[object]],
        joined: Callable[[List[object]], ResultType],
    ) -> None:
        self._sources = sources
        self._joined = joined

    def _plan(self, plan: Plan) -> None:
        plan.reads(self, self._sources)

    def _compute(self, scope: Scope) -> ResultType:
        return self._joined([scope.value(source) for source in self._sources])


class _Constant(Step[ResultType]):
    """A value that is given."""

    _value: ResultType

    def __init__(self, value: ResultType) -> None:
        self._value = value

    def _plan(self, plan: Plan) -> None:
        plan.reads(self, [])

    def _compute(self, scope: Scope) -> ResultType:
        return self._value


@overload
def combine(
    steps: Mapping[NameType, Step[ItemType]], /
) -> Step[Mapping[NameType, ItemType]]: ...


@overload
def combine(steps: Sequence[Step[ItemType]], /) -> Step[Sequence[ItemType]]: ...


@overload
def combine(
    first: Step[FirstType], second: Step[SecondType], /
) -> Step[Tuple[FirstType, SecondType]]: ...


@overload
def combine(
    first: Step[FirstType], second: Step[SecondType], third: Step[ThirdType], /
) -> Step[Tuple[FirstType, SecondType, ThirdType]]: ...


@overload
def combine(
    first: Step[FirstType],
    second: Step[SecondType],
    third: Step[ThirdType],
    fourth: Step[FourthType],
    /,
) -> Step[Tuple[FirstType, SecondType, ThirdType, FourthType]]: ...


@overload
def combine(
    first: Step[FirstType],
    second: Step[SecondType],
    third: Step[ThirdType],
    fourth: Step[FourthType],
    fifth: Step[FifthType],
    /,
) -> Step[Tuple[FirstType, SecondType, ThirdType, FourthType, FifthType]]: ...


@overload
def combine(
    first: Step[FirstType],
    second: Step[SecondType],
    third: Step[ThirdType],
    fourth: Step[FourthType],
    fifth: Step[FifthType],
    sixth: Step[SixthType],
    /,
) -> Step[
    Tuple[FirstType, SecondType, ThirdType, FourthType, FifthType, SixthType]
]: ...


@overload
def combine(
    first: Step[FirstType],
    second: Step[SecondType],
    third: Step[ThirdType],
    fourth: Step[FourthType],
    fifth: Step[FifthType],
    sixth: Step[SixthType],
    seventh: Step[SeventhType],
    /,
) -> Step[
    Tuple[
        FirstType, SecondType, ThirdType, FourthType, FifthType, SixthType, SeventhType
    ]
]: ...


@overload
def combine(
    first: Step[FirstType],
    second: Step[SecondType],
    third: Step[ThirdType],
    fourth: Step[FourthType],
    fifth: Step[FifthType],
    sixth: Step[SixthType],
    seventh: Step[SeventhType],
    eighth: Step[EighthType],
    /,
) -> Step[
    Tuple[
        FirstType,
        SecondType,
        ThirdType,
        FourthType,
        FifthType,
        SixthType,
        SeventhType,
        EighthType,
    ]
]: ...


def combine(
    first: Union[Step[object], Sequence[Step[object]], Mapping[Any, Step[object]]],
    /,
    *others: Step[object],
) -> Step[object]:
    """Makes one step of several.

    Two to eight steps given one by one become the step of the tuple of their
    values. A list of steps becomes the step of the list of their values, and
    a mapping of steps the step of the mapping of their values under the same
    keys. The step has a value if every one of the steps has one.

    Args:
        first (Union[Step[object], Sequence[Step[object]], Mapping[Any, Step[object]]]):
            The first of the steps given one by one, or the list or the mapping
            of steps.
        *others (Step[object]): The other steps given one by one.

    Returns:
        Step[object]: The step of the tuple, the list or the mapping.
    """
    if isinstance(first, Mapping):
        keys = list(first)

        return _Combined(
            list(first.values()), lambda values: dict(zip(keys, values, strict=True))
        )

    if isinstance(first, Sequence):
        return _Combined(first, list)

    return _Combined([first, *others], tuple)


def constant(value: ResultType) -> Step[ResultType]:
    """Makes a step of a value that is given, not computed.

    Args:
        value (ResultType): The value.

    Returns:
        Step[ResultType]: The step of the value.
    """
    return _Constant(value)
