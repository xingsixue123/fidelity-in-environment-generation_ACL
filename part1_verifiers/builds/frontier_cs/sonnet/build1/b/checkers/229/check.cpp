// Checker for problem 229: LIS after exactly 10 range additions.
// usage: check <input> <output> <ref(unused)>
// Output: line 1 = claimed LIS length, then exactly 10 lines "l r d".
// The score is computed from the LIS length actually obtained by applying the 10 operations.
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
    string in, out;
    if (!readAll(argv[1], 64u << 20, in)) fail("cannot read input");
    long long n, x;
    vector<long long> t;
    {
        Tok tk(in); bool bad = false;
        if (!tk.integer(n, bad) || bad || !tk.integer(x, bad) || bad) fail("bad input");
        t.resize(n);
        for (long long i = 0; i < n; i++) if (!tk.integer(t[i], bad) || bad) fail("bad input");
    }
    if (!readAll(argv[2], 1 << 20, out)) fail("output unreadable or too large");
    Tok tk(out); bool bad = false;
    long long claimed;
    if (!tk.integer(claimed, bad) || bad) fail("missing/invalid first line");
    vector<long long> diff(n + 2, 0);
    for (int k = 0; k < 10; k++) {
        long long l, r, d;
        if (!tk.integer(l, bad) || bad) fail("missing/invalid l");
        if (!tk.integer(r, bad) || bad) fail("missing/invalid r");
        if (!tk.integer(d, bad) || bad) fail("missing/invalid d");
        if (l < 1 || r > n || l > r) fail("interval out of range");
        if (d < -x || d > x) fail("|d| exceeds x");
        diff[l] += d; diff[r + 1] -= d;
    }
    if (!tk.atEnd()) fail("extra tokens after the 10 operations");
    // apply and compute strict LIS
    vector<long long> tails;
    long long cur = 0;
    for (long long i = 1; i <= n; i++) {
        cur += diff[i];
        long long v = t[i - 1] + cur;
        auto it = lower_bound(tails.begin(), tails.end(), v);   // strictly increasing
        if (it == tails.end()) tails.push_back(v); else *it = v;
    }
    long long len = tails.size();
    if (claimed != len) fail("claimed LIS length " + to_string(claimed) + " differs from actual " + to_string(len));
    double P;
    if (10 * len <= 6 * n) P = 100.0 * (double)len / (double)n;      // P_low <= 60  <=> len <= 0.6 n
    else P = min(100.0, 60.0 + log((double)len / (0.6 * (double)n)));
    printf("valid len=%lld n=%lld\nPOINTS %.9f\n", len, n, P);
    return 0;
}
