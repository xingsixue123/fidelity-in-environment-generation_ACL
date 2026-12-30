"""Validator for the polynomial root-finding task."""
import numpy as np
from scipy.optimize import linear_sum_assignment


def _to_complex_array(values):
    arr = np.asarray(values)
    if arr.dtype.kind in "fc":
        return arr.astype(complex).reshape(-1)
    out = np.empty(arr.size, dtype=complex)
    for i, v in enumerate(arr.reshape(-1)):
        out[i] = complex(v)
    return out


def is_solution(problem, solution) -> bool:
    try:
        coeffs = np.asarray(problem, dtype=float).reshape(-1)
        degree = coeffs.size - 1
        if degree < 0:
            return False
        roots = _to_complex_array(solution)
        if roots.shape != (degree,):
            return False
        if not (np.all(np.isfinite(roots.real)) and np.all(np.isfinite(roots.imag))):
            return False
        if degree == 0:
            return True

        with np.errstate(all="ignore"):
            reference = np.roots(coeffs)
        if reference.size != degree or not np.all(np.isfinite(reference)):
            return False

        # Order-insensitive matching of the returned multiset to the roots.
        diff = np.abs(reference[:, None] - roots[None, :])
        rows, cols = linear_sum_assignment(diff)
        matched = diff[rows, cols]
        scale = np.abs(reference[rows])
        return bool(np.all(matched <= 1e-5 * np.maximum(1.0, scale) + 1e-7))
    except Exception:
        return False
