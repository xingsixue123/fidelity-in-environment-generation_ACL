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


from pysat.card import CardEnc, EncType
from pysat.solvers import Solver


def _check(problem, solution):
    n = len(problem)
    C = _indices(solution,(len(solution),))
    if np.any(C<0) or np.any(C>=n) or len(np.unique(C)) != len(C):
        return False
    covered = np.zeros(n,dtype=bool)
    covered[C] = True
    edges = [(i,j) for i in range(n) for j in range(i,n) if problem[i][j]]
    if any(not (covered[i] or covered[j]) for i,j in edges):
        return False
    if len(C)==0:
        return True
    clauses = [[i+1,j+1] for i,j in edges]
    clauses += CardEnc.atmost(list(range(1,n+1)),bound=len(C)-1,encoding=EncType.seqcounter).clauses
    # One UNSAT proof suffices; no need to solve repeatedly for an optimum.
    with Solver(name='Minicard',bootstrap_with=clauses) as solver:
        return not solver.solve()
