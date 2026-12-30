import warnings
import numpy as np
from sklearn.cluster import KMeans


def _parse_int_1d(obj, expected_len: int):
    if isinstance(obj, (dict, str, bytes, set)):
        return None
    if isinstance(obj, np.ndarray):
        if obj.ndim != 1 or obj.shape[0] != expected_len:
            return None
        if obj.dtype == np.bool_ or not np.issubdtype(obj.dtype, np.integer):
            return None
        return obj.astype(np.int64)
    if isinstance(obj, (list, tuple)):
        if len(obj) != expected_len:
            return None
        vals = []
        for item in obj:
            if isinstance(item, (bool, np.bool_)) or not isinstance(item, (int, np.integer)):
                return None
            vals.append(int(item))
        return np.array(vals, dtype=np.int64)
    return None


def _compute_wcss_and_voronoi(X: np.ndarray, labels: np.ndarray):
    uniq = np.unique(labels)
    k_used = len(uniq)
    d = X.shape[1]
    centers = np.empty((k_used, d), dtype=np.float64)
    wcss = 0.0
    for idx, c in enumerate(uniq):
        pts = X[labels == c]
        mean = np.mean(pts, axis=0)
        centers[idx] = mean
        diff = pts - mean
        wcss += float(np.sum(diff * diff))

    # Compute 1-step Voronoi reassignment cost in chunks to avoid huge temporary arrays
    n = X.shape[0]
    reassigned = 0.0
    c_sq = np.sum(centers * centers, axis=1)  # (k_used,)
    chunk_size = max(1, min(n, 2_000_000 // max(1, k_used)))
    for start in range(0, n, chunk_size):
        end = min(n, start + chunk_size)
        Xb = X[start:end]
        x_sq = np.sum(Xb * Xb, axis=1, keepdims=True)
        d2 = np.maximum(0.0, x_sq + c_sq[None, :] - 2.0 * (Xb @ centers.T))
        # Refine minimum using exact subtraction for numerical safety
        best = np.argmin(d2, axis=1)
        diff = Xb - centers[best]
        reassigned += float(np.sum(diff * diff))
    return wcss, reassigned


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict):
            return False
        if "X" not in problem or "k" not in problem:
            return False

        X = np.asarray(problem["X"], dtype=np.float64)
        if X.ndim != 2 or not np.all(np.isfinite(X)):
            return False
        n = X.shape[0]

        k_raw = problem["k"]
        if isinstance(k_raw, (bool, np.bool_)) or not isinstance(k_raw, (int, np.integer)):
            return False
        k = int(k_raw)
        if k < 1:
            return False

        labels = _parse_int_1d(solution, n)
        if labels is None:
            return False
        if n == 0:
            return True

        if int(np.min(labels)) < 0 or int(np.max(labels)) >= k:
            return False

        # Distinct non-empty clusters must match k (or between n_unique_pts and min(k, n) if duplicates exist)
        n_unique_pts = int(np.unique(X, axis=0).shape[0])
        expected_k = min(k, n_unique_pts)
        n_used = int(np.unique(labels).shape[0])
        if n_unique_pts >= k:
            if n_used != k:
                return False
        else:
            if not (n_unique_pts <= n_used <= min(k, n)):
                return False

        cost_sol, reassigned_cost = _compute_wcss_and_voronoi(X, labels)

        # Voronoi local-optimality consistency check: 1 reassignment step cannot drop WCSS by > 0.5%
        if cost_sol > 1e-12:
            drop = (cost_sol - reassigned_cost) / cost_sol
            if drop > 0.005:
                return False

        # Deterministic reference k-means baseline
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            ref_km = KMeans(n_clusters=expected_k, n_init=3, random_state=42).fit(X)
        c_ref = float(ref_km.inertia_)

        if cost_sol > 1.20 * c_ref + 1e-6:
            return False

        return True
    except Exception:
        return False
