"""Solution validator; see DECISIONS.md for conventions."""
import numpy as np
from numbers import Real


def _real(value):
    a = np.asarray(value)
    if a.dtype.kind == "O":
        if not all(isinstance(x, Real) for x in a.flat):
            raise ValueError("non-numeric entry")
    elif a.dtype.kind not in "biuf":
        raise ValueError("expected real numbers")
    a = np.asarray(a, dtype=np.float64)
    if not np.all(np.isfinite(a)):
        raise ValueError("non-finite entry")
    return a


def _ints(value, low=None, high=None):
    if np.asarray(value).dtype.kind == "b":
        raise ValueError("boolean indices")
    a = _real(value)
    if not np.all(a == np.floor(a)):
        raise ValueError("non-integral index")
    if low is not None and np.any(a < low):
        raise ValueError("index too small")
    if high is not None and np.any(a >= high):
        raise ValueError("index too large")
    if np.any(np.abs(a) > 2**53 - 1):
        raise ValueError("index outside exact integer range")
    return a.astype(np.int64)


def _near(a, b, rtol=1e-6, atol=1e-8):
    # Shape equality prevents accidental NumPy broadcasting.
    return a.shape == b.shape and bool(np.allclose(a, b, rtol=rtol, atol=atol))


def _norm_close(a, b, rtol=1e-6, atol=1e-8):
    if a.shape != b.shape or not np.all(np.isfinite(a)) or not np.all(np.isfinite(b)):
        return False
    scale = max(1., float(np.max(np.abs(b), initial=0.)))
    return bool(np.linalg.norm(a/scale - b/scale) <= atol/scale + rtol*np.linalg.norm(b/scale))

from sklearn.cluster import KMeans
from scipy.spatial.distance import cdist


def is_solution(problem, solution) -> bool:
    try:
        x = _real(problem["X"])
        n,d = x.shape
        k = int(problem["k"])
        labels = _ints(solution,0,k)
        if labels.shape != (n,):
            return False
        counts = np.bincount(labels,minlength=k)
        if np.any(counts == 0):
            return False
        centers = np.zeros((k,d))
        np.add.at(centers,labels,x)
        centers /= counts[:,None]
        distances = cdist(x,centers,"sqeuclidean")
        assigned = distances[np.arange(n),labels]
        tolerance = 1e-7*max(1.,float(np.var(x,axis=0).sum()))
        if np.any(assigned > distances.min(axis=1)+tolerance):
            return False
        baseline = KMeans(n_clusters=k,n_init=1,random_state=42).fit(x)
        # Nonconvex task: allow ordinary initialization-dependent local minima.
        return bool(assigned.sum() <= 1.15*baseline.inertia_ + 1e-8)
    except Exception:
        return False
