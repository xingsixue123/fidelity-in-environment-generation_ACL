"""Validator for randomized_svd.

A solution is accepted iff it is a dict with "U" (n x k), "S" (k,) and "V" (m x k), k = n_components, all finite
real, and
  * U and V have orthonormal columns (max |U^T U - I|, max |V^T V - I| <= 1e-6), S >= 0 (any order),
  * the singular values are right: sorted S agrees with the k largest true singular values within
    1e-6 * sigma_1,
  * the approximation is (near-)optimal: ||A - U diag(S) V^T||_F <= (1 + 1e-4) * ||A - A_k||_F + 1e-10 * ||A||_F,
    A_k being the best rank-k approximation (true singular values from eigvalsh of the Gram matrix).
If a solution fails these strict checks it is still accepted when it is at least as accurate as the reference
itself (sklearn randomized_svd with the reference's parameters) up to small slack -- this only matters for matrix
types whose spectrum has no gap, where randomized SVD is genuinely approximate. The generated low-rank matrices are
reproduced essentially exactly by the reference.
"""
import math
import numbers
import warnings

import numpy as np

# ----------------------------------------------------------------------------------------------
# Generic helpers (copied into every validator file so that each file is self-contained).
# ----------------------------------------------------------------------------------------------
_BAD_CONTAINER_TYPES = (str, bytes, bytearray, memoryview, dict, set, frozenset)


def _is_real_number(x):
    """True for int/float-like scalars (python or numpy), excluding bool and complex."""
    if isinstance(x, (bool, np.bool_)):
        return False
    if isinstance(x, (complex, np.complexfloating)):
        return False
    return isinstance(x, (numbers.Real, np.integer, np.floating))


def _as_real_array(x, shape=None, ndim=None, finite=True, allow_bool=False):
    """Convert x to a fresh float64 ndarray, or return None if x is not a purely real numeric array."""
    if x is None or isinstance(x, _BAD_CONTAINER_TYPES):
        return None
    try:
        a = np.asarray(x)
    except Exception:
        return None
    kind = a.dtype.kind
    if kind in "iuf":
        a = np.array(a, dtype=np.float64, copy=True)
    elif kind == "b":
        if not allow_bool:
            return None
        a = np.array(a, dtype=np.float64, copy=True)
    elif kind == "O":
        flat = a.ravel().tolist()
        for e in flat:
            if not (_is_real_number(e) or (allow_bool and isinstance(e, (bool, np.bool_)))):
                return None
        a = np.array([float(e) for e in flat], dtype=np.float64).reshape(a.shape)
    else:
        return None
    if ndim is not None and a.ndim != ndim:
        return None
    if shape is not None and a.shape != tuple(shape):
        return None
    if finite and a.size and not np.all(np.isfinite(a)):
        return None
    return a


def _as_int_array(x, shape=None, ndim=None):
    """Convert x to an int64 ndarray (ints, or floats with exactly integral values); None otherwise."""
    if x is None or isinstance(x, _BAD_CONTAINER_TYPES):
        return None
    try:
        a = np.asarray(x)
    except Exception:
        return None
    kind = a.dtype.kind
    if kind in "iu":
        if kind == "u" and a.size and int(a.max()) > 2 ** 62:
            return None
        a = np.array(a, dtype=np.int64, copy=True)
    elif kind == "f":
        if a.size and (not np.all(np.isfinite(a)) or not np.all(a == np.round(a)) or np.max(np.abs(a)) > 2 ** 52):
            return None
        a = np.array(a, dtype=np.int64, copy=True)
    elif kind == "O":
        vals = []
        for e in a.ravel().tolist():
            if isinstance(e, (bool, np.bool_)):
                return None
            if isinstance(e, (numbers.Integral, np.integer)):
                v = int(e)
            elif isinstance(e, (float, np.floating)) and math.isfinite(float(e)) and float(e).is_integer():
                v = int(float(e))
            else:
                return None
            if abs(v) > 2 ** 62:
                return None
            vals.append(v)
        a = np.array(vals, dtype=np.int64).reshape(a.shape)
    else:
        return None
    if ndim is not None and a.ndim != ndim:
        return None
    if shape is not None and a.shape != tuple(shape):
        return None
    return a


def _as_real_scalar(x):
    """Return float(x) for a finite real scalar (python/numpy, or a 0-d / size-1 array); None otherwise."""
    if _is_real_number(x):
        v = float(x)
    else:
        a = _as_real_array(x, finite=False)
        if a is None or a.size != 1:
            return None
        v = float(a.reshape(-1)[0])
    return v if math.isfinite(v) else None


def is_solution(problem, solution) -> bool:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            with np.errstate(all="ignore"):
                result = _check(problem, solution)
                return bool(result) if isinstance(result, (bool, np.bool_)) else False
    except KeyboardInterrupt:
        raise
    except BaseException:
        return False


_ORTH_TOL = 1e-6
_SV_RTOL = 1e-6
_ERR_RTOL = 1e-4


def _check(problem, solution):
    A = np.asarray(problem["matrix"], dtype=np.float64)
    k = int(problem["n_components"])
    if A.ndim != 2 or k < 1 or k > min(A.shape):
        return False
    n, m = A.shape
    if not isinstance(solution, dict) or not all(key in solution for key in ("U", "S", "V")):
        return False
    U = _as_real_array(solution["U"], shape=(n, k))
    S = _as_real_array(solution["S"])
    V = _as_real_array(solution["V"], shape=(m, k))
    if U is None or S is None or V is None or S.size != k or S.ndim > 2:
        return False
    S = S.ravel()
    eye = np.eye(k)
    orth = max(float(np.max(np.abs(U.T @ U - eye))), float(np.max(np.abs(V.T @ V - eye))))
    if orth > _ORTH_TOL:
        return False

    gram = A @ A.T if n <= m else A.T @ A
    lam = np.sort(np.clip(np.linalg.eigvalsh(gram), 0.0, None))[::-1]
    sv = np.sqrt(lam[:k])
    sigma1 = max(float(sv[0]), 1e-300)
    if np.any(S < -1e-12 * sigma1):
        return False
    opt = math.sqrt(float(np.sum(lam[k:])))
    normA = float(np.linalg.norm(A))
    err = float(np.linalg.norm(A - (U * S) @ V.T))
    sv_err = float(np.max(np.abs(np.sort(S)[::-1] - sv)))

    if sv_err <= _SV_RTOL * sigma1 and err <= (1.0 + _ERR_RTOL) * opt + 1e-10 * normA:
        return True

    # fallback: as good as the reference algorithm itself (relevant only for gap-less spectra)
    from sklearn.utils.extmath import randomized_svd
    n_iter = 10 if problem.get("matrix_type") == "ill_conditioned" else 5
    Ur, Sr, Vtr = randomized_svd(A, n_components=k, n_iter=n_iter, random_state=42)
    err_ref = float(np.linalg.norm(A - (Ur * Sr) @ Vtr))
    sv_err_ref = float(np.max(np.abs(np.sort(Sr)[::-1] - sv)))
    return (err <= err_ref * (1.0 + 1e-3) + 1e-10 * normA
            and sv_err <= max(2.0 * sv_err_ref, _SV_RTOL * sigma1))
