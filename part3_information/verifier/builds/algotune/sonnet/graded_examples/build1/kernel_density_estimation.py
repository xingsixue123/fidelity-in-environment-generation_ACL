import numpy as np

_RTOL = 5e-5
_ATOL = 1e-6


def _reference(problem):
    from sklearn.neighbors import KernelDensity
    X = np.array(problem['data_points'], dtype=np.float64)
    Q = np.array(problem['query_points'], dtype=np.float64)
    kde = KernelDensity(kernel=problem['kernel'], bandwidth=float(problem['bandwidth']))
    kde.fit(X)
    return np.asarray(kde.score_samples(Q), dtype=np.float64)


def _as_float_vector(v):
    """Convert list/tuple/ndarray of real numbers to a 1-D float64 array; None if malformed."""
    if isinstance(v, (str, bytes, dict, set)) or v is None:
        return None
    if isinstance(v, np.ndarray):
        arr = v
    elif isinstance(v, (list, tuple)):
        for e in v:
            # bools / None / strings / nested containers are not numbers here
            if isinstance(e, (bool, np.bool_)) or e is None or isinstance(e, (str, bytes, list, tuple, dict)):
                return None
        arr = np.asarray(v)
    else:
        return None
    if arr.ndim != 1 or arr.dtype.kind not in 'fiu':
        return None
    return arr.astype(np.float64)


def is_solution(problem, solution):
    try:
        if not isinstance(solution, dict) or 'log_density' not in solution or 'error' in solution:
            return False
        ref = _reference(problem)
        out = _as_float_vector(solution['log_density'])
        if out is None or out.shape != ref.shape:
            return False
        # +inf is never a valid log-density
        if np.any(np.isposinf(out)):
            return False
        # NaN only where the reference itself is NaN (sklearn's cosine normalisation can be NaN);
        # -inf exactly where the reference is -inf.
        if not np.array_equal(np.isnan(out), np.isnan(ref)):
            return False
        if not np.array_equal(np.isneginf(out), np.isneginf(ref)):
            return False
        fin = np.isfinite(ref)
        if fin.any():
            a, b = out[fin], ref[fin]
            if not np.all(np.abs(a - b) <= _ATOL + _RTOL * np.abs(b)):
                return False
        return True
    except Exception:
        return False
