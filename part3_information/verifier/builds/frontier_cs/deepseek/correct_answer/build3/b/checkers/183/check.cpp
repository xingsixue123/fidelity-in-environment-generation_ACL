#include <bits/stdc++.h>
using namespace std;

static void done(double p) {
    if (!isfinite(p)) p = 0;
    p = max(0.0, min(100.0, p));
    cout << "POINTS " << fixed << setprecision(12) << p << "\n";
}

int main(int argc, char** argv) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    if (argc < 3) { done(0); return 0; }
    ifstream in(argv[1]), out(argv[2]);
    ifstream ref(argc >= 4 ? argv[3] : "");
    int n, m;
    if (!(in >> n >> m) || n < 1 || m < 0) { done(0); return 0; }
    vector<pair<int,int>> edges;
    edges.reserve((size_t)m);
    for (int i = 0; i < m; ++i) {
        int u, v;
        if (!(in >> u >> v)) { done(0); return 0; }
        if (u < 1 || u > n || v < 1 || v > n) { done(0); return 0; }
        edges.emplace_back(u - 1, v - 1);
    }

    long long R = 1;
    if (ref) {
        if (!(ref >> R) || R <= 0) R = 1;
    }

    vector<unsigned char> sel(n, 0);
    long long K = 0;
    for (int i = 0; i < n; ++i) {
        int x;
        if (!(out >> x) || (x != 0 && x != 1)) { done(0); return 0; }
        sel[i] = (unsigned char)x;
        K += x;
    }
    string extra;
    if (out >> extra) { done(0); return 0; }

    for (auto [u, v] : edges) {
        if (sel[u] && sel[v]) { done(0); return 0; }
    }

    if (K == 0) { done(0); return 0; }
    double ratio = (double)K / (double)R;
    double low = 60.0 * ratio;
    double p;
    if (low <= 60.0) p = low;
    else p = 60.0 + log(ratio);
    done(p);
    return 0;
}
