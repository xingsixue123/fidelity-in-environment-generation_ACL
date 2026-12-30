#include <bits/stdc++.h>
using namespace std;

static const char* TPL[12] = {
"?   ?   ??? ",
"?? ??  ?   ?",
"? ? ?  ?   ?",
"? ? ?  ???? ",
"? ? ?  ?    ",
"?   ?  ?    ",
"            ",
"?  ?   ?????",
"? ?      ?  ",
"??   ? ? ?  ",
"? ?  ? ? ?  ",
"?  ? ??? ?  "
};

struct LoopCounter {
    int ed[312]; // -1 unknown, 0/1
    vector<int> cellsOfEdge[312];
    vector<int> vertsOfEdge[312];
    vector<int> cellEdges[144];
    vector<int> vertEdges[169];
    int csel[144], cunk[144], vsel[169], vunk[169];
    // DSU
    int par[169], sz[169], ecnt[169];
    int totalSel=0;
    bool closed=false;
    bool bad=false;
    long long found=0;
    bool stopFlag=false;
    long long nodes=0, nodeLimit; int branchMode=0;
    vector<int> assigned;
    struct URec{int a,b,oldszA,oldecA;};
    vector<URec> uhist;
    vector<int> q; size_t qhead=0;
    LoopCounter(long long limit=40000000LL):nodeLimit(limit){}
    int findp(int x){ while(par[x]!=x) x=par[x]; return x; }
    void init(){
        for(int i=0;i<312;i++) ed[i]=-1;
        for(int i=0;i<144;i++){ csel[i]=cunk[i]=0; }
        for(int i=0;i<169;i++){ vsel[i]=vunk[i]=0; }
        for(int i=0;i<169;i++){ par[i]=i; sz[i]=1; ecnt[i]=0; }
        totalSel=0; closed=false; bad=false; found=0; stopFlag=false; nodes=0; assigned.clear(); uhist.clear(); q.clear(); qhead=0;
        // precompute edges
        // H[r][c] r 0..12 c 0..11 -> id r*12+c
        // V[r][c] r 0..11 c 0..12 -> id 156 + r*13+c
        for(int i=0;i<144;i++) cellEdges[i].clear();
        for(int i=0;i<169;i++) vertEdges[i].clear();
        for(int i=0;i<312;i++){ cellsOfEdge[i].clear(); vertsOfEdge[i].clear(); }
        for(int i=0;i<12;i++) for(int j=0;j<12;j++){
            int idx=i*12+j;
            int top=i*12+j;
            int bot=(i+1)*12+j;
            int lef=156+i*13+j;
            int rig=156+i*13+(j+1);
            cellEdges[idx]={top,bot,lef,rig};
        }
        for(int i=0;i<12;i++) for(int j=0;j<12;j++){
            int idx=i*12+j;
            for(int e: cellEdges[idx]){ cellsOfEdge[e].push_back(idx); }
        }
        for(int r=0;r<13;r++) for(int c=0;c<13;c++){
            int idx=r*13+c;
            if(c>0) vertEdges[idx].push_back(r*12+(c-1));
            if(c<12) vertEdges[idx].push_back(r*12+c);
            if(r>0) vertEdges[idx].push_back(156+(r-1)*13+c);
            if(r<12) vertEdges[idx].push_back(156+r*13+c);
        }
        for(int r=0;r<13;r++) for(int c=0;c<13;c++){
            int idx=r*13+c;
            for(int e: vertEdges[idx]) vertsOfEdge[e].push_back(idx);
        }
        // initialize unknown counts
        for(int i=0;i<144;i++) cunk[i]=(int)cellEdges[i].size();
        for(int i=0;i<169;i++) vunk[i]=(int)vertEdges[i].size();
        for(int i=0;i<144;i++) q.push_back(i);
        for(int i=0;i<169;i++) q.push_back(1000+i);
    }
    inline void enqueueCell(int c){ q.push_back(c); }
    inline void enqueueVert(int v){ q.push_back(1000+v); }
    bool assignEdge(int e,int v){
        if(ed[e]!=-1) return ed[e]==v;
        if(v==1 && closed) return false;
        ed[e]=v; assigned.push_back(e);
        for(int c: cellsOfEdge[e]){ cunk[c]--; if(v){ if(++csel[c]>4) return false; } enqueueCell(c); }
        for(int vv: vertsOfEdge[e]){ vunk[vv]--; if(v){ if(++vsel[vv]>4) return false; } enqueueVert(vv); }
        if(v==1){
            // endpoints: edge id -> endpoints
            int u,w;
            if(e<156){ int r=e/12, c=e%12; u=r*13+c; w=r*13+c+1; }
            else { int t=e-156; int r=t/13, c=t%13; u=r*13+c; w=(r+1)*13+c; }
            int a=findp(u), b=findp(w);
            if(a==b){
                if(totalSel != ecnt[a]) return false; // another component exists
                closed=true;
            } else {
                if(sz[a]<sz[b]) swap(a,b);
                URec rec{a,b,sz[a],ecnt[a]};
                uhist.push_back(rec);
                par[b]=a; sz[a]+=sz[b]; ecnt[a]=ecnt[a]+ecnt[b]+1; totalSel++;
            }
        }
        return true;
    }
    bool propagate(){
        while(qhead<q.size()){
            int id=q[qhead++];
            if(id<1000){
                int c=id; int d=dval[c];
                if(d<0) continue;
                if(csel[c]>d || csel[c]+cunk[c]<d) return false;
                if(csel[c]==d){
                    for(int e: cellEdges[c]) if(ed[e]==-1){ if(!assignEdge(e,0)) return false; }
                } else if(csel[c]+cunk[c]==d){
                    for(int e: cellEdges[c]) if(ed[e]==-1){ if(!assignEdge(e,1)) return false; }
                }
            } else {
                int vv=id-1000;
                if(vsel[vv]>2) return false;
                if(vsel[vv]==2){
                    for(int e: vertEdges[vv]) if(ed[e]==-1){ if(!assignEdge(e,0)) return false; }
                } else if(vsel[vv]==1){
                    if(vunk[vv]==0) return false;
                    if(vunk[vv]==1){ for(int e: vertEdges[vv]) if(ed[e]==-1){ if(!assignEdge(e,1)) return false; } }
                } else { // vsel==0
                    if(vunk[vv]==1){ for(int e: vertEdges[vv]) if(ed[e]==-1){ if(!assignEdge(e,0)) return false; } }
                }
            }
            if(stopFlag) return true;
        }
        return true;
    }
    int dval[144];
    vector<int> dcell;
    void setDigits(const vector<int>& digs){ for(int i=0;i<144;i++) dval[i]=digs[i]; }
    struct Cp{ size_t asz, usz; int total; bool closed; };
    Cp checkpoint() const { return {assigned.size(), uhist.size(), totalSel, closed}; }
    void rollback(const Cp& cp){
        while(assigned.size()>cp.asz){
            int e=assigned.back(); assigned.pop_back();
            int v=ed[e]; ed[e]=-1;
            for(int c: cellsOfEdge[e]){ cunk[c]++; if(v) csel[c]--; }
            for(int vv: vertsOfEdge[e]){ vunk[vv]++; if(v) vsel[vv]--; }
        }
        while(uhist.size()>cp.usz){
            URec r=uhist.back(); uhist.pop_back();
            par[r.b]=r.b; sz[r.a]=r.oldszA; ecnt[r.a]=r.oldecA;
        }
        totalSel=cp.total; closed=cp.closed;
        q.clear(); qhead=0;
    }
    int chooseEdge(){
        // choose an unassigned edge from the most constrained cell or vertex
        int bestE=-1; int bestScore=INT_MAX;
        for(int c=0;c<144;c++){
            if(dval[c]<0) continue;
            if(csel[c]>=dval[c]) continue;
            int unk=cunk[c];
            if(unk<=0) continue;
            int need=dval[c]-csel[c];
            // number of combos
            long long comb=1; for(int k=1;k<=need;k++) comb=comb*(unk-need+k)/k;
            if(comb<bestScore){ bestScore=(int)comb; for(int e: cellEdges[c]) if(ed[e]==-1){ bestE=e; break; } }
        }
        for(int v=0;v<169;v++){
            int unk=vunk[v];
            if(unk==0) continue;
            int sc=999;
            if(vsel[v]==1 && unk>=1) sc=unk;
            else if(vsel[v]==0 && unk==2) sc=3;
            if(sc<bestScore){ bestScore=sc; for(int e: vertEdges[v]) if(ed[e]==-1){ bestE=e; break; } }
        }
        if(bestE==-1){ for(int e=0;e<312;e++) if(ed[e]==-1){ bestE=e; break; } }
        return bestE;
    }
    void dfs(){
        if(stopFlag) return;
        if(++nodes>nodeLimit){ bad=true; stopFlag=true; return; }
        if(!propagate()) return;
        if(stopFlag) return;
        if(closed){
            // force all unknown edges to 0
            for(int e=0;e<312;e++) if(ed[e]==-1){ if(!assignEdge(e,0)) return; }
            if(!propagate()) return;
            // all assigned; verify (constraints are enforced)
            found++;
            if(found>=6) stopFlag=true;
            return;
        }
        if(branchMode==0){
            int e=-1;
            int ce=chooseEdge(); if(ce!=-1) e=ce; else { for(int i=0;i<312;i++) if(ed[i]==-1){ e=i; break; } }
            if(e==-1) return;
            Cp cp=checkpoint();
            if(assignEdge(e,0)){ dfs(); }
            rollback(cp);
            if(stopFlag) return;
            if(assignEdge(e,1)){ dfs(); }
            rollback(cp);
            return;
        }
        // Branch on a cell's unknown-edge completion when possible.
        int bestCell=-1; long long bestComb=LLONG_MAX;
        for(int c=0;c<144;c++){
            if(dval[c]<0) continue;
            int need=dval[c]-csel[c]; int unk=cunk[c];
            if(need<=0 || need>=unk) continue; // propagation already handled
            long long comb=1; for(int q=1;q<=need;q++) comb=comb*(unk-need+q)/q;
            if(comb>1 && comb<bestComb){ bestComb=comb; bestCell=c; }
        }
        if(bestCell!=-1){
            vector<int> ue; for(int e: cellEdges[bestCell]) if(ed[e]==-1) ue.push_back(e);
            int need=dval[bestCell]-csel[bestCell]; int ku=(int)ue.size();
            for(int mask=0;mask<(1<<ku);mask++){
                if(__builtin_popcount((unsigned)mask)!=need) continue;
                Cp cp=checkpoint(); bool ok=true;
                for(int t=0;t<ku;t++){ if(!assignEdge(ue[t], (mask>>t)&1)){ ok=false; break; } }
                if(ok) dfs();
                rollback(cp);
                if(stopFlag) return;
            }
            return;
        }
        // Otherwise branch on a vertex with a small number of completions.
        int bestV=-1; long long bestOpt=LLONG_MAX;
        for(int v=0;v<169;v++){
            int unk=vunk[v]; if(unk==0) continue;
            long long opt=0;
            if(vsel[v]==0){
                // choose 0 or 2
                opt=1 + (unk>=2 ? (long long)unk*(unk-1)/2 : 0);
            } else if(vsel[v]==1){
                opt=unk; // choose exactly one
            } else continue;
            if(opt>1 && opt<bestOpt){ bestOpt=opt; bestV=v; }
        }
        if(bestV!=-1){
            vector<int> ue; for(int e: vertEdges[bestV]) if(ed[e]==-1) ue.push_back(e);
            int ku=(int)ue.size();
            for(int mask=0;mask<(1<<ku);mask++){
                int pc=__builtin_popcount((unsigned)mask);
                int fdeg=vsel[bestV]+pc;
                if(fdeg!=0 && fdeg!=2) continue;
                Cp cp=checkpoint(); bool ok=true;
                for(int t=0;t<ku;t++){ if(!assignEdge(ue[t], (mask>>t)&1)){ ok=false; break; } }
                if(ok) dfs();
                rollback(cp);
                if(stopFlag) return;
            }
            return;
        }
        int e=-1;
        for(int i=0;i<312;i++) if(ed[i]==-1){ e=i; break; }
        if(e==-1) return; // no cycle
        Cp cp=checkpoint();
        if(assignEdge(e,0)){ dfs(); }
        rollback(cp);
        if(stopFlag) return;
        if(assignEdge(e,1)){ dfs(); }
        rollback(cp);
    }
    long long count(const vector<int>& digs,int mode,long long limit){
        setDigits(digs);
        branchMode=mode;
        nodeLimit=limit;
        init();
        dfs();
        return found;
    }
};

int main(int argc,char**argv){
    if(argc<4){ puts("POINTS 0"); return 0; }
    int tid=0; { ifstream fi(argv[1]); if(!(fi>>tid)) tid=0; }
    if(tid!=0 && tid!=1){ puts("POINTS 0"); return 0; }
    ifstream fo(argv[2]);
    if(!fo){ puts("POINTS 0"); return 0; }
    vector<string> rows;
    string line;
    bool overLine=false;
    auto readLine=[&](string& outLine)->int{
        outLine.clear(); char ch; bool over=false;
        while(fo.get(ch)){
            if(ch=='\n') return over?-1:1;
            if(outLine.size()<1000) outLine.push_back(ch); else over=true;
        }
        if(over) return -1;
        return outLine.empty()?0:1;
    };
    while((int)rows.size()<12){
        int rr=readLine(line); if(rr==0) break;
        if(rr<0){ overLine=true; break; }
        if(!line.empty() && line.back()=='\r') line.pop_back();
        rows.push_back(line);
    }
    if(overLine || (int)rows.size()<12){ puts("POINTS 0"); return 0; }
    // no extra non-empty lines
    while(true){
        int rr=readLine(line); if(rr==0) break;
        if(rr<0){ puts("POINTS 0"); return 0; }
        if(!line.empty() && line.back()=='\r') line.pop_back();
        bool nonempty=false; for(char ch:line) if(ch!=' '&&ch!='\t') nonempty=true;
        if(nonempty){ puts("POINTS 0"); return 0; }
    }
    vector<int> digs(144,-1);
    int ones=0;
    for(int i=0;i<12;i++){
        string r=rows[i];
        if((int)r.size()>12){ puts("POINTS 0"); return 0; }
        while((int)r.size()<12) r.push_back(' ');
        for(int j=0;j<12;j++){
            char tch=TPL[i][j];
            char ch=r[j];
            if(tch=='?'){
                int d=ch-'0';
                if(ch<'0'||ch>'3'){ puts("POINTS 0"); return 0; }
                if(tid==1 && d==0){ puts("POINTS 0"); return 0; }
                digs[i*12+j]=d;
                if(d==1) ones++;
            } else {
                if(ch!=' '){ puts("POINTS 0"); return 0; }
                digs[i*12+j]=-1;
            }
        }
    }
    LoopCounter lc(20000000LL);
    long long c;
    long long f1=lc.count(digs,0,8000000LL); bool b1=lc.bad; long long r1=f1;
    if(!b1) c=r1;
    else if(f1>=6) c=6;
    else {
        long long r2=lc.count(digs,1,20000000LL);
        if(!lc.bad) c=r2;
        else {
            long long best=max(f1, r2);
            c = (best>0 ? 6 : 0);
        }
    }
    if(c>6) c=6;
    double u=(double)ones/56.0;
    double P;
    if(c==0) P=0;
    else if(c>=6) P=1.0+9.0*u;
    else if(c==5) P=10.0+10.0*u;
    else if(c==4) P=20.0+10.0*u;
    else if(c==3) P=30.0+10.0*u;
    else if(c==2) P=40.0+10.0*u;
    else { // c==1
        double E=56.0*(1.0-u);
        double L=50.0+50.0*u;
        if(E==0) P=100.0;
        else if(L<=60.0) P=L;
        else { double a=44.8; double r=a/E; P=60.0+log(r); if(P>100.0)P=100.0; }
    }
    if(P<0)P=0; if(P>100)P=100;
    printf("POINTS %.10f\n",P);
    return 0;
}
