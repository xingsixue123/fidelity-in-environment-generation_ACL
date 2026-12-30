"""Standalone solution validator for randomized_svd."""
import numpy as np
from numbers import Number


def _array(value, shape=None, *, complex_ok=False, finite=True, boolean=False, strings=False):
    a = np.asarray(value)
    if a.dtype.kind == "O" and any(isinstance(x, (list, tuple, np.ndarray)) for x in a.flat):
        a = np.asarray(a.tolist())
    if shape is not None and a.shape != shape:
        if a.shape == (0,) and 0 in shape:
            a = a.reshape(shape)
        else:
            raise ValueError("Wrong shape")
    kinds = "iuf" + ("b" if boolean else "") + ("c" if complex_ok else "")
    if a.dtype.kind == "O":
        if not all((strings and isinstance(x, (str, np.str_))) or
                   (isinstance(x, Number) and (boolean or not isinstance(x, (bool, np.bool_)))
                    and (complex_ok or not isinstance(x, (complex, np.complexfloating)))) for x in a.flat):
            raise ValueError("Non-numeric entry")
    elif a.dtype.kind not in kinds and not (strings and a.dtype.kind in "US"):
        raise ValueError("Non-numeric array")
    a = a.astype(np.complex128 if complex_ok else np.float64)
    if finite and not np.all(np.isfinite(a)):
        raise ValueError("Non-finite entry")
    return a


def _indices(value, shape, upper):
    a = _array(value, shape)
    if np.any(a != np.floor(a)) or np.any(a < 0) or np.any(a >= upper):
        raise ValueError("Invalid index")
    return a.astype(np.int64)


def _close(a, b, rtol=1e-6, atol=1e-8):
    return a.shape == b.shape and bool(np.allclose(a, b, rtol=rtol, atol=atol, equal_nan=False))


def is_solution(problem, solution) -> bool:
    """Validate a candidate without propagating malformed-output exceptions."""
    try:
        with np.errstate(all="ignore"):
            return bool(_validate(problem, solution))
    except BaseException:
        return False


from sklearn.utils.extmath import randomized_svd


def _validate(problem, solution):
    A = _array(problem['matrix'])
    m, n = A.shape
    k = int(problem['n_components'])
    U = _array(solution['U'], (m, k))
    s = _array(solution['S'], (k,))
    V = _array(solution['V'], (n, k))
    if np.any(s < 0) or np.any(s[1:] > s[:-1] + 1e-8):
        return False
    if not _close(U.T @ U, np.eye(k), atol=3e-6) or not _close(V.T @ V, np.eye(k), atol=3e-6):
        return False
    iters = 10 if problem.get('matrix_type') == 'ill_conditioned' else 5
    Ur, sr, Vr = randomized_svd(A, n_components=k, n_iter=iters, random_state=42)
    err = np.linalg.norm(A - (U * s) @ V.T)
    referr = np.linalg.norm(A - (Ur * sr) @ Vr)
    # The accepted zero-iteration example has 8–11% reconstruction error.
    scale = max(1., np.linalg.norm(A))
    if err > max(1.01*referr, 0.15*scale) + 1e-7*scale:
        return False
    if np.dot(s, s) < 0.95*np.dot(sr, sr) - 1e-10*scale**2:
        return False
    core = U.T @ A @ V
    if not _close(core, np.diag(s), rtol=1e-4, atol=1e-5 * scale):
        return False
    # Randomized SVD solves one of the projected singular problems accurately.
    left = np.linalg.norm(A @ V - U*s)
    right = np.linalg.norm(A.T @ U - V*s)
    return min(left, right) <= 1e-5*scale
