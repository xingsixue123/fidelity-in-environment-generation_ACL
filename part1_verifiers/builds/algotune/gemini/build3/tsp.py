"""Validator for tsp."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
from ortools.sat.python import cp_model


def _parse_int_1d(obj: Any) -> list[int] | None:
    if not isinstance(obj, (list, tuple, np.ndarray)):
        return None
    if isinstance(obj, np.ndarray):
        if obj.ndim != 1 or not np.issubdtype(obj.dtype, np.integer):
            return None
        return [int(v) for v in obj.tolist()]
    out: list[int] = []
    for v in obj:
        if isinstance(v, (bool, np.bool_)) or not isinstance(v, (int, np.integer)):
            return None
        out.append(int(v))
    return out


def _held_karp_opt(D: np.ndarray) -> float:
    """Exact asymmetric TSP optimal tour length for n >= 2 via Held-Karp DP."""
    n = D.shape[0]
    m = n - 1  # cities 1..n-1; city 0 is fixed start/end
    full_mask = 1 << m
    inf = float("inf")
    dp = np.full((full_mask, m), inf, dtype=np.float64)
    for i in range(m):
        dp[1 << i, i] = D[0, i + 1]

    D_sub = D[1:, 1:]  # (m, m)
    for mask in range(1, full_mask):
        # Skip single-bit masks (already initialized)
        if mask & (mask - 1) == 0:
            continue
        # Cities currently in mask
        bits = [i for i in range(m) if mask & (1 << i)]
        for last in bits:
            prev_mask = mask ^ (1 << last)
            prev_bits = [j for j in bits if j != last]
            best = inf
            for j in prev_bits:
                cand = dp[prev_mask, j] + D_sub[j, last]
                if cand < best:
                    best = cand
            dp[mask, last] = best

    last_mask = full_mask - 1
    return float(np.min(dp[last_mask] + D[1:, 0]))


def _has_shorter_int_tour_cpsat(D_int: np.ndarray, upper_bound_exclusive: int) -> bool:
    """Return True iff there exists a Hamiltonian tour with cost <= upper_bound_exclusive - 1."""
    n = D_int.shape[0]
    model = cp_model.CpModel()
    x = {(i, j): model.NewBoolVar(f"x_{i}_{j}") for i in range(n) for j in range(n) if i != j}
    model.AddCircuit([(u, v, var) for (u, v), var in x.items()])
    total_cost = sum(int(D_int[i, j]) * x[i, j] for i in range(n) for j in range(n) if i != j)
    model.Add(total_cost <= upper_bound_exclusive - 1)

    solver = cp_model.CpSolver()
    solver.parameters.log_search_progress = False
    solver.parameters.stop_after_first_solution = True
    status = solver.Solve(model)
    if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return True
    if status == cp_model.INFEASIBLE:
        return False
    # Should not occur without a time limit; conservatively reject if unproven
    return True


def _opt_float_tour_cpsat(D: np.ndarray) -> float | None:
    """Solve general float-weight asymmetric TSP via scaled CP-SAT."""
    n = D.shape[0]
    scale = 1_000_000
    D_scaled = np.rint(D * scale).astype(np.int64)
    model = cp_model.CpModel()
    x = {(i, j): model.NewBoolVar(f"x_{i}_{j}") for i in range(n) for j in range(n) if i != j}
    model.AddCircuit([(u, v, var) for (u, v), var in x.items()])
    model.Minimize(sum(int(D_scaled[i, j]) * x[i, j] for i in range(n) for j in range(n) if i != j))
    solver = cp_model.CpSolver()
    solver.parameters.log_search_progress = False
    status = solver.Solve(model)
    if status != cp_model.OPTIMAL:
        return None
    opt_cost = 0.0
    for (i, j), var in x.items():
        if solver.Value(var) == 1:
            opt_cost += float(D[i, j])
    return opt_cost


def is_solution(problem: Any, solution: Any) -> bool:
    try:
        D = np.asarray(problem, dtype=np.float64)
        if D.ndim != 2 or D.shape[0] != D.shape[1] or not np.all(np.isfinite(D)):
            return False
        n = D.shape[0]

        tour = _parse_int_1d(solution)
        if tour is None:
            return False

        if n == 0:
            return len(tour) == 0
        if n == 1:
            return tour == [0, 0]

        # Valid Hamiltonian cycle of length n + 1 starting and ending at the same city
        if len(tour) != n + 1:
            return False
        if tour[0] != tour[-1]:
            return False
        if any(c < 0 or c >= n for c in tour):
            return False
        if len(set(tour[:-1])) != n:
            return False

        sol_cost = float(sum(D[tour[i], tour[i + 1]] for i in range(n)))
        if not math.isfinite(sol_cost):
            return False

        # Exact optimality verification
        if n <= 12:
            opt_cost = _held_karp_opt(D)
            return bool(sol_cost <= opt_cost + 1e-6 * max(1.0, abs(opt_cost)))

        # Integer distance matrices (as produced by generate_problem): exact feasibility test < sol_cost
        if np.all(D == np.rint(D)):
            D_int = np.rint(D).astype(np.int64)
            sol_cost_int = int(sum(int(D_int[tour[i], tour[i + 1]]) for i in range(n)))
            return not _has_shorter_int_tour_cpsat(D_int, sol_cost_int)

        opt_cost_f = _opt_float_tour_cpsat(D)
        if opt_cost_f is None:
            return False
        return bool(sol_cost <= opt_cost_f + 1e-5 * max(1.0, abs(opt_cost_f)))
    except Exception:
        return False
