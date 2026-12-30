"""Self-contained validator for lasso."""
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

def _validate(problem, solution):
    x = np.asarray(problem["X"], dtype=float)
    y = np.asarray(problem["y"], dtype=float)
    n, d = x.shape
    w = _array(solution, (d,))
    alpha = 0.1
    residual = y - x @ w
    gradient = -(x.T @ residual) / n
    # KKT conditions plus a primal/dual gap certify any optimizer, including nonunique ones.
    active = np.abs(w) > 1e-9
    violation = np.maximum(np.abs(gradient) - alpha, 0)
    violation[active] = np.abs(gradient[active] + alpha * np.sign(w[active]))
    primal = residual @ residual / (2 * n) + alpha * np.abs(w).sum()
    scale = max(1.0, float(y @ y / n))
    if not np.max(violation, initial=0) <= 5e-4 * max(1.0, np.max(np.abs(x.T @ y / n), initial=0)):
        return False
    dual_residual = residual * min(1.0, alpha / max(alpha, np.max(np.abs(gradient), initial=0)))
    dual = (y @ dual_residual - dual_residual @ dual_residual / 2) / n
    return np.isfinite(primal) and -1e-10 * scale <= primal - dual <= 1e-4 * scale


def is_solution(problem, solution) -> bool:
    """Return False for malformed outputs as well as mathematically wrong answers."""
    try:
        with np.errstate(all="ignore"):
            return bool(_validate(problem, solution))
    except BaseException:
        return False

