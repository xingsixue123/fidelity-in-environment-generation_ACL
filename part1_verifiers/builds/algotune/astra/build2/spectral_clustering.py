"""Check a complete partition and normalized-cut quality on the supplied graph."""
import numpy as np
from sklearn.cluster import SpectralClustering



def _numeric(value, complex_ok=False, allow_bool=False):
    """Normalize numeric containers without coercing strings or discarding masks."""
    if np.ma.isMaskedArray(value) and np.any(np.ma.getmaskarray(value)):
        raise ValueError('Masked values are not complete output')
    a = np.asarray(value)
    if a.dtype.kind == 'O':
        types = (int, float, np.integer, np.floating)
        if complex_ok:
            types += (complex, np.complexfloating)
        if allow_bool:
            types += (bool, np.bool_)
        if not all(isinstance(v, types) and (allow_bool or not isinstance(v, (bool, np.bool_))) for v in a.flat):
            raise ValueError('Expected numeric entries')
        with np.errstate(over='raise', invalid='raise'):
            a = a.astype(complex if complex_ok else float)
    return a

def _cut(affinity, labels, k):
    degree = affinity.sum(axis=1)
    total = 0.0
    for cluster in range(k):
        members = labels == cluster
        volume = degree[members].sum()
        boundary = affinity[np.ix_(members, ~members)].sum()
        if volume > 0:
            total += boundary / volume
    return total


def is_solution(problem, solution) -> bool:
    try:
        affinity = np.asarray(problem['similarity_matrix'], dtype=float)
        n = len(affinity)
        k = min(problem['n_clusters'], n)
        labels = _numeric(solution['labels'])
        if labels.shape != (n,) or labels.dtype.kind not in 'iuf' or not np.isfinite(labels).all():
            return False
        if np.any(labels != np.floor(labels)):
            return False
        # Cluster identifiers are names: any k distinct integers are equivalent.
        unique, labels = np.unique(labels, return_inverse=True)
        if len(unique) != k:
            return False
        if 'n_clusters' in solution:
            count = _numeric(solution['n_clusters'])
            if count.shape != () or count.dtype.kind not in 'iu' or int(count) != k:
                return False
        if k in (0, 1, n):
            return True
        model = SpectralClustering(n_clusters=k, affinity='precomputed', assign_labels='kmeans', random_state=42)
        expected = model.fit_predict(affinity)
        # Self-loops are excluded in the normalized Laplacian used by sklearn.
        graph = affinity.copy()
        np.fill_diagonal(graph, 0)
        baseline = _cut(graph, expected, k)
        achieved = _cut(graph, labels, k)
        return bool(np.isfinite(achieved) and achieved <= baseline + 1e-8 + 1e-6 * abs(baseline))
    except Exception:
        return False
