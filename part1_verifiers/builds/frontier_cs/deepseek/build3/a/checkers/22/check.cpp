#include <bits/stdc++.h>
using namespace std;

struct DSU {
    vector<int> p, r;
    void init(int n) { p.resize(n+1); r.assign(n+1,0); for (int i=0;i<=n;i++) p[i]=i; }
    int find(int x) { while (p[x]!=x) { p[x]=p[p[x]]; x=p[x]; } return x; }
    bool unite(int a, int b) { a=find(a); b=find(b); if (a==b) return false; if(r[a]<r[b]) swap(a,b); p[b]=a; if(r[a]==r[b]) r[a]++; return true; }
};

static long long enc(int a, int b, int n) {
    if (a>b) swap(a,b);
    return (long long)a * (n+1LL) + b;
}

int main(int argc, char** argv) {
    if (argc < 3) { cout << "POINTS 0\n"; return 0; }
    ifstream fin(argv[1]);
    ios::sync_with_stdio(false);
    long long N;
    if (!(fin >> N)) { cout << "POINTS 0\n"; return 0; }
    if (N < 4 || N > 100000) { cout << "POINTS 0\n"; return 0; }
    vector<int> par(N+1,0), deg(N+1,0);
    vector<pair<int,int>> treeEdges;
    treeEdges.reserve(N-1);
    for (int i = 2; i <= N; ++i) {
        int p;
        if (!(fin >> p) || p < 1 || p > i-1) { cout << "POINTS 0\n"; return 0; }
        par[i]=p; deg[i]++; deg[p]++;
        treeEdges.push_back({p,i});
    }
    vector<int> leaves;
    for (int v=1; v<=N; ++v) if (deg[v]==1) leaves.push_back(v);
    vector<pair<int,int>> city = treeEdges;
    int k = (int)leaves.size();
    for (int i=0;i<k;i++) {
        int u=leaves[i], v=leaves[(i+1)%k];
        city.push_back({u,v});
    }
    unordered_set<long long> citySet;
    citySet.reserve(city.size()*2+10);
    for (auto &e : city) citySet.insert(enc(e.first,e.second,N));

    ifstream fout(argv[2]);
    long long K;
    if (!(fout >> K)) { cout << "POINTS 0\n"; return 0; }
    if (K < 1 || K > 4*N) { cout << "POINTS 0\n"; return 0; }
    vector<vector<int>> sets(K+1);
    vector<vector<int>> verts(N+1);
    for (int i=1;i<=K;i++) {
        long long sz;
        if (!(fout >> sz)) { cout << "POINTS 0\n"; return 0; }
        if (sz < 0 || sz > 4) { cout << "POINTS 0\n"; return 0; }
        sets[i].resize((int)sz);
        vector<int> tmp;
        for (int j=0;j<sz;j++) {
            long long v;
            if (!(fout >> v)) { cout << "POINTS 0\n"; return 0; }
            if (v < 1 || v > N) { cout << "POINTS 0\n"; return 0; }
            tmp.push_back((int)v);
        }
        sort(tmp.begin(), tmp.end());
        for (int j=1;j<(int)tmp.size();j++) if (tmp[j]==tmp[j-1]) { cout << "POINTS 0\n"; return 0; }
        sets[i]=tmp;
        for (int v : tmp) verts[v].push_back(i);
    }
    vector<pair<int,int>> newEdges;
    newEdges.reserve(K-1);
    DSU dsu; dsu.init((int)K);
    bool treeOK = true;
    for (long long i=0;i<K-1;i++) {
        long long a,b;
        if (!(fout >> a >> b)) { cout << "POINTS 0\n"; return 0; }
        if (a < 1 || a > K || b < 1 || b > K || a == b) { treeOK=false; continue; }
        if (!dsu.unite((int)a,(int)b)) treeOK=false;
        newEdges.push_back({(int)a,(int)b});
    }
    if (!treeOK) { cout << "POINTS 0\n"; return 0; }
    if (K > 1) {
        int root = dsu.find(1);
        for (int i=2;i<=K;i++) if (dsu.find(i)!=root) { cout << "POINTS 0\n"; return 0; }
    }

    // edge coverage of city roads
    unordered_set<long long> covered;
    covered.reserve(citySet.size()*2+10);
    for (int i=1;i<=K;i++) {
        auto &s = sets[i];
        for (int a=0;a<(int)s.size();a++) for (int b=a+1;b<(int)s.size();b++) {
            long long e = enc(s[a],s[b],N);
            if (citySet.find(e)!=citySet.end()) {
                long long code = e;
                covered.insert(code);
            }
        }
    }
    if (covered.size() != citySet.size()) { cout << "POINTS 0\n"; return 0; }
    // Every city road must have at least one set containing both endpoints. This follows from
    // covered.size()==citySet.size() because every inserted code is a city road.

    // Connectivity of S_j in the new tree.
    vector<vector<pair<int,int>>> inc(N+1);
    for (auto &e : newEdges) {
        int a=e.first, b=e.second;
        auto &A=sets[a], &B=sets[b];
        int i=0,j=0;
        while (i<(int)A.size() && j<(int)B.size()) {
            if (A[i]==B[j]) { inc[A[i]].push_back({a,b}); ++i; ++j; }
            else if (A[i]<B[j]) ++i;
            else ++j;
        }
    }
    vector<int> parent(K+1), rnk(K+1,0);
    auto findp = [&](int x) {
        while (parent[x]!=x) { parent[x]=parent[parent[x]]; x=parent[x]; }
        return x;
    };
    for (int j=1;j<=N;j++) {
        auto &V = verts[j];
        if (V.empty()) { cout << "POINTS 0\n"; return 0; }
        for (int v : V) { parent[v]=v; rnk[v]=0; }
        auto unite = [&](int a,int b) {
            a=findp(a); b=findp(b); if(a==b) return;
            if(rnk[a]<rnk[b]) swap(a,b); parent[b]=a; if(rnk[a]==rnk[b]) rnk[a]++;
        };
        for (auto &e : inc[j]) unite(e.first,e.second);
        int r0 = findp(V[0]);
        bool ok = true;
        for (int v : V) if (findp(v)!=r0) { ok=false; break; }
        if (!ok) { cout << "POINTS 0\n"; return 0; }
    }

    double P;
    double a = 3.0*N;
    double L = 60.0 * max(0.0, (5.0*N - (double)K) / (2.0*N));
    if ((double)K == 0.0) P = 100.0;
    else if (L <= 60.0) P = L;
    else P = min(100.0, 60.0 + log(a / (double)K));
    if (!isfinite(P)) P = 0;
    P = max(0.0, min(100.0, P));
    cout.setf(ios::fixed); cout << setprecision(10);
    cout << "POINTS " << P << "\n";
    return 0;
}
