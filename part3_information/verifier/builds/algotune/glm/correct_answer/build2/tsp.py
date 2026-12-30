from ortools.sat.python import cp_model


def is_solution(problem, solution):
    try:
        size = len(problem)
        if not isinstance(solution, list):
            return False
        if any(isinstance(node, bool) for node in solution):
            return False
        nodes = [int(node) for node in solution]
        if len(nodes) != size + 1 or nodes[0] != 0 or nodes[-1] != 0:
            return False
        if set(nodes[:-1]) != set(range(size)):
            return False
        edges = [(nodes[i], nodes[i + 1]) for i in range(len(nodes) - 1)]
        solution_cost = sum(int(problem[u][v]) for u, v in edges)
        model = cp_model.CpModel()
        x = {(i, j): model.NewBoolVar("") for i in range(size) for j in range(size) if i != j}
        model.AddCircuit([(i, j, variable) for (i, j), variable in x.items()])
        total_cost = sum(int(problem[i][j]) * variable for (i, j), variable in x.items())
        model.Add(total_cost < solution_cost)
        solver = cp_model.CpSolver()
        solver.parameters.num_workers = 1
        return solver.Solve(model) == cp_model.INFEASIBLE
    except Exception:
        return False

