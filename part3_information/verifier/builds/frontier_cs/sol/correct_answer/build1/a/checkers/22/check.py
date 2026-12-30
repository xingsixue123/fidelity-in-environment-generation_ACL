import sys
from array import array
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import *


def check(inp, out, ref):
    a = Reader(tokens(inp))
    n = a.int()
    parent = [0, 0] + [a.int(1, i-1) for i in range(2, n+1)]
    a.end()
    degree = [0]*(n+1)
    required = set()
    for i in range(2, n+1):
        p = parent[i]
        degree[p] += 1
        degree[i] += 1
        required.add((p, i) if p < i else (i, p))
    leaves = [i for i in range(1, n+1) if degree[i] == 1]
    for i, u in enumerate(leaves):
        v = leaves[(i+1) % len(leaves)]
        required.add((min(u,v), max(u,v)))
    ans = Reader(tokens(out, 18_000_000))
    k = ans.int(1, 4*n)
    bags = []
    occurrences = array('I', [0])*(n+1)
    shared_edges = array('I', [0])*(n+1)
    for _ in range(k):
        size = ans.int(0, 4)
        bag = tuple(ans.int(1, n) for _ in range(size))
        if len(set(bag)) != size:
            raise Invalid()
        bags.append(bag)
        for v in bag:
            occurrences[v] += 1
        for i in range(size):
            for j in range(i+1, size):
                u, v = bag[i], bag[j]
                required.discard((min(u,v), max(u,v)))
    if required or any(occurrences[i] == 0 for i in range(1, n+1)):
        raise Invalid()
    dsu = array('I', range(k))
    def root(x):
        while dsu[x] != x:
            dsu[x] = dsu[dsu[x]]
            x = dsu[x]
        return x
    for _ in range(k-1):
        u, v = ans.int(1, k)-1, ans.int(1, k)-1
        ru, rv = root(u), root(v)
        if ru == rv:
            raise Invalid()
        dsu[ru] = rv
        for x in bags[u]:
            if x in bags[v]:
                shared_edges[x] += 1
    ans.end()
    if any(shared_edges[i] != occurrences[i]-1 for i in range(1, n+1)):
        raise Invalid()
    return min_score(k, 3*n, 60*max(0, (5*n-k)/(2*n)))


run(check)
