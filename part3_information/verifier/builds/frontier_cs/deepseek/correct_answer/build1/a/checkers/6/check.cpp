#include <bits/stdc++.h>
using namespace std;

static double scoreMap(int N, int K) {
    double x = (double)K;
    if (x == 0) return 100.0;
    double a = 1.5 * (double)N;
    double L = 60.0 * max(0.0, (6.0 - x / (double)N) / 4.5);
    double P;
    if (L <= 60.0) P = L;
    else P = min(100.0, 60.0 + log(a / x));
    if (!(P >= 0.0)) P = 0.0;
    if (P > 100.0) P = 100.0;
    return P;
}

int main(int argc, char** argv) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    if (argc < 3) { cout << "POINTS 0\n"; return 0; }
    ifstream in(argv[1]);
    if (!in) { cout << "POINTS 0\n"; return 0; }
    int T;
    if (!(in >> T) || T < 0) { cout << "POINTS 0\n"; return 0; }
    vector<int> Ns(T), Ms(T);
    vector<vector<pair<int,int>>> edges(T);
    for (int tc = 0; tc < T; tc++) {
        int N, M;
        if (!(in >> N >> M)) { cout << "POINTS 0\n"; return 0; }
        Ns[tc] = N; Ms[tc] = M;
        edges[tc].resize(M);
        for (int i = 0; i < M; i++) {
            int a, b;
            if (!(in >> a >> b)) { cout << "POINTS 0\n"; return 0; }
            edges[tc][i] = {a, b};
        }
    }

    ifstream out(argv[2]);
    if (!out) { cout << "POINTS 0\n"; return 0; }
    {
        out.seekg(0, ios::end);
        streamoff sz = out.tellg();
        out.seekg(0, ios::beg);
        if (sz < 0 || sz > 100000000LL) { cout << "POINTS 0\n"; return 0; }
    }
    double sumP = 0.0;
    int scored = 0;
    bool parseDead = false;
    for (int tc = 0; tc < T; tc++) {
        int N = Ns[tc];
        if (parseDead) { continue; }
        long long KL;
        if (!(out >> KL)) { parseDead = true; continue; }
        if (KL < 1 || KL > 240) { parseDead = true; continue; }
        int K = (int)KL;
        vector<long long> Q(K);
        bool qok = true;
        long long totalCells = 0;
        for (int i = 0; i < K; i++) {
            if (!(out >> Q[i])) { parseDead = true; qok = false; break; }
            if (Q[i] < 0 || Q[i] > 240) qok = false;
            if (Q[i] == K) totalCells += Q[i];
        }
        if (parseDead) continue;
        bool valid = qok;
        vector<vector<int>> C(K);
        for (int i = 0; i < K; i++) {
            if (!qok) {
                // still consume a bounded number of tokens to try to stay aligned
                long long lim = (Q[i] >= 0 && Q[i] <= 240) ? Q[i] : 0;
                long long x;
                for (long long j = 0; j < lim; j++) if (!(out >> x)) { parseDead = true; break; }
                if (parseDead) break;
                continue;
            }
            C[i].resize(K);
            for (int j = 0; j < K; j++) {
                long long x;
                if (!(out >> x)) { parseDead = true; valid = false; break; }
                if (x < 1 || x > N) valid = false;
                C[i][j] = (int)x;
            }
            if (parseDead) break;
        }
        if (parseDead) continue;
        if (!qok) { // cannot reliably read the rest
            parseDead = true;
            continue;
        }
        if (!valid) { scored++; continue; }

        vector<int> cnt(N + 1, 0);
        for (int i = 0; i < K; i++) for (int j = 0; j < K; j++) cnt[C[i][j]]++;
        for (int c = 1; c <= N; c++) if (cnt[c] == 0) valid = false;
        vector<vector<char>> inEdge(N + 1, vector<char>(N + 1, 0));
        vector<vector<char>> present(N + 1, vector<char>(N + 1, 0));
        for (auto& e : edges[tc]) {
            int a = e.first, b = e.second;
            if (a > b) swap(a, b);
            if (a < 1 || a > N || b < 1 || b > N) { valid = false; continue; }
            inEdge[a][b] = 1;
        }
        for (int i = 0; i < K && valid; i++) for (int j = 0; j < K; j++) {
            if (i + 1 < K && C[i][j] != C[i+1][j]) {
                int a = C[i][j], b = C[i+1][j];
                if (a > b) swap(a, b);
                if (!inEdge[a][b]) valid = false;
                else present[a][b] = 1;
            }
            if (j + 1 < K && C[i][j] != C[i][j+1]) {
                int a = C[i][j], b = C[i][j+1];
                if (a > b) swap(a, b);
                if (!inEdge[a][b]) valid = false;
                else present[a][b] = 1;
            }
        }
        for (auto& e : edges[tc]) {
            int a = e.first, b = e.second;
            if (a > b) swap(a, b);
            if (a >= 1 && a <= N && b >= 1 && b <= N && !present[a][b]) valid = false;
        }
        scored++;
        if (valid) sumP += scoreMap(N, K);
    }
    double P = (T > 0) ? (sumP / (double)T) : 0.0;
    if (!(P >= 0.0)) P = 0.0;
    if (P > 100.0) P = 100.0;
    cout.setf(ios::fixed); cout << setprecision(10) << "POINTS " << P << "\n";
    return 0;
}
