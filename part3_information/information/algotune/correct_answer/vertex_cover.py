from ortools.sat.python import cp_model


class Solver:
    def solve(self, problem, **kwargs):
        A = problem
        n = len(A)
        edges = [
            (i, j)
            for i in range(n)
            for j in range(i + 1, n)
            if A[i][j] == 1 or A[j][i] == 1
        ]
        if not edges:
            return []

        # Minimum vertex cover: exact CP-SAT model.
        model = cp_model.CpModel()
        x = [model.NewBoolVar(f"x{i}") for i in range(n)]
        for i, j in edges:
            model.AddBoolOr([x[i], x[j]])
        model.Minimize(sum(x))

        solver = cp_model.CpSolver()
        status = solver.Solve(model)
        if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            return list(range(n))
        return [i for i in range(n) if solver.Value(x[i])]
