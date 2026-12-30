"""Validator for the principal matrix square root task."""
import numpy as np


def _to_complex_array(values):
    arr = np.asarray(values)
    if arr.dtype.kind in "fc":
        return arr.astype(complex)
    out = np.empty(arr.shape, dtype=complex)
    for idx in np.ndindex(arr.shape):
        v = arr[idx]
        if isinstance(v, (str, bytes)):
            out[idx] = complex(v)
        else:
            out[idx] = complex(v)
    return out


def is_solution(problem, solution) -> bool:
    try:
        A = _to_complex_array(problem["matrix"])
        if A.ndim != 2 or A.shape[0] != A.shape[1]:
            return False
        X = _to_complex_array(solution["sqrtm"]["X"])
        if X.shape != A.shape:
            return False
        if not (np.all(np.isfinite(X.real)) and np.all(np.isfinite(X.imag))):
            return False

        scale = max(1.0, float(np.linalg.norm(A)))

        # Principal square root: X @ X = A.
        if np.linalg.norm(X @ X - A) > 1e-6 * scale:
            return False

        # Principal branch: the spectrum of X lies in the closed right half-plane.
        eigvals = np.linalg.eigvals(X)
        xscale = max(1.0, float(np.linalg.norm(X)))
        if np.min(eigvals.real) < -1e-6 * xscale:
            return False

        # A true square root must also commute with A (implied by X*X=A, but
        # provide a cheap safety net against numerical oddities).
        if np.linalg.norm(X @ A - A @ X) > 1e-5 * max(scale * xscale, 1.0):
            return False
        return True
    except Exception:
        return False
