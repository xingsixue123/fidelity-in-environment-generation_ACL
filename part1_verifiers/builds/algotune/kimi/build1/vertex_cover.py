import numpy as np
from pysat.card import CardEnc, EncType
from pysat.solvers import Solver


def _has_cover_of_size(adjacency, bound):
    size = len(adjacency)
    clauses = [[row + 1, column + 1] for row in range(size) for column in range(row + 1, size) if adjacency[row][column] != 0]
    clauses.extend(CardEnc.atmost(lits=list(range(1, size + 1)), bound=bound, encoding=EncType.seqcounter).clauses)
    with Solver(name="Minicard") as solver:
        solver.append_formula(clauses)
        return bool(solver.solve())


def is_solution(problem, solution) -> bool:
    try:
        adjacency = np.asarray(problem, dtype=int)
        if adjacency.ndim != 2 or adjacency.shape[0] != adjacency.shape[1]:
            return False
        if not isinstance(solution, (list, tuple, np.ndarray)):
            return False
        selected = []
        for vertex in solution:
            if isinstance(vertex, (bool, np.bool_)) or not isinstance(vertex, (int, np.integer)):
                return False
            selected.append(int(vertex))
        size = len(adjacency)
        if len(set(selected)) != len(selected) or any(vertex < 0 or vertex >= size for vertex in selected):
            return False
        chosen = set(selected)
        for row in range(size):
            for column in range(row + 1, size):
                if adjacency[row, column] != 0 and row not in chosen and column not in chosen:
                    return False
        if not selected:
            return not np.any(adjacency)
        lower, upper = -1, len(selected)
        while upper - lower > 1:
            middle = (lower + upper) // 2
            if _has_cover_of_size(adjacency, middle):
                upper = middle
            else:
                lower = middle
        return upper == len(selected)
    except Exception:
        return False
