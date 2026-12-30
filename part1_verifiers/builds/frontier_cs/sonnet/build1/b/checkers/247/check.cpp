// Checker for problem 247 (pair operation A_i,A_j -> A_j-1,A_i+1; reach B with few operations).
// usage: check <input> <contestant_output> <reference_file>
// reference file: first token "No"  -> correct answer is No
//                 first tokens "Yes <m_std>" -> correct answer is Yes, reference op count m_std (>=0)
// Last stdout line: POINTS x
#include <bits/stdc++.h>
using namespace std;
typedef long long ll;

static void done(double p, const char* why) {
    if (!(p >= 0)) p = 0;
    if (p > 100) p = 100;
    printf("%s\n", why);
    printf("POINTS %.10f\n", p);
    exit(0);
}

static bool readFile(const char* path, string& out, size_t cap, bool& truncated) {
    FILE* f = fopen(path, "rb");
    if (!f) return false;
    out.clear();
    truncated = false;
    char buf[1 << 16];
    size_t n;
    while ((n = fread(buf, 1, sizeof buf, f)) > 0) {
        if (out.size() + n > cap) {
            out.append(buf, cap - out.size());
            truncated = true;
            break;
        }
        out.append(buf, n);
    }
    fclose(f);
    return true;
}

struct Tok {
    const string& s;
    size_t pos = 0;
    explicit Tok(const string& str) : s(str) {}
    // returns false at EOF
    bool next(string& t) {
        while (pos < s.size() && isspace((unsigned char)s[pos])) pos++;
        if (pos >= s.size()) return false;
        size_t st = pos;
        while (pos < s.size() && !isspace((unsigned char)s[pos])) pos++;
        t.assign(s, st, pos - st);
        return true;
    }
};

// strict integer: optional '-', digits, at most 18 digits
static bool parseInt(const string& t, ll& v) {
    size_t i = 0;
    bool neg = false;
    if (i < t.size() && t[i] == '-') { neg = true; i++; }
    if (i >= t.size() || t.size() - i > 18) return false;
    ll x = 0;
    for (; i < t.size(); i++) {
        if (t[i] < '0' || t[i] > '9') return false;
        x = x * 10 + (t[i] - '0');
    }
    v = neg ? -x : x;
    return true;
}

int main(int argc, char** argv) {
    if (argc < 4) { printf("usage\nPOINTS 0\n"); return 0; }
    // ---- input
    string inS; bool tr;
    if (!readFile(argv[1], inS, (size_t)1 << 24, tr)) done(0, "cannot read input");
    int N = 0;
    vector<ll> A, B;
    {
        Tok tk(inS); string t; ll v;
        if (!tk.next(t) || !parseInt(t, v) || v < 1 || v > 100000) done(0, "bad input");
        N = (int)v;
        A.resize(N); B.resize(N);
        for (int i = 0; i < N; i++) { if (!tk.next(t) || !parseInt(t, v)) done(0, "bad input"); A[i] = v; }
        for (int i = 0; i < N; i++) { if (!tk.next(t) || !parseInt(t, v)) done(0, "bad input"); B[i] = v; }
    }
    // ---- reference (ground truth)
    // truthKnown: 0 = unknown/missing, then derive Yes/No ourselves
    int truthYes = -1; ll mstd = -1;
    {
        string rs; bool t2;
        if (readFile(argv[3], rs, 1 << 16, t2)) {
            Tok tk(rs); string t; ll v;
            if (tk.next(t)) {
                if (t == "No") truthYes = 0;
                else if (t == "Yes" && tk.next(t) && parseInt(t, v) && v >= 0) { truthYes = 1; mstd = v; }
            }
        }
    }
    ll sumA = 0, sumB = 0;
    for (int i = 0; i < N; i++) { sumA += A[i]; sumB += B[i]; }
    if (truthYes < 0) {
        // fallback when no reference is available: sum differs -> No ; N==2 handled exactly ; otherwise Yes (N>=3 equal sum)
        if (sumA != sumB) truthYes = 0;
        else if (A == B) { truthYes = 1; mstd = 0; }
        else if (N == 2) {  // reachable iff B == (A2-1, A1+1)
            if (B[0] == A[1] - 1 && B[1] == A[0] + 1) { truthYes = 1; mstd = 1; } else truthYes = 0; }
        else { truthYes = 1; mstd = -1; /* unknown reference */ }
    }
    // ---- contestant output
    string out; bool trunc;
    if (!readFile(argv[2], out, (size_t)1 << 26, trunc)) done(0, "cannot read output");
    Tok tk(out);
    string t;
    if (!tk.next(t)) done(0, "empty output");
    if (t == "No") {
        if (tk.next(t)) done(0, "extra tokens after No");
        if (trunc) done(0, "output too large");
        if (truthYes == 0) done(100, "correct No");
        done(0, "said No but answer is Yes");
    }
    if (t != "Yes") done(0, "first token is neither Yes nor No");
    if (truthYes == 0) done(0, "said Yes but answer is No");
    ll M;
    if (!tk.next(t) || !parseInt(t, M) || M < 0) done(0, "bad M");
    // Early exit: a valid sequence with M >= 2*m_std earns 0 anyway (and m_std=0 requires M=0).
    if (mstd >= 0 && M >= 2 * mstd) {
        if (!(mstd == 0 && M == 0)) done(0, "too many operations (>= 2*m_std)");
    }
    if (M > 5000000) done(0, "M too large");
    if (trunc) done(0, "output too large");
    vector<ll> C = A;
    for (ll k = 0; k < M; k++) {
        ll i, j;
        if (!tk.next(t) || !parseInt(t, i)) done(0, "bad op (missing/malformed i)");
        if (!tk.next(t) || !parseInt(t, j)) done(0, "bad op (missing/malformed j)");
        if (i < 1 || j > N || i >= j) done(0, "op indices out of range (need 1<=i<j<=N)");
        ll a = C[i - 1], b = C[j - 1];
        C[i - 1] = b - 1;
        C[j - 1] = a + 1;
    }
    if (tk.next(t)) done(0, "extra tokens after operations");
    if (C != B) done(0, "final sequence != B");
    // ---- score
    double P;
    if (mstd < 0) {
        P = 60;  // no reference available (should not happen): valid answer earns the reference level
    } else if (mstd == 0) {
        P = (M == 0) ? 100 : 0;
    } else {
        double m = (double)M;
        double ms = (double)mstd;
        double Plow = 60.0 * max(0.0, (2.0 * ms - m) / ms);
        if (M == 0) P = 100;  // cannot happen when mstd>0 (A!=B) but be safe
        else if (Plow <= 60.0) P = Plow;
        else P = min(100.0, 60.0 + log(ms / m));
    }
    done(P, "valid");
}
