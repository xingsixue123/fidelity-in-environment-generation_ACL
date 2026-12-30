import numpy as np


def _int_list(x):
    if x is None or isinstance(x, (str, bytes, dict, set, frozenset)):
        return None
    a = np.asarray(list(x) if isinstance(x, (tuple, range)) else x)
    if a.ndim != 1 or a.size == 0:
        return None
    if a.dtype.kind in "iu":
        return a.astype(np.int64)
    if a.dtype.kind == "f" and np.all(np.isfinite(a)) and np.all(a == np.round(a)):
        return a.astype(np.int64)
    return None


def is_solution(problem, solution) -> bool:
    try:
        D = np.asarray(problem, dtype=np.float64)
        if D.ndim != 2 or D.shape[0] != D.shape[1] or not np.all(np.isfinite(D)):
            return False
        n = D.shape[0]
        tour = _int_list(solution)
        if tour is None:
            return False
        if n <= 1:
            return bool(len(tour) == 2 and tour[0] == 0 and tour[1] == 0) if n == 1 else False
        # closed tour: n distinct cities followed by the origin again
        if len(tour) != n + 1 or tour[0] != tour[-1]:
            return False
        if tour.min() < 0 or tour.max() >= n:
            return False
        if len(np.unique(tour[:-1])) != n:
            return False
        cost = float(np.sum(D[tour[:-1], tour[1:]]))
        # optimal tour cost (exact CP-SAT circuit model); distances are integers in the benchmark
        integral = bool(np.all(D == np.round(D)))
        scale = 1.0 if integral else 1e6
        Di = np.round(D * scale).astype(np.int64)
        from ortools.sat.python import cp_model
        model = cp_model.CpModel()
        arcs = []
        lits = {}
        for i in range(n):
            for j in range(n):
                if i != j:
                    b = model.NewBoolVar("")
                    lits[i, j] = b
                    arcs.append((i, j, b))
        model.AddCircuit(arcs)
        obj = sum(int(Di[i, j]) * b for (i, j), b in lits.items())
        model.Minimize(obj)
        # the given tour is a feasible solution: use it as hint and as upper bound
        cost_i = int(sum(int(Di[a, b]) for a, b in zip(tour[:-1].tolist(), tour[1:].tolist())))
        model.Add(obj <= cost_i)
        used = set(zip(tour[:-1].tolist(), tour[1:].tolist()))
        for (i, j), b in lits.items():
            model.AddHint(b, 1 if (i, j) in used else 0)
        solver = cp_model.CpSolver()
        solver.parameters.num_workers = 8
        solver.parameters.random_seed = 1
        status = solver.Solve(model)
        if status != cp_model.OPTIMAL:
            return False
        opt_i = int(round(solver.ObjectiveValue()))
        return bool(cost_i <= opt_i)
    except Exception:
        return False
