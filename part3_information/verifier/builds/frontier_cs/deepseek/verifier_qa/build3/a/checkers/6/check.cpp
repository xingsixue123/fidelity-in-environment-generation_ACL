#include <bits/stdc++.h>
using namespace std;
struct Scanner {
    string data; size_t pos=0; bool ok=true;
    static Scanner fromFile(const string& path, size_t cap){
        Scanner s; ifstream f(path, ios::binary);
        if(!f){ s.ok=false; return s; }
        f.seekg(0,ios::end); size_t sz=(size_t)f.tellg(); f.seekg(0,ios::beg);
        if(sz>cap){ s.ok=false; return s; }
        s.data.resize(sz); f.read(&s.data[0],sz);
        if(!f && sz) s.ok=false; return s;
    }
    bool hasNext(){ while(pos<data.size() && isspace((unsigned char)data[pos])) pos++; return pos<data.size(); }
    bool nextInt(long long &v){
        if(!hasNext()) return false;
        bool neg=false;
        if(data[pos]=='+'||data[pos]=='-'){neg=(data[pos]=='-');pos++;}
        if(pos>=data.size() || !isdigit((unsigned char)data[pos])){ok=false;return false;}
        long long x=0;
        while(pos<data.size() && isdigit((unsigned char)data[pos])){
            if(x>(LLONG_MAX-9)/10){ok=false;return false;}
            x=x*10+(data[pos]-'0');pos++;
        }
        v=neg?-x:x; return true;
    }
};
static double clampP(double v){if(!isfinite(v))return 0;return max(0.0,min(100.0,v));}
int main(int argc,char**argv){
    if(argc<4){printf("POINTS 0\n");return 0;}
    Scanner in=Scanner::fromFile(argv[1],64ull<<20);
    Scanner out=Scanner::fromFile(argv[2],8ull<<20);
    if(!in.ok||!out.ok){printf("POINTS 0\n");return 0;}
    long long T; if(!in.nextInt(T)||T<1||T>100){printf("POINTS 0\n");return 0;}
    double total=0.0; bool allok=true;
    for(long long sc=0; sc<T && allok; sc++){
        long long N,M; if(!in.nextInt(N)||!in.nextInt(M)){allok=false;break;}
        if(N<1||N>40||M<0||M>N*(N-1)/2){allok=false;break;}
        unordered_set<unsigned long long> adjs; adjs.reserve((size_t)M*2+16);
        vector<pair<int,int>> edges; edges.reserve(M);
        for(long long i=0;i<M;i++){
            long long A,B; if(!in.nextInt(A)||!in.nextInt(B)){allok=false;break;}
            if(A<1||B<1||A>N||B>N||A==B){allok=false;break;}
            int u=(int)min(A,B), v=(int)max(A,B);
            unsigned long long key=((unsigned long long)u<<32)|(unsigned)v;
            adjs.insert(key); edges.push_back({u,v});
        }
        if(!allok)break;
        long long K; if(!out.nextInt(K)||K<1||K>240){allok=false;break;}
        // row length line: exactly K values, each equal to K
        for(long long i=0;i<K;i++){
            long long q; if(!out.nextInt(q)){allok=false;break;}
            if(q!=K){allok=false;break;}
        }
        if(!allok)break;
        vector<vector<int>> C(K, vector<int>(K));
        for(long long i=0;i<K && allok;i++){
            for(long long j=0;j<K;j++){
                long long c; if(!out.nextInt(c)){allok=false;break;}
                if(c<1||c>N){allok=false;break;}
                C[i][j]=(int)c;
            }
        }
        if(!allok)break;
        // each color appears
        vector<char> seen(N+1,0);
        for(int i=0;i<K;i++) for(int j=0;j<K;j++) seen[C[i][j]]=1;
        for(int c=1;c<=N;c++) if(!seen[c]){allok=false;break;}
        if(!allok)break;
        // adjacent cells: equal colors always allowed; different colors must be an input edge
        vector<vector<pair<int,int>>> adj(N+1);
        for(auto &e:edges) { adj[e.first].push_back({e.second,0}); adj[e.second].push_back({e.first,0}); }
        for(int i=0;i<K && allok;i++) for(int j=0;j<K && allok;j++){
            if(j+1<K && C[i][j]!=C[i][j+1]){
                int u=min(C[i][j],C[i][j+1]), v=max(C[i][j],C[i][j+1]);
                if(!adjs.count(((unsigned long long)u<<32)|(unsigned)v)){allok=false;break;}
            }
            if(i+1<K && C[i][j]!=C[i+1][j]){
                int u=min(C[i][j],C[i+1][j]), v=max(C[i][j],C[i+1][j]);
                if(!adjs.count(((unsigned long long)u<<32)|(unsigned)v)){allok=false;break;}
            }
        }
        if(!allok)break;
        // each input edge appears as an adjacent pair of cells
        vector<char> covered(M,0);
        vector<vector<int>> eidx(N+1);
        for(int ei=0;ei<(int)edges.size();ei++){ eidx[edges[ei].first].push_back(ei); }
        // Build pair -> list of edge indices for lower endpoint
        unordered_map<unsigned long long,int> pairIdx; pairIdx.reserve((size_t)M*2+16);
        for(int ei=0;ei<(int)edges.size();ei++){
            int u=edges[ei].first, v=edges[ei].second;
            pairIdx[((unsigned long long)u<<32)|(unsigned)v]=ei;
        }
        for(int i=0;i<K && allok;i++) for(int j=0;j<K && allok;j++){
            auto mark=[&](int a,int b){
                if(a==b) return;
                if(a>b) swap(a,b);
                auto it=pairIdx.find(((unsigned long long)a<<32)|(unsigned)b);
                if(it!=pairIdx.end()) covered[it->second]=1;
            };
            if(j+1<K) mark(C[i][j],C[i][j+1]);
            if(i+1<K) mark(C[i][j],C[i+1][j]);
        }
        for(int ei=0;ei<(int)edges.size();ei++) if(!covered[ei]){allok=false;break;}
        if(!allok)break;
        double x=(double)K, a=1.5*(double)N;
        double L=60.0*max(0.0,(6.0-x/(double)N)/4.5);
        double P;
        if(L<=60.0) P=max(0.0,L);
        else P=min(100.0,60.0+log(a/x));
        total += clampP(P);
    }
    if(allok && out.hasNext()) allok=false;
    if(!allok){printf("POINTS 0\n");return 0;}
    double P=total/(double)T;
    printf("POINTS %.10f\n",clampP(P));
    return 0;
}
