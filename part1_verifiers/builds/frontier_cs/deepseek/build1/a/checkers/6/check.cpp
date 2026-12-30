#include <bits/stdc++.h>
using namespace std;

static void pts(long double p) {
    if (!isfinite((double)p)) p = 0;
    if (p < 0) p = 0;
    if (p > 100) p = 100;
    cout.setf(ios::fixed);
    cout << setprecision(10) << "POINTS " << (double)p << "\n";
}

static long long fileSize(const char* path) {
    ifstream f(path, ios::binary | ios::ate);
    if (!f) return -1;
    return (long long)f.tellg();
}

struct Scenario {
    int N = 0, M = 0;
    vector<pair<int,int>> edges;
};

int main(int argc, char** argv) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    if (argc < 3) { pts(0); return 0; }
    if (fileSize(argv[2]) < 0 || fileSize(argv[2]) > 16'000'000) { pts(0); return 0; }
    ifstream in(argv[1]), out(argv[2]);
    if (!in || !out) { pts(0); return 0; }

    int T;
    if (!(in >> T) || T < 1 || T > 100) { pts(0); return 0; }
    vector<Scenario> sc(T);
    for (int t = 0; t < T; ++t) {
        int N, M;
        if (!(in >> N >> M) || N < 1 || N > 40 || M < 0 || M > N * (N - 1) / 2) {
            pts(0); return 0;
        }
        sc[t].N = N; sc[t].M = M;
        sc[t].edges.resize(M);
        for (int i = 0; i < M; ++i) {
            int a, b;
            if (!(in >> a >> b) || a < 1 || b < 1 || a > N || b > N || a == b) {
                pts(0); return 0;
            }
            sc[t].edges[i] = {a, b};
        }
    }

    long double totalP = 0;
    for (int t = 0; t < T; ++t) {
        int N = sc[t].N;
        long long Pll;
        if (!(out >> Pll) || Pll < 1 || Pll > 240) { pts(0); return 0; }
        int K = (int)Pll;
        vector<int> Q(K);
        for (int i = 0; i < K; ++i) {
            long long q;
            if (!(out >> q) || q != K) { pts(0); return 0; }
            Q[i] = K;
        }
        vector<vector<int>> c(K, vector<int>(K));
        for (int i = 0; i < K; ++i) for (int j = 0; j < K; ++j) {
            long long v;
            if (!(out >> v) || v < 1 || v > N) { pts(0); return 0; }
            c[i][j] = (int)v;
        }

        vector<vector<char>> adj(N + 1, vector<char>(N + 1, 0));
        for (auto [a,b] : sc[t].edges) adj[a][b] = adj[b][a] = 1;
        vector<char> used(N + 1, 0);
        vector<vector<char>> seen(N + 1, vector<char>(N + 1, 0));
        for (int i = 0; i < K; ++i) for (int j = 0; j < K; ++j) {
            int a = c[i][j];
            used[a] = 1;
            if (i + 1 < K) {
                int b = c[i + 1][j];
                if (a != b) {
                    if (!adj[a][b]) { pts(0); return 0; }
                    seen[a][b] = seen[b][a] = 1;
                }
            }
            if (j + 1 < K) {
                int b = c[i][j + 1];
                if (a != b) {
                    if (!adj[a][b]) { pts(0); return 0; }
                    seen[a][b] = seen[b][a] = 1;
                }
            }
        }
        for (int i = 1; i <= N; ++i) if (!used[i]) { pts(0); return 0; }
        for (auto [a,b] : sc[t].edges) {
            if (!seen[a][b]) { pts(0); return 0; }
        }

        long double low = 60.0L * max((long double)0,
                                     ((long double)6 * N - K) / ((long double)4.5L * N));
        long double P;
        if (low <= 60.0L) {
            P = low;
        } else {
            long double r = 1.5L * N / (long double)K;
            P = min((long double)100, 60.0L + logl(r));
        }
        totalP += P;
    }
    {
        string extra;
        if (out >> extra) { pts(0); return 0; }
    }
    pts(totalP / (long double)T);
    return 0;
}
