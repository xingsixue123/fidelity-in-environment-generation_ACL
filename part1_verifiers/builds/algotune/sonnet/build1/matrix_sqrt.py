"""Validator for matrix_sqrt: X @ X = A (relative residual 1e-8) and X is the principal square root, i.e. the
square root whose eigenvalues all have non-negative real part.
Principality is verified by comparing with scipy.linalg.sqrtm (1e-6 relative Frobenius distance, cheap); if that
fails the eigenvalues of X are computed and must have real part >= -1e-7 (a root of A with such a spectrum is the
principal root). Complex numbers may be given as complex objects or strings such as '1+2j'."""
import numpy as np


def _complex_matrix(x):
    a = np.asarray(x)
    if a.dtype.kind in 'fiuc':
        a = a.astype(np.complex128)
    elif a.dtype.kind in 'US' or a.dtype == object:
        flat = []
        for v in a.reshape(-1).tolist():
            if isinstance(v, (bytes, bytearray)):
                v = v.decode()
            if isinstance(v, str):
                v = complex(v.replace(' ', '').replace('i', 'j').replace('I', 'j'))
            elif isinstance(v, (bool, np.bool_)) or v is None:
                raise ValueError('bad entry')
            else:
                v = complex(v)
            flat.append(v)
        a = np.array(flat, dtype=np.complex128).reshape(a.shape)
    else:
        raise ValueError('bad dtype')
    if not np.all(np.isfinite(a)):
        raise ValueError('non finite')
    return a


def is_solution(problem, solution):
    try:
        A = _complex_matrix(problem['matrix'])
        if A.ndim != 2 or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        if not isinstance(solution, dict) or 'sqrtm' not in solution:
            return False
        sq = solution['sqrtm']
        if not isinstance(sq, dict) or 'X' not in sq:
            return False
        X = _complex_matrix(sq['X'])
        if X.shape != (n, n):
            return False
        nA = np.linalg.norm(A)
        nX = np.linalg.norm(X)
        # X @ X = A (backward-error style tolerance)
        res = np.linalg.norm(X @ X - A)
        if res > 1e-8 * max(nA, nX * nX, 1e-300):
            return False
        # principal root: close to the reference sqrtm result ...
        try:
            import scipy.linalg
            import warnings
            with warnings.catch_warnings():
                warnings.simplefilter('ignore')
                Xref = scipy.linalg.sqrtm(A)
            if np.all(np.isfinite(Xref)) and np.linalg.norm(X - Xref) <= 1e-6 * max(np.linalg.norm(Xref), 1e-300):
                return True
        except Exception:
            pass
        # ... or all eigenvalues of X have non-negative real part
        ev = np.linalg.eigvals(X)
        if np.min(ev.real) < -1e-7 * max(1.0, np.max(np.abs(ev))):
            return False
        return True
    except Exception:
        return False
