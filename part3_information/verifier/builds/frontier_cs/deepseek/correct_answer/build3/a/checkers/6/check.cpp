#include <bits/stdc++.h>
using namespace std;
struct Scan {
    FILE* f; int c;
    Scan(const char* p){ f=fopen(p,"rb"); c=0; }
    ~Scan(){ if(f) fclose(f); }
    int readch(){ if(c){ int r=c; c=0; return r; } return fgetc(f); }
    bool nextInt(long long &x){
        int ch=readch();
        while(ch!=EOF && (ch==' '||ch=='\n'||ch=='\r'||ch=='\t')) ch=fgetc(f);
        if(ch==EOF) return false;
        bool neg=false; if(ch=='-'){ neg=true; ch=fgetc(f);} if(ch<'0'||ch>'9') return false;
        x=0; int nd=0; while(ch>='0'&&ch<='9'){ if(++nd>18) return false; x=x*10+(ch-'0'); ch=fgetc(f);} if(ch!=EOF)c=ch; if(neg)x=-x; return true;
    }
};
int main(int argc,char**argv){
    if(argc<4){ puts("POINTS 0"); return 0; }
    Scan in(argv[1]);
    long long T; if(!in.nextInt(T)||T<0||T>100000){ puts("POINTS 0"); return 0; }
    Scan out(argv[2]);
    vector<double> scores;
    for(long long tc=0;tc<T;tc++){
        long long N,M;
        if(!in.nextInt(N)||!in.nextInt(M)||N<1||N>40||M<0){ puts("POINTS 0"); return 0; }
        vector<vector<char>> adjmat(N+1, vector<char>(N+1,0));
        vector<pair<int,int>> edges;
        for(long long i=0;i<M;i++){
            long long a,b; if(!in.nextInt(a)||!in.nextInt(b)||a<1||b<1||a>N||b>N||a==b){ puts("POINTS 0"); return 0; }
            if(!adjmat[a][b]){ adjmat[a][b]=adjmat[b][a]=1; edges.push_back({(int)a,(int)b}); }
        }
        long long P;
        if(!out.nextInt(P)||P<1||P>240){ puts("POINTS 0"); return 0; }
        int K=(int)P;
        vector<int> Q(K);
        for(int i=0;i<K;i++){ long long v; if(!out.nextInt(v)||v<0||v>1000000){ puts("POINTS 0"); return 0; } Q[i]=(int)v; }
        bool ok=true;
        for(int i=0;i<K;i++) if(Q[i]!=K){ puts("POINTS 0"); return 0; }
        vector<vector<int>> C(K, vector<int>(K,0));
        for(int i=0;i<K;i++){
            for(int j=0;j<Q[i];j++){
                long long v; if(!out.nextInt(v)||v<1||v>N){ puts("POINTS 0"); return 0; }
                if(j<K) C[i][j]=(int)v;
            }
        }
        if(!ok){ puts("POINTS 0"); return 0; }
        vector<char> present(N+1,0);
        for(int i=0;i<K;i++) for(int j=0;j<K;j++) present[C[i][j]]=1;
        for(int c=1;c<=N;c++) if(!present[c]) ok=false;
        vector<vector<char>> seenPair(N+1, vector<char>(N+1,0));
        int dr[2]={1,0}, dc[2]={0,1};
        for(int i=0;i<K && ok;i++) for(int j=0;j<K && ok;j++){
            for(int d=0;d<2;d++){
                int ni=i+dr[d], nj=j+dc[d];
                if(ni>=K||nj>=K) continue;
                int u=C[i][j], v=C[ni][nj];
                if(u!=v){ if(!adjmat[u][v]) ok=false; seenPair[u][v]=seenPair[v][u]=1; }
            }
        }
        for(auto &e: edges) if(!seenPair[e.first][e.second]) ok=false;
        if(!ok){ puts("POINTS 0"); return 0; }
        double x=(double)K, a=1.5*(double)N;
        double L=60.0*max(0.0,(6.0-x/(double)N)/4.5);
        double Pscore;
        if(x==0) Pscore=100.0;
        else if(L<=60.0) Pscore=max(0.0,L);
        else { Pscore=60.0+log(a/x); if(Pscore>100.0)Pscore=100.0; }
        if(Pscore<0)Pscore=0; if(Pscore>100)Pscore=100;
        scores.push_back(Pscore);
    }
    long long extra; if(out.nextInt(extra)){ puts("POINTS 0"); return 0; }
    if(scores.empty()){ puts("POINTS 0"); return 0; }
    double s=0; for(double v:scores)s+=v; s/=scores.size();
    printf("POINTS %.10f\n",s);
    return 0;
}
