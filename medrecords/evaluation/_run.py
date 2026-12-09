"""Planning and running the computation of steps."""

from __future__ import annotations

from datetime import timedelta
from enum import Enum, auto
from itertools import starmap
from time import perf_counter
from typing import (
    TYPE_CHECKING,
    Any,
    Callable,
    Dict,
    FrozenSet,
    List,
    Mapping,
    Optional,
    Sequence,
    Set,
    TypeAlias,
    TypedDict,
    TypeVar,
    Union,
)

from medrecords.evaluation.entry import Failure, NotComputed, StepRecord, StepRun

if TYPE_CHECKING:
    from graphrecords import Value
    from typing_extensions import Never

    from medrecords.evaluation.analytic import Analytic, Detail
    from medrecords.evaluation.by_key import ByKey
    from medrecords.evaluation.entry import Keys
    from medrecords.evaluation.outline import Outline
    from medrecords.evaluation.step import Step


ValueType = TypeVar("ValueType")

SourceType = TypeVar("SourceType")

KeyType = TypeVar("KeyType", bound="Value")

#: A type alias for a value a run holds between the step that computed it and
#: the steps that read it. A run holds the values of steps of every type in one
#: place, so the type of a value is known only to the step that asks for it.
Held: TypeAlias = Any


class OnFailure(Enum):
    """Enumeration of what a run does when an analytic fails."""

    Record = auto()
    Raise = auto()


class ProgressArguments(TypedDict):
    """Arguments passed to the progress handler.

    The handler is called after every computation of an analytic: once for an
    analytic outside every each, and once per key for one inside, with the keys
    it was computed under. The finished step is given as the report records it,
    with the one run that just ended. When the run ends, the handler is called
    once more for every analytic that never ran, because a step it reads had no
    value or an each it is inside had no keys, with no run and no keys. The
    counts are in analytics: for how many the handler has been called so far,
    and how many there are, so that the last call has both equal.
    """

    finished: StepRecord
    keys: Keys
    completed: int
    total: int


#: A type alias for a handling function called after every computed analytic.
ProgressHandler: TypeAlias = Callable[[ProgressArguments], None]


class NoValueError(Exception):
    """Raised inside a run when a step reads a step that has no value."""

    cause: NotComputed

    def __init__(self, cause: NotComputed) -> None:
        """Initializes the error.

        Args:
            cause (NotComputed): The computation that failed.
        """
        super().__init__()

        self.cause = cause


class Partial:
    """The outcome of an each in which at least one key has no value.

    The keys are those of the value by key the each was computed over, whose type
    only the steps that read the each know.
    """

    outcomes: Mapping[Held, object]

    def __init__(self, outcomes: Mapping[Held, object]) -> None:
        """Initializes a partial outcome.

        Args:
            outcomes (Mapping[Held, object]): The outcome by key: a value, the
                cause it has none, or a partial outcome of an each inside.
        """
        self.outcomes = outcomes


def cause_of(outcome: Union[NotComputed, Partial]) -> NotComputed:
    """Finds why an outcome is not a whole value.

    Args:
        outcome (Union[NotComputed, Partial]): The outcome of a step that has
            no value, or not for every key.

    Returns:
        NotComputed: The cause, which for a partial outcome is the first one in
            the order of its keys.
    """
    if isinstance(outcome, NotComputed):
        return outcome

    return next(
        cause_of(inner)
        for inner in outcome.outcomes.values()
        if isinstance(inner, (NotComputed, Partial))
    )


class Plan:
    """What computing a set of steps takes, worked out before anything runs.

    Every step registers itself through one of the methods reads, analytic,
    each, item and inputs, which is how the plan learns the steps a step reads
    and the steps whose analytics made its value.
    """

    _inputs: Step[object]
    _targets: List[Step[object]]
    _reads: Dict[Step[object], List[Step[object]]]
    _enclosing_items: Dict[Step[object], FrozenSet[Step[object]]]
    _made_from: Dict[Step[object], List[Step[object]]]
    _analytics: Dict[Step[object], Analytic[Never, object]]
    _other_inputs: bool
    _steps: List[Step[object]]
    _sources: Dict[Step[object], List[Step[object]]]
    _readers: Dict[Step[object], List[Step[object]]]

    def __init__(
        self, inputs: Step[object], targets: Mapping[Step[object], str]
    ) -> None:
        """Plans the computation of steps.

        Args:
            inputs (Step[object]): The step that stands for the value the steps are
                computed on.
            targets (Mapping[Step[object], str]): The steps whose values are
                wanted, each with where it is used, which an error names.

        Raises:
            ValueError: If a step comes from other inputs, or a step made inside
                an each is used outside it.
        """
        self._inputs = inputs
        self._targets = list(targets)
        self._reads = {}
        self._enclosing_items = {}
        self._made_from = {}
        self._analytics = {}
        self._other_inputs = False
        self._steps = []

        for target, place in targets.items():
            enclosing_items = self._need(target)

            if self._other_inputs:
                msg = f"{place} comes from other inputs than the ones it is computed on"
                raise ValueError(msg)

            if enclosing_items:
                msg = f"{place} reads a step made inside an each outside it"
                raise ValueError(msg)

        self._sources = {step: self._outer_sources(step) for step in self._steps}
        self._readers = {step: [] for step in self._steps}

        for step in self._steps:
            for source in self._sources[step]:
                self._readers[source].append(step)

    def _need(self, step: Step[object]) -> FrozenSet[Step[object]]:
        if step not in self._enclosing_items:
            step._plan(self)

        return self._enclosing_items[step]

    def _outer_sources(self, step: Step[object]) -> List[Step[object]]:
        found: Dict[Step[object], None] = {}

        for source in self._reads[step]:
            if self._enclosing_items[source]:
                found.update(dict.fromkeys(self._outer_sources(source)))
            else:
                found[source] = None

        return list(found)

    def reads(
        self,
        step: Step[object],
        sources: Sequence[Step[object]],
        made_from: Optional[Sequence[Step[object]]] = None,
    ) -> None:
        """Registers a step that reads other steps.

        Args:
            step (Step[object]): The step.
            sources (Sequence[Step[object]]): The steps it reads.
            made_from (Optional[Sequence[Step[object]]]): The steps whose
                analytics made the value of the step, or None if they are the
                ones that made the values of the steps it reads. Defaults to
                None.
        """
        enclosing_items: FrozenSet[Step[object]] = frozenset().union(
            *(self._need(source) for source in sources)
        )
        made = (
            [found for source in sources for found in self._made_from[source]]
            if made_from is None
            else made_from
        )

        self._register(step, sources, enclosing_items, made)

    def analytic(
        self,
        step: Step[object],
        analytic: Analytic[Never, object],
        source: Step[object],
    ) -> None:
        """Registers a step that computes an analytic on the value of a step.

        Args:
            step (Step[object]): The step.
            analytic (Analytic[Never, object]): The analytic it computes.
            source (Step[object]): The step whose value the analytic is computed on.
        """
        enclosing_items = self._need(source)
        self._analytics[step] = analytic

        self._register(step, [source], enclosing_items, [step])

    def each(
        self,
        step: Step[object],
        source: Step[object],
        item: Step[object],
        body: Step[object],
    ) -> None:
        """Registers a step that computes a step for every key of a value by key.

        Args:
            step (Step[object]): The step.
            source (Step[object]): The step that gives the value by key.
            item (Step[object]): The step that stands for the value of one key.
            body (Step[object]): The step computed for every key.
        """
        source_items = self._need(source)
        self._made_from[item] = self._made_from[source]
        enclosing_items = (source_items | self._need(body)) - {item}

        self._register(step, [source, body], enclosing_items, self._made_from[body])

    def item(self, step: Step[object]) -> None:
        """Registers the step that stands for the value of one key in an each.

        Its value is made by the analytics that made the value by key of the each,
        which the each registers before the step.

        Args:
            step (Step[object]): The step.
        """
        self._register(step, [], frozenset([step]), self._made_from.get(step, []))

    def inputs(self, step: Step[object]) -> None:
        """Registers a step that stands for the value steps are computed on.

        Args:
            step (Step[object]): The step.
        """
        if step is not self._inputs:
            self._other_inputs = True

        self._register(step, [], frozenset(), [])

    def _register(
        self,
        step: Step[object],
        reads: Sequence[Step[object]],
        enclosing_items: FrozenSet[Step[object]],
        made_from: Sequence[Step[object]],
    ) -> None:
        self._reads[step] = list(reads)
        self._enclosing_items[step] = enclosing_items
        self._made_from[step] = list(dict.fromkeys(made_from))

        if not enclosing_items:
            self._steps.append(step)

    @property
    def targets(self) -> List[Step[object]]:
        """The steps whose values are wanted.

        Returns:
            List[Step[object]]: The steps, each once.
        """
        return list(self._targets)

    @property
    def registered(self) -> List[Step[object]]:
        """Every step of the plan, inside an each or not.

        Returns:
            List[Step[object]]: The steps, every step after the steps it reads.
        """
        return list(self._reads)

    @property
    def steps(self) -> List[Step[object]]:
        """The steps computed once in a run, every step after the steps it reads.

        A step inside an each is not among them: it is computed for every key
        as part of the each.

        Returns:
            List[Step[object]]: The steps.
        """
        return list(self._steps)

    @property
    def analytics(self) -> List[Step[object]]:
        """The steps that compute an analytic, inside an each or not.

        Returns:
            List[Step[object]]: The steps, every step after the steps it reads. The
                position of a step is its index in the report.
        """
        return list(self._analytics)

    def analytic_of(self, step: Step[object]) -> Analytic[Never, object]:
        """Gives the analytic a step computes.

        Args:
            step (Step[object]): One of the steps that compute an analytic.

        Returns:
            Analytic[Never, object]: The analytic.
        """
        return self._analytics[step]

    def made_from(self, step: Step[object]) -> List[Step[object]]:
        """Finds the steps whose analytics made the value of a step.

        Args:
            step (Step[object]): The step.

        Returns:
            List[Step[object]]: The step itself if it computes an analytic; for
                a step that passes values on or joins them, the steps that made
                those values; none for a given value or what went wrong.
        """
        return list(self._made_from[step])

    def computed_from(self, step: Step[object]) -> List[Step[object]]:
        """Finds the steps whose analytics made the value an analytic is computed on.

        Args:
            step (Step[object]): One of the steps that compute an analytic.

        Returns:
            List[Step[object]]: The steps that made the value of the step it reads.
        """
        return self.made_from(self._reads[step][0])

    def enclosing_items(self, step: Step[object]) -> FrozenSet[Step[object]]:
        """Gives the eaches a step is inside of.

        Args:
            step (Step[object]): The step.

        Returns:
            FrozenSet[Step[object]]: The item steps of those eaches; empty for a
                step computed once in a run.
        """
        return self._enclosing_items[step]

    def sources(self, step: Step[object]) -> List[Step[object]]:
        """Lists the steps computed once in a run that a step reads.

        What a step reads inside an each counts as read by the each.

        Args:
            step (Step[object]): A step computed once in a run.

        Returns:
            List[Step[object]]: The steps, each once.
        """
        return list(self._sources[step])

    def readers(self, step: Step[object]) -> List[Step[object]]:
        """Lists the steps computed once in a run that read a step.

        Args:
            step (Step[object]): A step computed once in a run.

        Returns:
            List[Step[object]]: The steps, in the order they are planned.
        """
        return list(self._readers[step])


class PlannedStep:
    """What is known of a step that computes an analytic before it runs."""

    name: str
    parameters: Dict[str, Detail]
    inputs: List[int]
    error: Optional[Exception]

    def __init__(self, analytic: Analytic[Never, object], inputs: List[int]) -> None:
        """Asks an analytic for its name and parameters.

        If asking for the parameters raises, the exception is kept as the
        failure of every computation of the analytic.

        Args:
            analytic (Analytic[Never, object]): The analytic.
            inputs (List[int]): The indices of the steps whose analytics made the
                value it is computed on.
        """
        self.name = analytic.name
        self.parameters = {}
        self.inputs = inputs
        self.error = None

        try:
            self.parameters = dict(analytic.parameters())
        except Exception as error:
            self.error = error


class Run:
    """One run of a plan on a value.

    The order of computation follows the dependencies: after a step is
    computed, the steps that read it are computed next, as far as their other
    sources are there. The outcome of a step is dropped when the last step that
    reads it has run; the outcome of a target is kept.
    """

    _plan: Plan
    _inputs: Held
    _on_failure: OnFailure
    _on_progress: Optional[ProgressHandler]
    _outline: Optional[Outline]
    _indices: Dict[Step[object], int]
    _planned: List[PlannedStep]
    _runs: List[List[StepRun]]
    _outcomes: Dict[Step[object], Held]
    _kept: Dict[Step[object], Held]
    _keep_exceptions: bool
    _exceptions: Dict[NotComputed, Exception]
    _progressed: Set[int]

    def __init__(
        self,
        plan: Plan,
        inputs: Held,
        on_failure: OnFailure,
        on_progress: Optional[ProgressHandler] = None,
        outline: Optional[Outline] = None,
        *,
        keep_exceptions: bool = False,
    ) -> None:
        """Runs a plan.

        Args:
            plan (Plan): The plan to run.
            inputs (Held): The value the steps are computed on.
            on_failure (OnFailure): Whether a failing analytic is recorded or
                ends the run.
            on_progress (Optional[ProgressHandler]): Called after every computed
                analytic. An exception it raises ends the run, whatever the
                failure policy is. Defaults to None.
            outline (Optional[Outline]): The outline the steps are reported in,
                or None for steps computed outside an evaluation. Defaults to
                None.
            keep_exceptions (bool): Whether to keep what every failed analytic
                raised, to be raised again by exception. The exception holds
                the values the analytic was computed on, so these are not
                dropped. Defaults to False.
        """
        self._plan = plan
        self._inputs = inputs
        self._on_failure = on_failure
        self._on_progress = on_progress
        self._outline = outline
        self._indices = {step: index for index, step in enumerate(plan.analytics)}
        self._planned = [
            PlannedStep(
                plan.analytic_of(step),
                [self._indices[source] for source in plan.computed_from(step)],
            )
            for step in self._indices
        ]
        self._runs = [[] for _ in self._indices]
        self._outcomes = {}
        self._kept = {}
        self._keep_exceptions = keep_exceptions
        self._exceptions = {}
        self._progressed = set()

        self._compute_targets()

    def _compute_targets(self) -> None:
        plan = self._plan
        root = Scope(self, self._outcomes)
        targets = set(plan.targets)
        computed: Set[Step[object]] = set()
        readers_left = {step: len(plan.readers(step)) for step in plan.steps}
        pending = list(reversed(plan.steps))

        while pending:
            step = pending.pop()
            sources = plan.sources(step)

            if step in computed or any(source not in computed for source in sources):
                continue

            outcome = root.outcome(step)
            computed.add(step)

            if step in targets:
                self._kept[step] = outcome

            for source in sources:
                readers_left[source] -= 1

                if readers_left[source] == 0:
                    del self._outcomes[source]

            if readers_left[step] == 0:
                del self._outcomes[step]

            pending.extend(reversed(plan.readers(step)))

        for index in range(len(self._runs)):
            if index not in self._progressed:
                self._progress(index, [], ())

    @property
    def plan(self) -> Plan:
        """The plan that was run.

        Returns:
            Plan: The plan.
        """
        return self._plan

    @property
    def inputs(self) -> Held:
        """The value the steps are computed on.

        Returns:
            Held: The value.
        """
        return self._inputs

    @property
    def outline(self) -> Outline:
        """The outline the steps are reported in.

        Returns:
            Outline: The outline.

        Raises:
            ValueError: If the steps are computed outside an evaluation.
        """
        if self._outline is None:
            msg = "a step that reads an outline is computed outside an evaluation"
            raise ValueError(msg)

        return self._outline

    def outcome(self, step: Step[ValueType]) -> Union[ValueType, NotComputed, Partial]:
        """Gives the outcome of a target.

        Args:
            step (Step[ValueType]): One of the targets of the plan.

        Returns:
            Union[ValueType, NotComputed, Partial]: The value, the cause the
                step has none, or the partial outcome of an each.
        """
        return self._kept[step]

    def exception(self, cause: NotComputed) -> Exception:
        """Gives what an analytic raised, if the run keeps exceptions.

        Args:
            cause (NotComputed): The computation that failed.

        Returns:
            Exception: The exception the analytic raised.
        """
        return self._exceptions[cause]

    def made_from(self, step: Step[object]) -> List[int]:
        """Finds the steps whose analytics made the value of a step.

        Args:
            step (Step[object]): The step.

        Returns:
            List[int]: The indices of those steps among the steps of the report:
                one for the value of an analytic, several for a value joined of
                several, and none for a given value.
        """
        return [self._indices[source] for source in self._plan.made_from(step)]

    def name(self, index: int) -> str:
        """Names a step as it is recorded.

        Args:
            index (int): The index of the step among the steps of the report.

        Returns:
            str: The name of its analytic.
        """
        return self._planned[index].name

    def failure(self, cause: NotComputed) -> Failure:
        """Gives the failure of the computation that left a step without a value.

        Args:
            cause (NotComputed): The computation that failed.

        Returns:
            Failure: The failure it ended with.
        """
        return self._step_record(cause.step, self._runs[cause.step]).failure(cause.keys)

    def steps(self) -> List[StepRecord]:
        """Records every step that computes an analytic.

        Returns:
            List[StepRecord]: The records, in the order of the plan.
        """
        return list(starmap(self._step_record, enumerate(self._runs)))

    def _step_record(self, index: int, runs: Sequence[StepRun]) -> StepRecord:
        planned = self._planned[index]

        return StepRecord(planned.name, planned.parameters, planned.inputs, runs)

    def compute(
        self,
        step: Step[object],
        analytic: Analytic[SourceType, ValueType],
        value: SourceType,
        keys: Keys,
    ) -> ValueType:
        """Computes the analytic of a step, times it and records the run.

        Args:
            step (Step[object]): The step.
            analytic (Analytic[SourceType, ValueType]): The analytic of the step.
            value (SourceType): The value the analytic is computed on.
            keys (Keys): The keys of the eaches the step is computed under.

        Returns:
            ValueType: The computed value.

        Raises:
            NoValueError: If the analytic fails and failures are recorded.
        """
        index = self._indices[step]
        error = self._planned[index].error
        started = perf_counter()

        if error is None:
            try:
                computed = analytic.compute(value)
            except Exception as raised:
                error = raised
            else:
                self._ran(index, keys, started, None)

                return computed

        cause = NotComputed(index, keys)
        self._ran(index, keys, started, Failure._from_exception(error))

        if self._on_failure is OnFailure.Raise:
            raise error

        if self._keep_exceptions:
            self._exceptions[cause] = error

        raise NoValueError(cause)

    def _ran(
        self, index: int, keys: Keys, started: float, failure: Optional[Failure]
    ) -> None:
        run = StepRun(keys, timedelta(seconds=perf_counter() - started), failure)
        self._runs[index].append(run)

        self._progress(index, [run], keys)

    def _progress(self, index: int, runs: Sequence[StepRun], keys: Keys) -> None:
        if self._on_progress is None:
            return

        self._progressed.add(index)

        self._on_progress(
            {
                "finished": self._step_record(index, runs),
                "keys": keys,
                "completed": len(self._progressed),
                "total": len(self._runs),
            }
        )


class Scope:
    """Where steps are computed: the run, or one key of an each inside it."""

    _run: Run
    _outcomes: Dict[Step[object], Held]
    _parent: Optional[Scope]
    _item: Optional[Step[object]]
    _item_outcome: Held
    _keys: Keys

    def __init__(
        self,
        run: Run,
        outcomes: Dict[Step[object], Held],
        parent: Optional[Scope] = None,
        item: Optional[Step[object]] = None,
        item_outcome: Held = None,
        keys: Keys = (),
    ) -> None:
        """Initializes a scope.

        Args:
            run (Run): The run the scope is part of.
            outcomes (Dict[Step[object], Held]): Where the outcomes of the steps
                computed in the scope are kept.
            parent (Optional[Scope]): The scope around the each this scope is
                one key of, or None for the scope of the run. Defaults to None.
            item (Optional[Step[object]]): The step that stands for the value
                of the key, or None for the scope of the run. Defaults to None.
            item_outcome (Held): The outcome of the key: its value, the cause
                it has none, or the partial outcome of an each that made it.
                Defaults to None.
            keys (Keys): The keys of the eaches around, from the outermost
                inwards. Defaults to no keys.
        """
        self._run = run
        self._outcomes = outcomes
        self._parent = parent
        self._item = item
        self._item_outcome = item_outcome
        self._keys = keys

    @property
    def run(self) -> Run:
        """The run the scope is part of.

        Returns:
            Run: The run.
        """
        return self._run

    def item(self) -> Union[Held, Partial]:
        """Gives the outcome of the key this scope is computed for.

        Returns:
            Union[Held, Partial]: The value, or the partial outcome of an each
                in which a key further in has no value.

        Raises:
            NoValueError: If the key has no value.
        """
        if isinstance(self._item_outcome, NotComputed):
            raise NoValueError(self._item_outcome)

        return self._item_outcome

    def outcome(self, step: Step[ValueType]) -> Union[ValueType, NotComputed, Partial]:
        """Gives the outcome of a step, computing it if it is not there yet.

        A step is computed in the scope of the innermost each it is inside of,
        so once for every key of that each and not once for every key of an
        each further in.

        Args:
            step (Step[ValueType]): The step.

        Returns:
            Union[ValueType, NotComputed, Partial]: The value, the cause the
                step has none, or the partial outcome of an each.
        """
        enclosing_items = self._run.plan.enclosing_items(step)
        scope = self

        while scope._parent is not None and scope._item not in enclosing_items:
            scope = scope._parent

        if step not in scope._outcomes:
            try:
                scope._outcomes[step] = step._compute(scope)
            except NoValueError as error:
                scope._outcomes[step] = error.cause

        return scope._outcomes[step]

    def value(self, step: Step[ValueType]) -> ValueType:
        """Gives the value of a step.

        Args:
            step (Step[ValueType]): The step.

        Returns:
            ValueType: The value.

        Raises:
            NoValueError: If the step has no value, or not for every key.
        """
        outcome = self.outcome(step)

        if isinstance(outcome, (NotComputed, Partial)):
            raise NoValueError(cause_of(outcome))

        return outcome

    def value_or_failure(self, step: Step[ValueType]) -> Union[ValueType, Failure]:
        """Gives the value of a step, or the failure that left it without one.

        Args:
            step (Step[ValueType]): The step.

        Returns:
            Union[ValueType, Failure]: The value or the failure.
        """
        outcome = self.outcome(step)

        if isinstance(outcome, (NotComputed, Partial)):
            return self._run.failure(cause_of(outcome))

        return outcome

    def compute(
        self,
        step: Step[object],
        analytic: Analytic[SourceType, ValueType],
        value: SourceType,
    ) -> ValueType:
        """Computes the analytic of a step on a value.

        Args:
            step (Step[object]): The step.
            analytic (Analytic[SourceType, ValueType]): The analytic of the step.
            value (SourceType): The value the analytic is computed on.

        Returns:
            ValueType: The computed value.
        """
        return self._run.compute(step, analytic, value, self._keys)

    def each(
        self,
        source: Step[ByKey[KeyType, SourceType]],
        item: Step[SourceType],
        body: Step[ValueType],
    ) -> Union[Mapping[KeyType, ValueType], Partial]:
        """Computes a step for the value of every key of a value by key.

        A key fails alone: the other keys keep their values. A key the value
        by key has no value for is passed on, so that the step computed for it
        fails with the same cause.

        Args:
            source (Step[ByKey[KeyType, SourceType]]): The step that gives the
                value by key.
            item (Step[SourceType]): The step that stands for the value of one
                key.
            body (Step[ValueType]): The step to compute for every key.

        Returns:
            Union[Mapping[KeyType, ValueType], Partial]: The values by key, or
                a partial outcome if a key has none.

        Raises:
            NoValueError: If the value by key has no value at all.
        """
        keyed = self.outcome(source)

        if isinstance(keyed, NotComputed):
            raise NoValueError(keyed)

        items = keyed.outcomes if isinstance(keyed, Partial) else keyed
        outcomes = {
            key: Scope(self._run, {}, self, item, outcome, (*self._keys, key)).outcome(
                body
            )
            for key, outcome in items.items()
        }
        values = {
            key: outcome
            for key, outcome in outcomes.items()
            if not isinstance(outcome, (NotComputed, Partial))
        }

        return values if len(values) == len(outcomes) else Partial(outcomes)
