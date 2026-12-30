// Checker for problem 207 (Efficient Sorting vs Jerry).  Usage: check <input> <output> <ref>
// ref file: "B H" (baseline and target efficiency values, integers), optional extra lines ignored.
// Prints diagnostics then, as last line, "POINTS x".
#include <bits/stdc++.h>
using namespace std;
typedef long long ll;
typedef __int128 lll;

static const size_t MAX_OUT_BYTES = 64u << 20;   // contestant output larger than this is rejected

static bool readFile(const char* path, size_t cap, vector<char>& buf, bool& tooBig) {
    tooBig = false;
    FILE* f = fopen(path, "rb");
    if (!f) return false;
    buf.clear();
    size_t chunk = 1 << 20;
    while (true) {
        size_t old = buf.size();
        buf.resize(old + chunk);
        size_t got = fread(buf.data() + old, 1, chunk, f);
        buf.resize(old + got);
        if (buf.size() > cap) { tooBig = true; break; }
        if (got < chunk) break;
    }
    fclose(f);
    return true;
}

struct Tok {
    const char* p; const char* e;
    Tok(const vector<char>& b) : p(b.data()), e(b.data() + b.size()) {}
    static bool ws(char c) { return c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\v' || c == '\f'; }
    void skip() { while (p < e && ws(*p)) p++; }
    bool atEnd() { skip(); return p >= e; }
    // parse signed decimal integer token; returns 0 on success, 1 if no token, 2 if malformed/overflow
    int next(ll& out) {
        skip();
        if (p >= e) return 1;
        const char* q = p; bool neg = false;
        if (*q == '-') { neg = true; q++; }
        if (q >= e || !(*q >= '0' && *q <= '9')) { while (p < e && !ws(*p)) p++; return 2; }
        lll v = 0; int digits = 0;
        while (q < e && *q >= '0' && *q <= '9') { v = v * 10 + (*q - '0'); if (++digits > 30) { v = ((lll)1) << 100; } q++; }
        if (q < e && !ws(*q)) { while (q < e && !ws(*q)) q++; p = q; return 2; }
        p = q;
        if (v > (lll)LLONG_MAX) return 2;
        out = neg ? -(ll)v : (ll)v;
        return 0;
    }
};

static void finish(double pts, const char* msg) {
    if (!(pts >= 0)) pts = 0;
    if (pts > 100) pts = 100;
    if (msg && *msg) printf("%s\n", msg);
    printf("POINTS %.9f\n", pts);
    exit(0);
}

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    // ---- input ----
    vector<char> inbuf; bool big;
    if (!readFile(argv[1], (size_t)1 << 30, inbuf, big) || big) finish(0, "cannot read input");
    Tok ti(inbuf);
    ll N, M;
    if (ti.next(N) || N < 1 || N > 10000000) finish(0, "bad input N");
    vector<int> S(N);
    for (ll i = 0; i < N; i++) { ll v; if (ti.next(v) || v < 0 || v >= N) finish(0, "bad input S"); S[i] = (int)v; }
    if (ti.next(M) || M < 0 || M > 100000000) finish(0, "bad input M");
    vector<int> X(M), Y(M);
    for (ll j = 0; j < M; j++) {
        ll a, b;
        if (ti.next(a) || ti.next(b) || a < 0 || b < 0 || a >= N || b >= N) finish(0, "bad input swaps");
        X[j] = (int)a; Y[j] = (int)b;
    }
    // ---- reference ----
    ll B = -1, H = -1;
    {
        vector<char> rb; bool bg;
        if (argc >= 4 && readFile(argv[3], 1 << 20, rb, bg) && !bg) {
            Tok tr(rb); ll b, h;
            if (tr.next(b) == 0 && tr.next(h) == 0 && b >= 0 && h >= 0) { B = b; H = h; }
        }
    }
    // ---- contestant output ----
    vector<char> ob; bool tooBig;
    if (!readFile(argv[2], MAX_OUT_BYTES, ob, tooBig)) finish(0, "cannot read output");
    if (tooBig) finish(0, "output too large");
    Tok to(ob);
    ll R;
    int rc = to.next(R);
    if (rc) finish(0, "missing/invalid R");
    if (R < 0 || R > M) finish(0, "R out of range [0,M]");
    vector<int> A = S;
    ll sum = 0;
    for (ll k = 0; k < R; k++) {
        ll u, v;
        if (to.next(u) || to.next(v)) finish(0, "missing/invalid swap line");
        if (u < 0 || u >= N || v < 0 || v >= N) finish(0, "swap index out of range");
        swap(A[X[k]], A[Y[k]]);
        swap(A[u], A[v]);
        sum += (u > v ? u - v : v - u);
    }
    ll claimed;
    if (to.next(claimed)) finish(0, "missing/invalid V line");
    if (!to.atEnd()) finish(0, "extra tokens after V");
    for (ll i = 0; i < N; i++) if (A[i] != i) finish(0, "array not sorted after R rounds");
    lll Vtrue = (lll)R * (lll)sum;     // fits in 64 bits for all legal inputs, kept wide for safety
    if (Vtrue != (lll)claimed) {
        printf("claimed V=%lld, recomputed V=%lld\n", claimed, (ll)Vtrue);
        finish(0, "V mismatch");
    }
    ll V = (ll)Vtrue;
    printf("R=%lld sumdist=%lld V=%lld\n", R, sum, V);
    if (V == 0) finish(100, "V=0");
    if (B < 0 || H < 0) {
        // reference missing: fall back to an in-checker baseline guess is not possible; give 60 for any valid answer
        finish(60, "no reference; valid output");
    }
    printf("B=%lld H=%lld\n", B, H);
    double P;
    if (H == 0) {
        // zero target: cannot have V>0 reach r>=1; use lower band relative to B
        P = (B > 0) ? 60.0 * max(0.0, (double)(B - V) / (double)B) : 0.0;
    } else if (V >= H) {
        if (B > H) P = 60.0 * max(0.0, (double)(B - V) / (double)(B - H));
        else P = (V == H) ? 60.0 : 0.0;           // degenerate B<=H: only matching/beating H scores
    } else {
        P = min(100.0, 60.0 + (double)logl((long double)H / (long double)V));
    }
    finish(P, "");
}
