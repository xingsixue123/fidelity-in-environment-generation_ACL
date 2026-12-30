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

from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import maximum_bipartite_matching


def is_solution(problem, solution) -> bool:
    try:
        raw = np.asarray(solution)
        if raw.dtype.kind not in "biufc":
            if raw.dtype.kind != "O" or not all(isinstance(z, (int, float, complex, np.number)) for z in raw.flat):
                return False
        roots = np.asarray(raw, dtype=complex)
        expected = np.roots(problem).astype(complex)
        if roots.shape != expected.shape or not np.all(np.isfinite(roots)):
            return False
        for a, b in zip(roots[:-1], roots[1:]):
            tol = 1e-8 + 1e-6 * max(abs(a), abs(b))
            if a.real < b.real - tol or (a.real == b.real and a.imag < b.imag - tol):
                return False
        if not len(roots):
            return True
        tolerance = 1e-8 + 1e-6 * np.abs(expected)
        allowed = np.abs(roots[:, None] - expected[None, :]) <= tolerance[None, :]
        # A perfect matching enforces every root's multiplicity.
        match = maximum_bipartite_matching(csr_matrix(allowed), perm_type="column")
        return bool(np.all(match >= 0))
    except Exception:
        return False
