"""Match the entire root multiset one-to-one, preserving the requested order."""
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import maximum_bipartite_matching



def _numeric(value, complex_ok=False, allow_bool=False):
    """Normalize numeric containers without coercing strings or discarding masks."""
    if np.ma.isMaskedArray(value) and np.any(np.ma.getmaskarray(value)):
        raise ValueError('Masked values are not complete output')
    a = np.asarray(value)
    if a.dtype.kind == 'O':
        types = (int, float, np.integer, np.floating)
        if complex_ok:
            types += (complex, np.complexfloating)
        if allow_bool:
            types += (bool, np.bool_)
        if not all(isinstance(v, types) and (allow_bool or not isinstance(v, (bool, np.bool_))) for v in a.flat):
            raise ValueError('Expected numeric entries')
        with np.errstate(over='raise', invalid='raise'):
            a = a.astype(complex if complex_ok else float)
    return a

def is_solution(problem, solution) -> bool:
    try:
        expected = np.asarray(np.roots(problem), dtype=complex)
        roots = _numeric(solution, complex_ok=True)
        if roots.shape != expected.shape or roots.dtype.kind not in 'iufc' or not np.isfinite(roots).all():
            return False
        roots = roots.astype(complex)
        # Treat real parts indistinguishable at floating-point roundoff as ties.
        for left, right in zip(roots[:-1], roots[1:]):
            tie = 1e-10 * max(1.0, abs(left.real), abs(right.real))
            if right.real > left.real + tie:
                return False
            if abs(left.real-right.real) <= tie and right.imag > left.imag + tie:
                return False
        if len(roots) == 0:
            return True
        distance = np.abs(roots[:, None] - expected[None, :])
        allowed = distance <= 1e-9 + 1e-6 * np.abs(expected)[None, :]
        # Perfect matching prevents repeated copies of one root hiding missing roots.
        matching = maximum_bipartite_matching(csr_matrix(allowed), perm_type='column')
        return bool(np.all(matching >= 0))
    except Exception:
        return False
