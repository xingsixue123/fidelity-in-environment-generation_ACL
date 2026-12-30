#include <bits/stdc++.h>
using namespace std;

struct DSU {
    vector<int> p;
    DSU(int n = 0) : p(n + 1) { iota(p.begin(), p.end(), 0); }
    int find(int x) { while (p[x] != x) { p[x] = p[p[x]]; x = p[x]; } return x; }
    bool unite(int a, int b) { a = find(a); b = find(b); if (a == b) return false; p[a] = b; return true; }
};

static long long enc(int a, int b) {
    if (a > b) swap(a, b);
    return (long long)a * 1000003LL + b;
}

int main(int argc, char** argv) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    if (argc < 3) { cout << "POINTS 0\n"; return 0; }
    ifstream in(argv[1]);
    if (!in) { cout << "POINTS 0\n"; return 0; }
    int N;
    if (!(in >> N)) { cout << "POINTS 0\n"; return 0; }
    vector<int> par(N + 1, 0);
    vector<int> deg(N + 1, 0);
    vector<pair<int,int>> treeEdges;
    treeEdges.reserve(max(0, N - 1));
    for (int i = 2; i <= N; i++) {
        int p; if (!(in >> p)) { cout << "POINTS 0\n"; return 0; }
        par[i] = p;
        deg[i]++; deg[p]++;
        treeEdges.push_back({p, i});
    }
    vector<int> leaves;
    for (int i = 1; i <= N; i++) if (deg[i] == 1) leaves.push_back(i);
    sort(leaves.begin(), leaves.end());

    vector<long long> origEdges;
    origEdges.reserve(treeEdges.size() + leaves.size());
    for (auto& e : treeEdges) origEdges.push_back(enc(e.first, e.second));
    if (leaves.size() >= 2) {
        for (size_t i = 0; i < leaves.size(); i++) {
            int a = leaves[i], b = leaves[(i + 1) % leaves.size()];
            if (a != b) origEdges.push_back(enc(a, b));
        }
    }
    unordered_set<long long> origSet;
    origSet.reserve(origEdges.size() * 2 + 10);
    for (long long x : origEdges) origSet.insert(x);

    ifstream out(argv[2]);
    if (!out) { cout << "POINTS 0\n"; return 0; }
    {
        out.seekg(0, ios::end);
        streamoff sz = out.tellg();
        out.seekg(0, ios::beg);
        if (sz < 0 || sz > 100000000LL) { cout << "POINTS 0\n"; return 0; }
    }
    long long K;
    if (!(out >> K)) { cout << "POINTS 0\n"; return 0; }
    if (K < 1 || K > 4LL * N) { cout << "POINTS 0\n"; return 0; }
    int k = (int)K;
    vector<vector<int>> bags(k);
    vector<int> bagsOfStart(N + 1, -1);
    vector<vector<int>> bagsOf(N + 1);
    for (int i = 0; i < k; i++) {
        long long s;
        if (!(out >> s)) { cout << "POINTS 0\n"; return 0; }
        if (s < 0 || s > 4) { cout << "POINTS 0\n"; return 0; }
        vector<int> v((size_t)s);
        for (int j = 0; j < (int)s; j++) {
            long long x;
            if (!(out >> x)) { cout << "POINTS 0\n"; return 0; }
            if (x < 1 || x > N) { cout << "POINTS 0\n"; return 0; }
            v[j] = (int)x;
        }
        sort(v.begin(), v.end());
        for (int j = 1; j < (int)v.size(); j++) if (v[j] == v[j-1]) { cout << "POINTS 0\n"; return 0; }
        bags[i] = v;
        for (int x : v) bagsOf[x].push_back(i);
    }
    vector<vector<int>> adj(k);
    DSU dsu(k);
    unordered_set<long long> newEdgeSet;
    newEdgeSet.reserve((size_t)k * 2 + 10);
    bool treeOk = true;
    for (int i = 0; i < k - 1; i++) {
        long long a, b;
        if (!(out >> a >> b)) { cout << "POINTS 0\n"; return 0; }
        if (a < 1 || a > k || b < 1 || b > k || a == b) { treeOk = false; break; }
        int u = (int)a - 1, v = (int)b - 1;
        long long key = (long long)min(u, v) * 1000003LL + max(u, v);
        if (!newEdgeSet.insert(key).second) { treeOk = false; break; }
        if (!dsu.unite(u, v)) { treeOk = false; break; }
        adj[u].push_back(v);
        adj[v].push_back(u);
    }
    if (!treeOk) { cout << "POINTS 0\n"; return 0; }
    if (k > 1) {
        int root = dsu.find(0);
        for (int i = 1; i < k; i++) if (dsu.find(i) != root) { treeOk = false; break; }
    }
    if (!treeOk) { cout << "POINTS 0\n"; return 0; }

    // coverage of all original edges by some bag
    unordered_set<long long> covered;
    covered.reserve(origSet.size() * 2 + 10);
    for (int i = 0; i < k; i++) {
        const auto& v = bags[i];
        for (int a = 0; a < (int)v.size(); a++)
            for (int b = a + 1; b < (int)v.size(); b++) {
                long long key = enc(v[a], v[b]);
                if (origSet.count(key)) covered.insert(key);
            }
    }
    for (long long key : origSet) if (!covered.count(key)) { cout << "POINTS 0\n"; return 0; }

    // connectivity of each Sj in the new tree
    vector<int> memberStamp(k, 0), visitStamp(k, 0);
    int stamp = 0;
    vector<int> q;
    for (int j = 1; j <= N; j++) {
        if (bagsOf[j].empty()) { cout << "POINTS 0\n"; return 0; }
        stamp++;
        for (int b : bagsOf[j]) memberStamp[b] = stamp;
        q.clear();
        q.push_back(bagsOf[j][0]);
        visitStamp[bagsOf[j][0]] = stamp;
        size_t head = 0, seen = 0;
        while (head < q.size()) {
            int b = q[head++];
            seen++;
            for (int nb : adj[b]) {
                if (memberStamp[nb] == stamp && visitStamp[nb] != stamp) {
                    visitStamp[nb] = stamp;
                    q.push_back(nb);
                }
            }
        }
        if (seen != bagsOf[j].size()) { cout << "POINTS 0\n"; return 0; }
    }

    double x = (double)k;
    double a = 3.0 * N;
    double P;
    if (x == 0) P = 100.0;
    else {
        double Lw = 60.0 * max(0.0, (5.0 * N - x) / (2.0 * N));
        if (Lw <= 60.0) P = Lw;
        else P = min(100.0, 60.0 + log(a / x));
    }
    if (!(P >= 0.0)) P = 0.0;
    if (P > 100.0) P = 100.0;
    cout.setf(ios::fixed); cout << setprecision(10) << "POINTS " << P << "\n";
    return 0;
}
