// Checker for problem 6 (World Map).
// usage: check <input> <contestant output> <reference (unused)>
#include <bits/stdc++.h>
using namespace std;

// ---------- streaming token reader (whitespace separated, bounded) ----------
struct Reader {
    FILE* f;
    unsigned char buf[1 << 16];
    size_t pos = 0, len = 0;
    unsigned long long total = 0;
    bool over = false;  // exceeded byte cap
    unsigned long long cap = 400ull << 20;  // max bytes consumed
    explicit Reader(FILE* ff) : f(ff) {}
    int get() {
        if (pos == len) {
            if (!f) return -1;
            len = fread(buf, 1, sizeof buf, f);
            pos = 0;
            if (len == 0) return -1;
            total += len;
            if (total > cap) { over = true; len = 0; return -1; }
        }
        return buf[pos++];
    }
    int peek() {
        int c = get();
        if (c >= 0) --pos;
        return c;
    }
    static bool isws(int c) { return c == ' ' || c == '\n' || c == '\t' || c == '\r' || c == '\v' || c == '\f'; }
    // reads next token (<= maxlen chars). returns false at EOF / too long / over
    bool token(string& t, size_t maxlen = 64) {
        t.clear();
        int c;
        while ((c = get()) >= 0 && isws(c)) {}
        if (c < 0) return false;
        while (c >= 0 && !isws(c)) {
            if (t.size() >= maxlen) return false;
            t.push_back((char)c);
            c = get();
        }
        return true;
    }
    bool integer(long long& v) {
        string t;
        if (!token(t, 24)) return false;
        size_t i = 0;
        bool neg = false;
        if (t[0] == '+' || t[0] == '-') { neg = t[0] == '-'; i = 1; }
        if (i >= t.size() || t.size() - i > 18) return false;
        long long r = 0;
        for (; i < t.size(); i++) {
            if (t[i] < '0' || t[i] > '9') return false;
            r = r * 10 + (t[i] - '0');
        }
        v = neg ? -r : r;
        return true;
    }
    // true iff only whitespace remains (and the cap was not hit)
    bool cleanEnd() {
        int c;
        while ((c = get()) >= 0 && isws(c)) {}
        return c < 0 && !over;
    }
};

static void finish(double pts, const char* why) {
    if (why && *why) printf("%s\n", why);
    if (pts < 0) pts = 0;
    if (pts > 100) pts = 100;
    printf("POINTS %.6f\n", pts);
    exit(0);
}
static void gradererr(const char* msg) {
    fprintf(stderr, "GRADER ERROR: %s\n", msg);
    printf("GRADER ERROR: %s\n", msg);
    exit(3);
}


int main(int argc, char** argv) {
    if (argc < 3) gradererr("usage");
    FILE* fi = fopen(argv[1], "rb");
    if (!fi) gradererr("cannot open input");
    Reader in(fi);
    long long T;
    if (!in.integer(T) || T < 1 || T > 1000) gradererr("bad input T");
    FILE* fo = fopen(argv[2], "rb");
    if (!fo) finish(0, "cannot open output");
    Reader out(fo);
    double total = 0;
    for (long long sc = 0; sc < T; sc++) {
        long long N, M;
        if (!in.integer(N) || !in.integer(M)) gradererr("bad input");
        static bool adj[64][64];
        memset(adj, 0, sizeof adj);
        vector<pair<int, int>> edges;
        for (int i = 0; i < M; i++) {
            long long a, b;
            if (!in.integer(a) || !in.integer(b)) gradererr("bad input edge");
            adj[a][b] = adj[b][a] = true;
            edges.push_back({(int)a, (int)b});
        }
        long long K;
        if (!out.integer(K)) finish(0, "invalid: cannot read K");
        if (K < 1 || K > 240) finish(0, "invalid: K out of range [1,240]");
        for (int i = 0; i < K; i++) {
            long long q;
            if (!out.integer(q)) finish(0, "invalid: missing row-length line");
            if (q != K) finish(0, "invalid: row length != K");
        }
        vector<int> g((size_t)K * K);
        vector<char> present(N + 1, 0);
        for (long long i = 0; i < K * K; i++) {
            long long v;
            if (!out.integer(v)) finish(0, "invalid: grid truncated or malformed");
            if (v < 1 || v > N) finish(0, "invalid: color out of range");
            g[i] = (int)v;
            present[v] = 1;
        }
        for (int j = 1; j <= N; j++)
            if (!present[j]) finish(0, "invalid: a color is missing");
        static bool seen[64][64];
        memset(seen, 0, sizeof seen);
        for (int i = 0; i < K; i++)
            for (int j = 0; j < K; j++) {
                int u = g[i * K + j];
                if (j + 1 < K) {
                    int v = g[i * K + j + 1];
                    if (u != v) {
                        if (!adj[u][v]) finish(0, "invalid: forbidden adjacency");
                        seen[u][v] = seen[v][u] = true;
                    }
                }
                if (i + 1 < K) {
                    int v = g[(i + 1) * K + j];
                    if (u != v) {
                        if (!adj[u][v]) finish(0, "invalid: forbidden adjacency");
                        seen[u][v] = seen[v][u] = true;
                    }
                }
            }
        for (auto& e : edges)
            if (!seen[e.first][e.second]) finish(0, "invalid: required adjacency missing");
        double x = (double)K, a = 1.5 * (double)N;
        double L = 60.0 * max(0.0, (6.0 - x / N) / 4.5);
        double P = (L <= 60.0) ? L : min(100.0, 60.0 + log(a / x));
        printf("scenario %lld: N=%lld K=%lld points=%.4f\n", sc, N, K, P);
        total += P;
    }
    if (!out.cleanEnd()) finish(0, "invalid: extra non-whitespace output after the answer (or output too large)");
    finish(total / T, "");
}
