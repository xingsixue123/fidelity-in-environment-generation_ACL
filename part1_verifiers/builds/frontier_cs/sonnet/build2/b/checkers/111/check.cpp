// Checker for problem 111: Distinct Pairwise XOR Set.
// usage: check <input> <contestant output> <reference>
// input: n.  output: m, then m distinct integers in [1,n] with pairwise-distinct XORs, m >= floor(sqrt(n/2)).
// reference file: one integer R = size of the reference set (>0).
// Score: X=m; L=60*X/R; P=L if L<=60 else min(100,60+ln(X/R)).
#include <bits/stdc++.h>
using namespace std;

static const size_t MAXFILE = 64u << 20;  // contestant output longer than this is rejected

static void finish(double p, const char* msg) {
    if (!(p > 0)) p = 0;
    if (p > 100) p = 100;
    if (msg && *msg) printf("%s\n", msg);
    printf("POINTS %.6f\n", p);
    exit(0);
}

// read whole file (bounded). returns false if too large / unreadable
static bool readFile(const char* path, string& out, size_t cap) {
    FILE* f = fopen(path, "rb");
    if (!f) return false;
    char buf[1 << 16];
    size_t k;
    while ((k = fread(buf, 1, sizeof buf, f)) > 0) {
        if (out.size() + k > cap) { fclose(f); return false; }
        out.append(buf, k);
    }
    fclose(f);
    return true;
}

struct Tok {
    const string& s;
    size_t pos = 0;
    explicit Tok(const string& str) : s(str) {}
    // next whitespace-delimited token; false at EOF
    bool next(string& t) {
        while (pos < s.size() && isspace((unsigned char)s[pos])) pos++;
        if (pos >= s.size()) return false;
        size_t b = pos;
        while (pos < s.size() && !isspace((unsigned char)s[pos])) pos++;
        t.assign(s, b, pos - b);
        return true;
    }
};

// strict integer parse: optional sign, digits only, fits in int64
static bool parseInt(const string& t, long long& v) {
    if (t.empty() || t.size() > 19) return false;
    size_t i = 0;
    bool neg = false;
    if (t[0] == '-' || t[0] == '+') { neg = t[0] == '-'; i = 1; }
    if (i >= t.size()) return false;
    unsigned long long x = 0;
    for (; i < t.size(); i++) {
        if (t[i] < '0' || t[i] > '9') return false;
        x = x * 10 + (t[i] - '0');
    }
    if (x > (unsigned long long)LLONG_MAX) return false;
    v = neg ? -(long long)x : (long long)x;
    return true;
}

int main(int argc, char** argv) {
    if (argc < 4) finish(0, "usage");
    string inS, outS, refS;
    if (!readFile(argv[1], inS, 1 << 20)) finish(0, "cannot read input");
    long long n = 0;
    {
        Tok tk(inS);
        string t;
        if (!tk.next(t) || !parseInt(t, n) || n < 1) finish(0, "bad input");
    }
    // reference size
    long long R = 0;
    if (readFile(argv[3], refS, 1 << 20)) {
        Tok tk(refS);
        string t;
        if (tk.next(t)) { long long v; if (parseInt(t, v) && v > 0) R = v; }
    }
    // threshold floor(sqrt(n/2)): largest t with 2 t^2 <= n
    long long thr = (long long)sqrt((double)n / 2.0);
    while (thr > 0 && 2 * thr * thr > n) thr--;
    while (2 * (thr + 1) * (thr + 1) <= n) thr++;
    if (R <= 0) R = max(1LL, thr);  // fallback if the reference is missing

    if (!readFile(argv[2], outS, MAXFILE)) finish(0, "output unreadable or too large");
    Tok tk(outS);
    string t;
    long long m;
    if (!tk.next(t) || !parseInt(t, m)) finish(0, "bad m");
    if (m < 0) finish(0, "negative m");
    if (m < thr) finish(0, "m below floor(sqrt(n/2))");
    // XORs of values in [1,n] are nonzero and < 2^B; pairs distinct => m(m-1)/2 <= 2^B-1
    int B = 1;
    while (B < 62 && (1LL << B) <= n) B++;
    if (m > 100000 || (m * (m - 1) / 2) > ((1LL << B) - 1)) finish(0, "m too large to be Sidon");
    vector<int64_t> a;
    a.reserve(m);
    for (long long i = 0; i < m; i++) {
        long long v;
        if (!tk.next(t) || !parseInt(t, v)) finish(0, "missing or malformed element");
        if (v < 1 || v > n) finish(0, "element out of range");
        a.push_back(v);
    }
    if (tk.next(t)) finish(0, "extra tokens after the set");
    // distinct XORs
    bool ok = true;
    if (B <= 28) {
        vector<uint64_t> seen(((size_t)1 << B) / 64 + 1, 0);
        for (long long i = 0; i < m && ok; i++)
            for (long long j = i + 1; j < m; j++) {
                uint64_t x = (uint64_t)(a[i] ^ a[j]);
                if (x == 0) { ok = false; break; }  // duplicate element
                uint64_t& w = seen[x >> 6];
                uint64_t bit = 1ULL << (x & 63);
                if (w & bit) { ok = false; break; }
                w |= bit;
            }
    } else {
        vector<uint64_t> xs;
        xs.reserve((size_t)(m * (m - 1) / 2));
        for (long long i = 0; i < m; i++)
            for (long long j = i + 1; j < m; j++) xs.push_back((uint64_t)(a[i] ^ a[j]));
        sort(xs.begin(), xs.end());
        for (size_t i = 0; i < xs.size(); i++)
            if (xs[i] == 0 || (i && xs[i] == xs[i - 1])) { ok = false; break; }
    }
    if (!ok) finish(0, "duplicate element or repeated pairwise XOR");
    double X = (double)m, Rr = (double)R;
    double L = 60.0 * X / Rr, P;
    if (L <= 60.0) P = L;
    else P = min(100.0, 60.0 + log(X / Rr));
    char msg[200];
    snprintf(msg, sizeof msg, "m=%lld R=%lld thr=%lld", m, R, thr);
    finish(P, msg);
}
