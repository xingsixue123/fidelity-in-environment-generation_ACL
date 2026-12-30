#include <bits/stdc++.h>
using namespace std;

static double clampP(double v){ if(!isfinite(v)) return 0; return max(0.0,min(100.0,v)); }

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

// Edge layout: 13x13 vertices, id=r*13+c
// Horizontal H[r][c]: r=0..12, c=0..11, index = r*12 + c  (0..155)
// Vertical   V[r][c]: r=0..11, c=0..12, index = 156 + r*13 + c (156..311)
static inline int vid(int r,int c){ return r*13+c; }
static inline int H(int r,int c){ return r*12+c; }
static inline int V(int r,int c){ return 156 + r*13 + c; }

struct Solver {
    static const int E=312, VN=169;
    vector<vector<int>> vinc, eincClue; // vertex -> edges, edge -> clue indices
    vector<int> clueEdge[144]; // only for clue cells, but keep 144
    bool isClue[144];
    int digit[144];
    int val[E];
    // DSU
    int par[VN], rnk[VN], compEdges[VN];
    long long totalSelected;
    bool hasCycle;
    // trail
    struct Rec { int type; int a,b,c,d; long long t; bool hc; };
    vector<Rec> trail;
    long long count=0;
    bool aborted=false;
    chrono::steady_clock::time_point t0;
    long long nodes=0;

    void init(const vector<pair<int,int>>& clueCells){
        vinc.assign(VN,{});
        for(int r=0;r<13;r++) for(int c=0;c<12;c++){
            int e=H(r,c);
            vinc[vid(r,c)].push_back(e);
            vinc[vid(r,c+1)].push_back(e);
        }
        for(int r=0;r<12;r++) for(int c=0;c<13;c++){
            int e=V(r,c);
            vinc[vid(r,c)].push_back(e);
            vinc[vid(r+1,c)].push_back(e);
        }
        for(int i=0;i<VN;i++){
            sort(vinc[i].begin(),vinc[i].end());
            vinc[i].erase(unique(vinc[i].begin(),vinc[i].end()),vinc[i].end());
        }
        for(int i=0;i<E;i++) val[i]=-1;
        for(int i=0;i<VN;i++){ par[i]=i; rnk[i]=0; compEdges[i]=0; }
        totalSelected=0; hasCycle=false;
        for(int i=0;i<144;i++) isClue[i]=false;
        for(int r=0;r<12;r++) for(int c=0;c<12;c++){
            int id=r*12+c;
            clueEdge[id]={H(r,c),H(r+1,c),V(r,c),V(r,c+1)};
        }
        for(auto &p:clueCells){ int r=p.first,c=p.second; isClue[r*12+c]=true; }
        eincClue.assign(E,{});
        for(int id=0;id<144;id++) if(isClue[id]){
            for(int e: clueEdge[id]) eincClue[e].push_back(id);
        }
        t0=chrono::steady_clock::now();
    }
    int find(int x){ while(par[x]!=x) x=par[x]; return x; }
    bool timeUp(){
        if((nodes&4095)==0){
            double dt=chrono::duration<double>(chrono::steady_clock::now()-t0).count();
            if(dt>7.0) aborted=true;
        }
        return aborted;
    }
    bool assignEdge(int e,int v){
        if(val[e]!=-1) return val[e]==v;
        if(v==0){ val[e]=0; trail.push_back({0,e,0,0,0,0,false}); return true; }
        if(hasCycle) return false;
        val[e]=1;
        trail.push_back({0,e,0,0,0,0,false});
        int r,c;
        if(e<156){ r=e/12; c=e%12; }
        else { int t=e-156; r=t/13; c=t%13; }
        int u,vv; // endpoints
        if(e<156){ u=vid(r,c); vv=vid(r,c+1); }
        else { u=vid(r,c); vv=vid(r+1,c); }
        int ru=find(u), rv=find(vv);
        if(ru==rv){
            // closes a cycle
            if(totalSelected - compEdges[ru] > 0) return false; // other components exist
            // the whole component becomes one cycle; no more edges may be selected
            compEdges[ru]++;
            totalSelected++;
            hasCycle=true;
            trail.push_back({2,ru,0,0,0,0,false}); // record compEdges change and total/cycle? use type2 special
            return true;
        } else {
            if(rnk[ru]<rnk[rv]) swap(ru,rv);
            // record changes
            Rec rec; rec.type=1; rec.a=ru; rec.b=rv; rec.c=par[rv]; rec.d=rnk[ru]; rec.t=totalSelected; rec.hc=hasCycle;
            // also need old compEdges[ru]
            // store old compEdges[ru] in a separate field via another rec
            trail.push_back(rec);
            trail.push_back({3,ru,compEdges[ru],0,0,0,false});
            trail.push_back({3,rv,compEdges[rv],0,0,0,false});
            par[rv]=ru;
            if(rnk[ru]==rnk[rv]) rnk[ru]++;
            compEdges[ru]=compEdges[ru]+compEdges[rv]+1;
            compEdges[rv]=0; // not a root now
            totalSelected++;
            return true;
        }
    }
    void undoTo(size_t sz){
        while(trail.size()>sz){
            Rec rec=trail.back(); trail.pop_back();
            if(rec.type==0){
                val[rec.a]=-1;
            } else if(rec.type==1){
                // restore union
                int ru=rec.a, rv=rec.b;
                par[rv]=rec.c;
                rnk[ru]=rec.d;
                totalSelected=rec.t;
                hasCycle=rec.hc;
            } else if(rec.type==3){
                compEdges[rec.a]=rec.b;
            } else if(rec.type==2){
                int r=rec.a;
                compEdges[r]--;
                totalSelected--;
                hasCycle=false;
            }
        }
    }
    bool propagate(){
        bool changed=true;
        while(changed){
            changed=false;
            if(aborted) return false;
            for(int vv=0;vv<VN;vv++){
                int k=0,u=0;
                for(int e: vinc[vv]){ if(val[e]==1)k++; else if(val[e]==-1)u++; }
                if(k>2) return false;
                if(k==2){
                    for(int e: vinc[vv]) if(val[e]==-1){ if(!assignEdge(e,0)) return false; changed=true; }
                } else if(k==0){
                    if(u==1){
                        for(int e: vinc[vv]) if(val[e]==-1){ if(!assignEdge(e,0)) return false; changed=true; }
                    }
                } else { // k==1
                    if(u==0) return false;
                    if(u==1){
                        for(int e: vinc[vv]) if(val[e]==-1){ if(!assignEdge(e,1)) return false; changed=true; }
                    }
                }
            }
            for(int id=0;id<144;id++) if(isClue[id]){
                int d=digit[id];
                int k=0,u=0;
                for(int e: clueEdge[id]){ if(val[e]==1)k++; else if(val[e]==-1)u++; }
                if(k>d) return false;
                if(k+u<d) return false;
                if(k==d){
                    for(int e: clueEdge[id]) if(val[e]==-1){ if(!assignEdge(e,0)) return false; changed=true; }
                } else if(k+u==d){
                    for(int e: clueEdge[id]) if(val[e]==-1){ if(!assignEdge(e,1)) return false; changed=true; }
                }
            }
        }
        if(hasCycle){
            for(int e=0;e<E;e++) if(val[e]==-1){ if(!assignEdge(e,0)) return false; }
        }
        return true;
    }
    bool validateComplete(){
        for(int vv=0;vv<VN;vv++){
            int k=0;
            for(int e: vinc[vv]) if(val[e]==1)k++;
            if(!(k==0||k==2)) return false;
        }
        for(int id=0;id<144;id++) if(isClue[id]){
            int k=0;
            for(int e: clueEdge[id]) if(val[e]==1)k++;
            if(k!=digit[id]) return false;
        }
        return true;
    }
    int chooseEdge(){
        int best=-1; long long bestScore=-1;
        for(int e=0;e<E;e++) if(val[e]==-1){
            long long score=0;
            // clues containing e
            for(int id: eincClue[e]){
                int k=0,u=0;
                for(int x: clueEdge[id]){ if(val[x]==1)k++; else if(val[x]==-1)u++; }
                int need=digit[id]-k;
                if(need>0) score += 10 + 5*(u-need==0?2:0);
                if(digit[id]>=2) score+=3;
            }
            if(score>bestScore){bestScore=score;best=e;}
        }
        return best;
    }
    void dfs(){
        if(count>=6 || aborted) return;
        nodes++;
        if(timeUp()) return;
        size_t mark=trail.size();
        if(!propagate()){ undoTo(mark); return; }
        if(hasCycle){
            if(validateComplete()){
                count++;
            }
            undoTo(mark);
            return;
        }
        int e=chooseEdge();
        if(e<0){ undoTo(mark); return; }
        // try 1 first
        {
            size_t m2=trail.size();
            if(assignEdge(e,1)) dfs();
            undoTo(m2);
        }
        if(count>=6||aborted){ undoTo(mark); return; }
        {
            size_t m2=trail.size();
            if(assignEdge(e,0)) dfs();
            undoTo(m2);
        }
        undoTo(mark);
    }
};

int main(int argc,char**argv){
    if(argc<4){printf("POINTS 0\n");return 0;}
    ifstream fin(argv[1]);
    int mode;
    if(!(fin>>mode) || (mode!=0&&mode!=1)){printf("POINTS 0\n");return 0;}
    // read output
    ifstream fo(argv[2], ios::binary);
    if(!fo){printf("POINTS 0\n");return 0;}
    fo.seekg(0,ios::end); size_t sz=(size_t)fo.tellg(); fo.seekg(0,ios::beg);
    if(sz>(4ull<<20)){printf("POINTS 0\n");return 0;}
    string data(sz,'\0'); if(sz) fo.read(&data[0],sz);
    vector<string> lines;
    size_t tailPos=data.size();
    {
        size_t p=0;
        for(int i=0;i<12;i++){
            size_t e=data.find('\n',p);
            string L;
            if(e==string::npos){ L=data.substr(p); p=data.size(); }
            else { L=data.substr(p,e-p); p=e+1; }
            if(!L.empty()&&L.back()=='\r')L.pop_back();
            lines.push_back(L);
            tailPos=p;
            if(e==string::npos) break;
        }
    }
    if((int)lines.size()<12){printf("POINTS 0\n");return 0;}
    for(size_t k=tailPos;k<data.size();k++){
        char c=data[k];
        if(c=='\r') continue;
        if(!isspace((unsigned char)c)){printf("POINTS 0\n");return 0;}
    }
    auto stripAllowed=[](char c)->bool{
        return c==' ' || (c>='0'&&c<='3');
    };
    vector<string> grid(12);
    for(int r=0;r<12;r++){
        string L=lines[r];
        int a=0,b=(int)L.size()-1;
        while(a<=b && !stripAllowed(L[a])) a++;
        while(b>=a && !stripAllowed(L[b])) b--;
        string S = (a<=b)? L.substr(a,b-a+1) : string();
        if((int)S.size()!=12){printf("POINTS 0\n");return 0;}
        grid[r]=S;
    }
    vector<pair<int,int>> clueCells;
    int u1=0;
    for(int r=0;r<12;r++){
        for(int c=0;c<12;c++){
            char t=TPL[r][c];
            char o=grid[r][c];
            if(t==' '){
                if(o!=' '){printf("POINTS 0\n");return 0;}
            } else {
                if(!(o>='0'&&o<='3')){printf("POINTS 0\n");return 0;}
                if(mode==1 && o=='0'){printf("POINTS 0\n");return 0;}
                clueCells.push_back({r,c});
                if(o=='1') u1++;
            }
        }
    }
    Solver sol;
    for(int r=0;r<12;r++) for(int c=0;c<12;c++) if(TPL[r][c]=='?'){
        int id=r*12+c;
        sol.isClue[id]=false; // will init
    }
    // initialize solver then set digits
    // We need to call init before setting digit, but init resets isClue. So pass clue cells and then set digits.
    sol.init(clueCells);
    for(int r=0;r<12;r++) for(int c=0;c<12;c++) if(TPL[r][c]=='?'){
        int id=r*12+c;
        sol.isClue[id]=true;
        sol.digit[id]=grid[r][c]-'0';
    }
    sol.dfs();
    long long c=sol.count;
    if(sol.aborted && c<6) c=6; // conservative fallback
    double u=(double)u1/56.0;
    double P=0.0;
    if(c==0) P=0.0;
    else if(c>=6) P=1.0+9.0*u;
    else if(c==5) P=10.0+10.0*u;
    else if(c==4) P=20.0+10.0*u;
    else if(c==3) P=30.0+10.0*u;
    else if(c==2) P=40.0+10.0*u;
    else { // c==1
        double E=56.0*(1.0-u);
        double L=50.0+50.0*u;
        if(E==0.0) P=100.0;
        else if(L<=60.0) P=L;
        else {
            double a=44.8;
            P=min(100.0,60.0+log(a/E));
        }
    }
    printf("POINTS %.10f\n",clampP(P));
    return 0;
}
