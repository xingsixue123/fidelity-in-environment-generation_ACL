// Checker for problem 247 (make A equal to B with ops "choose i<j: A_i <- A_j - 1, A_j <- A_i + 1").
// Usage: check <input> <contestant output> <reference file>
// Prints diagnostics, then as LAST line "POINTS x".
//
// Feasibility (proved + verified by BFS, see NOTES.md):
//   N == 2 : A == B, or (B1,B2) == (A2-1, A1+1)
//   N >= 3 : sum(A) == sum(B)
// Reference file: first integer = m_std (best known op count; 0 iff A==B), optional second integer = feasibility flag
//   (1/0) used only as a cross-check/diagnostic. If the file is empty/unreadable a fallback m_std is computed.
#include <bits/stdc++.h>
using namespace std;
typedef long long ll;

static void finish(double pts, const char* why) {
    if (pts < 0) pts = 0;
    if (pts > 100) pts = 100;
    fprintf(stderr, "%s\n", why);
    printf("%s\n", why);
    printf("POINTS %.10f\n", pts);
    fflush(stdout);
    exit(0);
}

// Whole-file reader with a hard cap (sets truncated if the file is longer); returns false if file cannot be opened.
static bool readFile(const char* path, string& out, size_t cap, bool& truncated) {
    FILE* f = fopen(path, "rb");
    truncated = false;
    if (!f) return false;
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
    size_t p = 0;
    explicit Tok(const string& str) : s(str) {}
    static bool ws(unsigned char c) { return c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\f' || c == '\v'; }
    // next whitespace-separated token; false if none
    bool next(string& t) {
        while (p < s.size() && ws((unsigned char)s[p])) p++;
        if (p >= s.size()) return false;
        size_t b = p;
        while (p < s.size() && !ws((unsigned char)s[p])) p++;
        t.assign(s, b, p - b);
        return true;
    }
};

// strict non-negative decimal integer: digits only, at most 15 digits
static bool parseUInt(const string& t, ll& v) {
    if (t.empty() || t.size() > 15) return false;
    ll r = 0;
    for (char c : t) {
        if (c < '0' || c > '9') return false;
        r = r * 10 + (c - '0');
    }
    v = r;
    return true;
}
static bool parseInt(const string& t, ll& v) {
    if (t.empty()) return false;
    size_t b = 0;
    bool neg = false;
    if (t[0] == '-') { neg = true; b = 1; }
    else if (t[0] == '+') b = 1;
    if (b >= t.size() || t.size() - b > 15) return false;
    ll r = 0;
    for (size_t i = b; i < t.size(); i++) {
        if (t[i] < '0' || t[i] > '9') return false;
        r = r * 10 + (t[i] - '0');
    }
    v = neg ? -r : r;
    return true;
}

static string lower(string s) {
    for (auto& c : s) c = (char)tolower((unsigned char)c);
    return s;
}

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check input output [ref]");
    // ---------- input ----------
    string inS;
    bool trunc;
    if (!readFile(argv[1], inS, 1 << 24, trunc)) finish(0, "cannot read input");
    int N = 0;
    vector<ll> A, B;
    {
        Tok tk(inS);
        string t;
        ll v;
        if (!tk.next(t) || !parseInt(t, v) || v < 2 || v > 100000) finish(0, "bad input N");
        N = (int)v;
        A.resize(N + 1);
        B.resize(N + 1);
        for (int i = 1; i <= N; i++) {
            if (!tk.next(t) || !parseInt(t, v)) finish(0, "bad input A");
            A[i] = v;
        }
        for (int i = 1; i <= N; i++) {
            if (!tk.next(t) || !parseInt(t, v)) finish(0, "bad input B");
            B[i] = v;
        }
    }
    ll sumA = 0, sumB = 0;
    bool same = true;
    for (int i = 1; i <= N; i++) {
        sumA += A[i];
        sumB += B[i];
        if (A[i] != B[i]) same = false;
    }
    // ---------- exact feasibility ----------
    bool feasible;
    if (N == 2) feasible = same || (B[1] == A[2] - 1 && B[2] == A[1] + 1);
    else feasible = (sumA == sumB);

    // ---------- reference ----------
    ll mstd = -1;
    int refFeas = -1;
    {
        string rs;
        bool tr;
        if (argc >= 4 && readFile(argv[3], rs, 1 << 16, tr)) {
            Tok tk(rs);
            string t;
            ll v;
            if (tk.next(t) && parseUInt(t, v)) {
                mstd = v;
                if (tk.next(t) && parseUInt(t, v) && v <= 1) refFeas = (int)v;
            }
        }
    }
    if (refFeas >= 0 && (refFeas == 1) != feasible)
        fprintf(stderr, "WARNING: ref feasibility flag disagrees with checker criterion (using checker criterion)\n");
    if (feasible && same) mstd = 0;  // A==B: zero operations is optimal
    if (feasible && !same && mstd <= 0) {
        // fallback when the ref is missing: value lower bound sum_{c>0} c under sorted matching (never below 1)
        vector<ll> a(A.begin() + 1, A.end()), b(B.begin() + 1, B.end());
        sort(a.begin(), a.end());
        sort(b.begin(), b.end());
        ll lb = 0;
        for (int i = 0; i < N; i++) lb += max(0LL, b[i] - a[i]);
        mstd = 2 * max(1LL, lb);  // deliberately lenient (twice the value lower bound)
        fprintf(stderr, "WARNING: no usable ref, fallback m_std=%lld\n", mstd);
    }

    // ---------- contestant output ----------
    // Output is parsed incrementally; the op list is capped: an answer with M >= 2*m_std earns 0 anyway
    // (P_low = 0), so there is no need to read beyond that.
    string outS;
    // A legitimate answer is tiny (< 2*m_std op lines, i.e. well under 1 MB); anything above 32 MB is rejected.
    if (!readFile(argv[2], outS, (size_t)32 << 20, trunc)) finish(0, "cannot read contestant output");
    if (trunc) finish(0, "output larger than 32 MB");
    Tok tk(outS);
    string t;
    if (!tk.next(t)) finish(0, "empty output");
    string lt = lower(t);
    if (lt == "no") {
        if (tk.next(t)) finish(0, "extra tokens after No");
        if (!feasible) finish(100, "correct No");
        finish(0, "No on a feasible instance");
    }
    if (lt != "yes") finish(0, "first token is neither Yes nor No");
    if (!feasible) finish(0, "Yes on an infeasible instance");
    if (!tk.next(t)) finish(0, "missing M");
    ll M;
    if (!parseUInt(t, M)) finish(0, "bad M");
    // cap: ops count that can still earn something is < 2*m_std
    ll cap = 2 * mstd;
    if (M >= cap && !(mstd == 0 && M == 0)) {
        // still check cheaply that the declared count is not absurd; score is 0 regardless of validity
        finish(0, "M >= 2*m_std (score 0 regardless of validity)");
    }
    vector<ll> C(A);
    for (ll k = 0; k < M; k++) {
        string ts;
        ll i, j;
        if (!tk.next(ts) || !parseUInt(ts, i)) finish(0, "bad/missing i");
        if (!tk.next(ts) || !parseUInt(ts, j)) finish(0, "bad/missing j");
        if (i < 1 || j > N || i >= j) finish(0, "op out of range or i>=j");
        ll ai = C[i], aj = C[j];
        C[i] = aj - 1;
        C[j] = ai + 1;
    }
    if (tk.next(t)) finish(0, "extra tokens after operations");
    for (int i = 1; i <= N; i++)
        if (C[i] != B[i]) finish(0, "final sequence != B");

    // ---------- scoring ----------
    double m = (double)M, ms = (double)mstd;
    if (M == 0) finish(100, "valid, m = 0");
    if (mstd == 0) finish(0, "m_std = 0 but positive count");
    double plow = 60.0 * max(0.0, (2.0 * ms - m) / ms);
    double pts;
    if (plow <= 60.0) pts = max(0.0, plow);
    else pts = min(100.0, 60.0 + log(ms / m));
    char msg[200];
    snprintf(msg, sizeof msg, "valid: m=%lld m_std=%lld", M, mstd);
    finish(pts, msg);
}
