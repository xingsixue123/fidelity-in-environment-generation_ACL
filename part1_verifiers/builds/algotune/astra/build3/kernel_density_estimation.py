"""Self-contained validator for kernel_density_estimation."""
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

from sklearn.neighbors import KernelDensity
from scipy.integrate import quad
from scipy.spatial.distance import cdist
from scipy.special import gammaln, logsumexp


def _cosine_density(x, queries, bandwidth):
    # Normalize the radial kernel by integrating over a d-dimensional unit ball.
    # The packet's sklearn version has an unstable/incorrect cosine normalizer.
    d = x.shape[1]
    radial = quad(lambda r: r ** (d - 1) * np.cos(np.pi * r / 2),
                  0, 1, epsabs=1e-14, epsrel=1e-12)[0]
    log_surface = np.log(2) + d / 2 * np.log(np.pi) - gammaln(d / 2)
    log_normalization = log_surface + np.log(radial) + d * np.log(bandwidth) + np.log(len(x))
    expected = np.empty(len(queries))
    for start in range(0, len(queries), 64):
        radius = cdist(queries[start:start + 64], x) / bandwidth
        inside = radius < 1
        log_kernel = np.full(radius.shape, -np.inf)
        log_kernel[inside] = np.log(np.sin(np.pi / 2 * (1 - radius[inside])))
        expected[start:start + 64] = logsumexp(log_kernel, axis=1) - log_normalization
    return expected


def _validate(problem, solution):
    if not isinstance(solution, dict):
        return False
    x = np.asarray(problem["data_points"], dtype=float)
    queries = np.asarray(problem["query_points"], dtype=float)
    log_density = _array(solution["log_density"], (len(queries),), finite=False)
    if np.any(np.isnan(log_density)) or np.any(np.isposinf(log_density)):
        return False
    if len(queries) == 0:
        return True
    if problem["kernel"] == "cosine":
        expected = _cosine_density(x, queries, float(problem["bandwidth"]))
    else:
        expected = KernelDensity(kernel=problem["kernel"], bandwidth=float(problem["bandwidth"])).fit(x).score_samples(queries)
    return _near(log_density, expected, rtol=1e-7, atol=1e-6)


def is_solution(problem, solution) -> bool:
    """Return False for malformed outputs as well as mathematically wrong answers."""
    try:
        with np.errstate(all="ignore"):
            return bool(_validate(problem, solution))
    except BaseException:
        return False

