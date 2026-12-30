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

from sklearn.utils.extmath import randomized_svd


def is_solution(problem, solution) -> bool:
    try:
        a = _real(problem["matrix"])
        n,m = a.shape
        k = int(problem["n_components"])
        u,s,v = (_real(solution[key]) for key in ("U","S","V"))
        if u.shape != (n,k) or s.shape != (k,) or v.shape != (m,k):
            return False
        if np.any(s < 0) or np.any(np.diff(s) > 1e-8*max(1.,float(s.max(initial=0)))):
            return False
        if not _norm_close(u.T@u,np.eye(k)) or not _norm_close(v.T@v,np.eye(k)):
            return False
        scale = max(1.,float(np.linalg.norm(a)))
        # Values must be the SVD of the reported subspaces, not fabricated scores.
        if not _norm_close(u.T@a@v,np.diag(s),rtol=1e-5,atol=1e-8*scale):
            return False
        n_iter = 10 if problem.get("matrix_type") == "ill_conditioned" else 5
        ru,rs,rvt = randomized_svd(a,n_components=k,n_iter=n_iter,random_state=42)
        # The reference underestimates singular values. Larger Ritz values are
        # improvements (the compression identity above bounds them by A's
        # true singular values), so an exact SVD must never fail an upper cap.
        if np.any(s < 0.98*rs - 1e-8*scale):
            return False
        error = float(np.linalg.norm(a-(u*s)@v.T))
        reference_error = float(np.linalg.norm(a-(ru*rs)@rvt))
        return bool(error <= 1.01*reference_error + 1e-7*scale)
    except Exception:
        return False
