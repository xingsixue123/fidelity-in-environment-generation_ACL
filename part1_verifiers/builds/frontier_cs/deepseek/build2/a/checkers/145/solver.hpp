#pragma once
#include <bits/stdc++.h>
using namespace std;

// Generic single-loop (Slitherlink-style) solution counter with a DFS +
// constraint propagation.  The whole configuration is a set of grid edges such
// that every vertex has degree 0 or 2 and the selected edges form exactly one
// non-empty simple cycle.  Clue cells prescribe the number of selected edges on
// their boundary; a digit of -1 means "no constraint".
struct LoopSolver {
    int R, C;
    int Hcnt, Ecnt;
    vector<int> vdeg;             // number of incident grid edges (unused)
    vector<vector<int>> vEdges;   // incident edges per vertex
    vector<array<int,4>> cEdges;  // 4 edges per cell
    vector<int> clue;             // per cell digit or -1
    vector<signed char> val;      // -1 unknown, 0, 1
    vector<int> cellK, cellU, vertK, vertU;
    // rollback DSU
    vector<int> par, dsz;
    vector<long long> compEdges;
    long long selEdges=0;
    bool cycleClosed=false;
    bool bad=false;
    deque<int> q;
    struct Change {
        int e;              // edge assigned
        signed char oldv;   // old value
        bool dsuUnion;      // did a union happen
        int child, root;    // union: child attached to root
        int oldRootSize;
        long long oldRootComp, oldChildComp;
        bool cycleChg;
        bool oldCycle;
        long long oldSel;
        bool compChgEdge;   // edge contributed to a component (cycle close also)
        int compRoot;
        long long oldCompVal;
    };
    vector<Change> trail;
    long long nodeBudget;
    long long nodes=0;
    chrono::steady_clock::time_point startTime;
    bool overflow=false;
    long long cap;

    LoopSolver(int r,int c):R(r),C(c){ setup(); }

    int vid(int r,int c) const { return r*(C+1)+c; }

    void setup(){
        Hcnt=(R+1)*C;
        Ecnt=Hcnt + R*(C+1);
        vEdges.assign((R+1)*(C+1), {});
        cEdges.assign(R*C, {-1,-1,-1,-1});
        auto addEdge=[&](int id,int r1,int c1,int r2,int c2){
            vEdges[vid(r1,c1)].push_back(id);
            vEdges[vid(r2,c2)].push_back(id);
        };
        // horizontal
        for(int r=0;r<=R;r++) for(int c=0;c<C;c++){
            int id=r*C+c;
            addEdge(id,r,c,r,c+1);
        }
        // vertical
        for(int r=0;r<R;r++) for(int c=0;c<=C;c++){
            int id=Hcnt + r*(C+1)+c;
            addEdge(id,r,c,r+1,c);
        }
        for(int i=0;i<R;i++) for(int j=0;j<C;j++){
            int hTop=i*C+j;
            int hBot=(i+1)*C+j;
            int vLeft=Hcnt + i*(C+1)+j;
            int vRight=Hcnt + i*(C+1)+j+1;
            cEdges[i*C+j]={hTop,hBot,vLeft,vRight};
        }
        int V=(R+1)*(C+1);
        par.resize(V); dsz.assign(V,1); compEdges.assign(V,0);
        for(int i=0;i<V;i++) par[i]=i;
        val.assign(Ecnt,-1);
        cellK.assign(R*C,0); cellU.assign(R*C,0);
        vertK.assign(V,0); vertU.assign(V,(int)vEdges[0].size());
        for(int v=0;v<V;v++) vertU[v]=(int)vEdges[v].size();
        for(int c=0;c<R*C;c++) cellU[c]=4;
    }
    int find(int x) const { while(par[x]!=x) x=par[x]; return x; }


    bool assign(int e,int v){
        if(val[e]!=-1){ return val[e]==v; }
        Change ch{}; ch.e=e; ch.oldv=-1; ch.dsuUnion=false; ch.cycleChg=false; ch.compChgEdge=false;
        val[e]=v;
        // update constraint counters
        // find incident cells/vertices by scanning is too slow; maintain edge-> cells/vertices maps
        for(int cv: eCells[e]){
            if(v==1){ cellK[cv]++; } else { }
            cellU[cv]--;
            q.push_back(cv);
        }
        for(int vv: eVerts[e]){
            if(v==1){ vertK[vv]++; } else { }
            vertU[vv]--;
            q.push_back(-1-vv);
        }
        if(v==1){
            ch.oldSel=selEdges;
            selEdges++;
            int a=eU[e], b=eV[e];
            int ra=find(a), rb=find(b);
            if(ra==rb){
                // closing a cycle
                if(cycleClosed){ // cannot add another edge
                    trail.push_back(ch);
                    bad=true; return false;
                }
                if(compEdges[ra] != selEdges-1){
                    // there are selected edges outside this component
                    trail.push_back(ch);
                    bad=true; return false;
                }
                cycleClosed=true;
                ch.cycleChg=true; ch.oldCycle=false;
                compEdges[ra]++;
                ch.compChgEdge=true; ch.compRoot=ra; ch.oldCompVal=compEdges[ra]-1;
            } else {
                // union by size
                if(dsz[ra] < dsz[rb]) swap(ra,rb);
                ch.dsuUnion=true; ch.child=rb; ch.root=ra;
                ch.oldRootSize=dsz[ra]; ch.oldChildComp=compEdges[rb];
                long long sum=compEdges[ra]+compEdges[rb]+1;
                ch.oldRootComp=compEdges[ra];
                par[rb]=ra; dsz[ra]+=dsz[rb];
                compEdges[ra]=sum;
            }
        }
        trail.push_back(ch);
        return true;
    }

    // maps from edge to incident cells/vertices
    vector<vector<int>> eCells, eVerts;
    vector<int> eU, eV;
    void buildMaps(){
        eCells.assign(Ecnt,{}); eVerts.assign(Ecnt,{});
        eU.assign(Ecnt,0); eV.assign(Ecnt,0);
        for(int i=0;i<R;i++) for(int j=0;j<C;j++){
            for(int e: cEdges[i*C+j]) eCells[e].push_back(i*C+j);
        }
        // de-duplicate cells per edge (an edge can border two cells)
        for(int e=0;e<Ecnt;e++){
            sort(eCells[e].begin(), eCells[e].end());
            eCells[e].erase(unique(eCells[e].begin(),eCells[e].end()),eCells[e].end());
        }
        // endpoints and vertices
        for(int r=0;r<=R;r++) for(int c=0;c<C;c++){
            int id=r*C+c; eU[id]=vid(r,c); eV[id]=vid(r,c+1);
        }
        for(int r=0;r<R;r++) for(int c=0;c<=C;c++){
            int id=Hcnt+r*(C+1)+c; eU[id]=vid(r,c); eV[id]=vid(r+1,c);
        }
        for(int e=0;e<Ecnt;e++){ eVerts[e]={eU[e],eV[e]}; }
    }

    void undo(size_t checkpoint){
        while(trail.size()>checkpoint){
            Change &ch=trail.back();
            int e=ch.e;
            // restore counters
            int v = val[e];
            if(v==1){
                for(int cv: eCells[e]) cellK[cv]--;
                for(int vv: eVerts[e]) vertK[vv]--;
            }
            for(int cv: eCells[e]) cellU[cv]++;
            for(int vv: eVerts[e]) vertU[vv]++;
            val[e]=-1;
            if(ch.compChgEdge){
                compEdges[ch.compRoot]=ch.oldCompVal;
            }
            if(ch.dsuUnion){
                par[ch.child]=ch.child;
                dsz[ch.root]=ch.oldRootSize;
                compEdges[ch.child]=ch.oldChildComp;
                compEdges[ch.root]=ch.oldRootComp;
            }
            if(ch.cycleChg){ cycleClosed=ch.oldCycle; }
            if(v==1) selEdges--;
            trail.pop_back();
        }
        q.clear(); bad=false;
    }

    bool propagate(){
        while(!q.empty()){
            int item=q.front(); q.pop_front();
            if(item>=0){
                int c=item;
                int d=clue[c];
                if(d<0) continue;
                if(cellK[c]>d || cellK[c]+cellU[c]<d){ bad=true; return false; }
                if(cycleClosed && cellK[c]!=d){ bad=true; return false; }
                if(cellK[c]==d){
                    if(cellU[c]>0){
                        for(int e: cEdges[c]) if(val[e]==-1){ if(!assign(e,0)) return false; }
                    }
                } else if(cellK[c]+cellU[c]==d){
                    for(int e: cEdges[c]) if(val[e]==-1){ if(!assign(e,1)) return false; }
                }
            } else {
                int vv=-1-item;
                int ku=vertK[vv], un=vertU[vv];
                if(cycleClosed){
                    if(ku==1 || ku>2){ bad=true; return false; }
                    continue;
                }
                if(ku>2){ bad=true; return false; }
                if(ku==2){
                    if(un>0) for(int e: vEdges[vv]) if(val[e]==-1){ if(!assign(e,0)) return false; }
                } else if(ku+un<2){
                    if(un>0) for(int e: vEdges[vv]) if(val[e]==-1){ if(!assign(e,0)) return false; }
                } else if(ku==1 && un==1){
                    for(int e: vEdges[vv]) if(val[e]==-1){ if(!assign(e,1)) return false; }
                } else if(ku==1 && un==0){
                    bad=true; return false;
                }
            }
        }
        return true;
    }

    bool finalValid(){
        for(int c=0;c<R*C;c++){
            if(clue[c]>=0){
                if(cellK[c]!=clue[c]) return false;
            }
        }
        int V=(R+1)*(C+1);
        for(int v=0;v<V;v++){
            if(vertK[v]!=0 && vertK[v]!=2) return false;
        }
        return cycleClosed;
    }

    int chooseEdge(){
        int bestCell=-1, bestScore=INT_MAX;
        for(int c=0;c<R*C;c++){
            if(clue[c]>=0 && cellU[c]>0 && cellK[c]<clue[c]){
                int sc=cellU[c];
                if(sc<bestScore){ bestScore=sc; bestCell=c; }
            }
        }
        if(bestCell>=0){
            int bestE=-1, bestC=-1;
            for(int e: cEdges[bestCell]){
                if(val[e]==-1){
                    // prefer edge that touches the most currently-selected edges (heuristic)
                    int adj=0;
                    for(int vv: eVerts[e]){
                        for(int f: vEdges[vv]) if(f!=e && val[f]==1) adj++;
                    }
                    if(adj>bestC){ bestC=adj; bestE=e; }
                }
            }
            if(bestE!=-1) return bestE;
        }
        int first=-1, adjE=-1;
        for(int e=0;e<Ecnt;e++) if(val[e]==-1){
            if(first==-1) first=e;
            bool adj=false;
            for(int vv: eVerts[e]) for(int f: vEdges[vv]) if(f!=e && val[f]==1){ adj=true; break; }
            if(adj){ adjE=e; break; }
        }
        if(adjE!=-1) return adjE;
        return first;
    }

    long long rec(){
        if(overflow) return cap;
        ++nodes;
        if(nodes > nodeBudget){ overflow=true; return cap; }
        if((nodes & 4095)==0){
            double el=chrono::duration<double>(chrono::steady_clock::now()-startTime).count();
            if(el>8.0){ overflow=true; return cap; }
        }
        if(!propagate()){ q.clear(); return 0; }
        if(cycleClosed){ return finalValid()?1:0; }
        int e=chooseEdge();
        if(e==-1) return 0;
        long long res=0;
        for(int v=1; v>=0; v--){
            size_t cp=trail.size();
            if(assign(e,v)){
                long long add=rec();
                res+=add;
            }
            undo(cp);
            if(res>=cap) return cap;
        }
        return res;
    }

    long long count(long long capIn, long long budget){
        cap=capIn; nodeBudget=budget; overflow=false; nodes=0;
        startTime=chrono::steady_clock::now();
        bad=false; q.clear();
        // initial propagation of unconstrained state
        long long r=rec();
        if(overflow) return cap;
        return min(r,cap);
    }

    void setClues(const vector<int>& cl){
        clue=cl;
        // reset all state
        fill(val.begin(),val.end(),-1);
        fill(cellK.begin(),cellK.end(),0);
        fill(cellU.begin(),cellU.end(),4);
        int V=(R+1)*(C+1);
        fill(vertK.begin(),vertK.end(),0);
        for(int v=0;v<V;v++) vertU[v]=(int)vEdges[v].size();
        for(int i=0;i<V;i++){ par[i]=i; dsz[i]=1; compEdges[i]=0; }
        selEdges=0; cycleClosed=false; trail.clear(); q.clear(); nodes=0; overflow=false; bad=false;
    }

    void finishSetup(){
        buildMaps();
    }
};
