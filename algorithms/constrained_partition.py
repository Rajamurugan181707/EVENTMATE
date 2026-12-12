"""
Constrained Integer Partition Engine & Domain Partitioners for EVENTMATE.

Implements exact DP counting and filtered generation for constrained partitions:
- Minimum part size (min_part)
- Maximum part size (max_part)
- Exact number of parts (num_parts) OR range (min_parts .. max_parts)
- Distinct parts option

Powers:
1. Smart Budget Partitioner
2. Volunteer Group Partitioner
3. Task Partition Generator
4. Constrained Partition Generator
5. Partition Comparison Engine
"""

from __future__ import annotations

import math
from collections import Counter
from functools import lru_cache
from typing import Dict, List, Optional, Tuple

from algorithms.partition import (
    explain_partition,
    partition_balance_metrics,
    partition_count_dp,
)


def count_constrained_partitions(
    n: int,
    min_part: int = 1,
    max_part: Optional[int] = None,
    num_parts: Optional[int] = None,
    min_parts: Optional[int] = None,
    max_parts: Optional[int] = None,
    distinct_only: bool = False,
) -> int:
    """
    Compute the EXACT count of integer partitions of n satisfying all constraints
    using memoized Dynamic Programming (never relies on truncated enumeration).
    """
    if n < 0:
        return 0
    if n == 0:
        if num_parts is not None:
            return 1 if num_parts == 0 else 0
        if min_parts is not None and min_parts > 0:
            return 0
        return 1

    low = max(1, min_part)
    high = n if max_part is None else min(n, max_part)
    if low > high:
        return 0

    if num_parts is not None:
        p_min = num_parts
        p_max = num_parts
    else:
        p_min = 1 if min_parts is None else max(1, min_parts)
        p_max = n if max_parts is None else min(n, max_parts)

    if p_min > p_max:
        return 0

    @lru_cache(maxsize=None)
    def dp(remaining: int, max_val: int, used_parts: int) -> int:
        if remaining == 0:
            return 1 if p_min <= used_parts <= p_max else 0
        if used_parts >= p_max:
            return 0
        if max_val < low:
            return 0
        # Pruning: even taking largest possible value won't reach remaining
        parts_left = p_max - used_parts
        if remaining > parts_left * max_val:
            return 0
        # Pruning: even taking smallest value exceeds remaining if min_parts still needed
        min_needed = max(0, p_min - used_parts)
        if remaining < min_needed * low:
            return 0

        total = 0
        upper_choice = min(remaining, max_val)
        for val in range(upper_choice, low - 1, -1):
            next_max = val - 1 if distinct_only else val
            total += dp(remaining - val, next_max, used_parts + 1)
        return total

    return dp(n, high, 0)


def generate_constrained_partitions(
    n: int,
    min_part: int = 1,
    max_part: Optional[int] = None,
    num_parts: Optional[int] = None,
    min_parts: Optional[int] = None,
    max_parts: Optional[int] = None,
    distinct_only: bool = False,
    limit: int = 200,
) -> Dict[str, object]:
    """
    Generate partitions of n satisfying all specified constraints AND clearly report
    both the unrestricted Ramanujan count p(n) and the exact constrained count p_C(n).
    """
    if n < 1:
        raise ValueError("Input n must be a positive integer (>= 1).")

    low = max(1, min_part)
    high = n if max_part is None else min(n, max_part)

    if num_parts is not None:
        p_min = num_parts
        p_max = num_parts
    else:
        p_min = 1 if min_parts is None else max(1, min_parts)
        p_max = n if max_parts is None else min(n, max_parts)

    unrestricted_count = partition_count_dp(n)
    constrained_count = count_constrained_partitions(
        n=n,
        min_part=low,
        max_part=high,
        num_parts=num_parts,
        min_parts=min_parts,
        max_parts=max_parts,
        distinct_only=distinct_only,
    )

    results: List[List[int]] = []

    if constrained_count > 0 and low <= high and p_min <= p_max:
        def backtrack(remaining: int, largest: int, current: List[int]) -> None:
            if len(results) >= limit:
                return
            used = len(current)
            if remaining == 0:
                if p_min <= used <= p_max:
                    results.append(current.copy())
                return
            if used >= p_max:
                return

            parts_left = p_max - used
            if remaining > parts_left * largest:
                return
            min_needed = max(0, p_min - used)
            if remaining < min_needed * low:
                return

            upper_choice = min(remaining, largest)
            for val in range(upper_choice, low - 1, -1):
                current.append(val)
                next_max = val - 1 if distinct_only else val
                backtrack(remaining - val, next_max, current)
                current.pop()
                if len(results) >= limit:
                    return

        backtrack(n, high, [])

    filtered_out = max(0, unrestricted_count - constrained_count)
    reduction_pct = (
        round((filtered_out / unrestricted_count) * 100.0, 2)
        if unrestricted_count > 0
        else 0.0
    )

    return {
        "n": n,
        "unrestricted_count": unrestricted_count,
        "constrained_count": constrained_count,
        "filtered_out_count": filtered_out,
        "reduction_percentage": reduction_pct,
        "constraints": {
            "min_part": low,
            "max_part": high,
            "num_parts": num_parts,
            "min_parts": p_min,
            "max_parts": p_max,
            "distinct_only": distinct_only,
        },
        "partitions": results,
        "displayed_count": len(results),
        "truncated": constrained_count > len(results),
    }


def parse_weighted_categories(categories: List[str]) -> Tuple[List[str], List[int]]:
    """
    Split entries like "Prizes:3" into a name and a priority weight (1-10).
    Entries without ":weight" get weight 1.
    """
    names: List[str] = []
    weights: List[int] = []
    for raw in categories:
        entry = raw.strip()
        if not entry:
            continue
        name, sep, weight_text = entry.rpartition(":")
        if not sep:
            name, weight_text = entry, "1"
        name = name.strip()
        try:
            weight = int(weight_text.strip())
        except ValueError:
            raise ValueError(f"Priority for '{entry}' must be a whole number, like Food:3.")
        if not name:
            raise ValueError(f"Category '{entry}' needs a name before the ':'.")
        if not 1 <= weight <= 10:
            raise ValueError(f"Priority for '{name}' must be between 1 and 10.")
        names.append(name)
        weights.append(weight)
    return names, weights


def count_bounded_compositions(n: int, k: int, low: int, high: int) -> int:
    """
    Count ORDERED ways to write n as k parts, each in [low, high].
    Budget categories have names, so (4, 3, 3) and (3, 4, 3) are different plans:
    this counts labelled plans, while p_C(n) counts their unordered shapes.
    """
    ways = [1] + [0] * n
    for _ in range(k):
        nxt = [0] * (n + 1)
        for total, count in enumerate(ways):
            if count:
                for part in range(low, min(high, n - total) + 1):
                    nxt[total + part] += count
        ways = nxt
    return ways[n]


def partition_arrangements(partition: List[int]) -> int:
    """Number of distinct orderings of a partition: k! / (m1! m2! ...)."""
    result = math.factorial(len(partition))
    for multiplicity in Counter(partition).values():
        result //= math.factorial(multiplicity)
    return result


def priority_fit(amounts: List[int], weights: List[int]) -> float:
    """
    0-100 score for how closely each category's share matches its priority share
    (100 minus the percentage of money that would have to move to match exactly).
    """
    total = sum(amounts)
    weight_total = sum(weights)
    misplaced = sum(abs(a / total - w / weight_total) for a, w in zip(amounts, weights)) / 2
    return round((1.0 - misplaced) * 100.0, 1)


def smart_budget_partitioner(
    total_budget: int,
    categories: List[str],
    min_per_category: int = 0,
    max_per_category: Optional[int] = None,
    unit_size: Optional[int] = None,
    limit: int = 60,
) -> Dict[str, object]:
    """
    FEATURE 1: SMART BUDGET PARTITIONER.

    Converts a real Rupee event budget into exact integer units:
        n = total_budget / unit_size
    Computes the unrestricted Ramanujan partition count p(n) and filters it
    to practical budget allocations matching the required categories and min/max bounds.

    Categories may carry a priority weight ("Prizes:3"). Each partition's parts go
    to categories largest-first in priority order (ties keep the typed order), which by
    the rearrangement inequality is the arrangement that best follows the priorities.
    Plans are ranked by how closely their shares match the priority shares.
    """
    if total_budget <= 0:
        raise ValueError("Total budget must be greater than zero.")

    clean_categories, weights = parse_weighted_categories(categories)
    num_categories = len(clean_categories)
    if num_categories < 2:
        raise ValueError("Please provide at least 2 expense categories.")

    # Auto-choose a clean mathematical unit so n sits in a tractable, meaningful range (5..40)
    if unit_size is None or unit_size <= 0:
        candidates = [100, 200, 250, 500, 1000, 2000, 2500, 5000, 10000]
        chosen_unit = 500
        for step in candidates:
            if total_budget % step == 0 and 4 <= (total_budget // step) <= 35:
                chosen_unit = step
                break
        else:
            # Fallback to gcd-friendly divisor yielding ~10-20 units
            approx = max(1, total_budget // 15)
            chosen_unit = max(1, (approx // 100) * 100) if total_budget >= 1000 else max(1, approx)
            while total_budget % chosen_unit != 0 and chosen_unit > 1:
                chosen_unit -= 1
        unit_size = chosen_unit

    if total_budget % unit_size != 0:
        raise ValueError(
            f"Total budget (₹{total_budget:,}) must be evenly divisible by the unit step (₹{unit_size:,})."
        )

    n_units = total_budget // unit_size
    if n_units > 120:
        raise ValueError(
            f"Unit step ₹{unit_size:,} creates n = {n_units} units, which is too granular. "
            f"Increase unit step so n ≤ 120 (recommended: ₹{max(100, (total_budget // 20 // 100) * 100):,})."
        )

    min_units = max(1, (min_per_category + unit_size - 1) // unit_size) if min_per_category > 0 else 1
    max_units = (
        max_per_category // unit_size
        if (max_per_category is not None and max_per_category > 0)
        else n_units
    )

    if min_units * num_categories > n_units:
        raise ValueError(
            f"Minimum expense ₹{min_per_category:,} × {num_categories} categories exceeds total budget ₹{total_budget:,}."
        )
    if max_units * num_categories < n_units:
        raise ValueError(
            f"Maximum expense ₹{max_per_category:,} × {num_categories} categories cannot sum to ₹{total_budget:,}."
        )

    # Rank from a wide pool, then return the best `limit`, so good plans are not cut off by enumeration order.
    # shortcut: pool capped at 20000 shapes (covers every case at the auto unit, n <= 35); past that
    # ranking_partial is set and the note asks for a larger unit. Upgrade to a search around the target split if needed.
    constrained = generate_constrained_partitions(
        n=n_units,
        min_part=min_units,
        max_part=max_units,
        num_parts=num_categories,
        limit=20000,
    )
    ranking_partial = constrained["truncated"]
    labelled_count = count_bounded_compositions(n_units, num_categories, min_units, max_units)

    # Highest weight first; sorted() is stable, so equal weights keep the typed order.
    priority_order = sorted(range(num_categories), key=lambda i: -weights[i])

    allocations = []
    for idx, part in enumerate(constrained["partitions"], start=1):
        units = [0] * num_categories
        for slot, value in zip(priority_order, part):
            units[slot] = value
        amounts = [u * unit_size for u in units]
        metrics = partition_balance_metrics(amounts)
        category_breakdown = [
            {
                "category": cat,
                "units": u,
                "amount": amt,
                "percentage": pct,
            }
            for cat, u, amt, pct in zip(clean_categories, units, amounts, metrics["percentages"])
        ]

        if metrics["spread"] == 0:
            tag = "Equal Split"
        elif metrics["balance_score"] >= 75:
            tag = "Balanced Practical"
        elif metrics["balance_score"] >= 55:
            tag = "Priority Focused"
        else:
            tag = "Top-Heavy"
        fit = priority_fit(amounts, weights)
        if len(set(weights)) > 1 and fit >= 95:
            tag = "Matches Priorities"

        allocations.append(
            {
                "id": idx,
                "unit_partition": part,
                "unit_expression": " + ".join(str(u) for u in part),
                "amounts": amounts,
                "amount_expression": " + ".join(f"₹{a:,}" for a in amounts),
                "breakdown": category_breakdown,
                "percentages": metrics["percentages"],
                "min_amount": metrics["min"],
                "max_amount": metrics["max"],
                "spread": metrics["spread"],
                "balance_score": metrics["balance_score"],
                "priority_fit": fit,
                "arrangements": partition_arrangements(part),
                "tag": tag,
                "explanation": explain_partition(
                    units, context="budget", unit_value=unit_size, labels=clean_categories
                ),
            }
        )

    # Best match to the organiser's priorities first; balance breaks ties.
    allocations_sorted = sorted(
        allocations, key=lambda x: (-x["priority_fit"], -x["balance_score"], x["spread"])
    )[:limit]
    for rank, item in enumerate(allocations_sorted, start=1):
        item["rank"] = rank

    return {
        "total_budget": total_budget,
        "unit_size": unit_size,
        "n_units": n_units,
        "categories": clean_categories,
        "priority_weights": weights,
        "labelled_count": labelled_count,
        "num_categories": num_categories,
        "min_per_category": min_units * unit_size,
        "max_per_category": max_units * unit_size,
        "unrestricted_count": constrained["unrestricted_count"],
        "constrained_count": constrained["constrained_count"],
        "filtered_out_count": constrained["filtered_out_count"],
        "reduction_percentage": constrained["reduction_percentage"],
        "mathematical_note": (
            f"Scaling ₹{total_budget:,} by ₹{unit_size:,} gives integer n = {n_units}. "
            f"Ramanujan's unrestricted partition function yields p({n_units}) = {constrained['unrestricted_count']:,} "
            f"theoretical partitions, many of which are impractical (e.g., funding only 1 category or ₹{unit_size:,} slivers). "
            f"Applying {num_categories} categories with bounds [₹{min_units*unit_size:,}, ₹{max_units*unit_size:,}] "
            f"isolates exactly {constrained['constrained_count']:,} practical partition shapes. "
            f"Because categories have names, each shape can be arranged in several orders "
            f"(k!/(m1!·m2!·…)), giving {labelled_count:,} distinct labelled plans in total. "
            f"Each shape is shown in the order that best follows your priorities."
            + (
                f" Only the first {constrained['displayed_count']:,} shapes were ranked; "
                f"use a larger unit step for a complete ranking."
                if ranking_partial
                else ""
            )
        ),
        "ranking_partial": ranking_partial,
        "allocations": allocations_sorted,
    }


def volunteer_group_partitioner(
    total_volunteers: int,
    min_group_size: int = 1,
    max_group_size: Optional[int] = None,
    min_groups: Optional[int] = None,
    max_groups: Optional[int] = None,
    limit: int = 100,
) -> Dict[str, object]:
    """
    FEATURE 2: VOLUNTEER GROUP PARTITIONER.

    Generates integer partitions of total_volunteers and highlights practical
    team structures vs unrestricted mathematical partitions p(N).
    """
    if total_volunteers < 1:
        raise ValueError("Total volunteers must be at least 1.")
    if total_volunteers > 100:
        raise ValueError("Please enter up to 100 volunteers for live team partitioning.")

    constrained = generate_constrained_partitions(
        n=total_volunteers,
        min_part=min_group_size,
        max_part=max_group_size,
        min_parts=min_groups,
        max_parts=max_groups,
        limit=limit,
    )

    group_plans = []
    for idx, part in enumerate(constrained["partitions"], start=1):
        metrics = partition_balance_metrics(part)
        k = len(part)
        if k == 1:
            practicality = "Single Squad"
            is_practical = total_volunteers <= 6
        elif metrics["min"] == 1 and total_volunteers >= 6:
            practicality = "Has Solo Role"
            is_practical = False
        elif metrics["spread"] <= 1:
            practicality = "Optimal Balanced"
            is_practical = True
        elif metrics["spread"] <= 2:
            practicality = "Practical Tiered"
            is_practical = True
        else:
            practicality = "Core + Support"
            is_practical = metrics["min"] >= 2

        group_plans.append(
            {
                "id": idx,
                "parts": part,
                "expression": " + ".join(str(x) for x in part),
                "num_groups": k,
                "largest_group": metrics["max"],
                "smallest_group": metrics["min"],
                "spread": metrics["spread"],
                "balance_score": metrics["balance_score"],
                "percentages": metrics["percentages"],
                "practicality": practicality,
                "is_practical": is_practical,
                "explanation": explain_partition(part, context="volunteer"),
            }
        )

    return {
        "total_volunteers": total_volunteers,
        "unrestricted_count": constrained["unrestricted_count"],
        "constrained_count": constrained["constrained_count"],
        "filtered_out_count": constrained["filtered_out_count"],
        "reduction_percentage": constrained["reduction_percentage"],
        "constraints": constrained["constraints"],
        "mathematical_note": (
            f"For N = {total_volunteers} volunteers, p({total_volunteers}) = {constrained['unrestricted_count']:,} "
            f"total unrestricted partitions exist. Under your team constraints, "
            f"{constrained['constrained_count']:,} valid team configurations remain."
        ),
        "plans": group_plans,
    }


def task_partition_generator(
    total_tasks: int,
    num_teams: Optional[int] = None,
    min_tasks_per_team: int = 1,
    max_tasks_per_team: Optional[int] = None,
    limit: int = 80,
) -> Dict[str, object]:
    """
    FEATURE 3: TASK PARTITION GENERATOR.

    Generates mathematical distributions of event tasks across volunteer teams.
    """
    if total_tasks < 1:
        raise ValueError("Total tasks must be at least 1.")
    if total_tasks > 100:
        raise ValueError("Please enter up to 100 tasks.")

    constrained = generate_constrained_partitions(
        n=total_tasks,
        min_part=min_tasks_per_team,
        max_part=max_tasks_per_team,
        num_parts=num_teams,
        limit=limit,
    )

    task_plans = []
    for idx, part in enumerate(constrained["partitions"], start=1):
        metrics = partition_balance_metrics(part)
        task_plans.append(
            {
                "id": idx,
                "parts": part,
                "expression": " + ".join(str(x) for x in part),
                "num_teams": len(part),
                "max_load": metrics["max"],
                "min_load": metrics["min"],
                "spread": metrics["spread"],
                "balance_score": metrics["balance_score"],
                "percentages": metrics["percentages"],
                "workload_label": (
                    "Balanced Load"
                    if metrics["spread"] <= 1
                    else ("Moderate Variance" if metrics["spread"] <= 3 else "Concentrated Load")
                ),
                "explanation": explain_partition(part, context="task"),
            }
        )

    return {
        "total_tasks": total_tasks,
        "unrestricted_count": constrained["unrestricted_count"],
        "constrained_count": constrained["constrained_count"],
        "filtered_out_count": constrained["filtered_out_count"],
        "constraints": constrained["constraints"],
        "mathematical_note": (
            f"Dividing T = {total_tasks} tasks mathematically has p({total_tasks}) = {constrained['unrestricted_count']:,} "
            f"unrestricted partitions; {constrained['constrained_count']:,} satisfy your team workload constraints."
        ),
        "plans": task_plans,
    }


def compare_partitions(
    partitions: List[List[int]],
    unit_value: int = 1,
    labels: Optional[List[str]] = None,
    names: Optional[List[str]] = None,
) -> Dict[str, object]:
    """
    FEATURE 6: PARTITION COMPARISON.

    Compares two or more partitions side-by-side: group count, group sizes,
    expense distribution, percentage distribution, balance score, and pairwise differences.
    """
    if len(partitions) < 2:
        raise ValueError("Select at least 2 partitions to compare.")

    compared = []
    for idx, p in enumerate(partitions):
        sorted_p = sorted([int(x) for x in p if int(x) > 0], reverse=True)
        amounts = [x * unit_value for x in sorted_p]
        metrics = partition_balance_metrics(amounts)
        name = names[idx] if (names and idx < len(names)) else f"Option {chr(65 + idx)}"
        compared.append(
            {
                "name": name,
                "unit_parts": sorted_p,
                "unit_expression": " + ".join(str(x) for x in sorted_p),
                "amounts": amounts,
                "num_groups": len(sorted_p),
                "total": sum(amounts),
                "min_val": metrics["min"],
                "max_val": metrics["max"],
                "spread": metrics["spread"],
                "mean": metrics["mean"],
                "std_dev": metrics["std_dev"],
                "balance_score": metrics["balance_score"],
                "percentages": metrics["percentages"],
                "labels": labels if (labels and len(labels) == len(sorted_p)) else [f"Part {i+1}" for i in range(len(sorted_p))],
            }
        )

    # Pairwise differences relative to Option A (baseline)
    baseline = compared[0]
    differences = []
    for other in compared[1:]:
        max_len = max(len(baseline["amounts"]), len(other["amounts"]))
        slot_diffs = []
        for i in range(max_len):
            a_val = baseline["amounts"][i] if i < len(baseline["amounts"]) else 0
            b_val = other["amounts"][i] if i < len(other["amounts"]) else 0
            slot_diffs.append(
                {
                    "slot": baseline["labels"][i] if i < len(baseline["labels"]) else f"Part {i+1}",
                    "baseline": a_val,
                    "candidate": b_val,
                    "delta": b_val - a_val,
                }
            )
        differences.append(
            {
                "pair": f"{other['name']} vs {baseline['name']}",
                "group_count_diff": other["num_groups"] - baseline["num_groups"],
                "spread_diff": other["spread"] - baseline["spread"],
                "balance_score_diff": round(other["balance_score"] - baseline["balance_score"], 1),
                "recommendation": (
                    f"{other['name']} is more evenly balanced (+{round(other['balance_score'] - baseline['balance_score'], 1)} pts)."
                    if other["balance_score"] > baseline["balance_score"]
                    else (
                        f"{baseline['name']} is more evenly balanced (+{round(baseline['balance_score'] - other['balance_score'], 1)} pts)."
                        if baseline["balance_score"] > other["balance_score"]
                        else "Both options achieve identical mathematical balance."
                    )
                ),
                "slot_diffs": slot_diffs,
            }
        )

    best_balanced = max(compared, key=lambda c: c["balance_score"])
    return {
        "unit_value": unit_value,
        "options": compared,
        "differences": differences,
        "most_balanced": best_balanced["name"],
    }
