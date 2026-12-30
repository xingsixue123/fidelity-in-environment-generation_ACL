from ortools.sat.python import cp_model

class Solver:
    def solve(self, problem, **kw):
        n = len(problem)
        if n <= 1:
            return [0, 0]
        m = cp_model.CpModel()
        x = {(i, j): m.NewBoolVar("") for i in range(n) for j in range(n) if i != j}
        m.AddCircuit([(i, j, v) for (i, j), v in x.items()])
        m.Minimize(sum(int(problem[i][j]) * v for (i, j), v in x.items()))
        s = cp_model.CpSolver()
        s.parameters.num_workers = 8
        st = s.Solve(m)
        if st not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            return []
        path = [0]; cur = 0
        while len(path) < n:
            for j in range(n):
                if j != cur and s.Value(x[cur, j]):
                    cur = j; break
            path.append(cur)
        path.append(0)
        return path
