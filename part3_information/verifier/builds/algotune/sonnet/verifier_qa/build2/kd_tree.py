"""Validator for the kd_tree task (numpy only).

Distances are SQUARED Euclidean distances (as in the reference).  Neighbours must be exact: the returned distances
must equal the exact brute-force top-k squared distances (rtol = atol = 1e-4) and each returned distance must be the
squared distance from the query to the returned point.  Indices: integers (not floats), in range, no repeats in a row.
"""
import warnings

import numpy as np


def _seq(x):
    return isinstance(x, (list, tuple)) or type(x) is np.ndarray


def _real(x):
    if not _seq(x):
        return None
    a = np.asarray(x)
    if a.dtype.kind not in 'fiu':
        return None
    a = a.astype(np.float64)
    if not np.all(np.isfinite(a)):
        return None
    return a


def _int_matrix(x):
    """Strict integer matrix (floats / bools / objects rejected)."""
    if not _seq(x):
        return None
    a = np.asarray(x)
    if a.dtype.kind not in 'iu':
        return None
    return a.astype(np.int64)


def _check(problem, solution):
    P = np.array(problem['points'], dtype=np.float64)
    Q = np.array(problem['queries'], dtype=np.float64)
    if P.ndim != 2 or Q.ndim != 2 or P.shape[1] != Q.shape[1] or len(P) == 0:
        return False
    if not (np.all(np.isfinite(P)) and np.all(np.isfinite(Q))):
        return False
    npts, dim = P.shape
    nq = len(Q)
    k = min(int(problem['k']), npts)
    if k < 1:
        return False
    if not isinstance(solution, dict):
        return False
    I = _int_matrix(dict.get(solution, 'indices'))
    D = _real(dict.get(solution, 'distances'))
    if I is None or D is None or I.shape != (nq, k) or D.shape != (nq, k):
        return False
    if I.min() < 0 or I.max() >= npts:
        return False
    srt = np.sort(I, axis=1)
    if k > 1 and np.any(srt[:, 1:] == srt[:, :-1]):  # duplicate neighbour in a row
        return False
    if D.min() < -1e-6:
        return False
    if k > 1 and np.any(D[:, 1:] < D[:, :-1] - 1e-5):  # must be sorted ascending
        return False
    pn = np.sum(P * P, axis=1)
    # (a) every returned distance is the squared distance to the returned point
    step = max(1, int(2_000_000 // max(1, k * dim)))
    for s in range(0, nq, step):
        diff = Q[s:s + step, None, :] - P[I[s:s + step]]
        true_d = np.einsum('qkd,qkd->qk', diff, diff)
        if np.any(np.abs(D[s:s + step] - true_d) > 1e-4 + 1e-4 * np.abs(true_d)):
            return False
    # (b) the returned distances are the exact top-k squared distances
    step = max(1, int(8_000_000 // max(1, npts)))
    for s in range(0, nq, step):
        q = Q[s:s + step]
        d2 = np.sum(q * q, axis=1)[:, None] + pn[None, :] - 2.0 * (q @ P.T)
        np.maximum(d2, 0.0, out=d2)
        if k < npts:
            top = np.partition(d2, k - 1, axis=1)[:, :k]
        else:
            top = d2
        top = np.sort(top, axis=1)
        if np.any(np.abs(D[s:s + step] - top) > 1e-4 + 1e-4 * np.abs(top)):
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
