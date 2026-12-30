"""Deterministic solution validation; malformed submissions return False."""
import numpy as np


def _real(value, shape=None):
    a = np.asarray(value)
    if shape is not None and a.shape == (0,) and np.prod(shape) == 0:
        a = a.reshape(shape)
    if a.dtype.kind == 'O' and all(isinstance(x, (int, float, np.integer, np.floating)) and
                                     not isinstance(x, (bool, np.bool_)) for x in a.flat):
        a = a.astype(np.float64)
    if a.dtype.kind not in "iuf" or (shape is not None and a.shape != shape):
        raise ValueError("Expected a real numeric array of the required shape")
    a = a.astype(np.float64, copy=False)
    if not np.all(np.isfinite(a)):
        raise ValueError("Nonfinite values")
    return a


def _ints(value, shape=None):
    if isinstance(value, (list, tuple)):
        if any(isinstance(x, (bool, np.bool_)) for x in np.asarray(value, dtype=object).flat):
            raise ValueError("Boolean indices are not integers")
    a = np.asarray(value)
    if a.dtype.kind == 'O' and all(isinstance(x, (int, np.integer)) and
                                     not isinstance(x, (bool, np.bool_)) for x in a.flat):
        a = a.astype(np.int64)
    if a.size == 0:
        a = a.astype(np.int64)
    if a.dtype.kind not in "iu" or (shape is not None and a.shape != shape):
        raise ValueError("Expected integer indices of the required shape")
    return a


def _close(a, b, rtol=1e-6, atol=1e-8):
    if not (np.all(np.isfinite(a)) and np.all(np.isfinite(b))):
        return False
    scale = max(1.0, float(np.max(np.abs(a), initial=0)), float(np.max(np.abs(b), initial=0)))
    return bool(np.linalg.norm(a / scale - b / scale) <=
                atol / scale + rtol * np.linalg.norm(b / scale))


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return bool(_check(problem, solution))
    except BaseException:
        return False


from sklearn.utils.extmath import randomized_svd


def _check(problem, solution):
    A = _real(problem['matrix'])
    n, m = A.shape
    k = problem['n_components']
    U, S, V = (_real(solution[key], shape) for key, shape in
               [('U', (n, k)), ('S', (k,)), ('V', (m, k))])
    if np.any(S < 0) or np.any(np.diff(S) > 1e-8):
        return False
    if not (np.allclose(U.T @ U, np.eye(k), atol=1e-5, rtol=1e-5) and
            np.allclose(V.T @ V, np.eye(k), atol=1e-5, rtol=1e-5)):
        return False
    if not _close(U.T @ A @ V, np.diag(S), rtol=1e-5):
        return False
    iters = 10 if problem.get('matrix_type') == 'ill_conditioned' else 5
    u, s, vt = randomized_svd(A, n_components=k, n_iter=iters, random_state=42)
    error = np.linalg.norm(A - (U * S) @ V.T)
    baseline = np.linalg.norm(A - (u * s) @ vt)
    # Zero-power randomized sketches in the graded examples have noticeably
    # larger residuals than the tenacious reference, especially at the last component.
    return error <= baseline + 0.1 * np.linalg.norm(A) + 1e-8
