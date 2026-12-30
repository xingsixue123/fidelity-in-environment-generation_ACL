"""Compare the positive final state against an accurate integration."""
import numpy as np
from scipy.integrate import solve_ivp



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
        result = _numeric(solution)
        if result.shape != (2,) or result.dtype.kind not in 'iuf' or not np.isfinite(result).all():
            return False
        result = result.astype(float)
        if np.any(result <= 0):
            return False
        params = problem['params']
        alpha, beta, delta, gamma = (params[key] for key in ('alpha', 'beta', 'delta', 'gamma'))

        def rhs(t, state):
            x, y = state
            return [alpha*x - beta*x*y, delta*x*y - gamma*y]

        if problem['t0'] == problem['t1']:
            expected = problem['y0']
        else:
            integration = solve_ivp(rhs, (problem['t0'], problem['t1']), problem['y0'],
                                    method='DOP853', rtol=2e-11, atol=2e-12)
            if not integration.success:
                return False
            expected = integration.y[:, -1]
        return bool(np.allclose(result, expected, rtol=1e-6, atol=1e-8))
    except Exception:
        return False
