"""Validator for the kernel_density_estimation task."""
import numpy as np
from sklearn.neighbors import KernelDensity


def _is_seq(x):
    return isinstance(x, (list, tuple, np.ndarray))


def _numeric_array(x):
    if not isinstance(x, (list, tuple, np.ndarray)):
        return None
    if isinstance(x, np.ndarray) and x.dtype.kind not in ('i', 'u', 'f'):
        return None
    try:
        raw = np.asarray(x)
    except Exception:
        return None
    if raw.dtype.kind not in ('i', 'u', 'f'):
        return None
    try:
        return raw.astype(float, copy=False)
    except Exception:
        return None


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict):
            return False
        X = np.asarray(problem['data_points'], dtype=float)
        Xq = np.asarray(problem['query_points'], dtype=float)
        kernel = problem['kernel']
        bandwidth = float(problem['bandwidth'])
        if X.ndim != 2 or Xq.ndim != 2 or X.shape[1] != Xq.shape[1]:
            return False
        if not np.all(np.isfinite(X)) or not np.all(np.isfinite(Xq)):
            return False
        if not isinstance(solution, dict) or 'log_density' not in solution:
            return False
        raw = solution['log_density']
        if not _is_seq(raw):
            return False
        ans = _numeric_array(raw)
        if ans is None or ans.ndim != 1 or ans.shape[0] != Xq.shape[0]:
            return False
        try:
            kde = KernelDensity(kernel=kernel, bandwidth=bandwidth)
            kde.fit(X)
            ref = kde.score_samples(Xq)
        except Exception:
            return False
        ref = np.asarray(ref, dtype=float)
        if ref.shape != ans.shape:
            return False
        finite_ref = np.isfinite(ref)
        finite_ans = np.isfinite(ans)
        if not np.array_equal(finite_ref, finite_ans):
            return False
        if np.any(finite_ref):
            diff = np.abs(ans[finite_ref] - ref[finite_ref])
            tol = 1e-6 + 1e-4 * np.abs(ref[finite_ref])
            if not np.all(diff <= tol):
                return False
        return True
    except Exception:
        return False
