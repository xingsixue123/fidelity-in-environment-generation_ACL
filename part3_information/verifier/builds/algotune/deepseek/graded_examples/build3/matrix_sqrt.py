import numpy as np


def _as_complex_array(x):
    a = np.asarray(x)
    if a.dtype.kind in "c":
        return a.astype(complex)
    if a.dtype.kind in "ifu":
        return a.astype(complex)
    # Object / string arrays: parse element-wise.
    out = np.empty(a.shape, dtype=complex)
    for idx in np.ndindex(a.shape):
        v = a[idx]
        if isinstance(v, (complex, float, int)):
            out[idx] = complex(v)
        elif isinstance(v, str):
            out[idx] = complex(v)
        else:
            raise ValueError("non-numeric entry")
    return out


def is_solution(problem, solution) -> bool:
    try:
        A = _as_complex_array(problem["matrix"])
        if A.ndim != 2 or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        if not np.all(np.isfinite(A)):
            return False
        if not isinstance(solution, dict) or "sqrtm" not in solution:
            return False
        sm = solution["sqrtm"]
        if not isinstance(sm, dict) or "X" not in sm:
            return False
        X = _as_complex_array(sm["X"])
        if X.shape != (n, n):
            return False
        if not np.all(np.isfinite(X)):
            return False

        scale = max(1.0, float(np.linalg.norm(A, "fro")))
        # Must be a square root of A.
        if np.linalg.norm(X @ X - A, "fro") > 1e-6 * scale:
            return False

        # Principal square root: all eigenvalues have non-negative real part.
        ev = np.linalg.eigvals(X)
        if ev.size == 0:
            return True
        evscale = max(1.0, float(np.max(np.abs(ev))))
        if np.min(ev.real) < -1e-6 * evscale:
            return False
        return True
    except Exception:
        return False
