"""Standalone solution validator for capacitated_facility_location."""

import numpy as np
from numbers import Real


def _real(value, shape=None, *, finite=True, boolean=False):
    """Read numeric data without silently discarding imaginary parts or coercing text."""
    if not isinstance(value, (list, tuple, np.ndarray, Real)):
        raise ValueError("not numeric data")
    raw = np.asarray(value)
    if shape is not None and raw.shape != shape:
        raise ValueError("wrong shape")
    if raw.dtype.kind == "O":
        if any(not isinstance(x, Real) or
               (not boolean and isinstance(x, (bool, np.bool_))) for x in raw.flat):
            raise ValueError("not real numbers")
    elif raw.dtype.kind not in ("biuf" if boolean else "iuf"):
        raise ValueError("not real numbers")
    a = raw.astype(np.float64)
    if finite and not np.all(np.isfinite(a)):
        raise ValueError("nonfinite data")
    return a


def _close(a, b, rtol=1e-6, atol=1e-8):
    a, b = np.asarray(a), np.asarray(b)
    return bool(a.shape == b.shape and np.all(np.isfinite(a)) and
                np.all(np.isfinite(b)) and np.allclose(a, b, rtol=rtol, atol=atol))

from scipy.optimize import milp, LinearConstraint, Bounds
from scipy.sparse import coo_matrix


def is_solution(problem, solution) -> bool:
    try:
        fixed = np.asarray(problem["fixed_costs"], float)
        capacity = np.asarray(problem["capacities"], float)
        demand = np.asarray(problem["demands"], float)
        transport = np.asarray(problem["transportation_costs"], float)
        n, m = len(fixed), len(demand)
        y = _real(solution["facility_status"], (n,), boolean=True)
        x = _real(solution["assignments"], (n, m), boolean=True)
        objective = float(_real(solution["objective_value"], ()))
        yr, xr = np.rint(y), np.rint(x)
        if (not _close(y, yr, rtol=0, atol=1e-6) or
            not _close(x, xr, rtol=0, atol=1e-6) or
            np.any((yr < 0) | (yr > 1)) or np.any((xr < 0) | (xr > 1))):
            return False
        if not np.all(xr.sum(axis=0) == 1) or np.any(xr > yr[:, None]):
            return False
        if np.any(xr @ demand > capacity*yr + 1e-7*np.maximum(1.0, capacity)):
            return False
        actual = float(fixed @ yr + np.sum(transport*xr))
        if abs(actual-objective) > 1e-6*max(1.0, abs(actual)):
            return False
        # Binary MILP, assembled sparsely; no fractional assignment relaxation.
        i, j = np.indices((n, m))
        i, j = i.ravel(), j.ravel()
        a = n+i*m+j
        link = m+n+np.arange(n*m)
        rows = np.concatenate([j, m+i, m+np.arange(n), link, link])
        cols = np.concatenate([a, a, np.arange(n), a, i])
        data = np.concatenate([np.ones(n*m), np.tile(demand, n), -capacity,
                               np.ones(n*m), -np.ones(n*m)])
        matrix = coo_matrix((data, (rows, cols)), shape=(m+n+n*m, n+n*m)).tocsc()
        lower = np.full(m+n+n*m, -np.inf)
        upper = np.zeros(m+n+n*m)
        lower[:m] = upper[:m] = 1
        result = milp(np.r_[fixed, transport.ravel()], integrality=np.ones(n+n*m),
                      bounds=Bounds(0, 1), constraints=LinearConstraint(matrix, lower, upper),
                      options={"mip_rel_gap": 0.0})
        return bool(result.success and np.isfinite(result.fun) and
                    abs(actual-result.fun) <= 1e-7*max(1.0, abs(result.fun)))
    except Exception:
        return False
