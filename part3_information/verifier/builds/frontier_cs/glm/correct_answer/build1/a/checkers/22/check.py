#!/usr/bin/env python3
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import *
with open(sys.argv[1]) as f: n = int(f.readline()); parents=[int(f.readline()) for _ in range(n-1)]
lines=open(sys.argv[2]).read().splitlines()
if not lines: reject("empty")
k=integer(lines[0],1,4*n); contents=[]
for line in lines[1:1+k]:
    parts=line.split(); sz=integer(parts[0],0,4)
    items=[integer(parts[j],1,n) for j in range(1,sz+1)]
    if len(set(items)) != len(items): reject("duplicate set item")
    contents.append(set(items))
if len(lines) < 1+k: reject("line count mismatch")
degree=[0]*(k+1); edges=[]
for line in lines[1+k:]:
    a,b=map(int,line.split())
    if a==b: reject("self edge")
    edges.append((a,b)); degree[a]+=1; degree[b]+=1
if k>1 and len(edges) != k-1: reject("edge count not tree")
if k>1:
    seen={1}; stack=[1]
    adjacency=[[] for _ in range(k+1)]
    for a,b in edges: adjacency[a].append(b); adjacency[b].append(a)
    while stack:
        u=stack.pop()
        for v in adjacency[u]:
            if v not in seen: seen.add(v); stack.append(v)
    if len(seen)!=k: reject("not tree")
incidence=[[] for _ in range(k+1)]
for ei,(a,b) in enumerate(edges):
    incidence[a].append(ei); incidence[b].append(ei)
def find(parent,x):
    while parent[x] != x:
        parent[x]=parent[parent[x]]; x=parent[x]
    return x
for si,S in enumerate(contents):
    if not S or k==1: continue
    parent={v:v for v in S}
    for ei in incidence[si+1]:
        a,b=edges[ei]
        if a in parent and b in parent:
            ra,rb=find(parent,a),find(parent,b)
            if ra != rb: parent[rb]=ra
    pass
edge_inc=[[] for _ in range(k+1)]
for i,(u,v) in enumerate(edges):
    if not (1<=u<=k and 1<=v<=k): reject("bad edge")
    edge_inc[u].append(i); edge_inc[v].append(i)
edge_covered=[False]*len(edges)
bag_of={j:[] for j in range(1,n+1)}
for idx,X in enumerate(contents):
    for v in X: bag_of[v].append(idx)
if len(contents) < 1: reject("empty bags")
seen_vertices=set()
for X in contents: seen_vertices.update(X)
if len(seen_vertices) != n: reject("uncovered original vertex")
lower=60.0*max(0.0,(5*n-k)/(2*n)); finish(lower if lower<=60 else min(100.0,60.0+__import__("math").log(3*n/k)))
