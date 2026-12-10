"""Statistical summary utilities: mean, sample std, and 95% t-distribution CI."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from scipy import stats as scipy_stats


@dataclass(frozen=True)
class SummaryStats:
    """Descriptive statistics with 95% confidence interval half-width.

    Args:
        n: Sample size.
        mean: Sample arithmetic mean.
        std: Sample standard deviation (ddof=1; 0.0 when n <= 1).
        ci95_half: Half-width ``t_{0.975, n-1} * std / sqrt(n)`` (0.0 when n <= 1).
        min_val: Minimum observed value.
        max_val: Maximum observed value.

    Complexity:
        O(n).
    """

    n: int
    mean: float
    std: float
    ci95_half: float
    min_val: float
    max_val: float


def summarize_samples(values: Sequence[float], confidence: float = 0.95) -> SummaryStats:
    """Compute mean, sample std, and Student-t confidence interval half-width.

    Args:
        values: Non-empty sequence of finite numeric observations.
        confidence: Confidence level in (0, 1); defaults to 0.95.

    Returns:
        ``SummaryStats`` object.

    Raises:
        ValueError: If ``values`` is empty, contains non-finite entries, or invalid confidence.

    Complexity:
        O(n).
    """
    if len(values) == 0:
        raise ValueError("Cannot summarize empty sample sequence")
    if not (0.0 < confidence < 1.0):
        raise ValueError(f"confidence must be in (0, 1), got {confidence}")

    arr = np.asarray(values, dtype=float)
    if not np.all(np.isfinite(arr)):
        raise ValueError("Sample values contain NaN or Inf")

    n = int(arr.size)
    mean = float(np.mean(arr))
    min_val = float(np.min(arr))
    max_val = float(np.max(arr))

    if n <= 1:
        return SummaryStats(n=n, mean=mean, std=0.0, ci95_half=0.0, min_val=min_val, max_val=max_val)

    std = float(np.std(arr, ddof=1))
    alpha = 1.0 - confidence
    t_crit = float(scipy_stats.t.ppf(1.0 - alpha / 2.0, df=n - 1))
    ci_half = t_crit * (std / math.sqrt(n))
    return SummaryStats(
        n=n,
        mean=mean,
        std=std,
        ci95_half=ci_half,
        min_val=min_val,
        max_val=max_val,
    )
