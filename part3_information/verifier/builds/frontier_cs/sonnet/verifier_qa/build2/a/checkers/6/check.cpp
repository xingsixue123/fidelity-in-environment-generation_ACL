// Checker for problem 6 (World Map, IOI 2025).
// usage: check <input> <contestant output> <reference (unused)>
// Input file: T, then T scenarios "N M / A_i B_i ...".
// Output: for every scenario (no scenario count): K, then K values each equal to K (row lengths),
//         then the K x K grid. Whitespace is free. Anything non-whitespace afterwards => invalid.
#include <bits/stdc++.h>
using namespace std;

static void finish(double pts, const string& msg) {
    printf("%s\n", msg.c_str());
    if (pts < 0) pts = 0;
    if (pts > 100) pts = 100;
    printf("POINTS %.6f\n", pts);
    exit(0);
}

struct Tok {
    string buf; size_t p = 0;
    bool load(const char* fn, size_t cap) {
        FILE* f = fopen(fn, "rb");
        if (!f) return false;
        if (fseek(f, 0, SEEK_END) != 0) { fclose(f); return false; }
        long sz = ftell(f);
        if (sz < 0 || (size_t)sz > cap) { fclose(f); return false; }
        fseek(f, 0, SEEK_SET);
        buf.resize((size_t)sz);
        size_t got = sz > 0 ? fread(&buf[0], 1, (size_t)sz, f) : 0;
        fclose(f);
        buf.resize(got);
        return true;
    }
    void skipws() { while (p < buf.size() && (buf[p] == ' ' || buf[p] == '\n' || buf[p] == '\r' || buf[p] == '\t' || buf[p] == '\v' || buf[p] == '\f')) p++; }
    bool atEnd() { skipws(); return p >= buf.size(); }
    // strict integer token: -?digits ; returns false on EOF / malformed / overflow
    bool nextInt(long long& out) {
        skipws();
        if (p >= buf.size()) return false;
        size_t q = p; bool neg = false;
        if (buf[q] == '-') { neg = true; q++; }
        if (q >= buf.size() || !isdigit((unsigned char)buf[q])) return false;
        long long v = 0; int cnt = 0;
        while (q < buf.size() && isdigit((unsigned char)buf[q])) {
            v = v * 10 + (buf[q] - '0'); q++;
            if (++cnt > 17) return false;
        }
        if (q < buf.size() && !(buf[q] == ' ' || buf[q] == '\n' || buf[q] == '\r' || buf[q] == '\t' || buf[q] == '\v' || buf[q] == '\f')) return false;
        p = q; out = neg ? -v : v;
        return true;
    }
};

int main(int argc, char** argv) {
    if (argc < 3) { printf("usage\nPOINTS 0\n"); return 0; }
    Tok in, out;
    if (!in.load(argv[1], 1 << 26)) { printf("cannot read input\nPOINTS 0\n"); return 0; }
    long long T;
    if (!in.nextInt(T)) { printf("bad input\nPOINTS 0\n"); return 0; }
    if (!out.load(argv[2], 1 << 24)) finish(0, "output unreadable or too large");
    double sumPts = 0, minPts = 1e18;
    for (long long sc = 0; sc < T; sc++) {
        long long N = 0, M = 0;
        in.nextInt(N); in.nextInt(M);
        vector<vector<char>> adj(N + 1, vector<char>(N + 1, 0));
        vector<pair<int, int>> edges;
        for (long long i = 0; i < M; i++) {
            long long a = 0, b = 0; in.nextInt(a); in.nextInt(b);
            adj[a][b] = adj[b][a] = 1;
            edges.push_back({(int)a, (int)b});
        }
        long long K;
        if (!out.nextInt(K)) finish(0, "missing/invalid K");
        if (K < 1 || K > 240) finish(0, "K out of range [1,240]");
        for (long long i = 0; i < K; i++) {
            long long q;
            if (!out.nextInt(q)) finish(0, "missing/invalid row length");
            if (q != K) finish(0, "row length differs from K");
        }
        vector<int> C(K * K);
        for (long long i = 0; i < K * K; i++) {
            long long c;
            if (!out.nextInt(c)) finish(0, "missing/invalid grid cell");
            if (c < 1 || c > N) finish(0, "color out of range");
            C[i] = (int)c;
        }
        // check
        vector<char> used(N + 1, 0);
        vector<vector<char>> seen(N + 1, vector<char>(N + 1, 0));
        for (int i = 0; i < K; i++)
            for (int j = 0; j < K; j++) {
                int c = C[i * K + j]; used[c] = 1;
                if (i + 1 < K) { int d = C[(i + 1) * K + j]; if (d != c) { if (!adj[c][d]) finish(0, "adjacent cells with non-adjacent countries"); seen[c][d] = seen[d][c] = 1; } }
                if (j + 1 < K) { int d = C[i * K + j + 1]; if (d != c) { if (!adj[c][d]) finish(0, "adjacent cells with non-adjacent countries"); seen[c][d] = seen[d][c] = 1; } }
            }
        for (int c = 1; c <= N; c++) if (!used[c]) finish(0, "a country is missing from the map");
        for (auto& e : edges) if (!seen[e.first][e.second]) finish(0, "an adjacency is not realised");
        double x = (double)K, a = 1.5 * N;
        double L = 60.0 * max(0.0, (6.0 - x / N) / 4.5);
        double P;
        if (L <= 60.0) P = L; else P = min(100.0, 60.0 + log(a / x));
        sumPts += P; minPts = min(minPts, P);
    }
    if (!out.atEnd()) finish(0, "extra non-whitespace output after the complete answer");
    // several scenarios: the worst scenario decides (K/N is the maximum over scenarios in the original task)
    double P = (T > 0) ? minPts : 0;
    char buf[100]; snprintf(buf, sizeof buf, "valid, %lld scenario(s)", T);
    finish(P, buf);
}
