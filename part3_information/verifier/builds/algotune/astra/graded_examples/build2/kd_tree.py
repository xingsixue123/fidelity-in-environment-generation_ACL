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


from scipy.spatial.distance import cdist


def _neighbors(points, queries, k, indices, distances):
    I = _indices(indices, (len(queries),k))
    D = _array(distances, (len(queries),k))
    if np.any(I < 0) or np.any(I >= len(points)) or np.any(D < 0):
        return False
    if k > 1 and np.any(np.diff(np.sort(I,axis=1),axis=1) == 0):
        return False
    if k == 0:
        return True
    actual = np.sum((points[I]-queries[:,None,:])**2,axis=2)
    # FAISS returns squared L2 distances in single precision. Also accept the
    # Euclidean distances explicitly requested by the prose specification.
    squared = np.allclose(D,actual,rtol=1e-5,atol=1e-6)
    euclidean = np.allclose(D,np.sqrt(actual),rtol=1e-5,atol=1e-6)
    if not (squared or euclidean):
        return False
    for start in range(0,len(queries),128):
        q = queries[start:start+128]
        full = cdist(q,points,'sqeuclidean')
        best = np.sort(np.partition(full,k-1,axis=1)[:,:k],axis=1)
        if not np.allclose(actual[start:start+len(q)],best,rtol=1e-5,atol=1e-6):
            return False
    return True


def _check(problem, solution):
    P = np.asarray(problem['points'],dtype=float)
    Q = np.asarray(problem['queries'],dtype=float)
    k = min(problem['k'],len(P))
    if not _neighbors(P,Q,k,solution['indices'],solution['distances']):
        return False
    if problem.get('distribution') == 'hypercube_shell':
        B = np.tile(np.stack([np.zeros(P.shape[1]),np.ones(P.shape[1])]),(P.shape[1],1))
        if not _neighbors(P,B,k,solution['boundary_indices'],solution['boundary_distances']):
            return False
    return True
