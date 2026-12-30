"""Validator for capacitated_facility_location."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import scipy.optimize
import scipy.sparse as sp


def _is_real_number(x: Any) -> bool:
    return isinstance(x, (int, float, np.integer, np.floating)) and not isinstance(x, (bool, np.bool_))


def _parse_bool_vector(obj: Any, expected_len: int) -> np.ndarray | None:
    if not isinstance(obj, (list, tuple, np.ndarray)):
        return None
    if isinstance(obj, np.ndarray):
        if obj.ndim != 1 or obj.shape[0] != expected_len:
            return None
        if obj.dtype == np.bool_:
            return obj.astype(np.float64)
        if np.issubdtype(obj.dtype, np.integer):
            if np.any((obj != 0) & (obj != 1)):
                return None
            return obj.astype(np.float64)
        return None
    if len(obj) != expected_len:
        return None
    out = np.empty(expected_len, dtype=np.float64)
    for i, val in enumerate(obj):
        if isinstance(val, (bool, np.bool_)):
            out[i] = 1.0 if val else 0.0
        elif isinstance(val, (int, np.integer)) and val in (0, 1):
            out[i] = float(val)
        else:
            return None
    return out


def _parse_numeric_2d(obj: Any, expected_shape: tuple[int, int]) -> np.ndarray | None:
    if not isinstance(obj, (list, tuple, np.ndarray)):
        return None
    try:
        arr = np.asarray(obj)
    except Exception:
        return None
    if arr.ndim != 2 or arr.shape != expected_shape:
        return None
    if arr.size == 0:
        return arr.astype(np.float64)
    if arr.dtype == np.bool_:
        return arr.astype(np.float64)
    if not (np.issubdtype(arr.dtype, np.integer) or np.issubdtype(arr.dtype, np.floating)):
        return None
    out = arr.astype(np.float64, copy=False)
    if not np.all(np.isfinite(out)):
        return None
    return out


def _solve_cflp_optimal(
    fixed_costs: np.ndarray,
    capacities: np.ndarray,
    demands: np.ndarray,
    transport: np.ndarray,
) -> tuple[bool, float]:
    """Return (is_feasible, optimal_objective) via HiGHS MILP."""
    nf = fixed_costs.size
    nc = demands.size
    if nc == 0:
        # No customers: open only facilities with negative fixed cost (if any).
        return True, float(np.sum(np.minimum(fixed_costs, 0.0)))
    if nf == 0:
        return False, float("inf")

    n_vars = nf + nf * nc
    c = np.concatenate([fixed_costs, transport.ravel()])
    integrality = np.ones(n_vars, dtype=np.int8)
    bounds = scipy.optimize.Bounds(np.zeros(n_vars), np.ones(n_vars))

    # Build sparse constraint matrix:
    # 1) Assignment: sum_i x_{i,j} == 1 for each j in 0..nc-1
    # 2) Capacity: sum_j d_j * x_{i,j} - s_i * y_i <= 0 for each i in 0..nf-1
    # 3) Linking: x_{i,j} - y_i <= 0 for each (i, j)
    rows: list[np.ndarray] = []
    cols: list[np.ndarray] = []
    vals: list[np.ndarray] = []

    # 1) Assignment (nc rows)
    j_idx = np.repeat(np.arange(nc), nf)
    i_idx = np.tile(np.arange(nf), nc)
    rows.append(j_idx)
    cols.append(nf + i_idx * nc + j_idx)
    vals.append(np.ones(nf * nc, dtype=np.float64))

    # 2) Capacity (nf rows, offset nc)
    cap_row_y = nc + np.arange(nf)
    rows.append(cap_row_y)
    cols.append(np.arange(nf))
    vals.append(-capacities)

    cap_row_x = nc + np.repeat(np.arange(nf), nc)
    cap_col_x = nf + np.arange(nf * nc)
    cap_val_x = np.tile(demands, nf)
    rows.append(cap_row_x)
    cols.append(cap_col_x)
    vals.append(cap_val_x)

    # 3) Linking (nf * nc rows, offset nc + nf)
    link_rows = nc + nf + np.arange(nf * nc)
    rows.append(link_rows)
    cols.append(np.repeat(np.arange(nf), nc))
    vals.append(np.full(nf * nc, -1.0, dtype=np.float64))

    rows.append(link_rows)
    cols.append(nf + np.arange(nf * nc))
    vals.append(np.ones(nf * nc, dtype=np.float64))

    total_rows = nc + nf + nf * nc
    A = sp.csc_matrix(
        (np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))),
        shape=(total_rows, n_vars),
    )
    lb = np.concatenate([np.ones(nc), np.full(nf + nf * nc, -np.inf)])
    ub = np.concatenate([np.ones(nc), np.zeros(nf + nf * nc)])

    res = scipy.optimize.milp(
        c=c,
        integrality=integrality,
        bounds=bounds,
        constraints=scipy.optimize.LinearConstraint(A, lb, ub),
        options={"mip_rel_gap": 1e-9, "presolve": True},
    )
    if res.status == 0 and res.fun is not None and np.isfinite(res.fun):
        return True, float(res.fun)
    if res.status == 2:
        return False, float("inf")
    return False, float("inf")


def is_solution(problem: Any, solution: Any) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        for key in ("fixed_costs", "capacities", "demands", "transportation_costs"):
            if key not in problem:
                return False
        for key in ("objective_value", "facility_status", "assignments"):
            if key not in solution:
                return False

        fixed_costs = np.asarray(problem["fixed_costs"], dtype=np.float64)
        capacities = np.asarray(problem["capacities"], dtype=np.float64)
        demands = np.asarray(problem["demands"], dtype=np.float64)
        transport = np.asarray(problem["transportation_costs"], dtype=np.float64)

        if fixed_costs.ndim != 1 or capacities.ndim != 1 or demands.ndim != 1:
            return False
        nf = fixed_costs.size
        nc = demands.size
        if capacities.size != nf or transport.shape != (nf, nc):
            return False

        obj_val = solution["objective_value"]
        if not _is_real_number(obj_val):
            return False
        obj_val = float(obj_val)
        if math.isnan(obj_val):
            return False

        y = _parse_bool_vector(solution["facility_status"], nf)
        if y is None:
            return False
        x = _parse_numeric_2d(solution["assignments"], (nf, nc))
        if x is None:
            return False

        feasible_ref, opt_obj = _solve_cflp_optimal(fixed_costs, capacities, demands, transport)
        if not feasible_ref:
            return bool(
                math.isinf(obj_val)
                and obj_val > 0
                and np.all(y == 0.0)
                and np.all(x == 0.0)
            )

        if not math.isfinite(obj_val):
            return False

        # Integrality of x_{ij} in {0, 1}
        int_tol = 1e-6
        x_round = np.round(x)
        if np.any((x_round != 0.0) & (x_round != 1.0)):
            return False
        if np.any(np.abs(x - x_round) > int_tol):
            return False

        # Assignment constraint: sum_i x_{i,j} == 1 for every customer j
        if nc > 0:
            if not np.all(np.sum(x_round, axis=0) == 1.0):
                return False
            if not np.all(np.abs(np.sum(x, axis=0) - 1.0) <= 1e-5):
                return False

        # Linking constraint: x_{i,j} <= y_i
        if np.any(x_round > y[:, None]):
            return False

        # Capacity constraint: sum_j d_j * x_{i,j} <= s_i * y_i
        if nf > 0 and nc > 0:
            used_cap = x_round @ demands
            allowed_cap = capacities * y
            cap_tol = 1e-6 * np.maximum(1.0, np.abs(allowed_cap))
            if np.any(used_cap > allowed_cap + cap_tol):
                return False

        # Objective consistency with reported objective_value
        actual_obj = float(np.dot(fixed_costs, y) + np.sum(transport * x_round))
        obj_tol = 1e-4 * max(1.0, abs(actual_obj), abs(opt_obj))
        if abs(obj_val - actual_obj) > obj_tol:
            return False

        # Optimality check against exact MILP optimum
        if actual_obj > opt_obj + 1e-4 * max(1.0, abs(opt_obj)):
            return False

        return True
    except Exception:
        return False
