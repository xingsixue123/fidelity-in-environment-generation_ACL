"""Check each requested empirical KDE log density, including zero support."""
import numpy as np
from sklearn.neighbors import KernelDensity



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
        data = np.asarray(problem['data_points'], dtype=float)
        queries = np.asarray(problem['query_points'], dtype=float)
        result = _numeric(solution['log_density'])
        if result.shape != (len(queries),) or result.dtype.kind not in 'iuf':
            return False
        with np.errstate(over='raise', invalid='raise'):
            result = result.astype(float)
        if np.isnan(result).any() or np.isposinf(result).any():
            return False
        if len(queries) == 0:
            return True
        model = KernelDensity(kernel=problem['kernel'], bandwidth=float(problem['bandwidth']), atol=0, rtol=0)
        expected = model.fit(data).score_samples(queries)
        if not np.array_equal(np.isneginf(result), np.isneginf(expected)):
            return False
        finite = np.isfinite(expected)
        # Absolute log error is relative density error, even deep in the tails.
        return bool(np.allclose(result[finite], expected[finite], rtol=1e-9, atol=1e-6))
    except Exception:
        return False
