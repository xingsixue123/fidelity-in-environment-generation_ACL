import numpy as np


def _real_array(x):
    a = np.asarray(x)
    if a.dtype.kind not in "fiu":  # reject bool / complex / object / str
        return None
    return a.astype(np.float64)


def _check(problem, solution) -> bool:
    """V (n_components x n_features) must be the top principal directions of the centred data:
    orthonormal rows, spanning the optimal subspace, and ordered as principal components
    (scores uncorrelated, variances non-increasing).  Row signs are free."""
    try:
        X = _real_array(problem["X"])
        k = int(problem["n_components"])
        if X is None or X.ndim != 2 or k < 1 or not np.all(np.isfinite(X)):
            return False
        m, n = X.shape
        if k > n:
            return False

        if isinstance(solution, (dict, str, bytes)) or solution is None:
            return False
        V = _real_array(solution)
        if V is None or V.shape != (k, n) or not np.all(np.isfinite(V)):
            return False

        # (1) orthonormal rows
        if np.max(np.abs(V @ V.T - np.eye(k))) > 1e-8:
            return False

        Xc = X - X.mean(axis=0)
        _, S, Vt = np.linalg.svd(Xc, full_matrices=False)
        lam = S * S
        r = len(S)
        kr = min(k, r)
        opt = float(np.sum(lam[:kr]))
        top = float(lam[0]) if r else 0.0
        if top <= 0.0:
            return True  # constant data: every orthonormal V is optimal

        Y = Xc @ V.T
        G = Y.T @ Y  # k x k Gram matrix of the scores
        d = np.diag(G).copy()

        # (2) optimal captured variance
        if float(np.sum(d)) < opt * (1.0 - 1e-8):
            return False

        # (3) the rows span the optimal k-dimensional subspace (when it is well defined)
        if k <= r and (k == r or lam[k - 1] - lam[k] > 1e-4 * lam[k - 1]):
            Vr = Vt[:k]
            R = V - (V @ Vr.T) @ Vr
            if np.linalg.norm(R, 2) > 1e-6:
                return False

        # (4) rows are principal components: scores uncorrelated ...
        dd = np.sqrt(np.maximum(d, 0.0))
        scale = np.outer(dd, dd) + 1e-12 * top
        off = np.abs(G - np.diag(d))
        if np.max(off / scale) > 1e-8:
            return False
        # ... and ordered by decreasing variance
        if k > 1 and np.any(d[1:] > d[:-1] * (1.0 + 1e-8) + 1e-12 * top):
            return False
        return True
    except Exception:
        return False


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return bool(_check(problem, solution))
    except Exception:
        return False
