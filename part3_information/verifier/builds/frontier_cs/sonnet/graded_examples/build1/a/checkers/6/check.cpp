// Checker for problem 6 (World Map, IOI 2025).  usage: check <input> <output> <reference>
// Input: T scenarios (N M, then M pairs).  Output per scenario (sample-grader format):
//   P / Q[0..P-1] / P rows of Q[i] integers.
// The file score is the mean of the per-scenario scores (every scenario must be valid, otherwise 0).
#include <bits/stdc++.h>
using namespace std;

static void finish(double pts, const char* msg) {
    if (!(pts >= 0)) pts = 0;
    if (pts > 100) pts = 100;
    printf("%s\nPOINTS %.6f\n", msg, pts);
    exit(0);
}
static string slurp(const char* path, size_t cap) {
    string s;
    FILE* f = fopen(path, "rb");
    if (!f) return s;
    char buf[1 << 16];
    size_t n;
    while ((n = fread(buf, 1, sizeof buf, f)) > 0) {
        s.append(buf, n);
        if (s.size() > cap) break;
    }
    fclose(f);
    return s;
}
struct Tok {
    const string& s;
    size_t i = 0;
    explicit Tok(const string& str) : s(str) {}
    int next(long long& v) {  // 0 EOF, 1 ok, 2 malformed
        while (i < s.size() && isspace((unsigned char)s[i])) i++;
        if (i >= s.size()) return 0;
        size_t j = i;
        while (j < s.size() && !isspace((unsigned char)s[j])) j++;
        size_t k = i;
        bool neg = false;
        if (s[k] == '-' || s[k] == '+') { neg = s[k] == '-'; k++; }
        if (k == j || j - k > 17) { i = j; return 2; }
        long long r = 0;
        for (size_t q = k; q < j; q++) {
            if (!isdigit((unsigned char)s[q])) { i = j; return 2; }
            r = r * 10 + (s[q] - '0');
        }
        v = neg ? -r : r;
        i = j;
        return 1;
    }
};

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    string in = slurp(argv[1], 1 << 24);
    Tok ti(in);
    long long T;
    ti.next(T);
    string out = slurp(argv[2], (size_t)16 << 20);
    Tok to(out);
    double total = 0;
    for (int sc = 0; sc < T; sc++) {
        long long N, M;
        ti.next(N);
        ti.next(M);
        vector<vector<char>> adj(N + 1, vector<char>(N + 1, 0));
        for (int i = 0; i < M; i++) {
            long long a, b;
            ti.next(a);
            ti.next(b);
            adj[a][b] = adj[b][a] = 1;
        }
        long long P;
        if (to.next(P) != 1) finish(0, "bad P");
        if (P < 1 || P > 240) finish(0, "K out of range [1,240]");
        for (int i = 0; i < P; i++) {
            long long q;
            if (to.next(q) != 1) finish(0, "bad Q");
            if (q != P) finish(0, "map is not square");
        }
        int K = (int)P;
        vector<vector<int>> C(K, vector<int>(K));
        vector<char> seen(N + 1, 0);
        for (int i = 0; i < K; i++)
            for (int j = 0; j < K; j++) {
                long long v;
                if (to.next(v) != 1) finish(0, "missing cell");
                if (v < 1 || v > N) finish(0, "color out of range");
                C[i][j] = (int)v;
                seen[v] = 1;
            }
        for (int c = 1; c <= N; c++)
            if (!seen[c]) finish(0, "some country is missing");
        vector<vector<char>> found(N + 1, vector<char>(N + 1, 0));
        for (int i = 0; i < K; i++)
            for (int j = 0; j < K; j++) {
                int dx[2] = {0, 1}, dy[2] = {1, 0};
                for (int d = 0; d < 2; d++) {
                    int a = i + dx[d], b = j + dy[d];
                    if (a >= K || b >= K) continue;
                    int u = C[i][j], v = C[a][b];
                    if (u == v) continue;
                    if (!adj[u][v]) finish(0, "adjacent cells of non-adjacent countries");
                    found[u][v] = found[v][u] = 1;
                }
            }
        // re-read adjacency list to verify every required pair appears
        // (adj matrix has symmetric entries; check each unordered pair once)
        for (int u = 1; u <= N; u++)
            for (int v = u + 1; v <= N; v++)
                if (adj[u][v] && !found[u][v]) finish(0, "required adjacency missing");
        double x = K, n = N, P_;
        double L = 60.0 * max(0.0, (6.0 - x / n) / 4.5);
        if (L <= 60.0) P_ = L;
        else P_ = min(100.0, 60.0 + log(1.5 * n / x));
        fprintf(stderr, "scenario %d N=%lld K=%d score=%.6f\n", sc, N, K, P_);
        total += P_;
    }
    long long extra;
    if (to.next(extra) != 0) finish(0, "trailing tokens");
    finish(T > 0 ? total / T : 0, "ok");
}
