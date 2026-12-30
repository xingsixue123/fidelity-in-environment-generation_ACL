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


from sklearn.neighbors import KernelDensity
from scipy.integrate import quad
from scipy.spatial.distance import cdist
from scipy.special import gammaln, logsumexp


def _cosine_density(problem, queries):
    """Positive integral avoids sklearn's unstable high-dimensional normalizer."""
    data = np.asarray(problem['data_points'])
    h = problem['bandwidth']
    d = data.shape[1]
    radial = quad(lambda r: r**(d-1)*np.cos(np.pi*r/2),0,1,epsabs=1e-14)[0]
    log_normalizer = np.log(2)+d/2*np.log(np.pi)-gammaln(d/2)+np.log(radial)+d*np.log(h)+np.log(len(data))
    out = np.empty(len(queries))
    for start in range(0,len(queries),128):
        distances = cdist(queries[start:start+128],data)/h
        weights = np.where(distances<1,np.maximum(np.cos(np.pi*np.minimum(distances,1)/2),0),0)
        out[start:start+len(distances)] = logsumexp(np.log(weights),axis=1)-log_normalizer
    return out


def _check(problem, solution):
    Q = np.asarray(problem['query_points'])
    got = _array(solution['log_density'], (len(Q),), finite=False)
    if np.any(np.isposinf(got)):
        return False
    if not len(Q):
        return True
    kde = KernelDensity(kernel=problem['kernel'], bandwidth=problem['bandwidth'])
    ref = kde.fit(np.asarray(problem['data_points'])).score_samples(Q)
    # The supplied cosine reference sometimes returns NaNs from its normalizer;
    # the owner explicitly accepts that output. Never accept NaNs elsewhere.
    if np.any(np.isnan(ref)):
        if np.array_equal(np.isnan(got),np.isnan(ref)) and np.allclose(got,ref,rtol=1e-4,atol=1e-8,equal_nan=True):
            return True
        if problem['kernel']=='cosine':
            ref = _cosine_density(problem,Q)
    # -inf is a legitimate log-density outside a compact kernel's support.
    return np.array_equal(np.isneginf(got), np.isneginf(ref)) and np.allclose(got, ref, rtol=1e-4, atol=1e-8)
