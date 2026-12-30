// Checker for problem 111: Distinct Pairwise XOR Set
// usage: check <input> <output> <reference>
// reference file: a single positive integer R (size of the validated reference set).
// If the reference file is empty/unparsable, R is recomputed from the algebraic construction formula
//   R(n) = max_{k>=0} min(2^k, floor(n / 2^k)).
#include <bits/stdc++.h>
using namespace std;

static void finish(double p) {
    if (!(p >= 0)) p = 0;
    if (p > 100) p = 100;
    printf("POINTS %.6f\n", p);
    exit(0);
}
static void fail(const char* why) {
    printf("invalid: %s\n", why);
    finish(0);
}

static bool readFile(const char* path, string& s, size_t cap) {
    FILE* f = fopen(path, "rb");
    if (!f) return false;
    char buf[1 << 16];
    size_t r;
    while ((r = fread(buf, 1, sizeof buf, f)) > 0) {
        if (s.size() + r > cap) { s.append(buf, cap - s.size()); fclose(f); return true; }
        s.append(buf, r);
    }
    fclose(f);
    return true;
}

// parse a (possibly signed) integer token strictly: [+-]?digits
static bool parseInt(const string& t, long long& v) {
    size_t i = 0;
    bool neg = false;
    if (i < t.size() && (t[i] == '-' || t[i] == '+')) { neg = t[i] == '-'; i++; }
    if (i >= t.size()) return false;
    if (t.size() - i > 18) return false;
    long long x = 0;
    for (; i < t.size(); i++) {
        if (t[i] < '0' || t[i] > '9') return false;
        x = x * 10 + (t[i] - '0');
    }
    v = neg ? -x : x;
    return true;
}

int main(int argc, char** argv) {
    if (argc < 3) { printf("usage\n"); finish(0); }
    string in;
    readFile(argv[1], in, 1 << 20);
    long long n = 0;
    {
        istringstream is(in);
        string t;
        is >> t;
        if (!parseInt(t, n) || n < 1) { printf("bad input\n"); finish(0); }
    }
    // reference
    long long R = 0;
    if (argc >= 4) {
        string rs;
        readFile(argv[3], rs, 1 << 16);
        istringstream is(rs);
        string t;
        if (is >> t) {
            long long v;
            if (parseInt(t, v) && v > 0) R = v;
        }
    }
    if (R <= 0) {
        for (int k = 0; k <= 24; k++) {
            long long a = 1LL << k, b = n >> k;
            R = max(R, min(a, b));
        }
    }
    // contestant output (cap at 32 MB: far more than any valid output needs)
    string out;
    if (!readFile(argv[2], out, 32u << 20)) fail("cannot open output");
    // tokenise
    vector<string> toks;
    {
        size_t i = 0, N = out.size();
        while (i < N) {
            while (i < N && isspace((unsigned char)out[i])) i++;
            if (i >= N) break;
            size_t j = i;
            while (j < N && !isspace((unsigned char)out[j])) j++;
            toks.emplace_back(out, i, j - i);
            i = j;
            if (toks.size() > 8000) break;  // way more than any valid answer
        }
    }
    if (toks.empty()) fail("empty output");
    long long m;
    if (!parseInt(toks[0], m)) fail("m not an integer");
    // |S| >= floor(sqrt(n/2))
    long long need = (long long)floor(sqrt((double)n / 2.0));
    while (need * need * 2 > n) need--;
    while ((need + 1) * (need + 1) * 2 <= n) need++;
    if (m < 1) fail("m < 1");
    // at most 2^24 - 1 distinct nonzero xor values (elements < 2^24)
    if (m > 6000) fail("m too large to have distinct pairwise xors");
    if ((long long)toks.size() != m + 1) fail("wrong number of elements");
    vector<int> a(m);
    for (long long i = 0; i < m; i++) {
        long long v;
        if (!parseInt(toks[i + 1], v)) fail("element not an integer");
        if (v < 1 || v > n) fail("element out of range");
        a[i] = (int)v;
    }
    {
        vector<int> b = a;
        sort(b.begin(), b.end());
        for (long long i = 1; i < m; i++)
            if (b[i] == b[i - 1]) fail("duplicate element");
    }
    if (m < need) fail("set smaller than floor(sqrt(n/2))");
    // distinct xors
    int bits = 1;
    while ((1LL << bits) <= n) bits++;
    vector<uint64_t> seen(((size_t)1 << bits) / 64 + 1, 0);
    for (long long i = 0; i < m; i++)
        for (long long j = i + 1; j < m; j++) {
            unsigned x = (unsigned)(a[i] ^ a[j]);
            uint64_t& w = seen[x >> 6];
            uint64_t bit = 1ULL << (x & 63);
            if (w & bit) fail("repeated pairwise xor");
            w |= bit;
        }
    double X = (double)m, Rd = (double)R;
    double L = 60.0 * X / Rd, P;
    if (L <= 60.0) P = L;
    else P = min(100.0, 60.0 + log(X / Rd));
    printf("valid m=%lld R=%lld\n", m, R);
    finish(P);
}
