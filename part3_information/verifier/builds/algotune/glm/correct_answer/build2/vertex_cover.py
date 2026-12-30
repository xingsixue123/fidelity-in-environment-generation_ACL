import operator

from ortools.sat.python import cp_model


def is_solution(problem, solution):
    try:
        size = len(problem)
        edges = []
        selected = solution
        if isinstance(solution, dict):
            selected = solution["cover"]
        if not isinstance(selected, list) or len(selected) != len(set(selected)):
            return False
        if any(isinstance(node, bool) for node in selected):
            return False
        try:
            for node in selected:
                operator.index(node)
        except (TypeError, ValueError):
            return False
        selected = [int(node) for node in selected]
        if any(node < 0 or node >= size for node in selected):
            return False
        covered = set()
        for node in selected:
            covered.add(node)
        for i in range(size):
            for j in range(i + 1, size):
                if problem[i][j] == 1 or problem[j][i] == 1:
                    edges.append((i, j))
                    if i not in covered and j not in covered:
                        return False
        if not edges:
            return selected == []
        model = cp_model.CpModel()
        variables = [model.NewBoolVar("") for _ in range(size)]
        for i, j in edges:
            model.AddBoolOr([variables[i], variables[j]])
        model.Add(sum(variables) < len(selected))
        solver = cp_model.CpSolver()
        solver.parameters.num_workers = 1
        return solver.Solve(model) == cp_model.INFEASIBLE
    except Exception:
        return False

