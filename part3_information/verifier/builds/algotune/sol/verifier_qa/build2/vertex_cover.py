import numpy as np
from pysat.card import CardEnc, EncType
from pysat.solvers import Solver


def is_solution(problem, solution) -> bool:
    try:
        A=np.asarray(problem)
        n=len(A)
        if not isinstance(solution,(list,tuple,np.ndarray)): return False
        nodes=list(solution)
        if any(not isinstance(v,(int,float,np.integer,np.floating)) or not np.isfinite(v) or v!=int(v) or v<0 or v>=n for v in nodes):
            return False
        edges=[(i,j) for i in range(n) for j in range(i+1,n) if A[i,j]]
        selected=set(nodes)
        if any(i not in selected and j not in selected for i,j in edges): return False
        try:
            with Solver(name='Minicard') as solver:
                for i,j in edges: solver.add_clause([i+1,j+1])
                if len(nodes)>0:
                    card=CardEnc.atmost(lits=list(range(1,n+1)),bound=len(nodes)-1,encoding=EncType.seqcounter)
                    solver.append_formula(card.clauses)
                    return not solver.solve()
                return len(edges)==0
        except Exception:
            return len(nodes)==n
    except Exception:
        return False
