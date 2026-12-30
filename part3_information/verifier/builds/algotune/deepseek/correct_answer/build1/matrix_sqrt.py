import numpy as np
import scipy.linalg


def _to_complex(value):
    if isinstance(value, complex):
        return value
    if isinstance(value, str):
        return complex(value.strip())
    if isinstance(value, dict):
        return complex(value.get("real", 0.0), value.get("imag", 0.0))
    if hasattr(value, "item"):
        value = value.item()
    return complex(value)


def _complex_matrix(value):
    arr = np.asarray(value)
    if arr.dtype.kind in "fcbiu":
        return arr.astype(complex)
    out = np.empty(arr.shape, dtype=complex)
    flat_in = arr.reshape(-1)
    flat_out = out.reshape(-1)
    for i in range(flat_in.size):
        flat_out[i] = _to_complex(flat_in[i])
    return out


def is_solution(problem, solution) -> bool:
    try:
        a = np.asarray(problem["matrix"])
        if a.dtype.kind not in "fcbiu":
            a = _complex_matrix(a)
        else:
            a = a.astype(complex)
        if a.ndim != 2 or a.shape[0] != a.shape[1] or a.shape[0] == 0:
            return False
        if not (np.all(np.isfinite(a.real)) and np.all(np.isfinite(a.imag))):
            return False
        if not isinstance(solution, dict) or "sqrtm" not in solution:
            return False
        sqrtm = solution["sqrtm"]
        if not isinstance(sqrtm, dict) or "X" not in sqrtm:
            return False
        x = _complex_matrix(sqrtm["X"])
        if x.shape != a.shape:
            return False
        if not (np.all(np.isfinite(x.real)) and np.all(np.isfinite(x.imag))):
            return False
        scale = max(1.0, float(np.linalg.norm(a, "fro")))
        if np.linalg.norm(x @ x - a, "fro") > 1e-6 * scale:
            return False
        try:
            reference = scipy.linalg.sqrtm(a)
            reference = np.asarray(reference, dtype=complex)
            ref_scale = max(1.0, float(np.linalg.norm(reference, "fro")))
            return np.linalg.norm(x - reference, "fro") <= 1e-5 * ref_scale
        except Exception:
            eigenvalues = np.linalg.eigvals(x)
            return bool(np.all(eigenvalues.real >= -1e-6 * scale))
    except Exception:
        return False
