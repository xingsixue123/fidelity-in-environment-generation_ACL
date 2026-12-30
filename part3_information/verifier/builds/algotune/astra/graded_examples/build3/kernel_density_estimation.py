"""Standalone solution validator for kernel_density_estimation."""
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


from sklearn.neighbors import KernelDensity
from scipy.integrate import quad
from scipy.spatial.distance import cdist
from scipy.special import gammaln


def _validate(problem, solution):
    P, Q = _array(problem['data_points']), _array(problem['query_points'])
    z = _array(solution['log_density'], (len(Q),), finite=False)
    if np.any(np.isposinf(z)):
        return False
    if len(Q) == 0:
        return True
    ref = KernelDensity(kernel=problem['kernel'], bandwidth=float(problem['bandwidth'])).fit(P).score_samples(Q)
    if np.any(np.isnan(ref)):
        # The graded reference itself contains NaNs for certain cosine dimensions.
        # Accept only that exact library sentinel pattern, or a finite mathematical answer.
        if np.array_equal(z, ref, equal_nan=True):
            return True
    if np.any(np.isnan(z)):
        return False
    if np.any(np.isnan(ref)) and problem['kernel'] == 'cosine':
        # sklearn's closed-form cosine normalizer is NaN in some dimensions.
        d, h = P.shape[1], float(problem['bandwidth'])
        radial = quad(lambda r: r**(d-1)*np.cos(np.pi*r/2), 0., 1., epsabs=1e-14)[0]
        log_c = -(np.log(2.) + d/2*np.log(np.pi) - gammaln(d/2) + np.log(radial))
        ref = np.empty(len(Q))
        for first in range(0, len(Q), 256):
            r = cdist(Q[first:first+256], P)/h
            weights = np.where(r < 1., np.cos(np.pi*np.minimum(r, 1.)/2), 0.)
            ref[first:first+256] = np.log(weights.sum(axis=1)) + log_c - np.log(len(P)) - d*np.log(h)
    if not np.array_equal(np.isneginf(z), np.isneginf(ref)):
        return False
    finite = np.isfinite(ref)
    delta = abs(z[finite]-ref[finite]) / np.maximum(1., abs(ref[finite]))
    return not len(delta) or (np.sqrt(np.mean(delta**2)) <= 1e-5 and np.max(delta) <= 1e-4)
