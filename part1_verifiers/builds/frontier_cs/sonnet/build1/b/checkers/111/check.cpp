// Checker for problem 111: subset of {1..n} with pairwise-distinct XORs, |S| >= floor(sqrt(n/2)).
// usage: check <input> <output> <ref>   ref file: first token = size R of the reference set
#include <bits/stdc++.h>
using namespace std;

static bool readAll(const char* path, size_t cap, string& s) {
    FILE* f = fopen(path, "rb");
    if (!f) return false;
    s.clear();
    char tmp[1 << 16];
    size_t r;
    while ((r = fread(tmp, 1, sizeof tmp, f)) > 0) {
        s.append(tmp, r);
        if (s.size() > cap) { fclose(f); return false; }
    }
    fclose(f);
    return true;
}
struct Tok {
    const string& s; size_t p = 0;
    explicit Tok(const string& s_) : s(s_) {}
    bool integer(long long& v, bool& bad) {
        while (p < s.size() && isspace((unsigned char)s[p])) p++;
        if (p >= s.size()) return false;
        size_t q = p; bool neg = false;
        if (s[q] == '-' || s[q] == '+') { neg = s[q] == '-'; q++; }
        size_t d0 = q; long long x = 0;
        while (q < s.size() && isdigit((unsigned char)s[q])) {
            if (q - d0 > 17) { bad = true; return true; }
            x = x * 10 + (s[q] - '0'); q++;
        }
        if (q == d0 || (q < s.size() && !isspace((unsigned char)s[q]))) { bad = true; return true; }
        v = neg ? -x : x; p = q; return true;
    }
    bool atEnd() { while (p < s.size() && isspace((unsigned char)s[p])) p++; return p >= s.size(); }
};
static void fail(const string& why) {
    printf("invalid: %s\nPOINTS 0\n", why.c_str());
    exit(0);
}
int main(int argc, char** argv) {
    if (argc < 3) { printf("POINTS 0\n"); return 0; }
    string in, out, ref;
    if (!readAll(argv[1], 1 << 20, in)) fail("cannot read input");
    long long n; bool bad = false;
    { Tok t(in); if (!t.integer(n, bad) || bad || n < 1) fail("bad input"); }
    long long need = 0;                       // floor(sqrt(n/2)): largest t with 2 t^2 <= n
    while (2 * (need + 1) * (need + 1) <= n) need++;
    long long R = 0;
    if (argc >= 4 && readAll(argv[3], 1 << 20, ref)) {
        Tok t(ref); bool b2 = false; long long v;
        if (t.integer(v, b2) && !b2 && v > 0) R = v;
    }
    if (R <= 0) R = max(1LL, need);           // fallback if no reference was provided
    if (!readAll(argv[2], 64u << 20, out)) fail("output unreadable or too large");
    Tok t(out);
    long long m;
    if (!t.integer(m, bad) || bad) fail("missing/invalid m");
    if (m < 0 || m > n) fail("m out of range");
    // m(m-1)/2 distinct non-zero XOR values < 2^K must fit: reject impossible sizes early
    int K = 0; while ((1LL << K) <= n) K++;
    long long cap = (1LL << K) - 1;
    if (m * (m - 1) / 2 > cap) fail("m too large to have distinct pairwise XORs");
    vector<int> a(m);
    vector<char> used(n + 1, 0);
    for (long long i = 0; i < m; i++) {
        long long v;
        if (!t.integer(v, bad) || bad) fail("missing/invalid element");
        if (v < 1 || v > n) fail("element out of range [1,n]");
        if (used[v]) fail("repeated element");
        used[v] = 1; a[i] = (int)v;
    }
    if (!t.atEnd()) fail("extra tokens after the m elements");
    if (m < need) fail("size below floor(sqrt(n/2))");
    vector<uint64_t> seen((size_t)((1LL << K) / 64 + 1), 0);
    for (long long i = 0; i < m; i++)
        for (long long j = i + 1; j < m; j++) {
            unsigned x = (unsigned)(a[i] ^ a[j]);
            uint64_t& w = seen[x >> 6]; uint64_t bit = 1ULL << (x & 63);
            if (w & bit) fail("two pairs have equal XOR");
            w |= bit;
        }
    double P;
    if (m <= R) P = 60.0 * (double)m / (double)R;   // L <= 60  <=> m <= R
    else P = min(100.0, 60.0 + log((double)m / (double)R));
    printf("valid m=%lld R=%lld need=%lld\nPOINTS %.9f\n", m, R, need, P);
    return 0;
}
