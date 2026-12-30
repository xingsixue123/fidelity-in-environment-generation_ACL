"""Validator for the ode_stiff_robertson task."""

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
    """Validate final state [y1(t1), y2(t1), y3(t1)] of the stiff Robertson kinetics ODE."""
    try:
        if not isinstance(problem, dict):
            return False
        for key in ("t0", "t1", "y0", "k"):
            if key not in problem:
                return False

        t0 = float(problem["t0"])
        t1 = float(problem["t1"])
        y0 = np.asarray(problem["y0"], dtype=np.float64)
        k = np.asarray(problem["k"], dtype=np.float64)
        if y0.shape != (3,) or k.shape != (3,):
            return False
        if not (np.isfinite(t0) and np.isfinite(t1) and np.all(np.isfinite(y0)) and np.all(np.isfinite(k))):
            return False

        cand = _to_real_1d(solution, 3)
        if cand is None:
            return False

        # Mass conservation check: y1 + y2 + y3 is invariant.
        mass0 = float(np.sum(y0))
        if abs(float(np.sum(cand)) - mass0) > 1e-5 * max(1.0, abs(mass0)):
            return False

        # Non-negativity check when initial concentrations are non-negative.
        if np.all(y0 >= 0.0) and np.any(cand < -1e-9):
            return False

        if t1 == t0:
            return bool(np.allclose(cand, y0, rtol=1e-6, atol=1e-12))

        k1, k2, k3 = float(k[0]), float(k[1]), float(k[2])

        def rober(_t, y):
            y1, y2, y3 = y[0], y[1], y[2]
            return [
                -k1 * y1 + k3 * y2 * y3,
                k1 * y1 - k2 * y2 * y2 - k3 * y2 * y3,
                k2 * y2 * y2,
            ]

        def jac(_t, y):
            y2, y3 = y[1], y[2]
            return [
                [-k1, k3 * y3, k3 * y2],
                [k1, -2.0 * k2 * y2 - k3 * y3, -k3 * y2],
                [0.0, 2.0 * k2 * y2, 0.0],
            ]

        sol = solve_ivp(
            rober,
            [t0, t1],
            y0,
            method="Radau",
            jac=jac,
            rtol=1e-9,
            atol=1e-13,
        )
        if not sol.success:
            sol = solve_ivp(rober, [t0, t1], y0, method="Radau", rtol=1e-11, atol=1e-9)
            if not sol.success:
                return False

        y_ref = sol.y[:, -1]
        if not np.all(np.isfinite(y_ref)):
            return False

        # Tight absolute tolerance (1e-12) ensures small species y2 (~1e-8) cannot be replaced with 0.
        return bool(np.allclose(cand, y_ref, rtol=1e-4, atol=1e-12))
    except Exception:
        return False
