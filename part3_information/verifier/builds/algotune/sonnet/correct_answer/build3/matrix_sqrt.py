"""Validator for matrix_sqrt: X must be the principal square root of A (X @ X = A and spectrum of X in the closed
right half-plane).  Checked via the residual ||X X - A|| and closeness to the (unique) principal root computed with
scipy.linalg.sqrtm; a root with any eigenvalue sign flipped differs from the principal one by >= 2|mu|, far above the
tolerance."""
import numpy as np
import scipy.linalg


def _complex_array(x):
    try:
        a = np.asarray(x)
        if a.dtype.kind in 'US' or a.dtype.kind == 'O':
            # allow strings such as "1+2j" or "1.5-0.5j"
            f = np.vectorize(lambda v: complex(v.replace(' ', '')) if isinstance(v, str) else complex(v),
                             otypes=[np.complex128])
            a = f(a)
        a = a.astype(np.complex128)
        if not np.all(np.isfinite(a)):
            return None
        return a
    except Exception:
        return None


def is_solution(problem, solution) -> bool:
    try:
        A = _complex_array(problem['matrix'])
        if A is None or A.ndim != 2 or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        if not isinstance(solution, dict) or 'sqrtm' not in solution:
            return False
        s = solution['sqrtm']
        if not isinstance(s, dict) or 'X' not in s:
            return False
        X = _complex_array(s['X'])
        if X is None:
            return False
        if n == 0:
            return X.size == 0
        if X.shape != (n, n):
            return False
        nA = max(1.0, float(np.linalg.norm(A)))
        # X @ X = A
        if np.linalg.norm(X @ X - A) > 1e-6 * nA:
            return False
        # principal branch: compare with the reference principal square root
        Xref = scipy.linalg.sqrtm(A)
        Xref = Xref[0] if isinstance(Xref, tuple) else Xref
        Xref = np.asarray(Xref, dtype=np.complex128)
        if not np.all(np.isfinite(Xref)):
            return False
        nX = max(1.0, float(np.linalg.norm(Xref)))
        if np.linalg.norm(X - Xref) > 1e-5 * nX:
            return False
        return True
    except Exception:
        return False
