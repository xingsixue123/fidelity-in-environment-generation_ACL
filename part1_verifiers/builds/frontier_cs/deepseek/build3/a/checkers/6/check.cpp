#include <bits/stdc++.h>
using namespace std;

int main(int argc, char** argv) {
    if (argc < 3) { cout << "POINTS 0\n"; return 0; }
    ifstream fin(argv[1]);
    ifstream fout(argv[2]);
    ios::sync_with_stdio(false);
    int T;
    if (!(fin >> T) || T < 0) { cout << "POINTS 0\n"; return 0; }
    vector<pair<int,long long>> scen;
    for (int tc=0; tc<T; ++tc) {
        int N,M;
        if (!(fin >> N >> M) || N<1 || N>40 || M<0) { cout << "POINTS 0\n"; return 0; }
        if (M > N*(N-1)/2) { cout << "POINTS 0\n"; return 0; }
        vector<pair<int,int>> edges(M);
        vector<char> has(N+1,0);
        unordered_set<long long> graph;
        auto enc=[&](int a,int b){ if(a>b) swap(a,b); return (long long)a*(N+1)+b; };
        for (int i=0;i<M;i++) {
            int a,b; if (!(fin >> a >> b)) { cout << "POINTS 0\n"; return 0; }
            if (a<1||a>N||b<1||b>N||a==b) { cout << "POINTS 0\n"; return 0; }
            edges[i]={a,b}; graph.insert(enc(a,b));
        }
        long long K;
        if (!(fout >> K)) { cout << "POINTS 0\n"; return 0; }
        if (K < 1 || K > 240) { cout << "POINTS 0\n"; return 0; }
        vector<int> Q(K);
        for (int i=0;i<K;i++) {
            long long q;
            if (!(fout >> q)) { cout << "POINTS 0\n"; return 0; }
            if (q != K) { cout << "POINTS 0\n"; return 0; }
            Q[i]=(int)q;
        }
        vector<vector<int>> C(K, vector<int>(K));
        vector<char> present(N+1,0);
        for (int i=0;i<K;i++) for (int j=0;j<K;j++) {
            long long c;
            if (!(fout >> c)) { cout << "POINTS 0\n"; return 0; }
            if (c<1 || c>N) { cout << "POINTS 0\n"; return 0; }
            C[i][j]=(int)c; present[c]=1;
        }
        for (int c=1;c<=N;c++) if (!present[c]) { cout << "POINTS 0\n"; return 0; }
        unordered_set<long long> seen;
        seen.reserve(K*K*4+10);
        for (int i=0;i<K;i++) for (int j=0;j<K;j++) {
            if (i+1<K) { int a=C[i][j], b=C[i+1][j]; if(a!=b) seen.insert(enc(a,b)); }
            if (j+1<K) { int a=C[i][j], b=C[i][j+1]; if(a!=b) seen.insert(enc(a,b)); }
        }
        if (seen != graph) { cout << "POINTS 0\n"; return 0; }
        scen.push_back({N,K});
    }
    double total=0;
    for (auto &pr : scen) {
        double N=pr.first, K=pr.second;
        double a=1.5*N;
        double L=60.0*max(0.0,(6.0-K/N)/4.5);
        double P;
        if (K==0) P=100.0;
        else if (L<=60.0) P=L;
        else P=min(100.0,60.0+log(a/K));
        if(!isfinite(P))P=0;
        P=max(0.0,min(100.0,P));
        total+=P;
    }
    double ans=scen.empty()?0.0:total/(double)scen.size();
    if(!isfinite(ans))ans=0;
    ans=max(0.0,min(100.0,ans));
    cout.setf(ios::fixed); cout<<setprecision(10);
    cout<<"POINTS "<<ans<<"\n";
    return 0;
}
