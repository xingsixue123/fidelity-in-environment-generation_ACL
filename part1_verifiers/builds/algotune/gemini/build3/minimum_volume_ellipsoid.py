"""Validator for minimum_volume_ellipsoid."""

from __future__ import annotations

import logging
import math
from typing import Any

import cvxpy as cp
import numpy as np


def _is_real_scalar(x: Any) -> bool:
    return isinstance(x, (int, float, np.integer, np.floating)) and not isinstance(x, (bool, np.bool_))


def _parse_real_array(obj: Any, expected_shape: tuple[int, ...]) -> np.ndarray | None:
    if not isinstance(obj, (list, tuple, np.ndarray)):
        return None
    try:
        arr = np.asarray(obj)
    except Exception:
        return None
    if arr.shape != expected_shape:
        return None
    if arr.size == 0:
        return arr.astype(np.float64)
    if not (np.issubdtype(arr.dtype, np.integer) or np.issubdtype(arr.dtype, np.floating)):
        return None
    if isinstance(obj, (list, tuple)):
        if len(expected_shape) == 1:
            if any(isinstance(v, (bool, np.bool_)) for v in obj):
                return None
        elif len(expected_shape) == 2:
            for row in obj:
                if not isinstance(row, (list, tuple, np.ndarray)):
                    return None
                if isinstance(row, (list, tuple)) and any(isinstance(v, (bool, np.bool_)) for v in row):
                    return None
    out = arr.astype(np.float64, copy=False)
    if not np.all(np.isfinite(out)):
        return None
    return out


def _solve_mve_optimal(points: np.ndarray) -> tuple[bool, float]:
    """Solve MVE via vectorized CVXPY + CLARABEL. Returns (solved, opt_obj)."""
    n, d = points.shape
    X = cp.Variable((d, d), symmetric=True)
    Y = cp.Variable((d,))
    # Vectorized SOC constraints: ||X @ a_i + Y||_2 <= 1 for all i
    # Since X is symmetric, row i of (points @ X + ones @ Y^T) is (X @ a_i + Y)^T
    expr = (points @ X + cp.outer(np.ones(n, dtype=np.float64), Y)).T
    prob = cp.Problem(cp.Minimize(-cp.log_det(X)), [cp.SOC(np.ones(n, dtype=np.float64), expr)])
    prev_level = logging.getLogger("__cvxpy__").level
    try:
        prob.solve(solver=cp.CLARABEL, verbose=False)
    except Exception:
        return False, float("inf")
    finally:
        logging.getLogger("__cvxpy__").setLevel(prev_level)
    if prob.status not in (cp.OPTIMAL, cp.OPTIMAL_INACCURATE) or prob.value is None:
        return False, float("inf")
    val = float(prob.value)
    if not math.isfinite(val):
        return False, float("inf")
    return True, val


def is_solution(problem: Any, solution: Any) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        if "points" not in problem:
            return False
        if "objective_value" not in solution or "ellipsoid" not in solution:
            return False

        points = np.asarray(problem["points"], dtype=np.float64)
        if points.ndim != 2 or not np.all(np.isfinite(points)):
            return False
        n, d = points.shape
        if n == 0 or d == 0:
            return False

        ellipsoid = solution["ellipsoid"]
        if not isinstance(ellipsoid, dict) or "X" not in ellipsoid or "Y" not in ellipsoid:
            return False

        obj_raw = solution["objective_value"]
        if not _is_real_scalar(obj_raw):
            return False
        obj_val = float(obj_raw)
        if not math.isfinite(obj_val):
            return False

        X = _parse_real_array(ellipsoid["X"], (d, d))
        Y = _parse_real_array(ellipsoid["Y"], (d,))
        if X is None or Y is None:
            return False

        # 1. X must be symmetric
        X_scale = max(1.0, float(np.max(np.abs(X))))
        if float(np.max(np.abs(X - X.T))) > 1e-5 * X_scale:
            return False

        # 2. X must be strictly positive definite
        X_sym = 0.5 * (X + X.T)
        eigvals = np.linalg.eigvalsh(X_sym)
        if float(eigvals[0]) <= 0.0:
            return False

        # 3. Feasibility: ||X @ a_i + Y||_2 <= 1 for all points a_i
        transformed = points @ X.T + Y[None, :]
        norms = np.linalg.norm(transformed, axis=1)
        max_norm = float(np.max(norms))
        if max_norm > 1.0 + 1e-5:
            return False

        # 4. Objective consistency: objective_value == -log det X
        actual_obj = float(-np.sum(np.log(eigvals)))
        if abs(obj_val - actual_obj) > 1e-4 * max(1.0, abs(actual_obj)):
            return False

        # 5. Optimality against exact convex optimum
        solved, opt_obj = _solve_mve_optimal(points)
        if not solved:
            return False

        # Account for any tiny feasibility slack by rescaling (X, Y) by max(1, max_norm)
        # so slight constraint violation cannot be abused to beat opt_obj
        feasible_obj = actual_obj + d * math.log(max(1.0, max_norm))
        opt_tol = 5e-4 * max(1.0, abs(opt_obj))
        if feasible_obj > opt_obj + opt_tol:
            return False

        return True
    except Exception:
        return False
