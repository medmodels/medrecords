"""Analytics over the groups of a MedRecord."""

from __future__ import annotations

from typing import TYPE_CHECKING, List

from graphrecords import groups

from medrecords.evaluation.analytic import Analytic
from medrecords.evaluation.query.query import Query
from medrecords.evaluation.values.table import Table
from medrecords.medrecord import MedRecord

if TYPE_CHECKING:
    from medrecords.evaluation.values.table import Cell


class GroupSizes(Analytic[MedRecord, Table]):
    """How many nodes and edges every group contains."""

    def compute(self, medrecord: MedRecord) -> Table:
        """Counts the nodes and edges per group.

        Args:
            medrecord (MedRecord): The MedRecord to look at.

        Returns:
            Table: One row per group with its node and edge counts.
        """
        edge_counts = dict(Query(groups().edge_count()).compute(medrecord))
        rows: List[List[Cell]] = [
            [group, node_count, edge_counts[group]]
            for group, node_count in Query(groups().node_count()).compute(medrecord)
        ]

        return Table(["group", "nodes", "edges"], rows)
