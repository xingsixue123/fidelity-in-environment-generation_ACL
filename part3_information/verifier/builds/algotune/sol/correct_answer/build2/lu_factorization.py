import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        a = np.asarray(problem['matrix'], dtype=float)
        data = solution['LU']
        p, l, u = (np.asarray(data[k], dtype=float) for k in ('P', 'L', 'U'))
        n = a.shape[0]
        if any(v.shape != (n, n) or not np.isfinite(v).all() for v in (p, l, u)):
            return False
        tol = 1e-7
        return bool(np.allclose(p, np.round(p), atol=tol, rtol=0)
                    and np.all((np.round(p) == 0) | (np.round(p) == 1))
                    and np.allclose(p.sum(axis=0), 1, atol=tol)
                    and np.allclose(p.sum(axis=1), 1, atol=tol)
                    and np.allclose(l, np.tril(l), atol=tol, rtol=0)
                    and np.allclose(np.diag(l), 1, atol=tol, rtol=0)
                    and np.allclose(u, np.triu(u), atol=tol, rtol=0)
                    and np.linalg.norm(p @ l @ u - a) <= 1e-6 * max(1, np.linalg.norm(a)))
    except BaseException:
        return False
