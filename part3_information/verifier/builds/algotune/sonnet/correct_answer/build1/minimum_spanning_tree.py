"""Validator for minimum_spanning_tree.

solution = {"mst_edges": [[u, v, w], ...]}.  Accepted iff the listed edges
  * are real edges of the input graph (either orientation; weight equal to the weight of that edge, 1e-9 tol),
  * contain no repeated edge and no cycle, and span the graph: n - c edges where c is the number of connected
    components (a spanning tree for a connected graph, a spanning forest otherwise),
  * have total weight equal (1e-9 relative/absolute) to the minimum spanning tree/forest weight (Kruskal).
Any minimum-weight tree is accepted (ties); the order of the list and the orientation u<v are not required.
"""
import numpy as np


def _find(par, a):
    while par[a] != a:
        par[a] = par[par[a]]
        a = par[a]
    return a


def _is_solution(problem, solution):
    try:
        n = int(problem["num_nodes"])
        edges = problem["edges"]
        if not isinstance(solution, dict) or "mst_edges" not in solution:
            return False
        sol = solution["mst_edges"]
        if isinstance(sol, np.ndarray):
            sol = sol.tolist()
        if not isinstance(sol, (list, tuple)):
            return False
        # graph edges: pair -> sorted list of weights
        gw = {}
        E = []
        for e in edges:
            u, v, w = int(e[0]), int(e[1]), float(e[2])
            if u == v:
                continue
            key = (u, v) if u < v else (v, u)
            gw.setdefault(key, []).append(w)
            E.append((w, key[0], key[1]))
        # Kruskal for the optimum and the number of components
        par = list(range(n))
        opt = 0.0
        cnt = 0
        for w, u, v in sorted(E):
            a, b = _find(par, u), _find(par, v)
            if a != b:
                par[a] = b
                opt += w
                cnt += 1
        if len(sol) != cnt:
            return False
        par = list(range(n))
        total = 0.0
        seen = set()
        for e in sol:
            if isinstance(e, np.ndarray):
                e = e.tolist()
            if not isinstance(e, (list, tuple)) or len(e) != 3:
                return False
            u, v, w = e
            for z in (u, v):
                if isinstance(z, (bool, str, bytes)) or float(z) != int(z):
                    return False
            if isinstance(w, (bool, str, bytes)):
                return False
            u, v, w = int(u), int(v), float(w)
            if not (0 <= u < n and 0 <= v < n) or u == v or not np.isfinite(w):
                return False
            key = (u, v) if u < v else (v, u)
            if key in seen or key not in gw:
                return False
            seen.add(key)
            cands = [x for x in gw[key] if abs(x - w) <= 1e-9 * max(1.0, abs(x))]
            if not cands:
                return False
            total += cands[0]
            a, b = _find(par, u), _find(par, v)
            if a == b:
                return False                       # cycle
            par[a] = b
        return bool(abs(total - opt) <= 1e-9 * max(1.0, abs(opt)))
    except Exception:
        return False


def _single_thread():
    try:
        from threadpoolctl import threadpool_limits
        return threadpool_limits(limits=1)
    except Exception:
        import contextlib
        return contextlib.nullcontext()


def is_solution(problem, solution):
    """Public entry point: never raises, runs BLAS/OpenMP single threaded (avoids thread oversubscription)."""
    try:
        try:
            ctx = _single_thread()
            ctx.__enter__()
        except Exception:
            ctx = None
        try:
            return bool(_is_solution(problem, solution))
        finally:
            if ctx is not None:
                try:
                    ctx.__exit__(None, None, None)
                except Exception:
                    pass
    except Exception:
        return False
