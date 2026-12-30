"""Validator for vertex_cover.

The answer is a list/tuple/1-D array of distinct vertex indices in [0, n) (ints; integral floats
tolerated), in any order. Accept iff every edge {i, j} (A[i][j] = 1, i < j) has an endpoint in the
set and the set size equals the minimum vertex cover size, computed exactly with OR-Tools CP-SAT
(falling back to the reference's SAT binary search if CP-SAT does not prove optimality).
"""
import math

import numpy as np


def _min_cover_size(A):
    n = len(A)
    edges = [(i, j) for i in range(n) for j in range(i + 1, n) if A[i][j] == 1 or A[j][i] == 1]
    if not edges:
        return 0
    try:
        from ortools.sat.python import cp_model

        m = cp_model.CpModel()
        x = [m.NewBoolVar(f"x{i}") for i in range(n)]
        for i, j in edges:
            m.AddBoolOr([x[i], x[j]])
        m.Minimize(sum(x))
        s = cp_model.CpSolver()
        s.parameters.max_time_in_seconds = 120.0
        st = s.Solve(m)
        if st == cp_model.OPTIMAL:
            return int(round(s.ObjectiveValue()))
    except Exception:
        pass
    # fallback: reference-style SAT search with an at-most-k cardinality constraint
    from pysat.card import CardEnc, EncType
    from pysat.formula import CNF
    from pysat.solvers import Solver

    def feasible(k):
        cnf = CNF()
        for i, j in edges:
            cnf.append([i + 1, j + 1])
        cnf.extend(CardEnc.atmost(lits=[i + 1 for i in range(n)], bound=k, encoding=EncType.seqcounter).clauses)
        with Solver(name="Minicard") as sv:
            sv.append_formula(cnf)
            return sv.solve()

    lo, hi = 0, n  # lo infeasible (edges exist), hi feasible
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if feasible(mid):
            hi = mid
        else:
            lo = mid
    return hi


def _as_index(v):
    if isinstance(v, (bool, np.bool_)):
        return None
    if isinstance(v, (int, np.integer)):
        return int(v)
    if isinstance(v, (float, np.floating)):
        fv = float(v)
        if math.isfinite(fv) and fv == int(fv):
            return int(fv)
    return None


def is_solution(problem, solution) -> bool:
    try:
        A = [list(row) for row in problem]
        n = len(A)
        if solution is None or isinstance(solution, (str, bytes, dict, set, frozenset)):
            return False
        if isinstance(solution, np.ndarray) and solution.ndim != 1:
            return False
        try:
            seq = list(solution)
        except Exception:
            return False
        sel = []
        for v in seq:
            iv = _as_index(v)
            if iv is None or iv < 0 or iv >= n:
                return False
            sel.append(iv)
        if len(set(sel)) != len(sel):
            return False
        chosen = [False] * n
        for v in sel:
            chosen[v] = True
        for i in range(n):
            row = A[i]
            if chosen[i]:
                continue
            for j in range(i + 1, n):
                if (row[j] == 1 or A[j][i] == 1) and not chosen[j]:
                    return False
        return bool(len(sel) <= _min_cover_size(A))
    except Exception:
        return False
