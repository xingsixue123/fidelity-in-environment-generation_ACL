"""Self-contained validator for kmeans."""
import numpy as np


def _array(value, shape=None, *, complex_ok=False, strings=False, finite=True, boolean=False):
    """Parse numeric containers without broadcasting or discarding imaginary parts."""
    a = np.asarray(value)
    if shape is not None and a.shape != shape:
        raise ValueError("wrong shape")
    allowed = "iuf" + ("c" if complex_ok else "") + ("b" if boolean else "")
    if a.dtype.kind == "O":
        types = (int, float, np.integer, np.floating)
        if complex_ok:
            types += (complex, np.complexfloating)
        if strings:
            types += (str,)
        for item in a.flat:
            if isinstance(item, (bool, np.bool_)):
                if not boolean:
                    raise ValueError("boolean instead of number")
            elif not isinstance(item, types):
                raise ValueError("non-numeric element")
    elif a.dtype.kind not in allowed and not (strings and a.dtype.kind in "US"):
        raise ValueError("non-numeric array")
    a = np.array(a, dtype=np.complex128 if complex_ok else np.float64, copy=True)
    if finite and not np.all(np.isfinite(a)):
        raise ValueError("non-finite number")
    return a


def _integers(value, shape=None):
    a = _array(value, shape)
    if not np.all((np.abs(a) <= 2**53) & (a == np.floor(a))):
        raise ValueError("non-integral value")
    return a.astype(np.int64)


def _scalar(value):
    return float(_array(value, ()))


def _near(a, b, rtol=1e-6, atol=1e-8):
    return bool(np.shape(a) == np.shape(b) and
                np.allclose(a, b, rtol=rtol, atol=atol, equal_nan=False))

from scipy.spatial.distance import cdist


def _validate(problem, solution):
    x = np.asarray(problem["X"], dtype=float)
    n, d = x.shape
    k = int(problem["k"])
    labels = _integers(solution, (n,))
    if not np.all((labels >= 0) & (labels < k)):
        return False
    counts = np.bincount(labels, minlength=k)
    if np.any(counts == 0):
        return False
    centers = np.zeros((k, d))
    np.add.at(centers, labels, x)
    centers /= counts[:, None]
    squared = cdist(x, centers, metric="sqeuclidean")
    assigned = squared[np.arange(n), labels]
    nearest = squared.min(axis=1)
    cost = assigned.sum()
    # Allow sklearn's small early-stopping error while checking the actual Lloyd condition.
    if not np.all(assigned - nearest <= 1e-4 * max(1.0, cost/n)):
        return False
    if k > 1:
        separation = cdist(centers, centers, metric="sqeuclidean")
        np.fill_diagonal(separation, np.inf)
        if np.any(separation <= 1e-14 * max(1.0, np.var(x))):
            return False
    # K-means has different legitimate local minima. The reference is also a
    # one-start Lloyd heuristic, so certify its fixed-point conditions rather
    # than making acceptance depend on which initialization happened to win.
    return True


def is_solution(problem, solution) -> bool:
    """Return False for malformed outputs as well as mathematically wrong answers."""
    try:
        with np.errstate(all="ignore"):
            return bool(_validate(problem, solution))
    except BaseException:
        return False

