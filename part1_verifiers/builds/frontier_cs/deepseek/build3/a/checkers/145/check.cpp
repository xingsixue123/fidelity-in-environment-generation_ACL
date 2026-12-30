#include <bits/stdc++.h>
using namespace std;

static const char* TEMPLATE[12] = {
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

struct TrailEntry { int e; int val; };
struct DSUChange { int root, child, oldSizeRoot, oldActive; unsigned char oldHasRoot, oldHasChild; };

struct Solver {
    static const int SZ=12;
    static const int VN=13*13;
    static const int CN=12*12;
    static const int EN=312;
    int eu[EN], ev[EN];
    vector<int> edgeCells[EN]; // cell ids 0..143
    vector<int> vEdges[VN];
    vector<int> cEdges[CN];
    int clue[CN];
    bool isClue[CN];
    int state[EN];
    int vsel[VN], vund[VN];
    int csel[CN], cund[CN];

    // rollback DSU
    vector<int> par, sz;
    vector<unsigned char> has;
    vector<DSUChange> hist;
    int activeComps=0;

    bool cycleFormed=false;
    int selectedEdges=0;
    vector<TrailEntry> trail;
    chrono::steady_clock::time_point deadline;
    bool aborted=false;

    void init() {
        for (int i=0;i<CN;i++){ isClue[i]=false; clue[i]=0; }
        for (int i=0;i<VN;i++) vEdges[i].clear();
        for (int i=0;i<CN;i++) cEdges[i].clear();
        int id=0;
        for (int r=0;r<13;r++) for (int c=0;c<12;c++) {
            int v1=r*13+c, v2=r*13+c+1;
            eu[id]=v1; ev[id]=v2;
            if (r>0) { int cell=(r-1)*12+c; edgeCells[id].push_back(cell); cEdges[cell].push_back(id); }
            if (r<12) { int cell=r*12+c; edgeCells[id].push_back(cell); cEdges[cell].push_back(id); }
            vEdges[v1].push_back(id); vEdges[v2].push_back(id);
            id++;
        }
        for (int r=0;r<12;r++) for (int c=0;c<13;c++) {
            int v1=r*13+c, v2=(r+1)*13+c;
            eu[id]=v1; ev[id]=v2;
            if (c>0) { int cell=r*12+(c-1); edgeCells[id].push_back(cell); cEdges[cell].push_back(id); }
            if (c<12) { int cell=r*12+c; edgeCells[id].push_back(cell); cEdges[cell].push_back(id); }
            vEdges[v1].push_back(id); vEdges[v2].push_back(id);
            id++;
        }
        assert(id==EN);
        par.resize(VN); sz.resize(VN); has.assign(VN,0);
        for (int i=0;i<VN;i++){par[i]=i;sz[i]=1;}
        activeComps=0;
        for (int i=0;i<EN;i++) state[i]=-1;
        for (int i=0;i<VN;i++){vsel[i]=0;vund[i]=(int)vEdges[i].size();}
        for (int i=0;i<CN;i++){csel[i]=0;cund[i]=4;}
        hist.clear(); trail.clear();
        cycleFormed=false; selectedEdges=0;
    }
    int findp(int x){ while(par[x]!=x) x=par[x]; return x; }

    bool applyEdge(int e, int val, vector<int>& q, vector<int>& qused) {
        if (state[e]!=-1) return state[e]==val;
        if (val==1 && cycleFormed) return false;
        state[e]=val;
        trail.push_back({e,val});
        if (val==1) selectedEdges++;
        int a=eu[e], b=ev[e];
        if (val==1) { vsel[a]++; vsel[b]++; } 
        vund[a]--; vund[b]--;
        auto pushv=[&](int v){ q.push_back(v); qused.push_back(v); };
        pushv(a); pushv(b);
        for (int cell : edgeCells[e]) {
            if (isClue[cell]) {
                if (val==1) csel[cell]++;
                cund[cell]--;
                q.push_back(VN+cell); qused.push_back(VN+cell);
            }
            // non-clue cells need no constraints
        }
        if (val==1) {
            int ra=findp(a), rb=findp(b);
            if (ra==rb) {
                if (activeComps!=1) return false;
                cycleFormed=true;
                // all other undecided edges must be 0
                for (int ee=0; ee<EN; ee++) {
                    if (state[ee]==-1) {
                        if (!applyEdge(ee,0,q,qused)) return false;
                    }
                }
            } else {
                int oldActive=activeComps;
                unsigned char hra=has[ra], hrb=has[rb];
                activeComps = activeComps - (hra?1:0) - (hrb?1:0) + 1;
                int root=ra, child=rb;
                if (sz[root] < sz[child]) swap(root,child);
                int oldSizeRoot=sz[root];
                hist.push_back({root,child,oldSizeRoot,oldActive,has[root],has[child]});
                par[child]=root;
                sz[root]+=sz[child];
                has[root]=1;
            }
        }
        return true;
    }

    void rollback(int trailMark, int histMark, bool oldCycle, int oldSel) {
        while ((int)trail.size()>trailMark) {
            TrailEntry t=trail.back(); trail.pop_back();
            int e=t.e, val=t.val;
            state[e]=-1;
            int a=eu[e], b=ev[e];
            if (val==1) { vsel[a]--; vsel[b]--; }
            vund[a]++; vund[b]++;
            for (int cell : edgeCells[e]) if (isClue[cell]) {
                if (val==1) csel[cell]--;
                cund[cell]++;
            }
            if (val==1) selectedEdges--;
        }
        while ((int)hist.size()>histMark) {
            DSUChange d=hist.back(); hist.pop_back();
            par[d.child]=d.child;
            sz[d.root]=d.oldSizeRoot;
            has[d.root]=d.oldHasRoot;
            has[d.child]=d.oldHasChild;
            activeComps=d.oldActive;
        }
        cycleFormed=oldCycle;
        selectedEdges=oldSel;
    }

    bool processQueue(vector<int>& q) {
        while (!q.empty()) {
            int id=q.back(); q.pop_back();
            if (id < VN) {
                int v=id;
                int sel=vsel[v], und=vund[v];
                if (sel>2) return false;
                if (sel==0) {
                    if (und<2) {
                        for (int e : vEdges[v]) if (state[e]==-1) { vector<int> dummy; vector<int> d2; if(!applyEdge(e,0,q,d2)) return false; }
                    }
                } else if (sel==1) {
                    if (und==0) return false;
                    if (und==1) {
                        for (int e : vEdges[v]) if (state[e]==-1) { vector<int> d2; if(!applyEdge(e,1,q,d2)) return false; break; }
                    }
                } else if (sel==2) {
                    for (int e : vEdges[v]) if (state[e]==-1) { vector<int> d2; if(!applyEdge(e,0,q,d2)) return false; }
                }
            } else {
                int cell=id-VN;
                if (!isClue[cell]) continue;
                int d=clue[cell], sel=csel[cell], und=cund[cell];
                if (sel>d) return false;
                if (sel+und<d) return false;
                if (sel==d) {
                    for (int e : cEdges[cell]) if (state[e]==-1) { vector<int> d2; if(!applyEdge(e,0,q,d2)) return false; }
                } else if (sel+und==d) {
                    for (int e : cEdges[cell]) if (state[e]==-1) { vector<int> d2; if(!applyEdge(e,1,q,d2)) return false; }
                }
            }
        }
        return true;
    }

    bool assignAndPropagate(int e,int val){
        vector<int> q, qd;
        if(!applyEdge(e,val,q,qd)) return false;
        return processQueue(q);
    }
    bool initialPropagate(){
        vector<int> q;
        for(int i=0;i<VN;i++) q.push_back(i);
        for(int c=0;c<CN;c++) if(isClue[c]) q.push_back(VN+c);
        return processQueue(q);
    }

    bool assignMany(const vector<pair<int,int>>& as){
        vector<int> q, qd;
        for(auto &pr: as){
            if(!applyEdge(pr.first,pr.second,q,qd)) return false;
        }
        return processQueue(q);
    }

    long long dfs(long long cap){
        if(aborted) return 0;
        if(cap<=0) return 0;
        if(chrono::steady_clock::now() > deadline){ aborted=true; return 0; }
        // pick the constraint with the fewest satisfying completions (>1)
        int bestType=-1,bestId=-1; long long bestOpts=LLONG_MAX;
        for(int v=0;v<VN;v++){
            if(vsel[v]==0){
                if(vund[v]>=2){
                    long long u=vund[v]; long long opts=1 + u*(u-1)/2;
                    if(opts>1 && opts<bestOpts){bestOpts=opts;bestType=0;bestId=v;}
                }
            } else if(vsel[v]==1){
                if(vund[v]>=2){
                    long long opts=vund[v];
                    if(opts<bestOpts){bestOpts=opts;bestType=0;bestId=v;}
                }
            }
        }
        for(int c=0;c<CN;c++) if(isClue[c]){
            int rem=clue[c]-csel[c];
            if(rem<0) return 0;
            if(rem<=cund[c]){
                int u=cund[c];
                long long opts=1;
                if(rem<=u){
                    // C(u,rem)
                    opts=1;
                    for(int i=0;i<rem;i++){ opts*= (u-i); opts/=(i+1); }
                }
                if(opts>1 && opts<bestOpts){bestOpts=opts;bestType=1;bestId=c;}
            }
        }
        auto runBranch=[&](const vector<pair<int,int>>& as)->long long{
            if(aborted) return 0;
            int tm=(int)trail.size(), hm=(int)hist.size();
            bool oc=cycleFormed; int os=selectedEdges;
            long long add=0;
            if(assignMany(as)) add=dfs(cap);
            rollback(tm,hm,oc,os);
            return add;
        };
        long long total=0;
        if(bestType==0){
            int v=bestId;
            vector<int> U;
            for(int e:vEdges[v]) if(state[e]==-1) U.push_back(e);
            if(vsel[v]==0){
                // all zero
                vector<pair<int,int>> as;
                for(int e:U) as.push_back({e,0});
                total += runBranch(as);
                if(total>=cap) return total;
                // pairs one
                for(int i=0;i<(int)U.size() && total<cap;i++) for(int j=i+1;j<(int)U.size() && total<cap;j++){
                    vector<pair<int,int>> a2;
                    for(int k=0;k<(int)U.size();k++) a2.push_back({U[k], (k==i||k==j)?1:0});
                    total += runBranch(a2);
                    if(aborted) return total;
                }
            } else { // vsel==1, choose exactly one
                for(int i=0;i<(int)U.size() && total<cap;i++){
                    vector<pair<int,int>> a2;
                    for(int k=0;k<(int)U.size();k++) a2.push_back({U[k], (k==i)?1:0});
                    total += runBranch(a2);
                }
            }
            return total;
        } else if(bestType==1){
            int c=bestId;
            vector<int> U;
            for(int e:cEdges[c]) if(state[e]==-1) U.push_back(e);
            int k=clue[c]-csel[c];
            int u=(int)U.size();
            if(k<0||k>u) return 0;
            if(k==0){
                vector<pair<int,int>> as;
                for(int e:U) as.push_back({e,0});
                return runBranch(as);
            }
            // enumerate subsets of size k
            vector<int> comb(k);
            function<void(int,int)> rec = [&](int pos,int startIdx){
                if(total>=cap) return;
                if(pos==k){
                    vector<pair<int,int>> as;
                    vector<char> chosen(u,0);
                    for(int x:comb) chosen[x]=1;
                    for(int i=0;i<u;i++) as.push_back({U[i], chosen[i]?1:0});
                    total += runBranch(as);
                    if(aborted) return;
                    return;
                }
                for(int i=startIdx;i<=u-(k-pos);i++){ comb[pos]=i; rec(pos+1,i+1); if(total>=cap)break; }
            };
            rec(0,0);
            return total;
        }
        // fallback: no branching constraint, all remaining undecided edges are free (should not happen)
        int e=-1;
        for(int i=0;i<EN;i++) if(state[i]==-1){e=i;break;}
        if(e<0) return (cycleFormed && selectedEdges>0)?1:0;
        total += runBranch({{e,1}});
        if(!aborted && total<cap) total += runBranch({{e,0}});
        return total;
    }
};


// Exact transfer DP over vertex rows.  Returns the number of loops capped at 6,
// or -1 if the deadline expires before completion.
static long long countLoopsDP(const bool isClue[144], const int clue[144],
                              chrono::steady_clock::time_point deadline) {
    auto makekey=[](uint32_t br,int ph,bool cl)->uint64_t{
        return (uint64_t)br | ((uint64_t)ph<<26) | ((uint64_t)(cl?1:0)<<38);
    };
    auto decode=[](uint64_t k,uint32_t &br,int &ph,bool &cl){
        br=(uint32_t)(k&((1u<<26)-1)); ph=(int)((k>>26)&0xFFF); cl=((k>>38)&1)!=0;
    };
    int needMask[13]={0};
    for(int r=0;r<12;r++) for(int c=0;c<12;c++) if(isClue[r*12+c]) needMask[r]|=1<<c;

    struct BrInfo { int U[13]; vector<pair<int,int>> pairs; };
    unordered_map<uint32_t,BrInfo> brcache;
    unordered_map<uint64_t,int> cur,nxt;
    cur.reserve(8192); cur.max_load_factor(0.7f);
    cur.emplace(makekey(0,0,false),1);
    for(int r=0;r<13;r++){
        if(chrono::steady_clock::now()>deadline) return -1;
        nxt.clear(); nxt.reserve(min<size_t>(2000000, cur.size()*2+1000)); nxt.max_load_factor(0.7f);
        long long stateSeen=0;
        for(auto &kv:cur){
            if(((++stateSeen)&1023)==0 && chrono::steady_clock::now()>deadline) return -1;
            uint64_t key=kv.first; int cnt=kv.second;
            uint32_t br; int prevH; bool closed; decode(key,br,prevH,closed);
            BrInfo *info;
            auto itc=brcache.find(br);
            if(itc==brcache.end()){
                BrInfo bi;
                for(int c=0;c<13;c++){ int code=(br>>(2*c))&3; bi.U[c]=(code!=0); }
                vector<int> st; bool ok=true;
                for(int c=0;c<13;c++){
                    int code=(br>>(2*c))&3;
                    if(code==1) st.push_back(c);
                    else if(code==2){ if(st.empty()){ok=false;break;} int a=st.back();st.pop_back();bi.pairs.push_back({a,c}); }
                    else if(code!=0){ok=false;break;}
                }
                if(!st.empty()) ok=false;
                if(!ok) bi.pairs.clear();
                info=&(brcache[br]=std::move(bi));
            } else info=&itc->second;
            const int *U=info->U;
            if(closed){
                if(br!=0) continue;
                bool good=true;
                if(r>=1) for(int c=0;c<12;c++) if(isClue[(r-1)*12+c]){
                    int sum=(prevH>>c)&1;
                    if(sum!=clue[(r-1)*12+c]){good=false;break;}
                }
                if(!good) continue;
                uint64_t nk=makekey(0,0,true);
                auto &v=nxt[nk]; v=min(6,v+cnt);
                continue;
            }
            auto rec = [&](auto&& self,int c,int hprev,int hmask,int dmask)->void{
                if(c==12){
                    int base=U[12]+hprev; int d;
                    if(base==0||base==2) d=0; else if(base==1) d=1; else return;
                    if(r==12 && d) return;
                    int H=hmask; int D=dmask | (d<<12);
                    static __thread int adjv[26][8]; static __thread int adjd[26]; static __thread int deg[26];
                    static __thread int termCol[26]; static __thread int termId[13];
                    for(int i=0;i<26;i++){adjd[i]=0;deg[i]=0;termCol[i]=-1;}
                    for(int i=0;i<13;i++) termId[i]=-1;
                    int nn=13;
                    for(int c2=0;c2<13;c2++) if(D&(1<<c2)){ termId[c2]=nn; termCol[nn]=c2; nn++; }
                    auto add=[&](int a,int b){ if(adjd[a]<8&&adjd[b]<8){ adjv[a][adjd[a]++]=b; adjv[b][adjd[b]++]=a; deg[a]++;deg[b]++; } };
                    for(int c2=0;c2<13;c2++) if(D&(1<<c2)) add(c2,termId[c2]);
                    for(int c2=0;c2<12;c2++) if(H&(1<<c2)) add(c2,c2+1);
                    for(auto &pr:info->pairs) add(pr.first,pr.second);
                    char vis[26]={0}; int stackv[26]; int cycleCount=0;
                    int npA[13],npB[13],np=0; bool bad=false;
                    for(int st=0;st<nn;st++) if(!vis[st] && deg[st]>0){
                        int sp=0; stackv[sp++]=st; vis[st]=1; int terms[4]; int nt=0;
                        while(sp){
                            int v=stackv[--sp];
                            if(v>=13){ if(nt<4) terms[nt]=v; nt++; }
                            for(int ii=0;ii<adjd[v];ii++){ int w=adjv[v][ii]; if(!vis[w]){vis[w]=1;stackv[sp++]=w;} }
                        }
                        if(nt==0) cycleCount++;
                        else if(nt==2){ int a=termCol[terms[0]],b=termCol[terms[1]]; if(a>b)swap(a,b); if(np<13){npA[np]=a;npB[np]=b;np++;} }
                        else { bad=true; break; }
                    }
                    if(bad) return;
                    if(cycleCount>1) return;
                    if(cycleCount==1){
                        if(np>0) return;
                        uint64_t nk=makekey(0,H&needMask[r],true);
                        auto &v=nxt[nk]; v=min(6,v+cnt);
                    } else {
                        int at[13]; for(int i=0;i<13;i++) at[i]=-1; bool valid=true;
                        for(int i=0;i<np;i++){ int a=npA[i],b=npB[i]; if(at[a]!=-1||at[b]!=-1){valid=false;break;} at[a]=b;at[b]=a; }
                        if(!valid) return;
                        uint32_t nbr=0; int st2[13]; int sp2=0;
                        for(int c2=0;c2<13;c2++){
                            if(at[c2]==-1) continue;
                            if(at[c2]>c2){ st2[sp2++]=c2; nbr|=(1u<<(2*c2)); }
                            else { if(sp2==0||st2[sp2-1]!=at[c2]){valid=false;break;} sp2--; nbr|=(2u<<(2*c2)); }
                        }
                        if(!valid||sp2!=0) return;
                        uint64_t nk=makekey(nbr,H&needMask[r],false);
                        auto &v=nxt[nk]; v=min(6,v+cnt);
                    }
                    return;
                }
                int base=U[c]+hprev;
                int opts[2][2]; int no=0;
                if(r==12){
                    if(base==0){opts[0][0]=0;opts[0][1]=0;no=1;}
                    else if(base==1){opts[0][0]=1;opts[0][1]=0;no=1;}
                    else if(base==2){opts[0][0]=0;opts[0][1]=0;no=1;}
                    else return;
                } else {
                    if(base==0){opts[0][0]=0;opts[0][1]=0;opts[1][0]=1;opts[1][1]=1;no=2;}
                    else if(base==1){opts[0][0]=1;opts[0][1]=0;opts[1][0]=0;opts[1][1]=1;no=2;}
                    else if(base==2){opts[0][0]=0;opts[0][1]=0;no=1;}
                    else return;
                }
                for(int oi=0;oi<no;oi++){
                    int h=opts[oi][0],d=opts[oi][1];
                    if(r>=1 && isClue[(r-1)*12+c]){
                        int sum=((prevH>>c)&1)+h+U[c]+U[c+1];
                        if(sum!=clue[(r-1)*12+c]) continue;
                    }
                    self(self,c+1,h,hmask|(h<<c),dmask|(d<<c));
                }
            };
            rec(rec,0,0,0,0);
        }
        cur.swap(nxt);
    }
    long long total=0;
    for(auto &kv:cur){ uint32_t br;int ph;bool cl; decode(kv.first,br,ph,cl); if(cl&&br==0) total+=kv.second; }
    return min<long long>(total,6);
}

int main(int argc,char**argv){
    if(argc<3){ cout<<"POINTS 0\n"; return 0; }
    ifstream fin(argv[1]);
    int mode;
    if(!(fin>>mode)){ cout<<"POINTS 0\n"; return 0; }
    if(mode!=0 && mode!=1){ cout<<"POINTS 0\n"; return 0; }
    ifstream fout(argv[2]);
    vector<string> out;
    string line;
    while((int)out.size()<12 && getline(fout,line)){
        if(!line.empty() && line.back()=='\r') line.pop_back();
        out.push_back(line);
    }
    if((int)out.size()!=12){ cout<<"POINTS 0\n"; return 0; }
    Solver S; S.init();
    int ones=0;
    for(int r=0;r<12;r++){
        if((int)out[r].size()!=12){ cout<<"POINTS 0\n"; return 0; }
        for(int c=0;c<12;c++){
            char t=TEMPLATE[r][c];
            char ch=out[r][c];
            if(t=='?'){
                if(ch<'0'||ch>'3'){ cout<<"POINTS 0\n"; return 0; }
                if(mode==1 && ch=='0'){ cout<<"POINTS 0\n"; return 0; }
                int cell=r*12+c;
                S.isClue[cell]=true; S.clue[cell]=ch-'0';
                if(ch=='1') ones++;
            } else {
                if(ch!=' '){ cout<<"POINTS 0\n"; return 0; }
            }
        }
    }
    auto t0 = chrono::steady_clock::now();
    S.deadline = t0 + chrono::milliseconds(3500);
    long long c = 0;
    if(S.initialPropagate()) c = S.dfs(6);
    if(S.aborted){
        bool isc[144]; int cl[144];
        for(int r=0;r<12;r++) for(int cc=0;cc<12;cc++){ isc[r*12+cc]=S.isClue[r*12+cc]; cl[r*12+cc]=S.clue[r*12+cc]; }
        long long dpc = countLoopsDP(isc, cl, t0 + chrono::milliseconds(8500));
        if(dpc>=0) c=dpc;
    }
    if(c>6) c=6;
    double u = (double)ones/56.0;
    double P;
    if(c==0) P=0;
    else if(c>=6) P=1.0+9.0*u;
    else if(c==5) P=10.0+10.0*u;
    else if(c==4) P=20.0+10.0*u;
    else if(c==3) P=30.0+10.0*u;
    else if(c==2) P=40.0+10.0*u;
    else { // c==1
        double Edef = 56.0*(1.0-u);
        double a=44.8;
        double L=50.0+50.0*u;
        if(Edef==0.0) P=100.0;
        else {
            if(L<=60.0) P=L;
            else P=min(100.0,60.0+log(a/Edef));
        }
    }
    if(!isfinite(P))P=0;
    P=max(0.0,min(100.0,P));
    cout.setf(ios::fixed); cout<<setprecision(10);
    cout<<"POINTS "<<P<<"\n";
    return 0;
}
