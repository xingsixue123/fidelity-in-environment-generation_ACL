// Checker for problem 207 "Efficient Sorting".
// usage: check <input> <contestant output> <ref>      (ref = "B H", two integers; may be empty/missing)
// prints diagnostics, then as LAST line: POINTS <x>
#include <bits/stdc++.h>
using namespace std;
typedef long long ll;
typedef unsigned long long ull;

static void finish(double pts, const char* msg = nullptr) {
    if (msg) printf("%s\n", msg);
    if (!(pts >= 0)) pts = 0;          // also catches NaN
    if (pts > 100) pts = 100;
    printf("POINTS %.9f\n", pts);
    fflush(stdout);
    exit(0);
}
[[noreturn]] static void invalid(const string& why) {
    printf("INVALID: %s\n", why.c_str());
    finish(0);
    exit(0);
}

// ---------------------------------------------------------------- streaming tokenizer
struct Tok {
    FILE* f; static const size_t BS = 1 << 16; unsigned char buf[BS]; size_t len = 0, pos = 0; bool eof = false;
    explicit Tok(FILE* ff) : f(ff) {}
    int get() {
        if (pos >= len) {
            if (eof || !f) return -1;
            len = fread(buf, 1, BS, f); pos = 0;
            if (len == 0) { eof = true; return -1; }
        }
        return buf[pos++];
    }
    static bool ws(int c) { return c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\v' || c == '\f'; }
    // status: 0 = ok, 1 = EOF (no token), 2 = malformed token (not an integer / too long / overflow)
    int next(ll& out) {
        int c = get();
        while (c != -1 && ws(c)) c = get();
        if (c == -1) return 1;
        bool neg = false; size_t n = 0; bool bad = false; ull v = 0; size_t digits = 0;
        if (c == '+' || c == '-') { neg = (c == '-'); c = get(); n++; if (c == -1 || ws(c)) return 2; }
        while (c != -1 && !ws(c)) {
            n++;
            if (c < '0' || c > '9') bad = true;
            else {
                digits++;
                if (v > (ull)(9223372036854775807ULL - (c - '0')) / 10) bad = true; // overflow
                else v = v * 10 + (c - '0');
            }
            if (n > 40) { // absurdly long token: stop reading it, it is invalid anyway
                return 2;
            }
            c = get();
        }
        if (bad || digits == 0) return 2;
        out = neg ? -(ll)v : (ll)v;
        return 0;
    }
};

// ---------------------------------------------------------------- instance
struct Inst { int N = 0, M = 0; vector<int> S0, X, Y; };

static bool readInst(const char* fn, Inst& I) {
    FILE* f = fopen(fn, "rb"); if (!f) return false;
    Tok t(f); ll v;
    if (t.next(v) != 0 || v < 1 || v > 10000000) { fclose(f); return false; }
    I.N = (int)v; I.S0.resize(I.N);
    for (int i = 0; i < I.N; i++) { if (t.next(v) != 0 || v < 0 || v >= I.N) { fclose(f); return false; } I.S0[i] = (int)v; }
    if (t.next(v) != 0 || v < 0 || v > 100000000) { fclose(f); return false; }
    I.M = (int)v; I.X.resize(I.M); I.Y.resize(I.M);
    for (int i = 0; i < I.M; i++) {
        ll a, b;
        if (t.next(a) != 0 || t.next(b) != 0 || a < 0 || b < 0 || a >= I.N || b >= I.N) { fclose(f); return false; }
        I.X[i] = (int)a; I.Y[i] = (int)b;
    }
    fclose(f);
    return true;
}

// ---------------------------------------------------------------- fallback reference values (only if ref file unusable)
// B: R = smallest feasible R, each round fix the smallest-index mismatched position.
// H: R = same, each round fix the mismatched element with the smallest displacement (heap greedy).
static int needFor(const Inst& I, int R) {
    int N = I.N; vector<int> B(N), Q(N), vis(N, 0);
    iota(B.begin(), B.end(), 0);
    for (int k = R - 1; k >= 0; k--) swap(B[I.X[k]], B[I.Y[k]]);
    for (int i = 0; i < N; i++) Q[B[i]] = i;
    int cyc = 0;
    for (int i = 0; i < N; i++) if (!vis[i]) { cyc++; int p = i; while (!vis[p]) { vis[p] = 1; p = Q[I.S0[p]]; } }
    return N - cyc;
}
static int minRounds(const Inst& I) {
    int lo = 0, hi = I.M;
    if (needFor(I, hi) > hi) return -1;
    while (lo < hi) { int mid = (lo + hi) / 2; if (needFor(I, mid) <= mid) hi = mid; else lo = mid + 1; }
    return lo;
}
static ll naiveV(const Inst& I, int R) {
    int N = I.N; vector<int> A = I.S0, B(N), P(N);
    iota(B.begin(), B.end(), 0);
    for (int k = R - 1; k >= 0; k--) swap(B[I.X[k]], B[I.Y[k]]);
    for (int i = 0; i < N; i++) P[A[i]] = i;
    set<int> mm; for (int i = 0; i < N; i++) if (A[i] != B[i]) mm.insert(i);
    auto upd = [&](int i) { if (A[i] != B[i]) mm.insert(i); else mm.erase(i); };
    ll D = 0;
    for (int k = 0; k < R; k++) {
        int x = I.X[k], y = I.Y[k];
        if (x != y) { swap(A[x], A[y]); P[A[x]] = x; P[A[y]] = y; swap(B[x], B[y]); upd(x); upd(y); }
        if (mm.empty()) continue;
        int i = *mm.begin(); int j = P[B[i]];
        swap(A[i], A[j]); P[A[i]] = i; P[A[j]] = j; upd(i); upd(j);
        D += abs(i - j);
    }
    return D * (ll)R;
}
static ll greedyV(const Inst& I, int R) {
    int N = I.N; vector<int> A = I.S0, B(N), P(N), Q(N);
    iota(B.begin(), B.end(), 0);
    for (int k = R - 1; k >= 0; k--) swap(B[I.X[k]], B[I.Y[k]]);
    for (int i = 0; i < N; i++) { P[A[i]] = i; Q[B[i]] = i; }
    vector<unsigned> st(N, 0);
    typedef tuple<int, int, unsigned> E;
    priority_queue<E, vector<E>, greater<E>> pq;
    auto push = [&](int a) { st[a]++; if (P[a] != Q[a]) pq.emplace(abs(P[a] - Q[a]), a, st[a]); };
    for (int a = 0; a < N; a++) push(a);
    ll D = 0;
    for (int k = 0; k < R; k++) {
        int x = I.X[k], y = I.Y[k];
        if (x != y) {
            int a1 = A[x], a2 = A[y], c1 = B[x], c2 = B[y];
            swap(A[x], A[y]); P[a1] = y; P[a2] = x; swap(B[x], B[y]); Q[c1] = y; Q[c2] = x;
            push(a1); push(a2); push(c1); push(c2);
        }
        while (!pq.empty() && get<2>(pq.top()) != st[get<1>(pq.top())]) pq.pop();
        if (pq.empty()) continue;
        int a = get<1>(pq.top()); pq.pop();
        int u = P[a], v = Q[a], b = A[v];
        swap(A[u], A[v]); P[a] = v; P[b] = u; st[a]++; push(b);
        D += abs(u - v);
    }
    return D * (ll)R;
}

// ---------------------------------------------------------------- main
int main(int argc, char** argv) {
    if (argc < 3) { printf("usage: check input output [ref]\n"); finish(0); }
    Inst I;
    if (!readInst(argv[1], I)) { printf("bad input file\n"); finish(0); }
    const int N = I.N, M = I.M;

    // ---- parse contestant output
    FILE* fo = fopen(argv[2], "rb");
    if (!fo) invalid("cannot open output");
    Tok t(fo); ll v;
    int st = t.next(v);
    if (st == 1) invalid("empty output");
    if (st == 2) invalid("first token is not an integer");
    if (v < 0 || v > M) invalid("R out of range [0,M]");
    const int R = (int)v;
    vector<int> U(R), W(R);
    for (int k = 0; k < R; k++) {
        ll a, b;
        int s1 = t.next(a);
        if (s1 == 1) invalid("output ends before all swaps were given");
        if (s1 == 2) invalid("malformed token in swap list");
        int s2 = t.next(b);
        if (s2 == 1) invalid("output ends before all swaps were given");
        if (s2 == 2) invalid("malformed token in swap list");
        if (a < 0 || a >= N || b < 0 || b >= N) invalid("swap index out of range");
        U[k] = (int)a; W[k] = (int)b;
    }
    ll claimed;
    st = t.next(claimed);
    if (st == 1) invalid("missing final V");
    if (st == 2) invalid("final V is not an integer");
    ll extra; st = t.next(extra);
    if (st != 1) invalid("extra tokens after V");
    fclose(fo);

    // ---- simulate the game
    vector<int> S = I.S0; ll sum = 0;
    for (int k = 0; k < R; k++) {
        swap(S[I.X[k]], S[I.Y[k]]);
        swap(S[U[k]], S[W[k]]);
        sum += abs(U[k] - W[k]);
    }
    for (int i = 0; i < N; i++) if (S[i] != i) invalid("array not sorted after R rounds");
    ll V = sum * (ll)R;                       // <= 6e5 * (6e5 * 2e5) = 7.2e16, fits
    if (claimed != V) {
        printf("claimed V=%lld but R*sum=%lld\n", claimed, V);
        invalid("claimed V differs from R * sum |u-v|");
    }
    printf("valid R=%d sum=%lld V=%lld\n", R, sum, V);
    if (V == 0) finish(100, "V=0 -> 100");

    // ---- reference values
    ll Bv = 0, Hv = 0; bool ok = false;
    if (argc >= 4) {
        FILE* fr = fopen(argv[3], "rb");
        if (fr) {
            Tok tr(fr); ll b, h;
            if (tr.next(b) == 0 && tr.next(h) == 0 && b > 0 && h > 0) { Bv = b; Hv = h; ok = true; }
            fclose(fr);
        }
    }
    if (!ok) {
        printf("ref file missing/unusable: recomputing fallback reference\n");
        int Rm = minRounds(I);
        if (Rm < 0) { printf("input not solvable?\n"); finish(0); }
        Bv = naiveV(I, Rm); Hv = greedyV(I, Rm);
        if (Hv <= 0) Hv = 1;
    }
    if (Bv <= Hv) Bv = 2 * Hv;   // degenerate reference: define baseline as 2*H
    printf("B=%lld H=%lld\n", Bv, Hv);
    double Vd = (double)V, Bd = (double)Bv, Hd = (double)Hv;
    double plow = 60.0 * max(0.0, (Bd - Vd) / (Bd - Hd));
    double pts;
    if (plow <= 60.0) pts = max(0.0, plow);
    else pts = min(100.0, 60.0 + log(Hd / Vd));
    finish(pts);
}
