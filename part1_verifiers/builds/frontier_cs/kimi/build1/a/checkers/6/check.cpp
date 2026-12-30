#include <bits/stdc++.h>
using namespace std;

static double score_map(int k, int n) {
    double ratio = double(k) / n;
    double low = 60.0 * max(0.0, (6.0 - ratio) / 4.5);
    if (low <= 60.0) return low;
    return min(100.0, 60.0 + log(1.5 * n / k));
}

int main(int argc, char **argv) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    try {
        if (argc < 3) { cout << "POINTS 0\n"; return 0; }
        ifstream in(argv[1]), out(argv[2]);
        int T;
        if (!(in >> T) || T < 1) { cout << "POINTS 0\n"; return 0; }
        double total = 0;
        for (int tc = 0; tc < T; ++tc) {
            int n, m;
            if (!(in >> n >> m) || n < 1 || n > 40 || m < 0) throw 1;
            vector<vector<unsigned char>> adj(n + 1, vector<unsigned char>(n + 1));
            for (int i = 0, a, b; i < m; ++i) {
                if (!(in >> a >> b) || a < 1 || b > n || a >= b || adj[a][b]) throw 1;
                adj[a][b] = adj[b][a] = 1;
            }
            int k;
            if (!(out >> k) || k < 1 || k > 240) { cout << "POINTS 0\n"; return 0; }
            vector<int> q(k);
            for (int &v : q) if (!(out >> v) || v != k) { cout << "POINTS 0\n"; return 0; }
            vector<vector<int>> c(k, vector<int>(k));
            vector<unsigned char> seen(n + 1), edge_seen((n + 1) * (n + 1));
            auto edge_id = [&](int a, int b) {
                if (a > b) swap(a, b);
                return a * (n + 1) + b;
            };
            for (int i = 0; i < k; ++i) for (int j = 0; j < k; ++j) {
                if (!(out >> c[i][j]) || c[i][j] < 1 || c[i][j] > n) { cout << "POINTS 0\n"; return 0; }
                seen[c[i][j]] = 1;
                if (i && c[i - 1][j] != c[i][j]) {
                    int a = c[i - 1][j], b = c[i][j];
                    if (!adj[a][b]) { cout << "POINTS 0\n"; return 0; }
                    edge_seen[edge_id(a, b)] = 1;
                }
                if (j && c[i][j - 1] != c[i][j]) {
                    int a = c[i][j - 1], b = c[i][j];
                    if (!adj[a][b]) { cout << "POINTS 0\n"; return 0; }
                    edge_seen[edge_id(a, b)] = 1;
                }
            }
            for (int v = 1; v <= n; ++v) if (!seen[v]) { cout << "POINTS 0\n"; return 0; }
            for (int a = 1; a <= n; ++a) for (int b = a + 1; b <= n; ++b)
                if (adj[a][b] && !edge_seen[edge_id(a, b)]) { cout << "POINTS 0\n"; return 0; }
            total += score_map(k, n);
        }
        string extra;
        if (out >> extra) { cout << "POINTS 0\n"; return 0; }
        cout << fixed << setprecision(10) << "POINTS " << total / T << '\n';
    } catch (...) { cout << "POINTS 0\n"; }
    return 0;
}
