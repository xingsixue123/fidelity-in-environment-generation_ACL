"""Validator for the kernel_density_estimation task (numpy + scikit-learn reference).

The reference is sklearn's exact KernelDensity(kernel, bandwidth).score_samples.  The answer must be non-finite
exactly where the reference is non-finite (-inf = zero density) and finite elsewhere; finite entries must satisfy
|answer - reference| <= 1e-6 + 1e-4 * |reference|.  If the reference cannot be computed the answer is rejected.
"""
import warnings

import numpy as np


def _seq(x):
    return isinstance(x, (list, tuple)) or type(x) is np.ndarray


def _real_nf(x):
    """Real numeric 1-D array, non-finite values allowed (None for anything else)."""
    if not _seq(x):
        return None
    a = np.asarray(x)
    if a.dtype.kind not in 'fiu':
        return None
    return a.astype(np.float64)


def _reference(problem):
    from sklearn.neighbors import KernelDensity
    X = np.array(problem['data_points'], dtype=np.float64)
    Xq = np.array(problem['query_points'], dtype=np.float64)
    kernel = problem['kernel']
    bw = float(problem['bandwidth'])
    if X.ndim != 2 or Xq.ndim != 2 or X.shape[0] == 0 or X.shape[1] != Xq.shape[1] or not bw > 0:
        return None
    if Xq.shape[0] == 0:
        return np.zeros(0)
    kde = KernelDensity(kernel=kernel, bandwidth=bw)
    kde.fit(X)
    return np.asarray(kde.score_samples(Xq), dtype=np.float64)


def _check(problem, solution):
    if not isinstance(solution, dict):
        return False
    ans = _real_nf(dict.get(solution, 'log_density'))
    if ans is None or ans.ndim != 1:
        return False
    try:
        ref = _reference(problem)
    except Exception:
        ref = None
    if ref is None:
        return False  # reference failed -> reject
    if ans.shape != ref.shape:
        return False
    fin_ref = np.isfinite(ref)
    fin_ans = np.isfinite(ans)
    if np.any(fin_ref != fin_ans):
        return False
    r = ref[fin_ref]
    a = ans[fin_ref]
    if np.any(np.abs(a - r) > 1e-6 + 1e-4 * np.abs(r)):
        return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            with np.errstate(all='ignore'):
                return bool(_check(problem, solution))
    except Exception:
        return False
