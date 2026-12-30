"""Standalone validator; see DECISIONS.md for the acceptance policy."""
import numpy as np

_NUMERIC_TYPES = tuple(np.dtype(code).type for code in (
    'bool', 'int8', 'int16', 'int32', 'int64', 'uint8', 'uint16', 'uint32',
    'uint64', 'float16', 'float32', 'float64', 'longdouble',
    'complex64', 'complex128', 'clongdouble'))


def _plain(value, active=None):
    """Permit materialized data only; never call user conversion protocols."""
    t = type(value)
    if any(t is cls for cls in (int, float, complex, bool, str, bytes, type(None), np.str_)):
        return True
    if any(t is cls for cls in _NUMERIC_TYPES):
        return True
    if t is np.ndarray and value.dtype.kind in "biufcUS":
        return True
    if not any(t is cls for cls in (list, tuple, dict, np.ndarray)):
        return False
    if active is None:
        active = set()
    if id(value) in active or len(active) > 64:
        return False
    active.add(id(value))
    try:
        if t is dict:
            return all(type(k) is str and _plain(v, active) for k, v in value.items())
        if t is np.ndarray:
            return value.dtype.kind == "O" and all(_plain(v, active) for v in value.flat)
        return all(_plain(v, active) for v in value)
    finally:
        active.remove(id(value))


def _array(value, complex_ok=False, finite=True):
    a = np.asarray(value)
    allowed = "biufcUS" if complex_ok else "biuf"
    if a.dtype.kind == "O":
        for v in a.flat:
            if type(v) in (int, float, bool) or (complex_ok and type(v) in (complex, str)):
                continue
            if type(v).__module__ == "numpy" and isinstance(v, (np.number, np.bool_)):
                if complex_ok or not np.iscomplexobj(v):
                    continue
            raise ValueError("Non-numeric entry")
    elif a.dtype.kind not in allowed:
        raise ValueError("Invalid numeric dtype")
    a = np.array(a, dtype=np.complex128 if complex_ok else np.float64, copy=True)
    if finite and not np.all(np.isfinite(a)):
        raise ValueError("Non-finite entry")
    return a


def is_solution(problem, solution) -> bool:
    try:
        if not _plain(solution):
            return False
        with np.errstate(all="ignore"):
            return bool(_check(problem, solution))
    except Exception:
        return False

from pysat.card import CardEnc, EncType
from pysat.solvers import Solver


def _minimum_size(A):
    n = len(A)
    clauses = [[i + 1, j + 1] for i in range(n) for j in range(i + 1, n) if A[i][j] == 1]
    clauses += [[i + 1] for i in range(n) if A[i][i] == 1]
    left, right = 0, n
    while left < right:
        mid = (left + right) // 2
        cardinality = CardEnc.atmost(list(range(1, n + 1)), bound=mid, encoding=EncType.seqcounter)
        with Solver(name='Minicard', bootstrap_with=clauses + cardinality.clauses) as solver:
            if solver.solve():
                right = mid
            else:
                left = mid + 1
    return left


def _check(problem, solution):
    nodes = _array(solution)
    n = len(problem)
    if nodes.ndim != 1 or np.any(nodes < 0) or np.any(nodes >= n) or np.any(nodes != np.rint(nodes)):
        return False
    chosen = set(nodes.tolist())
    if any(problem[i][j] == 1 and i not in chosen and j not in chosen for i in range(n) for j in range(i, n)):
        return False
    try:
        optimum = _minimum_size(problem)
    except Exception:
        optimum = n
    return len(nodes) == optimum
