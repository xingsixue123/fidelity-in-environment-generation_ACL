
import numpy as np
def _check(problem,solution):
    roots=np.asarray(solution,dtype=complex); ref=np.roots(np.asarray(problem,dtype=float))
    if roots.shape!=ref.shape or not np.isfinite(roots).all(): return False
    roots=sorted(roots,key=lambda z:(z.real,z.imag),reverse=True)
    ref=sorted(ref,key=lambda z:(z.real,z.imag),reverse=True)
    return all(abs(a-b)<=1e-6*max(1.,abs(b)) for a,b in zip(roots,ref))

def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
