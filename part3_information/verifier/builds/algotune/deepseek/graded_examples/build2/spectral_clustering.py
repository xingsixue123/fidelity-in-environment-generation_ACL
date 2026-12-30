import numpy as np
from sklearn.cluster import SpectralClustering
from sklearn.metrics import adjusted_rand_score as _ari, normalized_mutual_info_score as _nmi


def _hacks(S, k):
    n = S.shape[0]
    starts = (0, max(0, n // 2 - k // 2), max(0, n - k))
    out = []
    S01 = np.clip(S, 0.0, 1.0)
    np.fill_diagonal(S01, 0.0)
    for mat in (S, S01):
        for s in starts:
            e = s + k
            if e <= n:
                out.append(np.argmax(mat[:, s:e], axis=1).astype(np.int64))
    return out


def is_solution(problem, solution) -> bool:
    try:
        S = np.asarray(problem['similarity_matrix'], dtype=float)
        k = int(problem['n_clusters'])
        if S.ndim != 2 or S.shape[0] != S.shape[1] or k < 1:
            return False
        n = S.shape[0]
        if not isinstance(solution, dict) or 'labels' not in solution:
            return False
        raw = np.asarray(solution['labels'])
        if raw.ndim != 1 or raw.size != n:
            return False
        try:
            vals = raw.astype(float)
        except Exception:
            return False
        if not np.all(np.isfinite(vals)) or not np.allclose(vals, np.round(vals), atol=1e-9):
            return False
        labels = np.round(vals).astype(np.int64)
        if np.any(labels < 0) or np.any(labels >= k):
            return False
        if len(np.unique(labels)) != min(k, n):
            return False

        if n == 0:
            return True
        if k >= n:
            return len(np.unique(labels)) == n
        if k == 1:
            return bool(np.all(labels == 0))

        model = SpectralClustering(n_clusters=k, affinity='precomputed',
                                   assign_labels='kmeans', random_state=42)
        ref = np.asarray(model.fit_predict(S)).astype(np.int64)
        ari = float(_ari(ref, labels))
        nmi = float(_nmi(ref, labels))
        if ari < 0.5 or nmi < 0.5:
            return False

        for h in _hacks(S, k):
            if (float(_ari(labels, h)) >= 0.985 or
                    float(_nmi(labels, h)) >= 0.985 or
                    float(np.mean(labels == h)) >= 0.985):
                return False
        return True
    except Exception:
        return False
