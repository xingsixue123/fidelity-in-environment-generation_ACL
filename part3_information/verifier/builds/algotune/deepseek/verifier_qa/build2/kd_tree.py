"""Validator for the kd-tree nearest-neighbour task."""
import numpy as np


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
        points = np.asarray(problem['points'], dtype=float)
        queries = np.asarray(problem['queries'], dtype=float)
        k = int(problem['k'])
        if points.ndim != 2 or queries.ndim != 2 or points.shape[1] != queries.shape[1]:
            return False
        if not np.all(np.isfinite(points)) or not np.all(np.isfinite(queries)):
            return False
        n_points = points.shape[0]
        n_queries = queries.shape[0]
        if k < 0:
            return False
        if not isinstance(solution, dict):
            return False
        if 'indices' not in solution or 'distances' not in solution:
            return False
        raw_idx = solution['indices']
        raw_dist = solution['distances']
        if not _is_seq(raw_idx) or not _is_seq(raw_dist):
            return False
        if len(raw_idx) != n_queries or len(raw_dist) != n_queries:
            return False

        all_idx = []
        all_dist = []
        for row in raw_idx:
            if not _is_seq(row):
                return False
            row_list = list(row)
            if len(row_list) != k:
                return False
            converted = []
            for v in row_list:
                if isinstance(v, (bool, np.bool_)):
                    return False
                # kd_tree indices must be genuine integers, not integral floats.
                if not isinstance(v, (int, np.integer)):
                    return False
                iv = int(v)
                if iv < 0 or iv >= n_points:
                    return False
                converted.append(iv)
            if len(set(converted)) != k:
                return False
            all_idx.append(converted)
        for row in raw_dist:
            if not _is_seq(row):
                return False
            d = _numeric_array(row)
            if d is None or d.ndim != 1 or d.shape[0] != k:
                return False
            if not np.all(np.isfinite(d)):
                return False
            all_dist.append(d)

        for qi in range(n_queries):
            q = queries[qi]
            ds = np.sum((points - q) ** 2, axis=1)
            exact = np.sort(ds)[:k]
            d = all_dist[qi]
            idx = all_idx[qi]
            for j in range(k):
                if d[j] < 0.0:
                    return False
                if j > 0 and d[j] < d[j - 1] - 1e-5:
                    return False
                if not (abs(d[j] - exact[j]) <= 1e-4 + 1e-4 * abs(exact[j])):
                    return False
                actual = ds[idx[j]]
                if not (abs(d[j] - actual) <= 1e-4 + 1e-4 * abs(actual)):
                    return False
        return True
    except Exception:
        return False
