"""Self-contained solution validator; see DECISIONS.md for numerical conventions."""
import numpy as np
from numbers import Number


def _array(value, shape=None, complex_ok=False, finite=True, bool_ok=False):
    if not isinstance(value, (list, tuple, np.ndarray)):
        raise ValueError("Expected an array")
    if np.ma.isMaskedArray(value) and np.any(np.ma.getmaskarray(value)):
        raise ValueError("Masked entries")
    a = np.asarray(value)
    if shape is not None and a.shape != shape:
        raise ValueError("Wrong shape")
    if a.dtype.kind == 'O':
        if any(not isinstance(x, Number) or (isinstance(x, (bool, np.bool_)) and not bool_ok) for x in a.flat):
            raise ValueError("Non-numeric entry")
    elif a.dtype.kind not in ('biufc' if bool_ok else 'iufc'):
        raise ValueError("Non-numeric array")
    if not complex_ok and np.iscomplexobj(a):
        if np.any(a.imag != 0):
            raise ValueError("Expected real numbers")
        a = a.real
    a = np.asarray(a, dtype=np.complex128 if complex_ok else np.float64)
    if finite and not np.all(np.isfinite(a)):
        raise ValueError("Nonfinite entry")
    return a


def _indices(value, shape):
    a = _array(value, shape)
    if np.any(a != np.floor(a)):
        raise ValueError("Nonintegral index")
    if np.any(np.abs(a) > 2**53):
        raise ValueError("Index out of range")
    return a.astype(np.int64)


def _scalar(value):
    if not isinstance(value, Number) or isinstance(value, (bool, np.bool_)) or np.iscomplexobj(value):
        raise ValueError("Expected real scalar")
    value = float(value)
    if not np.isfinite(value):
        raise ValueError("Nonfinite scalar")
    return value


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(over='ignore', invalid='ignore', divide='ignore'):
            return bool(_check(problem, solution))
    except Exception:
        return False


from sklearn.cluster import SpectralClustering
from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score, silhouette_score
from scipy.linalg import eigh


def _check(problem, solution):
    S = np.asarray(problem['similarity_matrix'],dtype=float)
    n = len(S)
    k = min(problem['n_clusters'],n)
    labels = _indices(solution['labels'],(n,))
    if 'n_clusters' in solution and _scalar(solution['n_clusters']) != problem['n_clusters']:
        return False
    if np.any(labels<0) or np.any(labels>=max(1,k)) or len(np.unique(labels)) != k:
        return False
    if k<=1 or k==n:
        return True
    reference = SpectralClustering(n_clusters=k,affinity='precomputed',assign_labels='kmeans',random_state=42).fit_predict(S)
    ari = adjusted_rand_score(reference,labels)
    nmi = normalized_mutual_info_score(reference,labels)
    if ari >= 0.6 and nmi >= 0.6:
        return True
    # Distinct good partitions can have low label agreement. Compare graph cut
    # and separation in the normalized Laplacian embedding in that case.
    W = S.copy()
    np.fill_diagonal(W,0)
    degree = W.sum(axis=1)
    def cut(l):
        total = 0.0
        for j in range(k):
            mask = l==j
            volume = degree[mask].sum()
            if volume>0:
                total += W[mask][:,~mask].sum()/volume
        return total
    if cut(labels) > 1.05*cut(reference)+1e-8:
        return False
    scale = np.sqrt(np.maximum(degree,1e-30))
    L = np.eye(n)-W/scale[:,None]/scale[None,:]
    _,V = eigh(L,subset_by_index=[0,k-1])
    V /= np.maximum(np.linalg.norm(V,axis=1,keepdims=True),1e-15)
    return silhouette_score(V,labels) >= silhouette_score(V,reference)-0.1
