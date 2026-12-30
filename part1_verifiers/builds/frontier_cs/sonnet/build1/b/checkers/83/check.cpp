// Checker for problem 83: completely multiplicative f:[1..n]->{+1,-1} minimising max |prefix sum|.
// usage: check <input> <output> <ref>   ref file: first token = reference max-prefix-sum R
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
    { Tok t(in); if (!t.integer(n, bad) || bad || n < 1 || n > 50000000) fail("bad input"); }
    long long R = 0;
    if (argc >= 4 && readAll(argv[3], 1 << 20, ref)) {
        Tok t(ref); bool b2 = false; long long v;
        if (t.integer(v, b2) && !b2 && v > 0) R = v;
    }
    if (!readAll(argv[2], 64u << 20, out)) fail("output unreadable or too large");
    vector<signed char> f(n + 1, 0);
    {
        Tok t(out);
        for (long long i = 1; i <= n; i++) {
            long long v;
            if (!t.integer(v, bad) || bad) fail("missing or malformed value at index " + to_string(i));
            if (v != 1 && v != -1) fail("value is not +1/-1 at index " + to_string(i));
            f[i] = (signed char)v;
        }
        if (!t.atEnd()) fail("extra tokens after n values");
    }
    if (f[1] != 1) fail("f(1) must be 1");
    vector<int> spf(n + 1, 0);
    for (long long i = 2; i <= n; i++) if (!spf[i]) for (long long j = i; j <= n; j += i) if (!spf[j]) spf[j] = (int)i;
    long long s = f[1], M = 1;
    for (long long i = 2; i <= n; i++) {
        int p = spf[i];
        if (p != i && f[i] != f[p] * f[i / p]) fail("not completely multiplicative at " + to_string(i));
        s += f[i];
        M = max(M, llabs(s));
    }
    if (R <= 0) R = M;
    double P;
    if (M >= R) P = 60.0 * (double)R / (double)M;                  // L(x)=60R/x <= 60
    else P = min(100.0, 60.0 + log((double)R / (double)M));
    printf("valid M=%lld R=%lld\nPOINTS %.9f\n", M, R, P);
    return 0;
}
