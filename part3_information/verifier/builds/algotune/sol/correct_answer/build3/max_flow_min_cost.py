import numpy as np
import networkx as nx

def is_solution(problem, solution) -> bool:
    try:
        cap=np.asarray(problem['capacity'],dtype=float); cost=np.asarray(problem['cost'],dtype=float); f=np.asarray(solution,dtype=float)
        n=len(cap); s=int(problem['s']); t=int(problem['t'])
        if f.shape!=(n,n) or not np.all(np.isfinite(f)) or np.any(f < -1e-8) or np.any(f>cap+1e-8): return False
        if np.any(np.abs(f[cap==0])>1e-8): return False
        balance=f.sum(axis=1)-f.sum(axis=0)
        mask=np.ones(n,dtype=bool); mask[[s,t]]=False
        if np.any(np.abs(balance[mask])>1e-7) or abs(balance[s]+balance[t])>1e-7 or balance[s]<-1e-7: return False
        g=nx.DiGraph(); g.add_nodes_from(range(n))
        for i,j in zip(*np.where(cap>0)): g.add_edge(int(i),int(j),capacity=cap[i,j],weight=cost[i,j])
        opt=nx.max_flow_min_cost(g,s,t)
        value=sum(opt[s].values()); objective=sum(cost[i,j]*v for i,row in opt.items() for j,v in row.items())
        return bool(abs(balance[s]-value)<=1e-7*max(1.,value) and abs(np.sum(cost*f)-objective)<=1e-6*max(1.,objective))
    except Exception: return False
