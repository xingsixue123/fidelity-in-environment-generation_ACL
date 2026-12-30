#include <bits/stdc++.h>
using namespace std;

struct DSU {
    vector<int> p, r;
    DSU(int n = 0) : p(n + 1), r(n + 1, 0) { iota(p.begin(), p.end(), 0); }
    int find(int x) { return p[x] == x ? x : p[x] = find(p[x]); }
    bool unite(int a, int b) {
        a = find(a); b = find(b);
        if (a == b) return false;
        if (r[a] < r[b]) swap(a, b);
        p[b] = a;
        if (r[a] == r[b]) ++r[a];
        return true;
    }
};

int main(int argc, char** argv) {
    if (argc < 3) { cout << "POINTS 0\n"; return 0; }
    ifstream fin(argv[1]);
    ifstream fout(argv[2]);
    if (!fin || !fout) { cout << "POINTS 0\n"; return 0; }
    fout.seekg(0, ios::end);
    if ((long long)fout.tellg() > 100000000LL) { cout << "POINTS 0\n"; return 0; }
    fout.seekg(0, ios::beg);

    int N;
    if (!(fin >> N) || N < 4 || N > 100000) { cout << "POINTS 0\n"; return 0; }
    vector<int> degree(N + 1, 0);
    vector<pair<int,int>> origEdges;
    origEdges.reserve(N - 1);
    for (int i = 2; i <= N; ++i) {
        int p;
        if (!(fin >> p) || p < 1 || p > i - 1) { cout << "POINTS 0\n"; return 0; }
        origEdges.push_back({p, i});
        degree[p]++; degree[i]++;
    }
    vector<int> leaves;
    for (int i = 1; i <= N; ++i) if (degree[i] == 1) leaves.push_back(i);

    int K;
    if (!(fout >> K) || K < 1 || K > 4LL * N) { cout << "POINTS 0\n"; return 0; }
    vector<array<int,4>> bags(K);
    vector<unsigned char> sz(K);
    vector<int> occ(N + 1, 0);
    vector<uint64_t> covered;
    covered.reserve((size_t)K * 6);
    const uint64_t BASE = (uint64_t)N + 1;
    for (int i = 0; i < K; ++i) {
        int s;
        if (!(fout >> s) || s < 0 || s > 4) { cout << "POINTS 0\n"; return 0; }
        sz[i] = (unsigned char)s;
        for (int j = 0; j < s; ++j) {
            int x;
            if (!(fout >> x) || x < 1 || x > N) { cout << "POINTS 0\n"; return 0; }
            for (int q = 0; q < j; ++q) if (bags[i][q] == x) { cout << "POINTS 0\n"; return 0; }
            bags[i][j] = x;
            occ[x]++;
        }
        for (int a = 0; a < s; ++a) for (int b = a + 1; b < s; ++b) {
            int x = bags[i][a], y = bags[i][b];
            if (x > y) swap(x, y);
            covered.push_back((uint64_t)x * BASE + (uint64_t)y);
        }
    }
    sort(covered.begin(), covered.end());
    covered.erase(unique(covered.begin(), covered.end()), covered.end());
    auto is_covered = [&](int a, int b) -> bool {
        if (a > b) swap(a, b);
        uint64_t key = (uint64_t)a * BASE + (uint64_t)b;
        return binary_search(covered.begin(), covered.end(), key);
    };
    for (auto &e : origEdges) if (!is_covered(e.first, e.second)) { cout << "POINTS 0\n"; return 0; }
    if (!leaves.empty()) {
        for (size_t i = 0; i < leaves.size(); ++i) {
            int a = leaves[i], b = leaves[(i + 1) % leaves.size()];
            if (!is_covered(a, b)) { cout << "POINTS 0\n"; return 0; }
        }
    }

    vector<int> both(N + 1, 0);
    DSU dsu(K);
    int unions = 0;
    for (int e = 0; e < K - 1; ++e) {
        int u, v;
        if (!(fout >> u >> v) || u < 1 || u > K || v < 1 || v > K || u == v) {
            cout << "POINTS 0\n"; return 0;
        }
        if (!dsu.unite(u, v)) { cout << "POINTS 0\n"; return 0; }
        ++unions;
        int su = sz[u - 1], sv = sz[v - 1];
        for (int i = 0; i < su; ++i) for (int j = 0; j < sv; ++j)
            if (bags[u - 1][i] == bags[v - 1][j]) both[bags[u - 1][i]]++;
    }
    if (unions != K - 1) { cout << "POINTS 0\n"; return 0; }
    for (int x = 1; x <= N; ++x) {
        if (occ[x] == 0 || both[x] != occ[x] - 1) { cout << "POINTS 0\n"; return 0; }
    }
    string extra;
    if (fout >> extra) { cout << "POINTS 0\n"; return 0; }

    double ans;
    if (K == 0) ans = 100.0;
    else {
        double L = 60.0 * max(0.0, (5.0 * N - (double)K) / (2.0 * N));
        if (L <= 60.0) ans = max(0.0, min(100.0, L));
        else {
            double r = 3.0 * (double)N / (double)K;
            ans = max(0.0, min(100.0, 60.0 + log(r)));
        }
    }
    cout.setf(ios::fixed); cout << setprecision(10) << "POINTS " << ans << "\n";
    return 0;
}
