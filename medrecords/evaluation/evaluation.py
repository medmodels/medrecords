"""Evaluation class: a name, the inputs and the outline of a report."""

from __future__ import annotations

from datetime import datetime, timedelta
from importlib.metadata import version
from time import perf_counter
from typing import (
    TYPE_CHECKING,
    Dict,
    Generic,
    Mapping,
    Optional,
    Sequence,
    Tuple,
    TypeVar,
)

from medrecords.evaluation._json import copy_details
from medrecords.evaluation._run import OnFailure, Plan, Run
from medrecords.evaluation.outline import Outline
from medrecords.evaluation.report import Report

if TYPE_CHECKING:
    from graphrecords import Value

    from medrecords.evaluation._run import ProgressHandler
    from medrecords.evaluation.analytic import Detail, Shown
    from medrecords.evaluation.outline import MemberOf
    from medrecords.evaluation.step import Inputs, Step

InputsType = TypeVar("InputsType")

ResultType = TypeVar("ResultType")


class Evaluation(Generic[InputsType]):
    """A name, the inputs and the outline of what is reported.

    The outline is the results and sections in the order every output shows them.
    Running the evaluation on inputs gives a report, and every output reads the
    report. The name, kind, description, parameters and keys of the evaluation
    become those of the report.
    """

    _name: str
    _description: Optional[str]
    _kind: Optional[str]
    _parameters: Dict[str, Detail]
    _keys: Tuple[Value, ...]
    _outline: Outline
    _plan: Plan

    def __init__(
        self,
        name: str,
        inputs: Inputs[InputsType],
        members: Sequence[MemberOf[Shown]],
        description: Optional[str] = None,
        *,
        kind: Optional[str] = None,
        parameters: Optional[Mapping[str, Detail]] = None,
        keys: Sequence[Value] = (),
    ) -> None:
        """Initializes an evaluation.

        A ValueError is raised if two members of one section have the same name,
        a result or section is in the outline twice, a section by key takes the
        key of a section around it or holds no result indexed with its key, a
        result or the titles of a section are indexed with the key of a section
        they are not inside, a step made inside an each is used outside it, a
        step comes from other inputs, or a reference or the failures are taken
        of a member that is not in the outline or is inside a section by key.

        Args:
            name (str): The name of the evaluation.
            inputs (Inputs[InputsType]): The step that stands for the value the
                evaluation is run on.
            members (Sequence[MemberOf[Shown]]): The results and sections of the
                evaluation, in the order they are shown.
            description (Optional[str]): The text under the name of the report.
                Defaults to None.
            kind (Optional[str]): The kind of report, which an output shows
                above the name, or None for none. Defaults to None.
            parameters (Optional[Mapping[str, Detail]]): What the evaluation was
                configured with, shown with its name and description. Defaults
                to None.
            keys (Sequence[Value]): The keys that name the same series in every
                result, in a fixed order, so that an output gives each the same
                colour everywhere. Defaults to no keys.
        """
        self._name = name
        self._description = description
        self._kind = kind
        self._parameters = {} if parameters is None else copy_details(parameters)
        self._keys = tuple(keys)
        self._outline = Outline(members)
        self._plan = Plan(inputs, self._outline.steps())

        self._outline.check(self._plan)

    def report(
        self,
        inputs: InputsType,
        on_failure: OnFailure = OnFailure.Record,
        on_progress: Optional[ProgressHandler] = None,
    ) -> Report:
        """Runs the evaluation on inputs.

        A step is computed once, after the steps it reads, and its value is
        dropped when the last step that reads it has run. If a step fails,
        every step that needs it is not computed either, and each result among
        them is recorded as not computed with the step that raised as its
        cause. A ValueError is raised if a result has a key that a report
        cannot store.

        Args:
            inputs (InputsType): The value the steps are computed on.
            on_failure (OnFailure): Whether a failing analytic is recorded in
                the report or raises its exception and ends the run. Defaults
                to OnFailure.Record.
            on_progress (Optional[ProgressHandler]): Called after every computed
                analytic. An exception it raises ends the run, whatever the
                failure policy is. Defaults to None.

        Returns:
            Report: The report of the run.
        """
        started_at = datetime.now().astimezone()
        clock = perf_counter()
        run = Run(self._plan, inputs, on_failure, on_progress, self._outline)
        records = self._outline.records(run)
        entries = self._outline.entries(run, records)

        return Report(
            self._name,
            self._description,
            entries,
            list(records.values()),
            run.steps(),
            started_at,
            timedelta(seconds=perf_counter() - clock),
            version=version("medrecords"),
            kind=self._kind,
            parameters=self._parameters,
            keys=self._keys,
        )

    def read(self, report: Report, step: Step[ResultType]) -> ResultType:
        """Reads the value of a reported step back from a report.

        A ValueError is raised if no result of the evaluation reports the step,
        and a NoResultError if the result, or a part of it, was not computed or
        is not in the report.

        Args:
            report (Report): A report of this evaluation, from a run or from a
                file.
            step (Step[ResultType]): A step that a result of the evaluation
                reports.

        Returns:
            ResultType: The value of the step. Levels of keys that were grouped
                values are read back as grouped values.
        """
        return self._outline.read(report.results, step)

    def __repr__(self) -> str:
        """Returns the string representation of the Evaluation.

        Returns:
            str: The name of the Evaluation.
        """
        return f"Evaluation({self._name!r})"
