#include <bits/stdc++.h>
using namespace std;

struct Scenario {
    int n, m;
    vector<int> a, b;
};

static double score_for(int K, int N) {
    if (K <= 0) return 100.0;
    double L = 60.0 * max(0.0, (6.0 - (double)K / (double)N) / 4.5);
    if (L <= 60.0) return max(0.0, min(100.0, L));
    double r = (1.5 * (double)N) / (double)K;
    return max(0.0, min(100.0, 60.0 + log(r)));
}

int main(int argc, char** argv) {
    if (argc < 3) { cout << "POINTS 0\n"; return 0; }
    ifstream fin(argv[1]);
    ifstream fout(argv[2]);
    if (!fin || !fout) { cout << "POINTS 0\n"; return 0; }
    fout.seekg(0, ios::end);
    if ((long long)fout.tellg() > 20000000LL) { cout << "POINTS 0\n"; return 0; }
    fout.seekg(0, ios::beg);

    int T;
    if (!(fin >> T) || T < 1 || T > 1000) { cout << "POINTS 0\n"; return 0; }
    vector<Scenario> sc(T);
    for (int t = 0; t < T; ++t) {
        if (!(fin >> sc[t].n >> sc[t].m)) { cout << "POINTS 0\n"; return 0; }
        if (sc[t].n < 1 || sc[t].n > 40 || sc[t].m < 0 || sc[t].m > sc[t].n * (sc[t].n - 1) / 2) {
            cout << "POINTS 0\n"; return 0;
        }
        sc[t].a.resize(sc[t].m);
        sc[t].b.resize(sc[t].m);
        for (int i = 0; i < sc[t].m; ++i) {
            if (!(fin >> sc[t].a[i] >> sc[t].b[i])) { cout << "POINTS 0\n"; return 0; }
            if (sc[t].a[i] < 1 || sc[t].a[i] > sc[t].n || sc[t].b[i] < 1 || sc[t].b[i] > sc[t].n ||
                sc[t].a[i] == sc[t].b[i]) { cout << "POINTS 0\n"; return 0; }
        }
    }

    double total = 0.0;
    for (int t = 0; t < T; ++t) {
        int N = sc[t].n;
        int K;
        if (!(fout >> K) || K < 1 || K > 240) { cout << "POINTS 0\n"; return 0; }
        vector<int> q(K);
        for (int i = 0; i < K; ++i) {
            if (!(fout >> q[i]) || q[i] != K) { cout << "POINTS 0\n"; return 0; }
        }
        vector<vector<int>> c(K, vector<int>(K));
        for (int i = 0; i < K; ++i) {
            for (int j = 0; j < K; ++j) {
                if (!(fout >> c[i][j]) || c[i][j] < 1 || c[i][j] > N) {
                    cout << "POINTS 0\n"; return 0;
                }
            }
        }

        vector<char> seen(N + 1, 0);
        for (int i = 0; i < K; ++i) for (int j = 0; j < K; ++j) seen[c[i][j]] = 1;
        for (int x = 1; x <= N; ++x) if (!seen[x]) { cout << "POINTS 0\n"; return 0; }

        vector<vector<char>> edge(N + 1, vector<char>(N + 1, 0));
        for (int i = 0; i < sc[t].m; ++i) {
            int u = sc[t].a[i], v = sc[t].b[i];
            edge[u][v] = edge[v][u] = 1;
        }
        vector<vector<char>> found(N + 1, vector<char>(N + 1, 0));
        auto check_pair = [&](int x, int y) -> bool {
            if (x == y) return true;
            if (x < 1 || x > N || y < 1 || y > N || !edge[x][y]) return false;
            found[x][y] = found[y][x] = 1;
            return true;
        };
        for (int i = 0; i < K; ++i) {
            for (int j = 0; j < K; ++j) {
                if (i + 1 < K && !check_pair(c[i][j], c[i + 1][j])) { cout << "POINTS 0\n"; return 0; }
                if (j + 1 < K && !check_pair(c[i][j], c[i][j + 1])) { cout << "POINTS 0\n"; return 0; }
            }
        }
        for (int i = 0; i < sc[t].m; ++i) {
            int u = sc[t].a[i], v = sc[t].b[i];
            if (!found[u][v]) { cout << "POINTS 0\n"; return 0; }
        }
        total += score_for(K, N);
    }

    string extra;
    if (fout >> extra) { cout << "POINTS 0\n"; return 0; }
    double ans = total / T;
    ans = max(0.0, min(100.0, ans));
    cout.setf(ios::fixed); cout << setprecision(10) << "POINTS " << ans << "\n";
    return 0;
}
