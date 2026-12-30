"""Self-contained validator for capacitated_facility_location."""
import numpy as np


def _array(value, shape=None, *, complex_ok=False, strings=False, finite=True, boolean=False):
    """Parse numeric containers without broadcasting or discarding imaginary parts."""
    a = np.asarray(value)
    if shape is not None and a.shape != shape:
        raise ValueError("wrong shape")
    allowed = "iuf" + ("c" if complex_ok else "") + ("b" if boolean else "")
    if a.dtype.kind == "O":
        types = (int, float, np.integer, np.floating)
        if complex_ok:
            types += (complex, np.complexfloating)
        if strings:
            types += (str,)
        for item in a.flat:
            if isinstance(item, (bool, np.bool_)):
                if not boolean:
                    raise ValueError("boolean instead of number")
            elif not isinstance(item, types):
                raise ValueError("non-numeric element")
    elif a.dtype.kind not in allowed and not (strings and a.dtype.kind in "US"):
        raise ValueError("non-numeric array")
    a = np.array(a, dtype=np.complex128 if complex_ok else np.float64, copy=True)
    if finite and not np.all(np.isfinite(a)):
        raise ValueError("non-finite number")
    return a


def _integers(value, shape=None):
    a = _array(value, shape)
    if not np.all((np.abs(a) <= 2**53) & (a == np.floor(a))):
        raise ValueError("non-integral value")
    return a.astype(np.int64)


def _scalar(value):
    return float(_array(value, ()))


def _near(a, b, rtol=1e-6, atol=1e-8):
    return bool(np.shape(a) == np.shape(b) and
                np.allclose(a, b, rtol=rtol, atol=atol, equal_nan=False))

from scipy.optimize import milp, Bounds, LinearConstraint
from scipy.sparse import csr_matrix, diags, eye, hstack, vstack, kron


def _validate(problem, solution):
    if not isinstance(solution, dict):
        return False
    fixed = np.asarray(problem["fixed_costs"], dtype=float)
    capacity = np.asarray(problem["capacities"], dtype=float)
    demand = np.asarray(problem["demands"], dtype=float)
    cost = np.asarray(problem["transportation_costs"], dtype=float)
    n, m = cost.shape
    y = _array(solution["facility_status"], (n,), boolean=True)
    x = _array(solution["assignments"], (n, m), boolean=True)
    claimed = _scalar(solution["objective_value"])
    yr, xr = np.rint(y), np.rint(x)
    if not (np.all((yr == 0) | (yr == 1)) and np.all((xr == 0) | (xr == 1)) and
            _near(y, yr, rtol=0, atol=1e-6) and _near(x, xr, rtol=0, atol=1e-6)):
        return False
    if not (np.all(xr.sum(axis=0) == 1) and np.all(xr <= yr[:, None]) and
            np.all(xr @ demand <= capacity * yr + 1e-7)):
        return False
    actual = fixed @ yr + np.sum(cost * xr)
    tolerance = 1e-6 + 1e-8 * abs(actual)
    if not abs(claimed - actual) <= 1e-6 + 1e-7 * abs(actual):
        return False
    # Vectorized binary MILP with the same objective and all three constraint families.
    customers = hstack([csr_matrix((m, n)), kron(np.ones((1, n)), eye(m))])
    capacities = hstack([-diags(capacity), kron(eye(n), demand[None, :])])
    links = hstack([-kron(eye(n), np.ones((m, 1))), eye(n*m)])
    matrix = vstack([customers, capacities, links]).tocsc()
    lower = np.r_[np.ones(m), np.full(n+n*m, -np.inf)]
    upper = np.r_[np.ones(m), np.zeros(n+n*m)]
    c = np.r_[fixed, cost.ravel()]
    optimum = milp(c, integrality=np.ones(len(c)), bounds=Bounds(0, 1),
                   constraints=LinearConstraint(matrix, lower, upper),
                   options={"mip_rel_gap": 0.0})
    return optimum.success and optimum.status == 0 and abs(actual - optimum.fun) <= tolerance


def is_solution(problem, solution) -> bool:
    """Return False for malformed outputs as well as mathematically wrong answers."""
    try:
        with np.errstate(all="ignore"):
            return bool(_validate(problem, solution))
    except BaseException:
        return False

