// Checker for problem 6 (World Map).  usage: check <input> <contestant output> <reference(ignored)>
#include <bits/stdc++.h>
using namespace std;

struct Reader {
    FILE* f; static const size_t BS = 1 << 16;
    unsigned char buf[BS]; size_t pos = 0, len = 0; bool bad = false;
    explicit Reader(FILE* ff) : f(ff) {}
    int peek() { if (pos == len) { len = f ? fread(buf, 1, BS, f) : 0; pos = 0; if (len == 0) return -1; } return buf[pos]; }
    void adv() { pos++; }
    void skipws() { for (;;) { int c = peek(); if (c == -1) return; if (c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\v' || c == '\f') adv(); else return; } }
    bool eof() { skipws(); return peek() == -1; }
    // reads an integer token; false on EOF / malformed token
    bool next(long long& v) {
        skipws(); int c = peek(); if (c == -1) return false;
        bool neg = false; if (c == '-' || c == '+') { neg = (c == '-'); adv(); c = peek(); }
        if (c < '0' || c > '9') { bad = true; return false; }
        long long x = 0; int nd = 0;
        while (c >= '0' && c <= '9') { if (nd < 18) x = x * 10 + (c - '0'); nd++; adv(); c = peek(); }
        if (nd > 18) { bad = true; return false; }
        if (c != -1 && !(c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\v' || c == '\f')) { bad = true; return false; }
        v = neg ? -x : x; return true;
    }
};

static double score_fn(double K, double N) {
    double L = 60.0 * max(0.0, (6.0 - K / N) / 4.5);
    if (L <= 60.0) return L;
    return min(100.0, 60.0 + log(1.5 * N / K));
}
static void finish(double p, const char* msg) {
    if (!(p >= 0)) p = 0;
    if (p > 100) p = 100;
    string m = msg; for (char& ch : m) if ((unsigned char)ch < 32 || (unsigned char)ch > 126) ch = '?';
    if (m.size() > 600) m.resize(600);
    printf("%s\nPOINTS %.6f\n", m.c_str(), p);
    exit(0);
}

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    FILE* fi = fopen(argv[1], "r"); if (!fi) finish(0, "cannot open input");
    int T; if (fscanf(fi, "%d", &T) != 1 || T < 1) finish(0, "bad input");
    FILE* fo = fopen(argv[2], "rb"); if (!fo) finish(0, "cannot open output");
    Reader rd(fo);
    double total = 0; string note;
    bool dead = false;
    for (int sc = 0; sc < T; sc++) {
        int N, M; if (fscanf(fi, "%d %d", &N, &M) != 2) finish(0, "bad input");
        vector<vector<char>> listed(N + 1, vector<char>(N + 1, 0));
        for (int i = 0; i < M; i++) { int a, b; if (fscanf(fi, "%d %d", &a, &b) != 2) finish(0, "bad input"); listed[a][b] = listed[b][a] = 1; }
        if (dead) continue;
        double pts = 0; string why;
        do {
            long long P;
            if (!rd.next(P)) { why = "missing/malformed P"; break; }
            if (P < 1 || P > 240) { why = "K out of [1,240]"; break; }
            int K = (int)P; bool ok = true;
            for (int i = 0; i < K; i++) { long long q; if (!rd.next(q)) { why = "missing Q"; ok = false; break; } if (q != K) { why = "row length != K (map must be square)"; ok = false; break; } }
            if (!ok) break;
            vector<vector<int>> C(K, vector<int>(K));
            for (int i = 0; i < K && ok; i++) for (int j = 0; j < K; j++) {
                long long v; if (!rd.next(v)) { why = "missing cell"; ok = false; break; }
                if (v < 1 || v > N) { why = "colour out of range"; ok = false; break; }
                C[i][j] = (int)v;
            }
            if (!ok) break;
            vector<char> present(N + 1, 0); vector<vector<char>> seen(N + 1, vector<char>(N + 1, 0));
            for (int i = 0; i < K && ok; i++) for (int j = 0; j < K; j++) {
                present[C[i][j]] = 1;
                if (i + 1 < K) { int a = C[i][j], b = C[i + 1][j]; if (a != b) { if (!listed[a][b]) { why = "adjacent cells of non-adjacent countries"; ok = false; break; } seen[a][b] = seen[b][a] = 1; } }
                if (j + 1 < K) { int a = C[i][j], b = C[i][j + 1]; if (a != b) { if (!listed[a][b]) { why = "adjacent cells of non-adjacent countries"; ok = false; break; } seen[a][b] = seen[b][a] = 1; } }
            }
            if (!ok) break;
            for (int c = 1; c <= N; c++) if (!present[c]) { why = "colour missing"; ok = false; break; }
            if (!ok) break;
            for (int a = 1; a <= N && ok; a++) for (int b = a + 1; b <= N; b++) if (listed[a][b] && !seen[a][b]) { why = "required adjacency missing"; ok = false; break; }
            if (!ok) break;
            pts = score_fn(K, N); why = "ok K=" + to_string(K) + " N=" + to_string(N);
        } while (0);
        if (pts == 0 && why.rfind("ok", 0) != 0) dead = true;  // cannot resynchronise after a failure
        note += "[sc" + to_string(sc) + ": " + why + "] ";
        total += pts;
    }
    if (!dead && !rd.eof()) { finish(0, "trailing garbage after last scenario"); }
    if (rd.bad && !dead) finish(0, "malformed token");
    finish(total / T, note.c_str());
}
