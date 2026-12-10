"""Prefix-SID and Adjacency-SID allocation for SR-MPLS Flex-Algo."""

from __future__ import annotations

from dataclasses import dataclass

from flexalgo.fad import FlexAlgoDefinition
from flexalgo.topology import Link, Topology

SRGB_BASE: int = 16000
ADJ_SID_BASE: int = 24000
ALGO_OFFSET_MAP: dict[int, int] = {
    0: 0,
    128: 1,
    129: 2,
    130: 3,
    131: 4,
}


@dataclass(frozen=True)
class SidTable:
    """Allocated SR-MPLS Prefix-SIDs and Adjacency-SIDs for a topology.

    Prefix-SID formula:
        ``label = SRGB_BASE + algo_offset * N + router_id``
        assigned only for routers participating in ``algo_id``.

    Adjacency-SID formula:
        Sequential labels starting at ``ADJ_SID_BASE`` (one per directed adjacency ``u -> v``).

    Args:
        num_routers: Total router count N.
        prefix_sids: Mapping ``(router_id, algo_id) -> int`` MPLS label.
        adj_sids: Mapping ``(u, v) -> int`` directed adjacency label.
        reverse_prefix: Mapping ``label -> (router_id, algo_id)``.
        reverse_adj: Mapping ``label -> (u, v)``.

    Complexity:
        O(A * N + |E|) storage where A is number of active algorithms.
    """

    num_routers: int
    prefix_sids: dict[tuple[int, int], int]
    adj_sids: dict[tuple[int, int], int]
    reverse_prefix: dict[int, tuple[int, int]]
    reverse_adj: dict[int, tuple[int, int]]

    def get_prefix_sid(self, router_id: int, algo_id: int) -> int:
        """Return Prefix-SID label for ``(router_id, algo_id)``."""
        key = (router_id, algo_id)
        if key not in self.prefix_sids:
            raise KeyError(
                f"Router {router_id} has no Prefix-SID for algo {algo_id} (unsupported?)"
            )
        return self.prefix_sids[key]

    def get_adj_sid(self, u: int, v: int) -> int:
        """Return Adjacency-SID label for directed link ``u -> v``."""
        key = (u, v)
        if key not in self.adj_sids:
            raise KeyError(f"No Adjacency-SID for directed link ({u}, {v})")
        return self.adj_sids[key]

    def sids_for_router(self, router_id: int) -> dict[int, int]:
        """Return ``{algo_id: label}`` for all algorithms ``router_id`` supports."""
        return {
            algo_id: label
            for (r, algo_id), label in sorted(self.prefix_sids.items(), key=lambda kv: kv[0][1])
            if r == router_id
        }


def allocate_sids(topology: Topology, fads: list[FlexAlgoDefinition]) -> SidTable:
    """Allocate globally unique Prefix-SIDs and Adjacency-SIDs for ``topology`` and ``fads``.

    Args:
        topology: Base SR-MPLS ``Topology``.
        fads: List of active ``FlexAlgoDefinition`` objects (starting with Algo 0).

    Returns:
        Validated ``SidTable`` with verified label uniqueness.

    Raises:
        ValueError: If label collision occurs or algorithm offset is unregistered.

    Complexity:
        O(|fads| * N + |E|).
    """
    n = topology.num_routers
    prefix_sids: dict[tuple[int, int], int] = {}
    reverse_prefix: dict[int, tuple[int, int]] = {}

    for fad in fads:
        if fad.algo_id in ALGO_OFFSET_MAP:
            offset = ALGO_OFFSET_MAP[fad.algo_id]
        elif fad.algo_id >= 128:
            offset = fad.algo_id - 127
        else:
            raise ValueError(f"Unsupported algo_id {fad.algo_id} for SID offset")

        for router_id in topology.participants(fad.algo_id):
            label = SRGB_BASE + offset * n + router_id
            if label in reverse_prefix:
                raise ValueError(
                    f"Prefix-SID collision at label {label}: "
                    f"{reverse_prefix[label]} vs {(router_id, fad.algo_id)}"
                )
            prefix_sids[(router_id, fad.algo_id)] = label
            reverse_prefix[label] = (router_id, fad.algo_id)

    adj_sids: dict[tuple[int, int], int] = {}
    reverse_adj: dict[int, tuple[int, int]] = {}
    next_adj_label = ADJ_SID_BASE
    for link in topology.links:
        link_u_v: Link = link
        for src, dst in ((link_u_v.u, link_u_v.v), (link_u_v.v, link_u_v.u)):
            if next_adj_label in reverse_prefix:
                next_adj_label = max(reverse_prefix.keys()) + 1
            adj_sids[(src, dst)] = next_adj_label
            reverse_adj[next_adj_label] = (src, dst)
            next_adj_label += 1

    return SidTable(
        num_routers=n,
        prefix_sids=prefix_sids,
        adj_sids=adj_sids,
        reverse_prefix=reverse_prefix,
        reverse_adj=reverse_adj,
    )
