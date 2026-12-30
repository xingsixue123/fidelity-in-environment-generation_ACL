"""Validator for ode_lotkavolterra."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
from scipy.integrate import solve_ivp


def _parse_real_1d(obj: Any, expected_len: int) -> np.ndarray | None:
    if not isinstance(obj, (list, tuple, np.ndarray)):
        return None
    try:
        arr = np.asarray(obj)
    except Exception:
        return None
    if arr.ndim != 1 or arr.shape[0] != expected_len:
        return None
    if not (np.issubdtype(arr.dtype, np.integer) or np.issubdtype(arr.dtype, np.floating)):
        return None
    if isinstance(obj, (list, tuple)):
        if any(isinstance(v, (bool, np.bool_)) for v in obj):
            return None
    out = arr.astype(np.float64, copy=False)
    if not np.all(np.isfinite(out)):
        return None
    return out


def is_solution(problem: Any, solution: Any) -> bool:
    try:
        if not isinstance(problem, dict):
            return False
        for key in ("t0", "t1", "y0", "params"):
            if key not in problem:
                return False

        t0 = float(problem["t0"])
        t1 = float(problem["t1"])
        y0 = np.asarray(problem["y0"], dtype=np.float64)
        params = problem["params"]
        if not isinstance(params, dict) or y0.shape != (2,):
            return False
        if not (math.isfinite(t0) and math.isfinite(t1) and np.all(np.isfinite(y0))):
            return False

        alpha = float(params["alpha"])
        beta = float(params["beta"])
        delta = float(params["delta"])
        gamma = float(params["gamma"])
        if not all(math.isfinite(v) for v in (alpha, beta, delta, gamma)):
            return False

        sol = _parse_real_1d(solution, 2)
        if sol is None:
            return False

        # Biological positivity constraint from task description
        if y0[0] > 0.0 and sol[0] <= 0.0:
            return False
        if y0[1] > 0.0 and sol[1] <= 0.0:
            return False
        if sol[0] < 0.0 or sol[1] < 0.0:
            return False

        if t0 == t1:
            return bool(np.allclose(sol, y0, rtol=1e-5, atol=1e-6))

        def lotka_volterra(_t: float, y: np.ndarray) -> np.ndarray:
            x, p = y[0], y[1]
            return np.array([alpha * x - beta * x * p, delta * x * p - gamma * p], dtype=np.float64)

        ref_res = solve_ivp(
            lotka_volterra,
            [t0, t1],
            y0,
            method="DOP853",
            rtol=1e-12,
            atol=1e-12,
        )
        if not ref_res.success:
            ref_res = solve_ivp(
                lotka_volterra,
                [t0, t1],
                y0,
                method="RK45",
                rtol=1e-10,
                atol=1e-10,
            )
        if not ref_res.success:
            return False

        ref = ref_res.y[:, -1]
        return bool(np.allclose(sol, ref, rtol=1e-5, atol=1e-6))
    except Exception:
        return False
