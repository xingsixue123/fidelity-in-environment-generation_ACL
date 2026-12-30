#include <bits/stdc++.h>
using namespace std;
struct DSU {
    vector<int> p;
    explicit DSU(int n): p(n, -1) {}
    int find(int x) { while (p[x] >= 0) { if (p[p[x]] >= 0) p[x] = p[p[x]]; x = p[x]; } return x; }
    bool join(int a, int b) {
        a = find(a); b = find(b); if (a == b) return false;
        if (p[a] > p[b]) swap(a, b);
        p[a] += p[b]; p[b] = a; return true;
    }
};
int main(int argc, char **argv) {
    ios::sync_with_stdio(false); cin.tie(nullptr);
    try {
        if (argc < 3) { cout << "POINTS 0\n"; return 0; }
        ifstream in(argv[1]), out(argv[2]);
        int n; if (!(in >> n) || n < 4 || n > 100000) throw 1;
        vector<int> parent(n + 1), degree(n + 1);
        vector<pair<int,int>> required;
        for (int v = 2; v <= n; ++v) {
            if (!(in >> parent[v]) || parent[v] < 1 || parent[v] >= v) throw 1;
            ++degree[parent[v]]; ++degree[v]; required.push_back({parent[v], v});
        }
        vector<int> leaves; for (int v = 1; v <= n; ++v) if (degree[v] == 1) leaves.push_back(v);
        for (int i = 0; i < int(leaves.size()); ++i)
            required.push_back({leaves[i], leaves[(i + 1) % leaves.size()]});
        int k; if (!(out >> k) || k < 1 || k > 4 * n) { cout << "POINTS 0\n"; return 0; }
        vector<vector<int>> occurrences(n + 1), tree(k + 1);
        vector<int> mark(k + 1);
        vector<uint64_t> pairs; pairs.reserve(size_t(k) * 6);
        auto code = [&](int a, int b) {
            if (a > b) swap(a, b);
            return uint64_t(a) * (n + 1) + b;
        };
        for (int i = 1; i <= k; ++i) {
            int z; if (!(out >> z) || z < 0 || z > 4) { cout << "POINTS 0\n"; return 0; }
            vector<int> vals(z);
            for (int &v : vals) {
                if (!(out >> v) || v < 1 || v > n) { cout << "POINTS 0\n"; return 0; }
                occurrences[v].push_back(i);
            }
            vector<int> sorted = vals; sort(sorted.begin(), sorted.end());
            if (adjacent_find(sorted.begin(), sorted.end()) != sorted.end()) { cout << "POINTS 0\n"; return 0; }
            for (int a = 0; a < z; ++a) for (int b = a + 1; b < z; ++b) pairs.push_back(code(vals[a], vals[b]));
        }
        DSU dsu(k + 1);
        for (int i = 0, a, b; i < k - 1; ++i) {
            if (!(out >> a >> b) || a < 1 || b < 1 || a > k || b > k || a == b) { cout << "POINTS 0\n"; return 0; }
            tree[a].push_back(b); tree[b].push_back(a);
            if (!dsu.join(a, b)) { cout << "POINTS 0\n"; return 0; }
        }
        string extra; if (out >> extra) { cout << "POINTS 0\n"; return 0; }
        if (dsu.find(1) != dsu.find(k)) { cout << "POINTS 0\n"; return 0; }
        sort(pairs.begin(), pairs.end());
        for (auto [a,b] : required) if (!binary_search(pairs.begin(), pairs.end(), code(a,b))) { cout << "POINTS 0\n"; return 0; }
        vector<int> stack;
        for (int v = 1; v <= n; ++v) {
            if (occurrences[v].empty()) { cout << "POINTS 0\n"; return 0; }
            for (int node : occurrences[v]) mark[node] = v;
            int seen = 0; stack.assign(1, occurrences[v][0]); mark[stack[0]] = 0;
            while (!stack.empty()) {
                int node = stack.back(); stack.pop_back(); ++seen;
                for (int to : tree[node]) if (mark[to] == v) { mark[to] = 0; stack.push_back(to); }
            }
            if (seen != int(occurrences[v].size())) { cout << "POINTS 0\n"; return 0; }
        }
        double low = 60.0 * max(0.0, (5.0 * n - k) / (2.0 * n));
        double points = low <= 60 ? low : min(100.0, 60.0 + log(3.0 * n / k));
        cout << fixed << setprecision(10) << "POINTS " << points << '\n';
    } catch (...) { cout << "POINTS 0\n"; }
}
