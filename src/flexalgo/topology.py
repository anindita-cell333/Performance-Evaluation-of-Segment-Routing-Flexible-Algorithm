"""Network topology generation, attributes, colouring, support flags, and BFS check."""

from __future__ import annotations

import math
from collections import deque
from collections.abc import Iterable
from dataclasses import dataclass, field

import numpy as np

from flexalgo.fad import DEFAULT_ALGO_ID, FLEX_ALGO_SEQUENCE, VALID_LINK_COLOURS

# Physical and generation constants (documented in report Section III-A)
MIN_ROUTERS: int = 2
MIN_IGP_COST: int = 1
MAX_IGP_COST: int = 50
BASE_DELAY_MIN_MS: float = 1.0
BASE_DELAY_SPAN_MS: float = 19.0
DELAY_JITTER_LOW: float = 0.65
DELAY_JITTER_HIGH: float = 1.55
WAXMAN_ALPHA: float = 0.6
WAXMAN_BETA: float = 0.4
DEFAULT_TARGET_AVG_DEGREE: float = 3.8
MAX_DIAMETER_UNIT_SQUARE: float = math.sqrt(2.0)


@dataclass(frozen=True)
class Link:
    """Undirected SR-MPLS network link with IGP cost, delay, and colour.

    Endpoints are stored canonically as ``u < v``.

    Args:
        u: Lower router ID endpoint.
        v: Higher router ID endpoint.
        igp_cost: Positive integer IGP link metric (typically 1-50).
        delay: Link propagation/queueing delay in milliseconds (> 0).
        colour: Link administrative colour ("red", "blue", or "none").

    Complexity:
        O(1) construction and validation.
    """

    u: int
    v: int
    igp_cost: int
    delay: float
    colour: str = "none"

    def __post_init__(self) -> None:
        """Validate canonical endpoints and link attribute ranges."""
        if self.u == self.v:
            raise ValueError(f"Self-loops are not allowed: ({self.u}, {self.v})")
        if self.u > self.v:
            u_orig, v_orig = self.u, self.v
            object.__setattr__(self, "u", v_orig)
            object.__setattr__(self, "v", u_orig)
        if self.igp_cost < 1:
            raise ValueError(f"igp_cost must be >= 1, got {self.igp_cost}")
        if self.delay <= 0.0 or not math.isfinite(self.delay):
            raise ValueError(f"delay must be finite and > 0, got {self.delay}")
        if self.colour not in VALID_LINK_COLOURS:
            raise ValueError(
                f"colour must be one of {sorted(VALID_LINK_COLOURS)}, got {self.colour!r}"
            )

    @property
    def endpoints(self) -> tuple[int, int]:
        """Return canonical ``(u, v)`` tuple."""
        return (self.u, self.v)

    def other(self, node: int) -> int:
        """Return the opposite endpoint of ``node``.

        Args:
            node: One endpoint of this link.

        Returns:
            The other endpoint router ID.
        """
        if node == self.u:
            return self.v
        if node == self.v:
            return self.u
        raise ValueError(f"Node {node} is not incident to link ({self.u}, {self.v})")


def is_connected_bfs(nodes: Iterable[int], links: Iterable[Link]) -> bool:
    """Check graph connectivity using our own Breadth-First Search (BFS).

    Args:
        nodes: Iterable of router IDs.
        links: Iterable of undirected ``Link`` objects.

    Returns:
        True if the graph has <= 1 node or all nodes are mutually reachable.

    Complexity:
        O(|V| + |E|).
    """
    node_list = list(nodes)
    if len(node_list) <= 1:
        return True
    node_set = set(node_list)
    adj: dict[int, list[int]] = {n: [] for n in node_list}
    for link in links:
        if link.u in node_set and link.v in node_set:
            adj[link.u].append(link.v)
            adj[link.v].append(link.u)

    start = node_list[0]
    visited: set[int] = {start}
    queue: deque[int] = deque([start])
    while queue:
        curr = queue.popleft()
        for nbr in adj[curr]:
            if nbr not in visited:
                visited.add(nbr)
                queue.append(nbr)
    return len(visited) == len(node_set)


@dataclass
class Topology:
    """Complete SR-MPLS network topology with router coordinates and Flex-Algo flags.

    Args:
        routers: Sorted list of integer router IDs ``0 .. N-1``.
        links: Sorted list of unique undirected ``Link`` objects.
        positions: Mapping ``router_id -> (x, y)`` coordinates.
        support_flags: Mapping ``algo_id -> frozenset[int]`` of participating router IDs.
        seed: Random seed used to construct the topology (or None for hand-built graphs).
        metadata: Optional descriptive key-value pairs.

    Complexity:
        O(|V| + |E|) initialization and validation.
    """

    routers: list[int]
    links: list[Link]
    positions: dict[int, tuple[float, float]] = field(default_factory=dict)
    support_flags: dict[int, frozenset[int]] = field(default_factory=dict)
    seed: int | None = None
    metadata: dict[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        """Validate router IDs, edge uniqueness, connectivity, and support flags."""
        self.routers = sorted(self.routers)
        if len(self.routers) < MIN_ROUTERS:
            raise ValueError(f"Topology requires >= {MIN_ROUTERS} routers, got {len(self.routers)}")
        router_set = set(self.routers)
        if len(router_set) != len(self.routers):
            raise ValueError("Duplicate router IDs detected")

        seen_edges: set[tuple[int, int]] = set()
        for link in self.links:
            if link.u not in router_set or link.v not in router_set:
                raise ValueError(f"Link {link.endpoints} references unknown router")
            if link.endpoints in seen_edges:
                raise ValueError(f"Duplicate link {link.endpoints}")
            seen_edges.add(link.endpoints)
        self.links = sorted(self.links, key=lambda e: (e.u, e.v))

        if not is_connected_bfs(self.routers, self.links):
            raise ValueError("Base topology must be connected")

        if DEFAULT_ALGO_ID not in self.support_flags:
            self.support_flags[DEFAULT_ALGO_ID] = frozenset(self.routers)
        elif set(self.support_flags[DEFAULT_ALGO_ID]) != router_set:
            raise ValueError("Algorithm 0 must be supported by all routers")

        for algo_id, members in self.support_flags.items():
            if not set(members).issubset(router_set):
                raise ValueError(f"Unknown router ID in support_flags for algo {algo_id}")

        if not self.positions:
            angle_step = 2.0 * math.pi / len(self.routers)
            self.positions = {
                r: (0.5 + 0.4 * math.cos(i * angle_step), 0.5 + 0.4 * math.sin(i * angle_step))
                for i, r in enumerate(self.routers)
            }

    @property
    def num_routers(self) -> int:
        """Return total number of routers N."""
        return len(self.routers)

    @property
    def num_links(self) -> int:
        """Return total number of undirected links |E|."""
        return len(self.links)

    @property
    def average_degree(self) -> float:
        """Return average node degree 2|E|/N."""
        return (2.0 * self.num_links) / self.num_routers

    def supports(self, router_id: int, algo_id: int) -> bool:
        """Return True if ``router_id`` participates in ``algo_id``.

        Args:
            router_id: Router identifier.
            algo_id: Algorithm identifier.

        Returns:
            Boolean participation flag.

        Complexity:
            O(1).
        """
        if algo_id not in self.support_flags:
            raise KeyError(f"Algorithm {algo_id} not registered in topology support_flags")
        return router_id in self.support_flags[algo_id]

    def participants(self, algo_id: int) -> list[int]:
        """Return sorted list of router IDs supporting ``algo_id``.

        Args:
            algo_id: Algorithm identifier.

        Returns:
            Sorted list of participating router IDs.

        Complexity:
            O(N log N).
        """
        if algo_id not in self.support_flags:
            raise KeyError(f"Algorithm {algo_id} not registered in topology support_flags")
        return sorted(self.support_flags[algo_id])

    def adjacency_count(self, router_id: int) -> int:
        """Return number of physical links incident to ``router_id``.

        Args:
            router_id: Router identifier.

        Returns:
            Degree of ``router_id`` in the base topology.

        Complexity:
            O(|E|).
        """
        return sum(1 for link in self.links if link.u == router_id or link.v == router_id)

    def link_lookup(self) -> dict[tuple[int, int], Link]:
        """Return symmetric dictionary mapping ``(u, v)`` and ``(v, u)`` to ``Link``.

        Complexity:
            O(|E|).
        """
        table: dict[tuple[int, int], Link] = {}
        for link in self.links:
            table[(link.u, link.v)] = link
            table[(link.v, link.u)] = link
        return table

    def without_link(self, u: int, v: int) -> Topology:
        """Return a new ``Topology`` with undirected link ``(u, v)`` removed.

        Used for single-link failure simulation when the remaining graph stays connected
        or for constructing pruned post-failure views. Note: if removing the link
        disconnects the base topology, ``Topology`` raises ``ValueError``; failure
        analysis operates directly on pruned topologies via ``failures.py``.

        Args:
            u: First endpoint.
            v: Second endpoint.

        Returns:
            New ``Topology`` without edge ``(min(u,v), max(u,v))``.

        Complexity:
            O(|V| + |E|).
        """
        target = (min(u, v), max(u, v))
        remaining = [link for link in self.links if link.endpoints != target]
        return Topology(
            routers=list(self.routers),
            links=remaining,
            positions=dict(self.positions),
            support_flags=dict(self.support_flags),
            seed=self.seed,
            metadata=dict(self.metadata),
        )


def _euclidean_dist(p1: tuple[float, float], p2: tuple[float, float]) -> float:
    """Return 2D Euclidean distance between two coordinates."""
    return math.hypot(p1[0] - p2[0], p1[1] - p2[1])


def generate_waxman_topology(
    num_routers: int = 20,
    excluded_pct: float = 0.15,
    support_pct: float = 1.0,
    seed: int = 42,
    target_avg_degree: float = DEFAULT_TARGET_AVG_DEGREE,
    algo_ids: tuple[int, ...] = FLEX_ALGO_SEQUENCE,
) -> Topology:
    """Generate a connected Waxman-style SR-MPLS topology with attributes and flags.

    Construction steps (pure Python/NumPy, no NetworkX):
        1. Place ``num_routers`` nodes uniformly in the unit square ``[0, 1]^2``.
        2. Build a random spanning tree (connecting each node in a shuffled order to
           a random earlier node weighted inversely by distance) to guarantee connectivity.
        3. Add remaining candidate edges sampled with Waxman probability
           ``alpha * exp(-d(u,v) / (beta * L))`` until reaching ``round(target_avg_degree * N / 2)``
           edges.
        4. Verify connectivity with ``is_connected_bfs``.
        5. Assign ``igp_cost ~ UniformInt(1, 50)`` and ``delay = base(dist) * jitter``.
        6. Colour exactly ``round(excluded_pct * |E|)`` links ``"red"`` and a disjoint
           ``round(excluded_pct * |E|)`` links ``"blue"``.
        7. Sample ``round(support_pct * N)`` participating routers independently per Flex-Algo.

    Args:
        num_routers: Number of routers ``N`` (>= 10).
        excluded_pct: Fraction of links coloured red and fraction coloured blue in [0.0, 0.5].
        support_pct: Fraction of routers supporting each Flex-Algo in [0.0, 1.0].
        seed: Integer PRNG seed for full reproducibility.
        target_avg_degree: Target average router degree (~3.5-4.0).
        algo_ids: Flex-Algo IDs for which support flags are generated.

    Returns:
        Validated connected ``Topology`` instance.

    Raises:
        ValueError: If parameters are out of valid bounds.

    Complexity:
        O(N^2) due to pairwise candidate distance evaluation.
    """
    if num_routers < 10:
        raise ValueError(f"num_routers must be >= 10, got {num_routers}")
    if not (0.0 <= excluded_pct <= 0.5):
        raise ValueError(f"excluded_pct must be in [0.0, 0.5], got {excluded_pct}")
    if not (0.0 <= support_pct <= 1.0):
        raise ValueError(f"support_pct must be in [0.0, 1.0], got {support_pct}")
    if target_avg_degree < 2.0 * (num_routers - 1) / num_routers:
        raise ValueError(
            f"target_avg_degree={target_avg_degree} is below spanning-tree minimum for N={num_routers}"
        )

    rng = np.random.default_rng(seed)
    routers = list(range(num_routers))
    coords = rng.uniform(0.0, 1.0, size=(num_routers, 2))
    positions: dict[int, tuple[float, float]] = {
        r: (float(coords[r, 0]), float(coords[r, 1])) for r in routers
    }

    # Step 1: Spanning tree over a random permutation for guaranteed connectivity.
    perm = rng.permutation(num_routers).tolist()
    edge_set: set[tuple[int, int]] = set()
    for idx in range(1, num_routers):
        u = perm[idx]
        candidates = perm[:idx]
        dists = np.array([_euclidean_dist(positions[u], positions[v]) for v in candidates])
        # Distance-biased attachment keeps spanning tree realistic without collapsing into a star.
        weights = np.exp(-dists / (WAXMAN_BETA * MAX_DIAMETER_UNIT_SQUARE))
        probs = weights / weights.sum()
        v = int(rng.choice(candidates, p=probs))
        edge_set.add((min(u, v), max(u, v)))

    # Step 2: Add extra Waxman-weighted edges to reach target edge count.
    max_edges = num_routers * (num_routers - 1) // 2
    target_edges = min(max_edges, max(num_routers - 1, round(target_avg_degree * num_routers / 2.0)))

    remaining_pairs: list[tuple[int, int]] = []
    pair_weights: list[float] = []
    for u in range(num_routers):
        for v in range(u + 1, num_routers):
            if (u, v) not in edge_set:
                d = _euclidean_dist(positions[u], positions[v])
                w = WAXMAN_ALPHA * math.exp(-d / (WAXMAN_BETA * MAX_DIAMETER_UNIT_SQUARE))
                remaining_pairs.append((u, v))
                pair_weights.append(w)

    needed = target_edges - len(edge_set)
    if needed > 0 and remaining_pairs:
        weight_arr = np.asarray(pair_weights, dtype=float)
        prob_arr = weight_arr / weight_arr.sum()
        chosen_indices = rng.choice(
            len(remaining_pairs),
            size=min(needed, len(remaining_pairs)),
            replace=False,
            p=prob_arr,
        )
        for idx in chosen_indices:
            edge_set.add(remaining_pairs[int(idx)])

    sorted_edges = sorted(edge_set)
    num_links = len(sorted_edges)

    # Step 3: Assign colours (disjoint red and blue sets of size round(excluded_pct * |E|)).
    # Leave one neutral link when an odd edge count cannot split equally.
    num_per_colour = min(round(excluded_pct * num_links), num_links // 2)
    link_colours = ["none"] * num_links
    if num_per_colour > 0:
        coloured_indices = rng.choice(num_links, size=2 * num_per_colour, replace=False)
        for idx in coloured_indices[:num_per_colour]:
            link_colours[int(idx)] = "red"
        for idx in coloured_indices[num_per_colour:]:
            link_colours[int(idx)] = "blue"

    # Step 4: Assign IGP costs and distance-based jittered delays.
    links: list[Link] = []
    for idx, (u, v) in enumerate(sorted_edges):
        igp_cost = int(rng.integers(MIN_IGP_COST, MAX_IGP_COST + 1))
        dist = _euclidean_dist(positions[u], positions[v])
        base_delay = BASE_DELAY_MIN_MS + BASE_DELAY_SPAN_MS * (dist / MAX_DIAMETER_UNIT_SQUARE)
        jitter = float(rng.uniform(DELAY_JITTER_LOW, DELAY_JITTER_HIGH))
        delay = round(base_delay * jitter, 4)
        links.append(Link(u=u, v=v, igp_cost=igp_cost, delay=delay, colour=link_colours[idx]))

    if not is_connected_bfs(routers, links):
        raise RuntimeError("Generated topology failed internal BFS connectivity check")

    # Step 5: Router algorithm participation flags.
    support_flags: dict[int, frozenset[int]] = {DEFAULT_ALGO_ID: frozenset(routers)}
    num_support = round(support_pct * num_routers)
    for algo_id in algo_ids:
        if num_support == 0:
            support_flags[algo_id] = frozenset()
        elif num_support == num_routers:
            support_flags[algo_id] = frozenset(routers)
        else:
            chosen = rng.choice(routers, size=num_support, replace=False)
            support_flags[algo_id] = frozenset(int(r) for r in chosen)

    return Topology(
        routers=routers,
        links=links,
        positions=positions,
        support_flags=support_flags,
        seed=seed,
        metadata={
            "excluded_pct": excluded_pct,
            "support_pct": support_pct,
            "target_avg_degree": target_avg_degree,
        },
    )
