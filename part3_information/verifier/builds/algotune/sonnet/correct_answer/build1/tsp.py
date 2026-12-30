"""Validator for tsp (asymmetric distance matrix, closed tour).

solution = list of city indices forming a closed tour: first == last and every city 0..n-1 visited exactly once in
between (n + 1 entries).  The tour length sum d[t[i]][t[i+1]] must equal the optimal TSP tour length.  Any rotation
of an optimal cycle is accepted (the tour need not start at city 0: it is the same cycle); the reversed cycle only
counts if it is also optimal for the *directed* matrix.  Optimality is proven with CP-SAT (AddCircuit): the model
is asked for a tour strictly shorter than the candidate; infeasible => the candidate is optimal.
n == 1 accepts [0, 0].
"""
import numpy as np


def _tour(sol, n):
    if isinstance(sol, np.ndarray):
        if sol.ndim != 1:
            raise ValueError("bad shape")
        sol = sol.tolist()
    if not isinstance(sol, (list, tuple)):
        raise ValueError("not a list")
    out = []
    for v in sol:
        if isinstance(v, (bool, np.bool_, str, bytes)) or v is None:
            raise ValueError("bad entry")
        if isinstance(v, (float, np.floating)):
            if not np.isfinite(v) or float(v) != int(v):
                raise ValueError("bad entry")
        elif not isinstance(v, (int, np.integer)):
            raise ValueError("bad entry")
        out.append(int(v))
    return out


def _is_solution(problem, solution):
    try:
        D = np.asarray(problem)
        if D.ndim != 2 or D.shape[0] != D.shape[1] or D.dtype.kind not in "biuf" or not np.all(np.isfinite(D)):
            return False
        n = D.shape[0]
        if n == 0:
            return False
        t = _tour(solution, n)
        if len(t) != n + 1 or t[0] != t[-1]:
            return False
        if sorted(t[:-1]) != list(range(n)):
            return False
        if n == 1:
            return True
        integral = bool(np.all(D == np.rint(D)))
        scale = 1 if integral else 10 ** 6
        W = np.rint(D * scale).astype(np.int64)
        cost = int(sum(int(W[t[i], t[i + 1]]) for i in range(n)))
        if n == 2:
            return True
        from ortools.sat.python import cp_model
        m = cp_model.CpModel()
        x = {(i, j): m.NewBoolVar("") for i in range(n) for j in range(n) if i != j}
        m.AddCircuit([(i, j, v) for (i, j), v in x.items()])
        total = sum(int(W[i, j]) * v for (i, j), v in x.items())
        # is there a tour strictly shorter than the candidate (by at least one unit)?
        m.Add(total <= cost - 1)
        s = cp_model.CpSolver()
        s.parameters.num_workers = 8
        s.parameters.random_seed = 1
        s.parameters.max_time_in_seconds = 600.0
        st = s.Solve(m)
        if st == cp_model.INFEASIBLE:
            return True
        if st in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            return False
        return False                                    # UNKNOWN (should not happen without a time limit)
    except Exception:
        return False


def _single_thread():
    try:
        from threadpoolctl import threadpool_limits
        return threadpool_limits(limits=1)
    except Exception:
        import contextlib
        return contextlib.nullcontext()


def is_solution(problem, solution):
    """Public entry point: never raises, runs BLAS/OpenMP single threaded (avoids thread oversubscription)."""
    try:
        try:
            ctx = _single_thread()
            ctx.__enter__()
        except Exception:
            ctx = None
        try:
            return bool(_is_solution(problem, solution))
        finally:
            if ctx is not None:
                try:
                    ctx.__exit__(None, None, None)
                except Exception:
                    pass
    except Exception:
        return False
