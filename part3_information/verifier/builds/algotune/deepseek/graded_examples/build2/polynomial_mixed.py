import numpy as np
from scipy.optimize import linear_sum_assignment


def _sorted_desc(z):
    return sorted(z, key=lambda x: (float(np.real(x)), float(np.imag(x))), reverse=True)


def is_solution(problem, solution) -> bool:
    try:
        coeff = np.asarray(problem, dtype=float).reshape(-1)
        if coeff.size < 2:
            return False
        degree = coeff.size - 1
        roots = np.asarray(solution, dtype=complex).reshape(-1)
        if roots.size != degree or not np.all(np.isfinite(roots.real)) or not np.all(np.isfinite(roots.imag)):
            return False

        # Must be ordered by descending real part, then descending imaginary part.
        stol = 1e-9 * (1.0 + float(np.max(np.abs(roots))))
        for i in range(degree - 1):
            dr = float(roots[i].real - roots[i + 1].real)
            if dr < -stol:
                return False
            if abs(dr) <= stol and float(roots[i].imag - roots[i + 1].imag) < -stol:
                return False

        try:
            from threadpoolctl import threadpool_limits
            with threadpool_limits(limits=1):
                ref = np.roots(coeff)
        except Exception:
            ref = np.roots(coeff)
        ref = np.asarray(ref, dtype=complex)
        # Match as a multiset: near-degenerate roots may be sorted in a
        # different order by an otherwise correct solver.
        cost = np.abs(roots[:, None] - ref[None, :])
        ri, ci = linear_sum_assignment(cost)
        err = cost[ri, ci]
        tol = 1e-8 + 1e-6 * np.abs(ref[ci])
        return bool(np.all(err <= tol))
    except Exception:
        return False
