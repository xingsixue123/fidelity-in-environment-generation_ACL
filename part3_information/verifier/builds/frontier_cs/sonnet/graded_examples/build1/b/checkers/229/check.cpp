// Checker for problem 229: LIS after ten range additions.
// usage: check <input> <output> <reference>  (reference unused: scoring is formula based, a = 0.6 n)
// Output: line 1 = claimed LIS length, then exactly 10 lines "l r d".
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
    static char buf[1 << 16];
    size_t r;
    while ((r = fread(buf, 1, sizeof buf, f)) > 0) {
        if (s.size() + r > cap) { s.append(buf, cap - s.size()); fclose(f); return true; }
        s.append(buf, r);
    }
    fclose(f);
    return true;
}

int main(int argc, char** argv) {
    if (argc < 3) fail("usage");
    string in;
    readFile(argv[1], in, 1u << 27);
    const char* p = in.c_str();
    auto nextInt = [&](long long& v) -> bool {
        while (*p && isspace((unsigned char)*p)) p++;
        if (!*p) return false;
        bool neg = false;
        if (*p == '-') { neg = true; p++; }
        if (!isdigit((unsigned char)*p)) return false;
        long long x = 0;
        while (isdigit((unsigned char)*p)) { x = x * 10 + (*p - '0'); p++; }
        v = neg ? -x : x;
        return true;
    };
    long long n, X;
    if (!nextInt(n) || !nextInt(X)) fail("bad input");
    vector<long long> t(n);
    for (long long i = 0; i < n; i++) if (!nextInt(t[i])) fail("bad input");
    string out;
    if (!readFile(argv[2], out, 1 << 20)) fail("cannot open output");
    vector<long long> tok;
    {
        size_t i = 0, SZ = out.size();
        while (i < SZ) {
            while (i < SZ && isspace((unsigned char)out[i])) i++;
            if (i >= SZ) break;
            size_t j = i;
            bool neg = false;
            if (out[j] == '-' || out[j] == '+') { neg = out[j] == '-'; j++; }
            size_t d0 = j;
            long long v = 0;
            while (j < SZ && isdigit((unsigned char)out[j])) {
                if (j - d0 > 17) fail("number too long");
                v = v * 10 + (out[j] - '0');
                j++;
            }
            if (j == d0 || (j < SZ && !isspace((unsigned char)out[j]))) fail("non-integer token");
            tok.push_back(neg ? -v : v);
            i = j;
            if (tok.size() > 64) fail("too many tokens");
        }
    }
    if (tok.size() != 31) fail("expected 31 integers (length + 10 operations)");
    long long claimed = tok[0];
    vector<long long> diff(n + 2, 0);
    for (int k = 0; k < 10; k++) {
        long long l = tok[1 + 3 * k], r = tok[2 + 3 * k], d = tok[3 + 3 * k];
        if (l < 1 || r > n || l > r) fail("bad interval");
        if (d < -X || d > X) fail("d out of range");
        diff[l - 1] += d;
        diff[r] -= d;
    }
    long long cur = 0;
    vector<long long> tails;
    for (long long i = 0; i < n; i++) {
        cur += diff[i];
        long long v = t[i] + cur;
        auto it = lower_bound(tails.begin(), tails.end(), v);  // strictly increasing
        if (it == tails.end()) tails.push_back(v);
        else *it = v;
    }
    long long len = tails.size();
    if (claimed != len) {
        printf("invalid: claimed length %lld but actual LIS is %lld\n", claimed, len);
        finish(0);
    }
    double pl = 100.0 * len / n, P;
    if (pl <= 60.0) P = pl;
    else P = min(100.0, 60.0 + log((double)len / (0.6 * n)));
    printf("valid len=%lld n=%lld\n", len, n);
    finish(P);
}
