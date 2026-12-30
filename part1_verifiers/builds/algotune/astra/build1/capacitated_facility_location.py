"""Solution validator; see DECISIONS.md for conventions."""
import numpy as np
from numbers import Real


def _real(value):
    a = np.asarray(value)
    if a.dtype.kind == "O":
        if not all(isinstance(x, Real) for x in a.flat):
            raise ValueError("non-numeric entry")
    elif a.dtype.kind not in "biuf":
        raise ValueError("expected real numbers")
    a = np.asarray(a, dtype=np.float64)
    if not np.all(np.isfinite(a)):
        raise ValueError("non-finite entry")
    return a


def _ints(value, low=None, high=None):
    if np.asarray(value).dtype.kind == "b":
        raise ValueError("boolean indices")
    a = _real(value)
    if not np.all(a == np.floor(a)):
        raise ValueError("non-integral index")
    if low is not None and np.any(a < low):
        raise ValueError("index too small")
    if high is not None and np.any(a >= high):
        raise ValueError("index too large")
    if np.any(np.abs(a) > 2**53 - 1):
        raise ValueError("index outside exact integer range")
    return a.astype(np.int64)


def _near(a, b, rtol=1e-6, atol=1e-8):
    # Shape equality prevents accidental NumPy broadcasting.
    return a.shape == b.shape and bool(np.allclose(a, b, rtol=rtol, atol=atol))


def _norm_close(a, b, rtol=1e-6, atol=1e-8):
    if a.shape != b.shape or not np.all(np.isfinite(a)) or not np.all(np.isfinite(b)):
        return False
    scale = max(1., float(np.max(np.abs(b), initial=0.)))
    return bool(np.linalg.norm(a/scale - b/scale) <= atol/scale + rtol*np.linalg.norm(b/scale))

import cvxpy as cp


def is_solution(problem, solution) -> bool:
    try:
        fixed = _real(problem["fixed_costs"])
        capacities = _real(problem["capacities"])
        demands = _real(problem["demands"])
        costs = _real(problem["transportation_costs"])
        n, m = len(fixed), len(demands)
        y, x = _real(solution["facility_status"]), _real(solution["assignments"])
        reported = _real(solution["objective_value"])
        if y.shape != (n,) or x.shape != (n,m) or reported.shape != ():
            return False
        iy, ix = np.rint(y), np.rint(x)
        if not _near(y,iy,rtol=0,atol=1e-6) or not _near(x,ix,rtol=0,atol=1e-6):
            return False
        if not np.all((iy == 0) | (iy == 1)) or not np.all((ix == 0) | (ix == 1)):
            return False
        if not np.all(ix.sum(axis=0) == 1) or np.any(ix > iy[:,None]):
            return False
        if np.any(ix @ demands > capacities*iy + 1e-7*np.maximum(1.,capacities)):
            return False
        actual = float(fixed @ iy + np.sum(costs*ix))
        if abs(float(reported)-actual) > 1e-6 + 1e-7*abs(actual):
            return False
        opened = cp.Variable(n, boolean=True)
        assigned = cp.Variable((n,m), boolean=True)
        objective = cp.Minimize(fixed @ opened + cp.sum(cp.multiply(costs, assigned)))
        constraints = [cp.sum(assigned,axis=0) == 1, assigned <= cp.reshape(opened,(n,1),order="C"), assigned @ demands <= cp.multiply(capacities,opened)]
        model = cp.Problem(objective, constraints)
        model.solve(solver=cp.HIGHS, verbose=False, mip_rel_gap=1e-9, mip_abs_gap=1e-8, parallel="off")
        if model.status != cp.OPTIMAL or not np.isfinite(model.value):
            return False
        return bool(abs(actual-model.value) <= 1e-6 + 1e-8*abs(model.value))
    except Exception:
        return False
