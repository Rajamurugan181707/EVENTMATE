"""
Ramanujan Integer Partition Engine for EVENTMATE.

Implements exact integer partition counting p(n), partition enumeration,
Euler's Pentagonal Number Theorem, Hardy-Ramanujan asymptotic formula,
Ramanujan congruences, Ferrers diagrams, conjugate partitions, and
mathematical explanations for real-world college event planning.
"""

from __future__ import annotations

import math
from functools import lru_cache
from typing import Dict, List, Optional, Tuple


@lru_cache(maxsize=2048)
def partition_count_dp(n: int) -> int:
    """
    Compute the exact unrestricted integer partition count p(n)
    using Euler's Pentagonal Number Theorem recurrence:

        p(n) = sum_{k >= 1} (-1)^(k-1) * [ p(n - k(3k-1)/2) + p(n - k(3k+1)/2) ]

    Base cases: p(0) = 1, p(m) = 0 for m < 0.
    Verified values: p(1)=1, p(2)=2, p(3)=3, p(4)=5, p(5)=7, p(10)=42.
    """
    if n < 0:
        return 0
    if n == 0:
        return 1

    dp = [0] * (n + 1)
    dp[0] = 1

    for i in range(1, n + 1):
        total = 0
        k = 1
        while True:
            pent1 = k * (3 * k - 1) // 2
            pent2 = k * (3 * k + 1) // 2
            if pent1 > i:
                break
            sign = 1 if (k % 2 == 1) else -1
            total += sign * dp[i - pent1]
            if pent2 <= i:
                total += sign * dp[i - pent2]
            k += 1
        dp[i] = total

    return dp[n]


def partition_count_table(max_n: int) -> List[int]:
    """
    Compute p(0), p(1), ..., p(max_n) using classic bottom-up Dynamic Programming
    derived directly from Euler's generating function:
        prod_{k>=1} 1/(1 - x^k) = sum_{n>=0} p(n) x^n
    """
    if max_n < 0:
        return []
    dp = [0] * (max_n + 1)
    dp[0] = 1
    for part in range(1, max_n + 1):
        for total in range(part, max_n + 1):
            dp[total] += dp[total - part]
    return dp


def hardy_ramanujan_estimate(n: int) -> float:
    """
    Hardy-Ramanujan (1918) asymptotic approximation for p(n):
        p(n) ~ (1 / (4 * n * sqrt(3))) * exp(pi * sqrt(2n / 3))
    """
    if n <= 0:
        return 1.0
    return (1.0 / (4.0 * n * math.sqrt(3.0))) * math.exp(
        math.pi * math.sqrt(2.0 * n / 3.0)
    )


def check_ramanujan_congruences(n: int) -> List[Dict[str, object]]:
    """
    Verify Srinivasa Ramanujan's three celebrated partition congruences:
        p(5k + 4)  ≡ 0 (mod 5)
        p(7k + 5)  ≡ 0 (mod 7)
        p(11k + 6) ≡ 0 (mod 11)
    """
    pn = partition_count_dp(n)
    rules = [
        (5, 4, "p(5k + 4) ≡ 0 (mod 5)"),
        (7, 5, "p(7k + 5) ≡ 0 (mod 7)"),
        (11, 6, "p(11k + 6) ≡ 0 (mod 11)"),
    ]
    matches = []
    for mod, rem, formula in rules:
        if n >= rem and (n - rem) % mod == 0:
            k = (n - rem) // mod
            matches.append(
                {
                    "modulus": mod,
                    "remainder": rem,
                    "k": k,
                    "formula": formula,
                    "p_n": pn,
                    "quotient": pn // mod,
                    "holds": (pn % mod == 0),
                    "description": (
                        f"Since n = {n} = {mod}({k}) + {rem}, Ramanujan's theorem guarantees "
                        f"p({n}) = {pn:,} is divisible by {mod} ({pn:,} = {mod} × {pn // mod:,})."
                    ),
                }
            )
    return matches


def generate_partitions(
    n: int,
    max_part: Optional[int] = None,
    limit: Optional[int] = 500,
) -> List[List[int]]:
    """
    Generate integer partitions of n in non-increasing order (reverse lexicographic),
    matching standard textbook ordering:
        For n = 5: [5], [4, 1], [3, 2], [3, 1, 1], [2, 2, 1], [2, 1, 1, 1], [1, 1, 1, 1, 1]

    Parameters:
        n: Positive integer to partition.
        max_part: Optional upper bound on each summand.
        limit: Maximum number of partitions to enumerate (None for unlimited).
    """
    if n < 0:
        return []
    if n == 0:
        return [[]]

    upper = n if max_part is None else min(n, max_part)
    results: List[List[int]] = []

    def backtrack(remaining: int, largest: int, current: List[int]) -> None:
        if limit is not None and len(results) >= limit:
            return
        if remaining == 0:
            results.append(current.copy())
            return
        start = min(remaining, largest)
        for val in range(start, 0, -1):
            current.append(val)
            backtrack(remaining - val, val, current)
            current.pop()
            if limit is not None and len(results) >= limit:
                return

    backtrack(n, upper, [])
    return results


def conjugate_partition(partition: List[int]) -> List[int]:
    """
    Compute the conjugate (transpose) of a Ferrers / Young diagram.
    Example: conjugate([4, 2, 1]) = [3, 2, 1, 1].
    """
    if not partition:
        return []
    max_val = partition[0]
    return [sum(1 for p in partition if p >= col) for col in range(1, max_val + 1)]


def generating_function_series(max_n: int = 10) -> Dict[str, object]:
    """
    Return the truncated generating function expansion:
        1 / [(1-x)(1-x^2)(1-x^3)...] = sum_{n=0}^{max_n} p(n) x^n
    """
    table = partition_count_table(max_n)
    terms = []
    for power, coeff in enumerate(table):
        if power == 0:
            terms.append("1")
        elif power == 1:
            terms.append(f"{coeff}x" if coeff != 1 else "x")
        else:
            terms.append(f"{coeff}x^{power}")
    return {
        "max_n": max_n,
        "coefficients": table,
        "polynomial": " + ".join(terms) + " + ...",
        "factors": "".join(f"(1 - x^{k})" if k > 1 else "(1 - x)" for k in range(1, min(max_n, 6) + 1)) + "...",
    }


def partition_balance_metrics(partition: List[int]) -> Dict[str, object]:
    """
    Calculate statistical spread and balance score (0-100) for a partition.
    Higher balance score indicates a more evenly distributed allocation.
    """
    if not partition:
        return {
            "count": 0,
            "total": 0,
            "min": 0,
            "max": 0,
            "spread": 0,
            "mean": 0.0,
            "std_dev": 0.0,
            "balance_score": 100.0,
            "percentages": [],
        }

    total = sum(partition)
    k = len(partition)
    mean = total / k
    variance = sum((x - mean) ** 2 for x in partition) / k
    std_dev = math.sqrt(variance)
    # Normalize balance score relative to worst-case spread
    max_possible_std = total / math.sqrt(2) if k > 1 else 1.0
    balance_score = round(max(0.0, min(100.0, (1.0 - (std_dev / max(mean, 1e-9))) * 100.0)), 1)
    if k == 1:
        balance_score = 40.0  # Single lump allocation is concentrated, not balanced across groups
    elif std_dev == 0:
        balance_score = 100.0

    percentages = [round((x / total) * 100.0, 1) if total > 0 else 0.0 for x in partition]

    return {
        "count": k,
        "total": total,
        "min": min(partition),
        "max": max(partition),
        "spread": max(partition) - min(partition),
        "mean": round(mean, 2),
        "std_dev": round(std_dev, 2),
        "balance_score": balance_score,
        "percentages": percentages,
    }


def explain_partition(
    partition: List[int],
    context: str = "general",
    unit_value: int = 1,
    labels: Optional[List[str]] = None,
) -> str:
    """
    Generate a clear mathematical & practical real-world explanation
    for an integer partition.
    """
    n = sum(partition)
    k = len(partition)
    expr = " + ".join(str(p) for p in partition)
    metrics = partition_balance_metrics(partition)

    if context == "budget":
        real_total = n * unit_value
        real_parts = [p * unit_value for p in partition]
        if labels and len(labels) == k:
            mapping = ", ".join(f"{lbl}: ₹{amt:,}" for lbl, amt in zip(labels, real_parts))
        else:
            mapping = ", ".join(f"Category {idx+1}: ₹{amt:,}" for idx, amt in enumerate(real_parts))

        if metrics["spread"] == 0:
            style = "Perfectly Equal Allocation — every expense category receives the exact same share."
        elif metrics["balance_score"] >= 75:
            style = "Well-Balanced Allocation — prioritizes top needs while maintaining healthy funding for all categories."
        elif metrics["balance_score"] >= 50:
            style = "Priority-Weighted Allocation — concentrates budget into key headline categories with modest support elsewhere."
        else:
            style = "Heavily Skewed Allocation — best only when one major expense dominates the event."

        return (
            f"Mathematical partition of n = {n} units (₹{unit_value:,}/unit → ₹{real_total:,}): "
            f"{n} = {expr} ({k} parts). Real-world mapping: {mapping}. {style}"
        )

    if context == "volunteer":
        if k == 1:
            style = "Single unified squad — suitable only for small, tightly coordinated tasks; lacks specialization."
        elif metrics["min"] == 1 and n >= 5:
            style = "Contains solo volunteer(s) — practical only if specialized single-person roles (e.g., Anchor/Photographer) exist."
        elif metrics["spread"] <= 1:
            style = "Highly balanced team structure — ideal for fair workload distribution across event stations."
        else:
            style = "Tiered core-and-support structure — large primary team backed by smaller specialized sub-teams."
        return (
            f"Integer partition {n} = {expr} splits {n} volunteers into {k} group(s) "
            f"(largest: {metrics['max']}, smallest: {metrics['min']}, balance: {metrics['balance_score']}%). {style}"
        )

    if context == "task":
        if metrics["spread"] <= 1:
            style = "Evenly balanced workload — minimizes bottlenecks across teams."
        elif k == 1:
            style = "All tasks bundled into one track — creates a single point of failure."
        else:
            style = "Focused batching — assigns a heavier core workload to the lead team and lighter batches to support teams."
        return (
            f"Task partition {n} = {expr} organizes {n} tasks into {k} workstream(s) "
            f"(max {metrics['max']} tasks/team, balance: {metrics['balance_score']}%). {style}"
        )

    conj = conjugate_partition(partition)
    return (
        f"Partition {n} = {expr} decomposes {n} into {k} positive integer summand(s) "
        f"with largest part {metrics['max']}, smallest part {metrics['min']}, and "
        f"Ferrers conjugate ({' + '.join(str(c) for c in conj)})."
    )


def analyze_integer_n(n: int, display_limit: int = 200) -> Dict[str, object]:
    """
    Comprehensive mathematical profile of integer n for the Visualizer & Calculator pages.
    """
    if n < 1:
        raise ValueError("n must be a positive integer (>= 1).")

    exact_pn = partition_count_dp(n)
    hr_est = hardy_ramanujan_estimate(n)
    rel_error = round(abs(hr_est - exact_pn) / exact_pn * 100.0, 2) if exact_pn > 0 else 0.0

    # Growth table from 1 to min(max(n, 15), 50)
    chart_max = min(max(n, 12), 50)
    growth_table = partition_count_table(chart_max)

    # Enumerate partitions up to display_limit
    partitions = generate_partitions(n, limit=display_limit)
    truncated = exact_pn > len(partitions)

    # Parts-count distribution across enumerated (or exact DP for small n)
    parts_distribution: Dict[int, int] = {}
    if not truncated:
        for p in partitions:
            k = len(p)
            parts_distribution[k] = parts_distribution.get(k, 0) + 1
    else:
        # Exact count of partitions of n into exactly k parts via DP
        from algorithms.constrained_partition import count_constrained_partitions
        for k in range(1, n + 1):
            parts_distribution[k] = count_constrained_partitions(n, num_parts=k)

    detailed_partitions = []
    for idx, p in enumerate(partitions, start=1):
        metrics = partition_balance_metrics(p)
        conj = conjugate_partition(p)
        detailed_partitions.append(
            {
                "index": idx,
                "parts": p,
                "expression": " + ".join(str(x) for x in p),
                "num_parts": len(p),
                "max_part": p[0],
                "min_part": p[-1],
                "conjugate": conj,
                "conjugate_expression": " + ".join(str(x) for x in conj),
                "is_self_conjugate": p == conj,
                "is_distinct": len(p) == len(set(p)),
                "balance_score": metrics["balance_score"],
                "percentages": metrics["percentages"],
                "explanation": explain_partition(p, context="general"),
            }
        )

    return {
        "n": n,
        "p_n": exact_pn,
        "hardy_ramanujan_estimate": round(hr_est, 2),
        "asymptotic_error_pct": rel_error,
        "congruences": check_ramanujan_congruences(n),
        "generating_function": generating_function_series(min(n, 12)),
        "growth_labels": list(range(1, chart_max + 1)),
        "growth_values": growth_table[1:],
        "parts_distribution_labels": list(parts_distribution.keys()),
        "parts_distribution_values": list(parts_distribution.values()),
        "partitions": detailed_partitions,
        "displayed_count": len(detailed_partitions),
        "truncated": truncated,
    }
