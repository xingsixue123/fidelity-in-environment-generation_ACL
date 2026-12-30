"""Validator for the ode_lotkavolterra task."""

from __future__ import annotations

import numpy as np
from scipy.integrate import solve_ivp


def _to_real_1d(obj, length: int) -> np.ndarray | None:
    if not isinstance(obj, (list, tuple, np.ndarray)):
        return None
    if isinstance(obj, np.ndarray):
        if obj.ndim != 1 or obj.shape[0] != length:
            return None
        if obj.dtype == np.bool_ or np.issubdtype(obj.dtype, np.bool_) or np.iscomplexobj(obj):
            return None
        if np.issubdtype(obj.dtype, np.floating) or np.issubdtype(obj.dtype, np.integer):
            arr = obj.astype(np.float64, copy=False)
            return arr if np.all(np.isfinite(arr)) else None
        if obj.dtype == object:
            vals = []
            for v in obj.tolist():
                if isinstance(v, (bool, np.bool_)) or not isinstance(
                    v, (int, float, np.integer, np.floating)
                ):
                    return None
                fv = float(v)
                if not np.isfinite(fv):
                    return None
                vals.append(fv)
            return np.array(vals, dtype=np.float64)
        return None

    if len(obj) != length:
        return None
    vals = []
    for v in obj:
        if isinstance(v, (bool, np.bool_)) or not isinstance(
            v, (int, float, np.integer, np.floating)
        ):
            return None
        fv = float(v)
        if not np.isfinite(fv):
            return None
        vals.append(fv)
    return np.array(vals, dtype=np.float64)


def is_solution(problem, solution) -> bool:
    """Validate final state [x(t1), y(t1)] of the Lotka-Volterra ODE system."""
    try:
        if not isinstance(problem, dict):
            return False
        for key in ("t0", "t1", "y0", "params"):
            if key not in problem:
                return False
        params = problem["params"]
        if not isinstance(params, dict):
            return False
        for pkey in ("alpha", "beta", "delta", "gamma"):
            if pkey not in params:
                return False

        t0 = float(problem["t0"])
        t1 = float(problem["t1"])
        y0 = np.asarray(problem["y0"], dtype=np.float64)
        if y0.shape != (2,) or not (np.isfinite(t0) and np.isfinite(t1) and np.all(np.isfinite(y0))):
            return False

        alpha = float(params["alpha"])
        beta = float(params["beta"])
        delta = float(params["delta"])
        gamma = float(params["gamma"])
        if not all(np.isfinite(v) for v in (alpha, beta, delta, gamma)):
            return False

        cand = _to_real_1d(solution, 2)
        if cand is None:
            return False

        # Positivity requirement for biological populations.
        if y0[0] > 0.0 and cand[0] <= 0.0:
            return False
        if y0[1] > 0.0 and cand[1] <= 0.0:
            return False
        if y0[0] >= 0.0 and cand[0] < -1e-9:
            return False
        if y0[1] >= 0.0 and cand[1] < -1e-9:
            return False

        if t1 == t0:
            return bool(np.allclose(cand, y0, rtol=1e-6, atol=1e-8))

        def rhs(_t, y):
            x, p = y[0], y[1]
            return [alpha * x - beta * x * p, delta * x * p - gamma * p]

        sol = solve_ivp(
            rhs,
            [t0, t1],
            y0,
            method="DOP853",
            rtol=1e-12,
            atol=1e-12,
        )
        if not sol.success:
            sol = solve_ivp(rhs, [t0, t1], y0, method="RK45", rtol=1e-10, atol=1e-10)
            if not sol.success:
                return False

        y_ref = sol.y[:, -1]
        if not np.all(np.isfinite(y_ref)):
            return False

        return bool(np.allclose(cand, y_ref, rtol=1e-4, atol=1e-6))
    except Exception:
        return False
