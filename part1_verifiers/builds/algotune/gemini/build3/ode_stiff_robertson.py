"""Validator for ode_stiff_robertson."""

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
        for key in ("t0", "t1", "y0", "k"):
            if key not in problem:
                return False

        t0 = float(problem["t0"])
        t1 = float(problem["t1"])
        y0 = np.asarray(problem["y0"], dtype=np.float64)
        k_arr = np.asarray(problem["k"], dtype=np.float64)
        if y0.shape != (3,) or k_arr.shape != (3,):
            return False
        if not (math.isfinite(t0) and math.isfinite(t1) and np.all(np.isfinite(y0)) and np.all(np.isfinite(k_arr))):
            return False

        k1, k2, k3 = float(k_arr[0]), float(k_arr[1]), float(k_arr[2])

        sol = _parse_real_1d(solution, 3)
        if sol is None:
            return False

        # Non-negativity of chemical species (allow tiny solver roundoff if >= 0 initial state)
        if np.all(y0 >= 0.0) and np.any(sol < -1e-10):
            return False

        # Mass conservation invariant: y1 + y2 + y3 == sum(y0)
        y0_sum = float(np.sum(y0))
        if abs(float(np.sum(sol)) - y0_sum) > 1e-5 * max(1.0, abs(y0_sum)):
            return False

        if t0 == t1:
            return bool(np.allclose(sol, y0, rtol=1e-5, atol=1e-10))

        def rober(_t: float, y: np.ndarray) -> np.ndarray:
            y1, y2, y3 = y[0], y[1], y[2]
            return np.array(
                [
                    -k1 * y1 + k3 * y2 * y3,
                    k1 * y1 - k2 * y2 * y2 - k3 * y2 * y3,
                    k2 * y2 * y2,
                ],
                dtype=np.float64,
            )

        def rober_jac(_t: float, y: np.ndarray) -> np.ndarray:
            y2, y3 = y[1], y[2]
            return np.array(
                [
                    [-k1, k3 * y3, k3 * y2],
                    [k1, -2.0 * k2 * y2 - k3 * y3, -k3 * y2],
                    [0.0, 2.0 * k2 * y2, 0.0],
                ],
                dtype=np.float64,
            )

        ref_res = solve_ivp(
            rober,
            [t0, t1],
            y0,
            method="Radau",
            jac=rober_jac,
            rtol=1e-10,
            atol=1e-11,
        )
        if not ref_res.success:
            return False

        ref = ref_res.y[:, -1]
        # Tight atol (1e-10) ensures small intermediate species y2 (~1e-8..1e-5) is genuinely validated
        return bool(np.allclose(sol, ref, rtol=1e-5, atol=1e-10))
    except Exception:
        return False
