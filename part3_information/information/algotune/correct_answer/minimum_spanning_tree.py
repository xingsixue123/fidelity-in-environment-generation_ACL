class Solver:
    def solve(self, problem, **kw):
        n = problem["num_nodes"]
        edges = sorted(problem["edges"], key=lambda e: e[2])
        par = list(range(n))
        res = []
        for u, v, w in edges:
            a = u
            while par[a] != a:
                par[a] = par[par[a]]; a = par[a]
            b = v
            while par[b] != b:
                par[b] = par[par[b]]; b = par[b]
            if a != b:
                par[a] = b
                res.append([u, v, w] if u <= v else [v, u, w])
                if len(res) == n - 1:
                    break
        res.sort(key=lambda e: (e[0], e[1]))
        return {"mst_edges": res}
