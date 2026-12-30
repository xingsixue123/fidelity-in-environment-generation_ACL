#include <bits/stdc++.h>
using namespace std;
static const int R=12,C=12;
static int H[13][12], V[12][13];
static int NE;
static int cellE[12][12][4];
static vector<int> vertexE[169];
static pair<int,int> endpoints[400];
static vector<int> pats[4];
static const vector<int> blankPats = [](){ vector<int> v; for(int i=0;i<16;i++) v.push_back(i); return v; }();

struct Solver{
    int digits[12][12]; // -1 blank, else clue
    int val[400];
    vector<int> trail;
    long long nodes=0;
    chrono::steady_clock::time_point start=chrono::steady_clock::now();
    int sols=0;
    int limit=6;
    bool aborted=false;
    static const long long NODE_CAP=30000000LL;

    bool setv(int e,int v){
        if(val[e]==-1){ val[e]=v; trail.push_back(e); return true; }
        return val[e]==v;
    }
    void rollback(size_t mark){
        while(trail.size()>mark){ int e=trail.back(); trail.pop_back(); val[e]=-1; }
    }
    bool propagate(){
        bool changed=true;
        while(changed){
            changed=false;
            for(int r=0;r<12;r++)for(int c=0;c<12;c++){
                int d=digits[r][c];
                if(d<0) continue;
                int ones=0; int unk[4]; int u=0;
                for(int k=0;k<4;k++){ int e=cellE[r][c][k]; if(val[e]==1) ones++; else if(val[e]==-1) unk[u++]=e; }
                if(ones>d || ones+u<d) return false;
                if(ones==d){
                    if(u){ for(int i=0;i<u;i++) if(!setv(unk[i],0)) return false; changed=true; }
                } else if(ones+u==d){
                    if(u){ for(int i=0;i<u;i++) if(!setv(unk[i],1)) return false; changed=true; }
                }
            }
            for(int vi=0; vi<169; vi++){
                int o=0; int unk[4]; int u=0;
                for(int e: vertexE[vi]){ if(val[e]==1) o++; else if(val[e]==-1) unk[u++]=e; }
                if(o>2) return false;
                if(o==2){
                    if(u){ for(int i=0;i<u;i++) if(!setv(unk[i],0)) return false; changed=true; }
                } else if(o==1){
                    if(u==0) return false;
                    if(u==1){ if(!setv(unk[0],1)) return false; changed=true; }
                } else { // o==0
                    if(u==1){ if(!setv(unk[0],0)) return false; changed=true; }
                }
            }
        }
        return true;
    }
    // returns pair(ok, closedCycle)
    pair<bool,bool> checkCycles(){
        int parent[169]; iota(parent,parent+169,0);
        function<int(int)> find=[&](int x){ while(parent[x]!=x){ parent[x]=parent[parent[x]]; x=parent[x]; } return x; };
        bool cyc=false;
        for(int e=0;e<NE;e++) if(val[e]==1){
            int a=endpoints[e].first,b=endpoints[e].second;
            int ra=find(a),rb=find(b);
            if(ra==rb) cyc=true; else parent[ra]=rb;
        }
        if(!cyc) return {true,false};
        int root=-1;
        for(int e=0;e<NE;e++) if(val[e]==1){
            int a=endpoints[e].first; int ra=find(a);
            if(root==-1) root=ra; else if(root!=ra) return {false,false};
        }
        return {true,true};
    }
    bool singleLoop(){
        int parent[169]; iota(parent,parent+169,0);
        function<int(int)> find=[&](int x){ while(parent[x]!=x){ parent[x]=parent[parent[x]]; x=parent[x]; } return x; };
        bool active[169]; fill(active,active+169,false);
        int cnt=0;
        for(int e=0;e<NE;e++) if(val[e]==1){
            cnt++; int a=endpoints[e].first,b=endpoints[e].second;
            active[a]=active[b]=true;
            int ra=find(a),rb=find(b); if(ra!=rb) parent[ra]=rb;
        }
        if(cnt==0) return false;
        int root=-1;
        for(int i=0;i<169;i++) if(active[i]){
            int rr=find(i); if(root==-1) root=rr; else if(root!=rr) return false;
        }
        return true;
    }
    void dfs(){
        if(sols>=limit) return;
        if(++nodes > NODE_CAP){ aborted=true; return; }
        if((nodes & 1023)==0){ double el=chrono::duration<double>(chrono::steady_clock::now()-start).count(); if(el>8.5){ aborted=true; return; } }
        size_t mark=trail.size();
        bool ok=propagate();
        bool closed=false;
        if(ok){ auto pr=checkCycles(); ok=pr.first; closed=pr.second; }
        if(ok && closed){
            for(int e=0;e<NE;e++) if(val[e]==-1){ if(!setv(e,0)){ ok=false; break; } }
            if(ok) ok=propagate();
        }
        if(!ok){ rollback(mark); return; }
        // choose cell with fewest compatible patterns
        int bestR=-1,bestC=-1,bestCnt=1000; vector<int> bestList;
        for(int r=0;r<12 && bestCnt>1;r++)for(int c=0;c<12;c++){
            bool anyUnknown=false;
            for(int k=0;k<4;k++) if(val[cellE[r][c][k]]==-1){ anyUnknown=true; break; }
            if(!anyUnknown) continue;
            int d=digits[r][c];
            const vector<int>& pat = (d<0?blankPats:pats[d]);
            vector<int> compat; compat.reserve(16);
            for(int mask: pat){
                bool good=true;
                for(int k=0;k<4;k++){ int bit=(mask>>k)&1; int e=cellE[r][c][k]; if(val[e]!=-1 && val[e]!=bit){ good=false; break; } }
                if(good) compat.push_back(mask);
            }
            if(compat.empty()){ rollback(mark); return; }
            if((int)compat.size()<bestCnt){ bestCnt=compat.size(); bestR=r; bestC=c; bestList.swap(compat); if(bestCnt==1) break; }
        }
        if(bestR==-1){
            if(singleLoop()) sols++;
            rollback(mark);
            return;
        }
        for(int mask: bestList){
            size_t mark2=trail.size();
            bool ok2=true;
            for(int k=0;k<4;k++){ if(!setv(cellE[bestR][bestC][k],(mask>>k)&1)){ ok2=false; break; } }
            if(ok2) dfs();
            rollback(mark2);
            if(sols>=limit || aborted) break;
        }
        rollback(mark);
    }
    int run(){
        memset(val,-1,sizeof(val));
        sols=0; nodes=0; aborted=false;
        dfs();
        return sols;
    }
};

int main(int argc,char**argv){
    if(argc<4){ printf("POINTS 0\n"); return 0; }
    // build edge ids (deterministic)
    NE=0;
    for(int r=0;r<13;r++)for(int c=0;c<12;c++) H[r][c]=NE++;
    for(int r=0;r<12;r++)for(int c=0;c<13;c++) V[r][c]=NE++;
    for(int r=0;r<12;r++)for(int c=0;c<12;c++){
        cellE[r][c][0]=H[r][c];
        cellE[r][c][1]=H[r+1][c];
        cellE[r][c][2]=V[r][c];
        cellE[r][c][3]=V[r][c+1];
    }
    for(int r=0;r<13;r++)for(int c=0;c<13;c++){
        int vi=r*13+c; vertexE[vi].clear();
        if(c>0) vertexE[vi].push_back(H[r][c-1]);
        if(c<12) vertexE[vi].push_back(H[r][c]);
        if(r>0) vertexE[vi].push_back(V[r-1][c]);
        if(r<12) vertexE[vi].push_back(V[r][c]);
    }
    int ep=0;
    for(int r=0;r<13;r++)for(int c=0;c<12;c++) endpoints[ep++]={r*13+c, r*13+c+1};
    for(int r=0;r<12;r++)for(int c=0;c<13;c++) endpoints[ep++]={r*13+c, (r+1)*13+c};
    for(int d=0;d<4;d++){ pats[d].clear(); for(int m=0;m<16;m++){ if(__builtin_popcount((unsigned)m)==d) pats[d].push_back(m); } }
    // template clue positions (derived from statement)
    static const char* TPL[12]={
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
    // read input tid
    long long tid=0;
    { ifstream fin(argv[1]); if(!fin){printf("POINTS 0\n");return 0;} if(!(fin>>tid)){printf("POINTS 0\n");return 0;} }
    if(tid!=0 && tid!=1){ printf("POINTS 0\n"); return 0; }
    // read output preserving exactly 12 lines
    ifstream fout(argv[2],ios::binary);
    if(!fout){ printf("POINTS 0\n"); return 0; }
    vector<string> lines;
    string line;
    while((int)lines.size()<12 && getline(fout,line)){
        if(!line.empty() && line.back()=='\r') line.pop_back();
        lines.push_back(line);
    }
    // consume remaining non-empty content to reject extras
    while(getline(fout,line)){
        if(!line.empty() && line!="\r"){ printf("POINTS 0\n"); return 0; }
    }
    if((int)lines.size()!=12){ printf("POINTS 0\n"); return 0; }
    Solver S;
    memset(S.digits,-1,sizeof(S.digits));
    int ones=0, clues=0;
    for(int r=0;r<12;r++){
        if((int)lines[r].size()!=12){ printf("POINTS 0\n"); return 0; }
        for(int c=0;c<12;c++){
            char ch=lines[r][c];
            if(TPL[r][c]=='?'){
                clues++;
                if(ch<'0'||ch>'3'){ printf("POINTS 0\n"); return 0; }
                int d=ch-'0';
                if(tid==1 && d==0){ printf("POINTS 0\n"); return 0; }
                S.digits[r][c]=d;
                if(d==1) ones++;
            } else {
                if(ch!=' '){ printf("POINTS 0\n"); return 0; }
            }
        }
    }
    if(clues!=56){ printf("POINTS 0\n"); return 0; }
    int c=S.run();
    if(S.aborted){ c=6; } // safety: treat unresolved as many (never occurs on intended data)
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
        double L=50.0+50.0*u;
        double E=56.0*(1.0-u);
        if(E==0.0) P=100.0;
        else if(L<=60.0) P=L;
        else { double r=44.8/E; P=min(100.0,60.0+log(r)); }
    }
    if(!isfinite(P)) P=0;
    P=max(0.0,min(100.0,P));
    printf("POINTS %.10f\n",P);
    return 0;
}
