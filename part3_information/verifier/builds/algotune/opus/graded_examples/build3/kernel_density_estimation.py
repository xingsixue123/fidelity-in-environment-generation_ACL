"""Validator for kernel_density_estimation.

The answer is compared with the reference (sklearn.neighbors.KernelDensity, exactly as in the task's solve()).
Accepted iff "log_density" has one value per query point, -inf exactly where the reference has -inf (except for
queries lying on a compact kernel's support boundary, where either is accepted), no NaN/+inf, and every finite
value satisfies |x - ref| <= 5e-5 * |ref| + 1e-6. NaN is required exactly where the reference output is NaN.
"""
from numbers import Real

import numpy as np

_RTOL = 5e-5
_ATOL = 1e-6
_KERNELS = ["gaussian", "tophat", "epanechnikov", "exponential", "linear", "cosine"]
_COMPACT = {"tophat", "epanechnikov", "linear", "cosine"}


def _reference(problem):
    from sklearn.neighbors import KernelDensity
    X = np.array(problem["data_points"])
    X_q = np.array(problem["query_points"])
    kernel = problem["kernel"]
    bandwidth = problem["bandwidth"]
    if X.ndim != 2 or X_q.ndim != 2:
        return None
    if X.shape[0] == 0:
        return None
    if X_q.shape[0] == 0:
        return np.zeros(0)
    if X.shape[1] != X_q.shape[1]:
        return None
    if not isinstance(bandwidth, Real) or bandwidth <= 0:
        return None
    if kernel not in _KERNELS:
        return None
    kde = KernelDensity(kernel=kernel, bandwidth=float(bandwidth))
    kde.fit(X)
    return np.asarray(kde.score_samples(X_q), dtype=np.float64)


def _boundary_queries(problem, rows):
    """Queries (among rows) having a data point at distance ~= bandwidth (support boundary)."""
    X = np.asarray(problem["data_points"], dtype=np.float64)
    Q = np.asarray(problem["query_points"], dtype=np.float64)[rows]
    h = float(problem["bandwidth"])
    out = []
    for r, q in zip(rows, Q):
        d = np.sqrt(np.sum((X - q) ** 2, axis=1))
        if np.any(np.abs(d - h) <= 1e-7 * h):
            out.append(r)
    return set(out)


def _check(problem, solution):
    ref = _reference(problem)
    if ref is None:
        # the reference itself reports an error for this input: only an error report is a matching answer
        return isinstance(solution, dict) and "error" in solution and "log_density" not in solution
    if not isinstance(solution, dict) or "log_density" not in solution:
        return False
    ld = solution["log_density"]
    if isinstance(ld, (str, bytes, dict)) or ld is None:
        return False
    a = np.asarray(ld)
    if a.dtype == object or a.dtype.kind not in "iuf":
        return False
    a = a.astype(np.float64)
    if a.shape != ref.shape:
        return False
    if np.any(a == np.inf):
        return False
    # sklearn returns NaN for some kernels/dimensions (e.g. cosine in high dimension); the reference output is the
    # ground truth here, so NaN is required exactly where the reference has NaN and forbidden elsewhere.
    nan_r = np.isnan(ref)
    if not np.array_equal(np.isnan(a), nan_r):
        return False
    if nan_r.any():
        keep = ~nan_r
        a, ref = a[keep], ref[keep]
        if not keep.any():
            return True
        rows_map = np.nonzero(keep)[0]
    else:
        rows_map = None

    ninf_a = np.isneginf(a)
    ninf_r = np.isneginf(ref)
    bad = ninf_a != ninf_r
    both = ~(ninf_a | ninf_r)
    diff = np.zeros_like(ref)
    diff[both] = np.abs(a[both] - ref[both])
    bad[both] = diff[both] > _RTOL * np.abs(ref[both]) + _ATOL
    rows = np.nonzero(bad)[0]
    if rows_map is not None:
        rows = rows_map[rows]
    if rows.size == 0:
        return True
    # disagreements are tolerated only for queries on the support boundary of a compact kernel
    if problem.get("kernel") not in _COMPACT or rows.size > 50:
        return False
    return len(_boundary_queries(problem, rows)) == rows.size


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
