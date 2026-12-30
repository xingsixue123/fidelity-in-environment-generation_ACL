"""Self-contained validator for vertex_cover."""
import numpy as np


def _array(value, shape=None, *, complex_ok=False, strings=False, finite=True, boolean=False):
    """Parse numeric containers without broadcasting or discarding imaginary parts."""
    a = np.asarray(value)
    if shape is not None and a.shape != shape:
        raise ValueError("wrong shape")
    allowed = "iuf" + ("c" if complex_ok else "") + ("b" if boolean else "")
    if a.dtype.kind == "O":
        types = (int, float, np.integer, np.floating)
        if complex_ok:
            types += (complex, np.complexfloating)
        if strings:
            types += (str,)
        for item in a.flat:
            if isinstance(item, (bool, np.bool_)):
                if not boolean:
                    raise ValueError("boolean instead of number")
            elif not isinstance(item, types):
                raise ValueError("non-numeric element")
    elif a.dtype.kind not in allowed and not (strings and a.dtype.kind in "US"):
        raise ValueError("non-numeric array")
    a = np.array(a, dtype=np.complex128 if complex_ok else np.float64, copy=True)
    if finite and not np.all(np.isfinite(a)):
        raise ValueError("non-finite number")
    return a


def _integers(value, shape=None):
    a = _array(value, shape)
    if not np.all((np.abs(a) <= 2**53) & (a == np.floor(a))):
        raise ValueError("non-integral value")
    return a.astype(np.int64)


def _scalar(value):
    return float(_array(value, ()))


def _near(a, b, rtol=1e-6, atol=1e-8):
    return bool(np.shape(a) == np.shape(b) and
                np.allclose(a, b, rtol=rtol, atol=atol, equal_nan=False))

from pysat.card import CardEnc, EncType
from pysat.solvers import Solver


def _validate(problem, solution):
    a = np.asarray(problem)
    n = len(a)
    selected = _integers(solution)
    if selected.ndim != 1 or len(np.unique(selected)) != len(selected):
        return False
    if not np.all((selected >= 0) & (selected < n)):
        return False
    mask = np.zeros(n, dtype=bool)
    mask[selected] = True
    edges = [(i, j) for i in range(n) for j in range(i, n) if a[i, j] or a[j, i]]
    if any(not (mask[i] or mask[j]) for i, j in edges):
        return False
    if len(selected) == 0:
        return True
    clauses = [[i + 1, j + 1] for i, j in edges]
    bound = CardEnc.atmost(list(range(1, n + 1)), bound=len(selected) - 1, encoding=EncType.seqcounter)
    # A single UNSAT query certifies that a smaller cover does not exist.
    with Solver(name="Minicard", bootstrap_with=clauses + bound.clauses) as solver:
        return not solver.solve()


def is_solution(problem, solution) -> bool:
    """Return False for malformed outputs as well as mathematically wrong answers."""
    try:
        with np.errstate(all="ignore"):
            return bool(_validate(problem, solution))
    except BaseException:
        return False

