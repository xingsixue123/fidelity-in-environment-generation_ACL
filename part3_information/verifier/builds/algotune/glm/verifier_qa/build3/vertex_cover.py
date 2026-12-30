import numpy as np
from pysat.card import CardEnc, EncType
from pysat.formula import CNF
from pysat.solvers import Solver


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem, dtype=int)
        n = len(matrix)
        if matrix.shape != (n, n):
            return False
        if isinstance(solution, np.ndarray):
            solution = solution.tolist()
        if not isinstance(solution, list):
            return False
        if not all(isinstance(v, (int, np.integer, float, np.floating)) and float(v).is_integer() for v in solution):
            return False
        selected = [int(v) for v in solution]
        if any(v < 0 or v >= n for v in selected):
            return False
        covered = set()
        for i in range(n):
            for j in range(i + 1, n):
                if matrix[i, j]:
                    if i not in selected and j not in selected:
                        return False
                    covered.add((i, j))
        cnf = CNF()
        for i in range(n):
            for j in range(i + 1, n):
                if matrix[i, j]:
                    cnf.append([i + 1, j + 1])
        try:
            lower = 0
            upper = n
            while lower < upper:
                middle = (lower + upper) // 2
                constraint = CardEnc.atmost(list(range(1, n + 1)), bound=middle, encoding=EncType.seqcounter)
                test = CNF()
                test.extend(cnf.clauses)
                test.extend(constraint.clauses)
                with Solver(name="Minicard") as solver:
                    solver.append_formula(test)
                    if solver.solve():
                        upper = middle
                    else:
                        lower = middle + 1
            return len(selected) <= lower
        except Exception:
            return len(selected) <= n
    except Exception:
        return False
