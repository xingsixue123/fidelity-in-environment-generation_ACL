"""Standalone solution validator for kmeans."""
import numpy as np
from numbers import Number


def _array(value, shape=None, *, complex_ok=False, finite=True, boolean=False, strings=False):
    a = np.asarray(value)
    if a.dtype.kind == "O" and any(isinstance(x, (list, tuple, np.ndarray)) for x in a.flat):
        a = np.asarray(a.tolist())
    if shape is not None and a.shape != shape:
        if a.shape == (0,) and 0 in shape:
            a = a.reshape(shape)
        else:
            raise ValueError("Wrong shape")
    kinds = "iuf" + ("b" if boolean else "") + ("c" if complex_ok else "")
    if a.dtype.kind == "O":
        if not all((strings and isinstance(x, (str, np.str_))) or
                   (isinstance(x, Number) and (boolean or not isinstance(x, (bool, np.bool_)))
                    and (complex_ok or not isinstance(x, (complex, np.complexfloating)))) for x in a.flat):
            raise ValueError("Non-numeric entry")
    elif a.dtype.kind not in kinds and not (strings and a.dtype.kind in "US"):
        raise ValueError("Non-numeric array")
    a = a.astype(np.complex128 if complex_ok else np.float64)
    if finite and not np.all(np.isfinite(a)):
        raise ValueError("Non-finite entry")
    return a


def _indices(value, shape, upper):
    a = _array(value, shape)
    if np.any(a != np.floor(a)) or np.any(a < 0) or np.any(a >= upper):
        raise ValueError("Invalid index")
    return a.astype(np.int64)


def _close(a, b, rtol=1e-6, atol=1e-8):
    return a.shape == b.shape and bool(np.allclose(a, b, rtol=rtol, atol=atol, equal_nan=False))


def is_solution(problem, solution) -> bool:
    """Validate a candidate without propagating malformed-output exceptions."""
    try:
        with np.errstate(all="ignore"):
            return bool(_validate(problem, solution))
    except BaseException:
        return False


from sklearn.cluster import KMeans
from scipy.spatial.distance import cdist


def _validate(problem, solution):
    X = _array(problem['X'])
    n, d = X.shape
    k = int(problem['k'])
    labels = _indices(solution, (n,), k)
    counts = np.bincount(labels, minlength=k)
    if np.any(counts == 0):
        return False
    centers = np.zeros((k, d))
    np.add.at(centers, labels, X)
    centers /= counts[:, None]
    cost = np.sum((X - centers[labels]) ** 2)
    ref = KMeans(n_clusters=k, n_init=1, random_state=42).fit(X).inertia_
    if cost > 1.10 * ref + 1e-8:
        return False
    # Reject arbitrary partitions even if their cost happens to meet a loose bound.
    best = 0.
    for start in range(0, n, 1024):
        best += cdist(X[start:start+1024], centers, 'sqeuclidean').min(axis=1).sum()
    return cost - best <= 1e-3 * max(1., cost)
