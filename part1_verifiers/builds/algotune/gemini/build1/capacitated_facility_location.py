"""Validator for the capacitated_facility_location task."""

from __future__ import annotations

import numpy as np
from scipy import sparse
from scipy.optimize import Bounds, LinearConstraint, milp


def _parse_binary_1d(obj, length: int) -> np.ndarray | None:
    if not isinstance(obj, (list, tuple, np.ndarray)):
        return None
    if isinstance(obj, np.ndarray):
        if obj.ndim != 1 or obj.shape[0] != length:
            return None
        if obj.dtype == np.bool_ or np.issubdtype(obj.dtype, np.bool_):
            return obj.astype(np.float64)
        if obj.dtype == object:
            vals = []
            for v in obj.tolist():
                if isinstance(v, (bool, np.bool_)):
                    vals.append(1.0 if v else 0.0)
                elif isinstance(v, (int, float, np.integer, np.floating)):
                    fv = float(v)
                    if not np.isfinite(fv):
                        return None
                    vals.append(fv)
                else:
                    return None
            return np.array(vals, dtype=np.float64)
        if np.iscomplexobj(obj) or not (
            np.issubdtype(obj.dtype, np.floating) or np.issubdtype(obj.dtype, np.integer)
        ):
            return None
        arr = obj.astype(np.float64, copy=False)
        return arr if np.all(np.isfinite(arr)) else None

    if len(obj) != length:
        return None
    vals = []
    for v in obj:
        if isinstance(v, (bool, np.bool_)):
            vals.append(1.0 if v else 0.0)
        elif isinstance(v, (int, float, np.integer, np.floating)):
            fv = float(v)
            if not np.isfinite(fv):
                return None
            vals.append(fv)
        else:
            return None
    return np.array(vals, dtype=np.float64)


def _parse_binary_2d(obj, shape: tuple[int, int]) -> np.ndarray | None:
    nf, nc = shape
    if not isinstance(obj, (list, tuple, np.ndarray)):
        return None
    if isinstance(obj, np.ndarray):
        if obj.shape != shape:
            return None
        if obj.dtype == np.bool_ or np.issubdtype(obj.dtype, np.bool_):
            return obj.astype(np.float64)
        if obj.dtype == object:
            out = np.empty(shape, dtype=np.float64)
            for i in range(nf):
                for j in range(nc):
                    v = obj[i, j]
                    if isinstance(v, (bool, np.bool_)):
                        out[i, j] = 1.0 if v else 0.0
                    elif isinstance(v, (int, float, np.integer, np.floating)):
                        fv = float(v)
                        if not np.isfinite(fv):
                            return None
                        out[i, j] = fv
                    else:
                        return None
            return out
        if np.iscomplexobj(obj) or not (
            np.issubdtype(obj.dtype, np.floating) or np.issubdtype(obj.dtype, np.integer)
        ):
            return None
        arr = obj.astype(np.float64, copy=False)
        return arr if np.all(np.isfinite(arr)) else None

    if len(obj) != nf:
        return None
    out = np.empty(shape, dtype=np.float64)
    for i, row in enumerate(obj):
        parsed = _parse_binary_1d(row, nc)
        if parsed is None:
            return None
        out[i] = parsed
    return out


def _solve_cflp_optimal(
    fixed_costs: np.ndarray,
    capacities: np.ndarray,
    demands: np.ndarray,
    transport_costs: np.ndarray,
) -> tuple[bool, float]:
    """Solve CFLP to optimality via HiGHS (scipy.optimize.milp). Returns (is_feasible, opt_obj)."""
    nf = fixed_costs.size
    nc = demands.size
    if nc == 0:
        # No customers: open any facility with negative fixed cost.
        opt = float(np.sum(np.minimum(fixed_costs, 0.0)))
        return True, opt
    if nf == 0:
        return False, float("inf")

    nvars = nf + nf * nc
    c_vec = np.concatenate([fixed_costs, transport_costs.ravel()])

    # 1. Customer assignment constraints: sum_i x_{ij} == 1 for j = 0..nc-1 (nc rows)
    j_idx = np.repeat(np.arange(nc, dtype=np.int64), nf)
    i_idx = np.tile(np.arange(nf, dtype=np.int64), nc)
    rows1 = j_idx
    cols1 = nf + i_idx * nc + j_idx
    data1 = np.ones(nf * nc, dtype=np.float64)

    # 2. Capacity constraints: sum_j d_j x_{ij} - s_i y_i <= 0 for i = 0..nf-1 (nf rows)
    row_off2 = nc
    rows2_y = row_off2 + np.arange(nf, dtype=np.int64)
    cols2_y = np.arange(nf, dtype=np.int64)
    data2_y = -capacities

    i_idx2 = np.repeat(np.arange(nf, dtype=np.int64), nc)
    j_idx2 = np.tile(np.arange(nc, dtype=np.int64), nf)
    rows2_x = row_off2 + i_idx2
    cols2_x = nf + i_idx2 * nc + j_idx2
    data2_x = demands[j_idx2]

    # 3. Linking constraints: x_{ij} - y_i <= 0 for all i, j (nf * nc rows)
    row_off3 = nc + nf
    link_rows = row_off3 + np.arange(nf * nc, dtype=np.int64)
    rows3 = np.concatenate([link_rows, link_rows])
    cols3 = np.concatenate([i_idx2, nf + i_idx2 * nc + j_idx2])
    data3 = np.concatenate(
        [-np.ones(nf * nc, dtype=np.float64), np.ones(nf * nc, dtype=np.float64)]
    )

    all_rows = np.concatenate([rows1, rows2_y, rows2_x, rows3])
    all_cols = np.concatenate([cols1, cols2_y, cols2_x, cols3])
    all_data = np.concatenate([data1, data2_y, data2_x, data3])

    n_cons = nc + nf + nf * nc
    A = sparse.csc_matrix((all_data, (all_rows, all_cols)), shape=(n_cons, nvars))
    lb = np.concatenate([np.ones(nc), np.full(nf + nf * nc, -np.inf)])
    ub = np.concatenate([np.ones(nc), np.zeros(nf + nf * nc)])

    res = milp(
        c=c_vec,
        integrality=np.ones(nvars, dtype=np.int8),
        bounds=Bounds(0.0, 1.0),
        constraints=LinearConstraint(A, lb, ub),
        options={"mip_rel_gap": 1e-9, "mip_abs_gap": 1e-9},
    )
    if res.status == 0 and res.fun is not None and np.isfinite(res.fun):
        return True, float(res.fun)
    return False, float("inf")


def is_solution(problem, solution) -> bool:
    """Validate feasibility, integrality, objective consistency, and optimality of CFLP solution."""
    try:
        if not isinstance(problem, dict):
            return False
        for key in ("fixed_costs", "capacities", "demands", "transportation_costs"):
            if key not in problem:
                return False

        fixed_costs = np.asarray(problem["fixed_costs"], dtype=np.float64)
        capacities = np.asarray(problem["capacities"], dtype=np.float64)
        demands = np.asarray(problem["demands"], dtype=np.float64)
        transport_costs = np.asarray(problem["transportation_costs"], dtype=np.float64)

        if fixed_costs.ndim != 1 or capacities.ndim != 1 or demands.ndim != 1:
            return False
        nf = fixed_costs.size
        nc = demands.size
        if capacities.size != nf:
            return False
        if nc == 0:
            if transport_costs.size != 0:
                return False
            transport_costs = np.empty((nf, 0), dtype=np.float64)
        elif transport_costs.shape != (nf, nc):
            return False

        if not (
            np.all(np.isfinite(fixed_costs))
            and np.all(np.isfinite(capacities))
            and np.all(np.isfinite(demands))
            and np.all(np.isfinite(transport_costs))
        ):
            return False

        if not isinstance(solution, dict):
            return False
        for key in ("objective_value", "facility_status", "assignments"):
            if key not in solution:
                return False

        raw_obj = solution["objective_value"]
        if isinstance(raw_obj, (bool, np.bool_)) or not isinstance(
            raw_obj, (int, float, np.integer, np.floating)
        ):
            return False
        reported_obj = float(raw_obj)
        if np.isnan(reported_obj):
            return False

        y = _parse_binary_1d(solution["facility_status"], nf)
        x = _parse_binary_2d(solution["assignments"], (nf, nc))
        if y is None or x is None:
            return False

        # Handle infeasible instances cleanly.
        if np.isposinf(reported_obj):
            is_feas, _ = _solve_cflp_optimal(fixed_costs, capacities, demands, transport_costs)
            return not is_feas
        if not np.isfinite(reported_obj):
            return False

        # 1. Binary integrality of y and x.
        tol_int = 1e-5
        y_bin = np.round(y)
        x_bin = np.round(x)
        if nf > 0:
            if float(np.max(np.abs(y - y_bin))) > tol_int or not np.all(
                (y_bin == 0.0) | (y_bin == 1.0)
            ):
                return False
        if nf > 0 and nc > 0:
            if float(np.max(np.abs(x - x_bin))) > tol_int or not np.all(
                (x_bin == 0.0) | (x_bin == 1.0)
            ):
                return False

        # 2. Assignment constraints: every customer served by exactly 1 facility.
        if nc > 0:
            if nf == 0:
                return False
            if not np.all(np.sum(x_bin, axis=0) == 1.0):
                return False
            if float(np.max(np.abs(np.sum(x, axis=0) - 1.0))) > 1e-4:
                return False

        # 3. Linking constraints: x_{ij} <= y_i.
        if nf > 0 and nc > 0:
            if np.any(x_bin > y_bin[:, np.newaxis]):
                return False
            if np.any(x > y[:, np.newaxis] + 1e-4):
                return False

        # 4. Capacity constraints: sum_j d_j x_{ij} <= s_i y_i.
        if nf > 0 and nc > 0:
            used_cap = x_bin @ demands
            avail_cap = capacities * y_bin
            cap_tol = 1e-6 * np.maximum(1.0, np.abs(capacities))
            if np.any(used_cap > avail_cap + cap_tol):
                return False

        # 5. Objective consistency.
        actual_obj = float(fixed_costs @ y_bin + np.sum(transport_costs * x_bin))
        raw_eval_obj = float(fixed_costs @ y + np.sum(transport_costs * x))
        obj_scale = max(1.0, abs(actual_obj))
        if abs(reported_obj - actual_obj) > 1e-4 * obj_scale:
            return False
        if abs(reported_obj - raw_eval_obj) > 1e-4 * obj_scale:
            return False

        # 6. Global optimality via HiGHS MILP.
        is_feas, opt_obj = _solve_cflp_optimal(fixed_costs, capacities, demands, transport_costs)
        if not is_feas:
            return False
        opt_tol = 1e-5 * max(1.0, abs(opt_obj))
        if actual_obj > opt_obj + opt_tol:
            return False

        return True
    except Exception:
        return False
