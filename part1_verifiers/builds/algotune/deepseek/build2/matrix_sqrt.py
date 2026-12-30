import warnings

import numpy as np
import scipy.linalg


def _complex_array(value):
    arr = np.asarray(value)
    if arr.dtype.kind in "fc":
        out = arr.astype(complex)
    elif arr.dtype.kind in "iub":
        out = arr.astype(complex)
    else:
        flat = [complex(item) for item in arr.reshape(-1)]
        out = np.asarray(flat, dtype=complex).reshape(arr.shape)
    return out


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        A = _complex_array(problem["matrix"])
        if A.ndim != 2 or A.shape[0] != A.shape[1] or not np.all(np.isfinite(A)):
            return False
        sqrtm = solution.get("sqrtm")
        if not isinstance(sqrtm, dict):
            return False
        X = _complex_array(sqrtm.get("X"))
        if X.shape != A.shape or not np.all(np.isfinite(X)):
            return False

        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            reference = np.asarray(scipy.linalg.sqrtm(A), dtype=complex)
        if reference.shape != A.shape:
            return False
        scale = max(1.0, float(np.linalg.norm(A, ord=np.inf)),
                    float(np.linalg.norm(reference, ord=np.inf)))
        return bool(np.allclose(X, reference, rtol=1e-6, atol=1e-7 * scale))
    except Exception:
        return False
