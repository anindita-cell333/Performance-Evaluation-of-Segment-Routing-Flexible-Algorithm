"""Bonus B3: Pure-Python GML loader mapping Internet Topology Zoo graphs to Topology."""

from __future__ import annotations

import math
import re
from pathlib import Path
from typing import Literal

import numpy as np

from flexalgo.fad import DEFAULT_ALGO_ID, FLEX_ALGO_SEQUENCE
from flexalgo.topology import Link, Topology, is_connected_bfs

EARTH_RADIUS_KM: float = 6371.0
FIBER_SPEED_KM_PER_MS: float = 200.0
MIN_GEO_DELAY_MS: float = 0.5

# Small offline GML test fixture (synthetic 11-node WAN with lat/lon coordinates) used
# for deterministic unit testing and offline demonstration when topology-zoo.org is unreachable.
EMBEDDED_SAMPLE_GML: str = """graph [
  directed 0
  node [ id 0 label "Seattle" Latitude 47.6062 Longitude -122.3321 ]
  node [ id 1 label "Sunnyvale" Latitude 37.3688 Longitude -122.0363 ]
  node [ id 2 label "LosAngeles" Latitude 34.0522 Longitude -118.2437 ]
  node [ id 3 label "SaltLake" Latitude 40.7608 Longitude -111.8910 ]
  node [ id 4 label "Denver" Latitude 39.7392 Longitude -104.9903 ]
  node [ id 5 label "KansasCity" Latitude 39.0997 Longitude -94.5786 ]
  node [ id 6 label "Houston" Latitude 29.7604 Longitude -95.3698 ]
  node [ id 7 label "Chicago" Latitude 41.8781 Longitude -87.6298 ]
  node [ id 8 label "Atlanta" Latitude 33.7490 Longitude -84.3880 ]
  node [ id 9 label "Washington" Latitude 38.9072 Longitude -77.0369 ]
  node [ id 10 label "NewYork" Latitude 40.7128 Longitude -74.0060 ]
  edge [ source 0 target 1 ]
  edge [ source 0 target 3 ]
  edge [ source 1 target 2 ]
  edge [ source 1 target 3 ]
  edge [ source 1 target 4 ]
  edge [ source 2 target 6 ]
  edge [ source 3 target 4 ]
  edge [ source 4 target 5 ]
  edge [ source 5 target 6 ]
  edge [ source 5 target 7 ]
  edge [ source 6 target 8 ]
  edge [ source 7 target 8 ]
  edge [ source 7 target 10 ]
  edge [ source 8 target 9 ]
  edge [ source 9 target 10 ]
]
"""

_BLOCK_NODE_RE = re.compile(r"node\s*\[([^\]]*)\]", re.IGNORECASE | re.DOTALL)
_BLOCK_EDGE_RE = re.compile(r"edge\s*\[([^\]]*)\]", re.IGNORECASE | re.DOTALL)
_KV_RE = re.compile(r'([A-Za-z_][A-Za-z0-9_]*)\s+("([^"]*)"|[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)')


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute great-circle distance in kilometers between two (lat, lon) points.

    Args:
        lat1: Latitude of point 1 in degrees.
        lon1: Longitude of point 1 in degrees.
        lat2: Latitude of point 2 in degrees.
        lon2: Longitude of point 2 in degrees.

    Returns:
        Great-circle distance in km.

    Complexity:
        O(1).
    """
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    return 2.0 * EARTH_RADIUS_KM * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))


def _parse_kv_fields(block: str) -> dict[str, str | float | int]:
    """Parse flat key-value attributes inside a GML node or edge block."""
    fields: dict[str, str | float | int] = {}
    for match in _KV_RE.finditer(block):
        key = match.group(1)
        if match.group(3) is not None:
            fields[key] = match.group(3)
        else:
            raw = match.group(2)
            if "." in raw or "e" in raw.lower():
                fields[key] = float(raw)
            else:
                fields[key] = int(raw)
    return fields


def parse_gml_to_topology(
    gml_text: str,
    excluded_pct: float = 0.15,
    support_pct: float = 1.0,
    seed: int = 42,
    cost_mode: Literal["random", "geo", "unit"] = "random",
    algo_ids: tuple[int, ...] = FLEX_ALGO_SEQUENCE,
    source_name: str = "gml",
) -> Topology:
    """Parse GML text into a connected ``Topology`` without using NetworkX.

    Args:
        gml_text: Raw GML string (e.g., Internet Topology Zoo format).
        excluded_pct: Fraction of links coloured red and fraction coloured blue.
        support_pct: Fraction of routers supporting each Flex-Algo.
        seed: Random seed for colouring, support flags, and fallback weights.
        cost_mode: ``"random"`` (1-50), ``"geo"`` (scaled great-circle distance), or ``"unit"`` (1).
        algo_ids: Flex-Algo IDs for which support flags are populated.
        source_name: Label stored in ``Topology.metadata``.

    Returns:
        Connected ``Topology`` instance with normalized 0..N-1 router IDs.

    Raises:
        ValueError: If the GML contains fewer than 2 nodes or no edges.

    Complexity:
        O(|V| + |E|).
    """
    raw_nodes: list[dict[str, str | float | int]] = [
        _parse_kv_fields(m.group(1)) for m in _BLOCK_NODE_RE.finditer(gml_text)
    ]
    raw_edges: list[dict[str, str | float | int]] = [
        _parse_kv_fields(m.group(1)) for m in _BLOCK_EDGE_RE.finditer(gml_text)
    ]
    if len(raw_nodes) < 2 or not raw_edges:
        raise ValueError("GML input must define at least 2 nodes and 1 edge")

    id_map: dict[int, int] = {}
    geo_coords: dict[int, tuple[float, float]] = {}
    labels: dict[int, str] = {}

    for idx, nf in enumerate(raw_nodes):
        orig_id = int(nf.get("id", idx))
        id_map[orig_id] = idx
        labels[idx] = str(nf.get("label", f"R{idx}"))
        if "Latitude" in nf and "Longitude" in nf:
            geo_coords[idx] = (float(nf["Latitude"]), float(nf["Longitude"]))

    routers = list(range(len(raw_nodes)))
    rng = np.random.default_rng(seed)

    unique_pairs: set[tuple[int, int]] = set()
    for ef in raw_edges:
        if "source" not in ef or "target" not in ef:
            continue
        u_raw = int(ef["source"])
        v_raw = int(ef["target"])
        if u_raw not in id_map or v_raw not in id_map:
            continue
        u = id_map[u_raw]
        v = id_map[v_raw]
        if u != v:
            unique_pairs.add((min(u, v), max(u, v)))

    sorted_pairs = sorted(unique_pairs)
    if not sorted_pairs:
        raise ValueError("GML input yielded zero valid undirected edges")

    num_links = len(sorted_pairs)
    num_per_colour = round(excluded_pct * num_links)
    colours = ["none"] * num_links
    if num_per_colour > 0 and 2 * num_per_colour <= num_links:
        chosen = rng.choice(num_links, size=2 * num_per_colour, replace=False)
        for idx in chosen[:num_per_colour]:
            colours[int(idx)] = "red"
        for idx in chosen[num_per_colour:]:
            colours[int(idx)] = "blue"

    links: list[Link] = []
    for idx, (u, v) in enumerate(sorted_pairs):
        if u in geo_coords and v in geo_coords:
            dist_km = haversine_km(
                geo_coords[u][0], geo_coords[u][1], geo_coords[v][0], geo_coords[v][1]
            )
            delay = round(max(MIN_GEO_DELAY_MS, dist_km / FIBER_SPEED_KM_PER_MS), 4)
        else:
            dist_km = 500.0
            delay = round(float(rng.uniform(2.0, 15.0)), 4)

        if cost_mode == "unit":
            igp_cost = 1
        elif cost_mode == "geo":
            igp_cost = max(1, min(50, int(round(dist_km / 100.0))))
        else:
            igp_cost = int(rng.integers(1, 51))

        links.append(Link(u=u, v=v, igp_cost=igp_cost, delay=delay, colour=colours[idx]))

    if not is_connected_bfs(routers, links):
        raise ValueError(f"GML graph {source_name!r} is disconnected")

    # Normalize coordinates into [0.05, 0.95]^2 for plotting if geo coordinates exist.
    positions: dict[int, tuple[float, float]] = {}
    if len(geo_coords) == len(routers):
        lons = [geo_coords[r][1] for r in routers]
        lats = [geo_coords[r][0] for r in routers]
        lon_span = max(lons) - min(lons) or 1.0
        lat_span = max(lats) - min(lats) or 1.0
        for r in routers:
            x = 0.05 + 0.9 * (geo_coords[r][1] - min(lons)) / lon_span
            y = 0.05 + 0.9 * (geo_coords[r][0] - min(lats)) / lat_span
            positions[r] = (x, y)

    support_flags: dict[int, frozenset[int]] = {DEFAULT_ALGO_ID: frozenset(routers)}
    num_support = round(support_pct * len(routers))
    for algo_id in algo_ids:
        if num_support == len(routers):
            support_flags[algo_id] = frozenset(routers)
        elif num_support == 0:
            support_flags[algo_id] = frozenset()
        else:
            chosen = rng.choice(routers, size=num_support, replace=False)
            support_flags[algo_id] = frozenset(int(r) for r in chosen)

    return Topology(
        routers=routers,
        links=links,
        positions=positions,
        support_flags=support_flags,
        seed=seed,
        metadata={"source": source_name, "labels": labels, "cost_mode": cost_mode},
    )


def load_gml_file(path: str | Path, **kwargs: object) -> Topology:
    """Load a local ``.gml`` file and map it into a ``Topology`` instance.

    Args:
        path: Filesystem path to the ``.gml`` file.
        **kwargs: Forwarded to ``parse_gml_to_topology``.

    Returns:
        Mapped ``Topology`` instance.

    Complexity:
        O(|V| + |E|).
    """
    p = Path(path)
    text = p.read_text(encoding="utf-8", errors="replace")
    return parse_gml_to_topology(text, source_name=p.stem, **kwargs)  # type: ignore[arg-type]
