"""Self-contained validator for randomized_svd."""
from sklearn.utils.extmath import randomized_svd
import numpy as np
from numbers import Real


def _real(value, shape=None, finite=True):
    a = np.asarray(value)
    if a.dtype.kind == 'O':
        if not all(isinstance(v, Real) for v in a.flat):
            raise ValueError('Non-numeric entry')
    elif a.dtype.kind not in 'biuf':
        raise ValueError('Expected real numbers')
    a = np.asarray(a, dtype=np.float64)
    if shape is not None and a.shape != shape:
        raise ValueError('Wrong shape')
    if finite and not np.isfinite(a).all():
        raise ValueError('Nonfinite entry')
    return a


def _indices(value, shape=None):
    raw = np.asarray(value)
    if raw.dtype.kind == 'b':
        raise ValueError('Boolean indices')
    a = _real(value, shape)
    if np.any(a != np.floor(a)) or np.any(np.abs(a) >= 2**53):
        raise ValueError('Nonintegral index')
    return a.astype(np.int64)


def _close(a, b, rtol=1e-6, atol=1e-8):
    return bool(np.all(np.abs(a - b) <= atol + rtol * np.abs(b)))


def _norm_close(a, b, rtol=1e-6, atol=1e-8):
    err = np.linalg.norm(a - b)
    return bool(np.isfinite(err) and err <= atol + rtol * np.linalg.norm(b))


def is_solution(problem, solution) -> bool:
    try:
        A = _real(problem['matrix'])
        n, m = A.shape
        k = int(problem['n_components'])
        U = _real(solution['U'], (n, k))
        S = _real(solution['S'], (k,))
        V = _real(solution['V'], (m, k))
        if np.any(S < 0):
            return False
        if not (_close(U.T @ U, np.eye(k), atol=1e-7) and _close(V.T @ V, np.eye(k), atol=1e-7)):
            return False
        if not _norm_close(U.T @ A @ V, np.diag(S), rtol=2e-6):
            return False
        iters = 10 if problem.get('matrix_type') == 'ill_conditioned' else 5
        Ur, Sr, Vtr = randomized_svd(A, n_components=k, n_iter=iters, random_state=42)
        scale = max(1., np.linalg.norm(A))
        error = np.linalg.norm(A - (U * S) @ V.T)
        baseline = np.linalg.norm(A - (Ur * Sr) @ Vtr)
        residual = max(np.linalg.norm(A @ V - U * S), np.linalg.norm(A.T @ U - V * S))
        baseline_residual = max(np.linalg.norm(A @ Vtr.T - Ur * Sr), np.linalg.norm(A.T @ Ur - Vtr.T * Sr))
        return bool(np.isfinite(error) and np.isfinite(residual)
                    and error <= 1.01 * baseline + 1e-7 * scale
                    and residual <= 1.05 * baseline_residual + 2e-6 * scale)
    except Exception:
        return False
