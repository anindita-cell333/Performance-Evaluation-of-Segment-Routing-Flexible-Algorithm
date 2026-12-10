"""Router LFIB entry and SPF-run accounting for SR-MPLS Flex-Algo."""

from __future__ import annotations

from dataclasses import dataclass

from flexalgo.sid import SidTable
from flexalgo.spf import SpfResult
from flexalgo.topology import Topology


@dataclass(frozen=True)
class LfibEntry:
    """Single forwarding entry in a router's MPLS LFIB.

    Args:
        algo_id: Algorithm ID (0 for default, >=128 for Flex-Algo).
        dest_router: Destination router ID.
        prefix_sid: Global SRGB label for ``(dest_router, algo_id)``.
        next_hop: Immediate next-hop router ID on the deterministic SPF path.
        path_cost: Total IGP cost along the chosen path.
        path_delay: Total delay (ms) along the chosen path.

    Complexity:
        O(1).
    """

    algo_id: int
    dest_router: int
    prefix_sid: int
    next_hop: int
    path_cost: int
    path_delay: float


@dataclass(frozen=True)
class RouterState:
    """Per-router control-plane and data-plane state summary.

    Conventions:
        - ``prefix_lfib_entries`` counts one entry per REMOTE participating destination
          reachable in each algorithm the router supports (self SIDs and unreachable
          destinations are excluded; unsupported algorithms contribute 0).
        - ``adj_lfib_entries`` equals the router's physical link degree (one Adjacency-SID
          per incident link, constant across algorithms).
        - ``total_lfib_entries = prefix_lfib_entries + adj_lfib_entries``.
        - ``spf_runs`` counts actual SPF computations executed at this router across all
          supported algorithms (including Algorithm 0).

    Args:
        router_id: Router identifier.
        supported_algos: Sorted tuple of algorithm IDs supported by this router.
        prefix_lfib_entries: Primary LFIB entry count (Prefix-SID entries).
        adj_lfib_entries: Constant Adjacency-SID LFIB overhead (local link count).
        total_lfib_entries: Combined ``prefix_lfib_entries + adj_lfib_entries``.
        spf_runs: Number of SPF executions rooted at this router.
        per_algo_prefix_entries: Mapping ``algo_id -> count`` of prefix LFIB entries.
        entries: Tuple of ``LfibEntry`` objects installed at this router.

    Complexity:
        O(A * N) per router.
    """

    router_id: int
    supported_algos: tuple[int, ...]
    prefix_lfib_entries: int
    adj_lfib_entries: int
    total_lfib_entries: int
    spf_runs: int
    per_algo_prefix_entries: dict[int, int]
    entries: tuple[LfibEntry, ...]


@dataclass(frozen=True)
class StateReport:
    """Aggregated router state metrics across all routers in a topology.

    Args:
        per_router: Mapping ``router_id -> RouterState``.
        mean_prefix_lfib: Mean Prefix-SID LFIB entries per router.
        min_prefix_lfib: Minimum Prefix-SID LFIB entries across routers.
        max_prefix_lfib: Maximum Prefix-SID LFIB entries across routers.
        mean_adj_lfib: Mean Adjacency-SID entries per router.
        mean_total_lfib: Mean total LFIB entries per router.
        min_total_lfib: Minimum total LFIB entries across routers.
        max_total_lfib: Maximum total LFIB entries across routers.
        mean_spf_runs: Mean SPF runs per router.
        min_spf_runs: Minimum SPF runs across routers.
        max_spf_runs: Maximum SPF runs across routers.

    Complexity:
        O(N) aggregation.
    """

    per_router: dict[int, RouterState]
    mean_prefix_lfib: float
    min_prefix_lfib: int
    max_prefix_lfib: int
    mean_adj_lfib: float
    mean_total_lfib: float
    min_total_lfib: int
    max_total_lfib: int
    mean_spf_runs: float
    min_spf_runs: int
    max_spf_runs: int


def compute_router_states(
    topology: Topology,
    spf_results: dict[int, SpfResult],
    sid_table: SidTable,
) -> StateReport:
    """Build LFIB tables and count SPF executions at every router from SPF outputs.

    Args:
        topology: Base SR-MPLS ``Topology``.
        spf_results: Mapping ``algo_id -> SpfResult`` for every active algorithm.
        sid_table: Allocated ``SidTable`` for ``topology``.

    Returns:
        ``StateReport`` containing per-router details and network-wide summaries.

    Complexity:
        O(|algos| * N^2).
    """
    sorted_algos = sorted(spf_results.keys())
    per_router: dict[int, RouterState] = {}

    for router_id in topology.routers:
        entries: list[LfibEntry] = []
        per_algo_counts: dict[int, int] = {}
        supported_algos: list[int] = []
        spf_count = 0

        for algo_id in sorted_algos:
            if not topology.supports(router_id, algo_id):
                per_algo_counts[algo_id] = 0
                continue
            supported_algos.append(algo_id)
            spf_res = spf_results[algo_id]
            spf_count += spf_res.spf_runs.get(router_id, 0)

            src_next_hops = spf_res.next_hops.get(router_id, {})
            algo_entry_count = 0
            for dst in spf_res.active_nodes:
                if dst == router_id or dst not in src_next_hops:
                    continue
                sid = sid_table.get_prefix_sid(dst, algo_id)
                entries.append(
                    LfibEntry(
                        algo_id=algo_id,
                        dest_router=dst,
                        prefix_sid=sid,
                        next_hop=src_next_hops[dst],
                        path_cost=spf_res.path_costs[router_id][dst],
                        path_delay=spf_res.path_delays[router_id][dst],
                    )
                )
                algo_entry_count += 1
            per_algo_counts[algo_id] = algo_entry_count

        prefix_count = len(entries)
        adj_count = topology.adjacency_count(router_id)
        total_count = prefix_count + adj_count

        per_router[router_id] = RouterState(
            router_id=router_id,
            supported_algos=tuple(supported_algos),
            prefix_lfib_entries=prefix_count,
            adj_lfib_entries=adj_count,
            total_lfib_entries=total_count,
            spf_runs=spf_count,
            per_algo_prefix_entries=per_algo_counts,
            entries=tuple(entries),
        )

    prefix_vals = [st.prefix_lfib_entries for st in per_router.values()]
    adj_vals = [st.adj_lfib_entries for st in per_router.values()]
    total_vals = [st.total_lfib_entries for st in per_router.values()]
    spf_vals = [st.spf_runs for st in per_router.values()]
    n = len(per_router)

    return StateReport(
        per_router=per_router,
        mean_prefix_lfib=sum(prefix_vals) / n,
        min_prefix_lfib=min(prefix_vals),
        max_prefix_lfib=max(prefix_vals),
        mean_adj_lfib=sum(adj_vals) / n,
        mean_total_lfib=sum(total_vals) / n,
        min_total_lfib=min(total_vals),
        max_total_lfib=max(total_vals),
        mean_spf_runs=sum(spf_vals) / n,
        min_spf_runs=min(spf_vals),
        max_spf_runs=max(spf_vals),
    )
