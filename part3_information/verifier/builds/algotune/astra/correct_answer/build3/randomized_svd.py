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

from sklearn.utils.extmath import randomized_svd


def is_solution(problem, solution) -> bool:
    try:
        a = _array(problem["matrix"])
        n, m = a.shape
        k = int(problem["n_components"])
        u = _array(solution["U"], (n, k))
        s = _array(solution["S"], (k,))
        v = _array(solution["V"], (m, k))
        if np.any(s < 0) or not (_close(u.T @ u, np.eye(k)) and _close(v.T @ v, np.eye(k))):
            return False
        ur, sr, vtr = randomized_svd(a, n_components=k,
            n_iter=10 if problem.get("matrix_type") == "ill_conditioned" else 5, random_state=42)
        scale = np.linalg.norm(a)
        error = np.linalg.norm(a - (u * s) @ v.T)
        reference_error = np.linalg.norm(a - (ur * sr) @ vtr)
        if not np.isfinite(error) or error > 1.01 * reference_error + 1e-7 * scale + 1e-10:
            return False
        # A low reconstruction error alone can conceal bogus smaller components.
        order = np.argsort(s)[::-1]
        u, s, v = u[:, order], s[order], v[:, order]
        left = np.linalg.norm(a @ v - u * s, axis=0)
        right = np.linalg.norm(a.T @ u - v * s, axis=0)
        lr = np.linalg.norm(a @ vtr.T - ur * sr, axis=0)
        rr = np.linalg.norm(a.T @ ur - vtr.T * sr, axis=0)
        budget = 1.1 * max(float(np.max(lr, initial=0)), float(np.max(rr, initial=0))) + 1e-6 * scale + 1e-10
        return bool(np.all(left <= budget) and np.all(right <= budget)
                    and np.all(np.abs(s - sr) <= budget + 1e-5 * sr))
    except Exception:
        return False
