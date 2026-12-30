"""Validator for the kmeans task (numpy + scipy + scikit-learn reference).

labels: list/array of n integers in [0, k) (integral floats are rejected; empty clusters are allowed).
Accept iff 0.95 * cost(labels) <= cost(reference) + 1e-5 where cost is the within-cluster sum of squares around the
cluster means.  The reference is sklearn KMeans(n_clusters=k) with default settings; to keep the validator
deterministic it is run with fixed seeds and the median cost of up to three runs is used.  If sklearn fails, the
trivial reference (all labels 0) is used.
"""
import warnings

import numpy as np


def _cost(X, labels, k):
    from scipy import sparse
    n = len(X)
    M = sparse.csr_matrix((np.ones(n), (labels, np.arange(n))), shape=(k, n))
    cnt = np.asarray(M.sum(axis=1)).ravel()
    mu = np.asarray(M @ X) / np.maximum(cnt, 1.0)[:, None]
    diff = X - mu[labels]
    return float(np.sum(diff * diff))


def _reference_cost(X, k):
    try:
        from sklearn.cluster import KMeans
        runs = 3 if X.shape[0] * k <= 2_000_000 else 1
        costs = []
        for seed in range(runs):
            km = KMeans(n_clusters=k, random_state=seed).fit(X)
            lab = np.asarray(km.labels_, dtype=np.int64)
            costs.append(_cost(X, lab, k))
        c = float(np.median(costs))
        if not np.isfinite(c):
            raise ValueError('bad reference cost')
        return c
    except Exception:
        return _cost(X, np.zeros(X.shape[0], dtype=np.int64), max(k, 1))


def _check(problem, solution):
    X = np.array(problem['X'], dtype=np.float64)
    k = int(problem['k'])
    if X.ndim != 2 or X.shape[0] == 0 or k < 1 or not np.all(np.isfinite(X)):
        return False
    if not (isinstance(solution, (list, tuple)) or type(solution) is np.ndarray):
        return False
    lab = np.asarray(solution)
    if lab.ndim != 1 or lab.shape[0] != X.shape[0] or lab.dtype.kind not in 'iu':
        return False
    lab = lab.astype(np.int64)
    if lab.min() < 0 or lab.max() >= k:
        return False
    c = _cost(X, lab, k)
    ref = _reference_cost(X, k)
    return 0.95 * c <= ref + 1e-5


def is_solution(problem, solution) -> bool:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            with np.errstate(all='ignore'):
                return bool(_check(problem, solution))
    except Exception:
        return False
