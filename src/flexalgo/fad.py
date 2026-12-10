"""Flexible Algorithm Definition (FAD) models and standard algorithm registry."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

MetricType = Literal["igp_cost", "delay"]

DEFAULT_ALGO_ID: int = 0
FLEX_ALGO_SEQUENCE: tuple[int, ...] = (128, 129, 130, 131)
VALID_METRIC_TYPES: frozenset[str] = frozenset({"igp_cost", "delay"})
VALID_LINK_COLOURS: frozenset[str] = frozenset({"red", "blue", "none"})


@dataclass(frozen=True)
class FlexAlgoDefinition:
    """Immutable definition of an SR Flexible Algorithm (RFC 9350 style).

    Args:
        algo_id: Numeric algorithm identifier (0 for default IGP, 128-255 for Flex-Algo).
        name: Human-readable label for tables and plots.
        metric_type: Optimization metric ("igp_cost" or "delay").
        exclude_colors: Set of link colours pruned before SPF computation.
        description: Short summary of the algorithm's intent.

    Complexity:
        O(1) construction and validation.
    """

    algo_id: int
    name: str
    metric_type: MetricType
    exclude_colors: frozenset[str] = frozenset()
    description: str = ""

    def __post_init__(self) -> None:
        """Validate FAD fields immediately on instantiation."""
        if self.algo_id < 0 or self.algo_id > 255:
            raise ValueError(f"algo_id must be in [0, 255], got {self.algo_id}")
        if self.algo_id != DEFAULT_ALGO_ID and self.algo_id < 128:
            raise ValueError(
                f"Flex-Algo ID must be 0 (default) or in [128, 255], got {self.algo_id}"
            )
        if self.metric_type not in VALID_METRIC_TYPES:
            raise ValueError(
                f"metric_type must be one of {sorted(VALID_METRIC_TYPES)}, got {self.metric_type!r}"
            )
        invalid = set(self.exclude_colors) - {"red", "blue"}
        if invalid:
            raise ValueError(f"Unsupported exclude colours: {sorted(invalid)}")


STANDARD_FADS: dict[int, FlexAlgoDefinition] = {
    0: FlexAlgoDefinition(
        algo_id=0,
        name="Algo 0 (Default IGP)",
        metric_type="igp_cost",
        exclude_colors=frozenset(),
        description="Default shortest-IGP-cost SPF across all routers and links.",
    ),
    128: FlexAlgoDefinition(
        algo_id=128,
        name="Algo 128 (Min-Delay, Excl. Red)",
        metric_type="delay",
        exclude_colors=frozenset({"red"}),
        description="Minimum-delay SPF excluding red links.",
    ),
    129: FlexAlgoDefinition(
        algo_id=129,
        name="Algo 129 (Min-IGP, Excl. Red)",
        metric_type="igp_cost",
        exclude_colors=frozenset({"red"}),
        description="Minimum-IGP-cost SPF excluding red links.",
    ),
    130: FlexAlgoDefinition(
        algo_id=130,
        name="Algo 130 (Min-Delay, Excl. Blue)",
        metric_type="delay",
        exclude_colors=frozenset({"blue"}),
        description="Minimum-delay SPF excluding blue links.",
    ),
    131: FlexAlgoDefinition(
        algo_id=131,
        name="Algo 131 (Min-IGP, Excl. Blue)",
        metric_type="igp_cost",
        exclude_colors=frozenset({"blue"}),
        description="Minimum-IGP-cost SPF excluding blue links.",
    ),
}


def get_fad(algo_id: int) -> FlexAlgoDefinition:
    """Return the standard FlexAlgoDefinition for ``algo_id``.

    Args:
        algo_id: Algorithm ID (0, 128, 129, 130, or 131).

    Returns:
        Matching ``FlexAlgoDefinition`` instance.

    Raises:
        KeyError: If ``algo_id`` is not in the standard registry.

    Complexity:
        O(1).
    """
    if algo_id not in STANDARD_FADS:
        raise KeyError(
            f"Unknown algo_id {algo_id}; supported IDs: {sorted(STANDARD_FADS)}"
        )
    return STANDARD_FADS[algo_id]


def get_active_fads(num_flex_algos: int) -> list[FlexAlgoDefinition]:
    """Return Algorithm 0 followed by the requested number of Flex-Algos.

    Mapping:
        - 0 -> [0]
        - 1 -> [0, 128]
        - 2 -> [0, 128, 129]
        - 4 -> [0, 128, 129, 130, 131]
        (Also supports 3 -> [0, 128, 129, 130] for completeness.)

    Args:
        num_flex_algos: Number of additional Flex-Algos (0 to 4).

    Returns:
        Ordered list of ``FlexAlgoDefinition`` objects starting with Algorithm 0.

    Raises:
        ValueError: If ``num_flex_algos`` is outside [0, 4].

    Complexity:
        O(num_flex_algos).
    """
    if num_flex_algos < 0 or num_flex_algos > len(FLEX_ALGO_SEQUENCE):
        raise ValueError(
            f"num_flex_algos must be between 0 and {len(FLEX_ALGO_SEQUENCE)}, got {num_flex_algos}"
        )
    selected_ids = [DEFAULT_ALGO_ID, *FLEX_ALGO_SEQUENCE[:num_flex_algos]]
    return [STANDARD_FADS[aid] for aid in selected_ids]
