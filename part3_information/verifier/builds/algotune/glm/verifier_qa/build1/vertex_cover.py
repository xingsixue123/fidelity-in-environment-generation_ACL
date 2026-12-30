from pysat.card import CardEnc, EncType
from pysat.formula import CNF
from pysat.solvers import Solver


def is_solution(problem, solution):
    try:
        n = len(problem)
        if not isinstance(solution, (list, tuple)):
            return False
        selected = []
        for value in solution:
            if isinstance(value, bool):
                return False
            if isinstance(value, float) and value.is_integer():
                value = int(value)
            if not isinstance(value, int) or value < 0 or value >= n:
                return False
            selected.append(value)
        covered = set()
        for i in range(n):
            for j in range(i + 1, n):
                if problem[i][j] == 1:
                    if i not in selected and j not in selected:
                        return False
                    covered.add((i, j))
        low, high = 0, n
        optimum = n
        while low < high:
            mid = (low + high) // 2
            cnf = CNF()
            for i in range(n):
                for j in range(i + 1, n):
                    if problem[i][j] == 1:
                        cnf.append([i + 1, j + 1])
            cnf.extend(CardEnc.atmost(list(range(1, n + 1)), bound=mid, encoding=EncType.seqcounter).clauses)
            with Solver(name="Minicard") as solver:
                solver.append_formula(cnf)
                if solver.solve():
                    high = mid
                    optimum = mid
                else:
                    low = mid + 1
        return len(selected) == optimum
    except Exception:
        return False
