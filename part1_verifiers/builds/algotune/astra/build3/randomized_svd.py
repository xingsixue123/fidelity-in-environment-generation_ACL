"""Self-contained validator for randomized_svd."""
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

from sklearn.utils.extmath import randomized_svd


def _validate(problem, solution):
    if not isinstance(solution, dict):
        return False
    a = np.asarray(problem["matrix"], dtype=float)
    n, m = a.shape
    k = int(problem["n_components"])
    u = _array(solution["U"], (n, k))
    s = _array(solution["S"], (k,))
    v = _array(solution["V"], (m, k))
    # The description does not require any ordering of the components.
    order = np.argsort(s)[::-1]
    s, u, v = s[order], u[:, order], v[:, order]
    if not (np.all(s >= 0) and
            _near(u.T @ u, np.eye(k), rtol=0, atol=1e-6) and
            _near(v.T @ v, np.eye(k), rtol=0, atol=1e-6)):
        return False
    core = u.T @ a @ v
    if not _near(core, np.diag(s), rtol=1e-5, atol=1e-6 * max(1.0, np.max(s, initial=0))):
        return False
    iterations = 10 if problem.get("matrix_type") == "ill_conditioned" else 5
    ru, rs, rvt = randomized_svd(a, n_components=k, n_iter=iterations, random_state=42)
    if not np.all(s >= 0.99 * rs - 1e-8):
        return False
    error = np.linalg.norm(a - (u * s) @ v.T, ord="fro")
    baseline = np.linalg.norm(a - (ru * rs) @ rvt, ord="fro")
    return error <= 1.01 * baseline + 1e-7 * max(1.0, np.linalg.norm(a, ord="fro"))


def is_solution(problem, solution) -> bool:
    """Return False for malformed outputs as well as mathematically wrong answers."""
    try:
        with np.errstate(all="ignore"):
            return bool(_validate(problem, solution))
    except BaseException:
        return False

