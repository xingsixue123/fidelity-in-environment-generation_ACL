// Checker for problem 183: Maximum Independent Set (heuristic, scored vs stored reference size R)
// usage: check <input> <contestant_output> <reference>
// Output must be exactly N whitespace-separated tokens, each exactly "0" or "1".
// Validity: no edge with both endpoints selected. K = number of selected vertices.
// P_low = 60*K/R ; if P_low <= 60: P = max(0,P_low) else P = min(100, 60 + ln(K/R)).
#include <bits/stdc++.h>
using namespace std;

static void fin(double p, const char* msg) {
    if (!(p >= 0)) p = 0;
    if (p > 100) p = 100;
    if (msg && *msg) printf("%s\n", msg);
    printf("POINTS %.6f\n", p);
    exit(0);
}

static bool readFile(const char* path, string& out, size_t cap) {
    FILE* f = fopen(path, "rb");
    if (!f) return false;
    out.clear();
    char buf[1 << 16];
    size_t r;
    while ((r = fread(buf, 1, sizeof buf, f)) > 0) {
        out.append(buf, r);
        if (out.size() > cap) { fclose(f); return false; }
    }
    fclose(f);
    return true;
}

// parse non-negative / signed integer tokens from a trusted-ish buffer
struct Tok {
    const string& s; size_t p;
    Tok(const string& str) : s(str), p(0) {}
    bool next(long long& v) {
        while (p < s.size() && isspace((unsigned char)s[p])) p++;
        if (p >= s.size()) return false;
        bool neg = false;
        if (s[p] == '-') { neg = true; p++; }
        if (p >= s.size() || !isdigit((unsigned char)s[p])) return false;
        long long x = 0;
        int digits = 0;
        while (p < s.size() && isdigit((unsigned char)s[p])) {
            if (++digits > 18) return false;
            x = x * 10 + (s[p] - '0'); p++;
        }
        v = neg ? -x : x;
        return true;
    }
};

int main(int argc, char** argv) {
    if (argc < 4) fin(0, "usage: check in out ref");
    string in;
    if (!readFile(argv[1], in, (size_t)256 << 20)) fin(0, "cannot read input");
    Tok ti(in);
    long long N, M;
    if (!ti.next(N) || !ti.next(M) || N < 1 || N > 2000000 || M < 0) fin(0, "bad input");
    vector<int> eu, ev;
    eu.reserve(M); ev.reserve(M);
    for (long long i = 0; i < M; i++) {
        long long u, v;
        if (!ti.next(u) || !ti.next(v)) break;
        if (u < 1 || v < 1 || u > N || v > N || u == v) continue;
        eu.push_back((int)(u - 1)); ev.push_back((int)(v - 1));
    }
    in.clear(); in.shrink_to_fit();

    // ---- reference
    long long R = -1;
    {
        string rs;
        if (readFile(argv[3], rs, 1 << 20)) {
            Tok tr(rs); long long v;
            if (tr.next(v) && v > 0) R = v;
        }
    }
    if (R <= 0) {
        // fallback: static min-degree greedy independent set as the reference
        vector<int> deg(N, 0);
        for (size_t i = 0; i < eu.size(); i++) { deg[eu[i]]++; deg[ev[i]]++; }
        vector<int> ord(N); iota(ord.begin(), ord.end(), 0);
        stable_sort(ord.begin(), ord.end(), [&](int a, int b) { return deg[a] < deg[b]; });
        vector<vector<int>> adj(N);
        for (size_t i = 0; i < eu.size(); i++) { adj[eu[i]].push_back(ev[i]); adj[ev[i]].push_back(eu[i]); }
        vector<char> blocked(N, 0);
        long long c = 0;
        for (int v : ord) if (!blocked[v]) { c++; blocked[v] = 1; for (int u : adj[v]) blocked[u] = 1; }
        R = max(1LL, c);
    }

    // ---- contestant output: stream tokens
    FILE* f = fopen(argv[2], "rb");
    if (!f) fin(0, "cannot open output");
    vector<char> x(N, 0);
    long long cnt = 0;
    {
        static char buf[1 << 16];
        size_t r;
        bool inTok = false; int tokLen = 0; char tokCh = 0;
        long long total = 0;
        auto endTok = [&]() -> bool {
            // returns false on error
            if (tokLen != 1 || (tokCh != '0' && tokCh != '1')) return false;
            if (cnt >= N) return false;  // too many tokens
            x[cnt++] = (tokCh == '1');
            return true;
        };
        while ((r = fread(buf, 1, sizeof buf, f)) > 0) {
            total += r;
            if (total > ((long long)1 << 28)) { fclose(f); fin(0, "output too large"); }
            for (size_t i = 0; i < r; i++) {
                unsigned char c = buf[i];
                if (c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\v' || c == '\f') {
                    if (inTok) { inTok = false; if (!endTok()) { fclose(f); fin(0, "invalid token / too many tokens"); } tokLen = 0; }
                } else {
                    if (!inTok) { inTok = true; tokLen = 0; tokCh = (char)c; }
                    tokLen++;
                    if (tokLen > 1) { fclose(f); fin(0, "invalid token"); }
                }
            }
        }
        fclose(f);
        if (inTok) { if (!endTok()) fin(0, "invalid token / too many tokens"); }
    }
    if (cnt != N) fin(0, "wrong number of tokens");

    long long K = 0;
    for (long long i = 0; i < N; i++) K += x[i];
    for (size_t i = 0; i < eu.size(); i++)
        if (x[eu[i]] && x[ev[i]]) {
            char m[128]; snprintf(m, sizeof m, "edge %d-%d inside set", eu[i] + 1, ev[i] + 1);
            fin(0, m);
        }
    if (K <= 0) fin(0, "empty set");
    double P;
    double low = 60.0 * (double)K / (double)R;
    if (low <= 60.0) P = max(0.0, low);
    else P = min(100.0, 60.0 + log((double)K / (double)R));
    char m[160]; snprintf(m, sizeof m, "K=%lld R=%lld", K, R);
    fin(P, m);
    return 0;
}
