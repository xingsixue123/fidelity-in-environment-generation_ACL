import networkx as nx


def is_solution(problem, solution) -> bool:
    try:
        edges = solution['mst_edges']
        if not isinstance(edges, list) or any(not isinstance(e, list) or len(e) != 3 for e in edges):
            return False
        G = nx.Graph()
        G.add_nodes_from(range(problem['num_nodes']))
        for u,v,w in problem['edges']:
            G.add_edge(u,v,weight=w)
        ref = []
        for u,v,d in nx.minimum_spanning_edges(G, data=True):
            if u > v: u,v = v,u
            ref.append([u,v,d['weight']])
        ref.sort(key=lambda e:(e[0],e[1]))
        return edges == ref
    except Exception:
        return False
