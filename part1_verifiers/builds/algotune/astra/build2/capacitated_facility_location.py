"""Check binary assignments, all capacities, reported cost, and optimality."""
import cvxpy as cp
import numpy as np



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

def _real(value, shape):
    a = _numeric(value, allow_bool=True)
    if a.shape != shape or a.dtype.kind not in 'biuf' or not np.isfinite(a).all():
        raise ValueError
    return a.astype(float)


def is_solution(problem, solution) -> bool:
    try:
        fixed = np.asarray(problem['fixed_costs'], dtype=float)
        capacities = np.asarray(problem['capacities'], dtype=float)
        demands = np.asarray(problem['demands'], dtype=float)
        costs = np.asarray(problem['transportation_costs'], dtype=float)
        n, m = costs.shape
        y = _real(solution['facility_status'], (n,))
        x = _real(solution['assignments'], (n, m))
        reported = float(_real(solution['objective_value'], ()))
        for values in (x, y):
            if np.any(np.minimum(np.abs(values), np.abs(values-1)) > 1e-7):
                return False
        x, y = np.rint(x), np.rint(y)
        if not np.all(x.sum(axis=0) == 1) or np.any(x > y[:, None]):
            return False
        if np.any(x @ demands > capacities * y + 1e-7):
            return False
        achieved = fixed @ y + np.sum(costs * x)
        tolerance = 1e-6 + 1e-8 * abs(achieved)
        if abs(reported - achieved) > tolerance:
            return False
        opening = cp.Variable(n, boolean=True)
        assignment = cp.Variable((n, m), boolean=True)
        objective = cp.Minimize(fixed @ opening + cp.sum(cp.multiply(costs, assignment)))
        constraints = [cp.sum(assignment, axis=0) == 1,
                       assignment @ demands <= cp.multiply(capacities, opening),
                       assignment <= cp.reshape(opening, (n, 1), order='C') @ np.ones((1, m))]
        model = cp.Problem(objective, constraints)
        model.solve(solver=cp.HIGHS, verbose=False, mip_rel_gap=1e-9, mip_abs_gap=1e-8)
        return bool(model.status == cp.OPTIMAL and np.isfinite(model.value)
                    and abs(achieved - model.value) <= tolerance)
    except Exception:
        return False
