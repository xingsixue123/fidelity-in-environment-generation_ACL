"""Self-contained solution validator; see DECISIONS.md for numerical conventions."""
import numpy as np


def _array(value, shape=None, finite=True):
    a = np.asarray(value)
    if a.dtype.kind == "O":
        if not all(isinstance(x, (int, float, np.integer, np.floating, np.bool_)) for x in a.flat):
            raise ValueError("non-numeric entry")
    elif a.dtype.kind not in "biuf":
        raise ValueError("expected real numbers")
    a = np.asarray(a, dtype=float)
    if shape is not None and a.shape != shape:
        raise ValueError("wrong shape")
    if finite and not np.all(np.isfinite(a)):
        raise ValueError("non-finite entry")
    return a


def _indices(value, shape=None):
    raw = np.asarray(value)
    if raw.dtype.kind == "b":
        raise ValueError("boolean indices")
    if isinstance(value, (list, tuple)) and any(isinstance(x, (bool, np.bool_)) for x in np.asarray(value, dtype=object).flat):
        raise ValueError("boolean indices")
    if raw.dtype.kind == "O" and any(isinstance(x, (bool, np.bool_)) for x in raw.flat):
        raise ValueError("boolean indices")
    a = _array(value, shape)
    if np.any(a != np.floor(a)) or np.any(np.abs(a) >= 2**53):
        raise ValueError("non-integral index")
    return a.astype(np.int64)


def _close(a, b, rtol=1e-6, atol=1e-7):
    return bool(a.shape == b.shape and np.all(np.isfinite(a))
                and np.all(np.isfinite(b)) and np.allclose(a, b, rtol=rtol, atol=atol))

import cvxpy as cp


def is_solution(problem, solution) -> bool:
    try:
        fixed, capacity, demand, cost = (_array(problem[k]) for k in ("fixed_costs", "capacities", "demands", "transportation_costs"))
        n, m = len(fixed), len(demand)
        y = _array(solution["facility_status"], (n,))
        x = _array(solution["assignments"], (n, m))
        reported = float(_array(solution["objective_value"], ()))
        if any(np.any(np.minimum(np.abs(a), np.abs(a - 1)) > 1e-6) for a in (x, y)):
            return False
        x, y = np.rint(x), np.rint(y)
        if not np.all(x.sum(axis=0) == 1) or np.any(x > y[:, None]):
            return False
        if np.any(x @ demand > capacity * y + 1e-7):
            return False
        actual = fixed @ y + np.sum(cost * x)
        if abs(reported - actual) > 1e-6 + 1e-7 * abs(actual):
            return False
        vy = cp.Variable(n, boolean=True)
        vx = cp.Variable((n, m), boolean=True)
        model = cp.Problem(cp.Minimize(fixed @ vy + cp.sum(cp.multiply(cost, vx))),
                           [cp.sum(vx, axis=0) == 1, vx @ demand <= cp.multiply(capacity, vy),
                            vx <= cp.reshape(vy, (n, 1), order="C")])
        model.solve(solver=cp.HIGHS, verbose=False, mip_rel_gap=0.0, parallel="off", random_seed=0)
        return bool(model.status == cp.OPTIMAL and np.isfinite(model.value)
                    and abs(actual - model.value) <= 1e-6 + 1e-8 * abs(model.value))
    except Exception:
        return False
