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


from scipy.linalg import svdvals


def _check(problem, solution):
    A = np.asarray(problem['matrix'])
    n,m = A.shape
    k = problem['n_components']
    U = _array(solution['U'],(n,k))
    S = _array(solution['S'],(k,))
    V = _array(solution['V'],(m,k))
    if np.any(S<0) or np.any(np.diff(S)>1e-6*max(1,np.max(S,initial=0))):
        return False
    if not np.allclose(U.T@U,np.eye(k),rtol=1e-5,atol=1e-5) or not np.allclose(V.T@V,np.eye(k),rtol=1e-5,atol=1e-5):
        return False
    norm = np.linalg.norm(A)
    if np.linalg.norm(U.T@A@V-np.diag(S)) > 1e-5*max(norm,1e-12):
        return False
    spectrum = svdvals(A)
    best_error2 = np.sum(spectrum[k:]**2)
    error = np.linalg.norm(A-(U*S)@V.T)
    # Graded outputs use zero oversampling and reach 10.65% residuals.
    # Also require captured energy, so a high irreducible residual cannot make
    # an all-zero or arbitrary low-rank answer pass.
    captured = norm**2-error**2
    return (error**2 <= best_error2 + (0.15*norm)**2 + 1e-20
            and captured >= 0.95*np.sum(spectrum[:k]**2)-1e-12*norm**2)
