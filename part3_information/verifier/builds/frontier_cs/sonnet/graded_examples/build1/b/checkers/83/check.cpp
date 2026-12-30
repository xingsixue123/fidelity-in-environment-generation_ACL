// Checker for problem 83: completely multiplicative +-1 function, minimise max |prefix sum|.
// usage: check <input> <output> <reference>; reference file = one positive integer R (max prefix sum of the stored comparison function).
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
    readFile(argv[1], in, 1 << 20);
    long long n;
    {
        istringstream is(in);
        if (!(is >> n) || n < 1 || n > 20000000) { printf("bad input\n"); finish(0); }
    }
    long long R = 7;
    if (argc >= 4) {
        string rs;
        readFile(argv[3], rs, 1 << 16);
        long long v = atoll(rs.c_str());
        if (v > 0) R = v;
    }
    string out;
    if (!readFile(argv[2], out, 8ull * n + (1 << 20))) fail("cannot open output");
    vector<signed char> f(n + 1, 0);
    long long cnt = 0;
    {
        size_t i = 0, SZ = out.size();
        while (i < SZ) {
            while (i < SZ && isspace((unsigned char)out[i])) i++;
            if (i >= SZ) break;
            size_t j = i;
            while (j < SZ && !isspace((unsigned char)out[j])) j++;
            size_t len = j - i;
            int val;
            if (len == 1 && out[i] == '1') val = 1;
            else if (len == 2 && out[i] == '-' && out[i + 1] == '1') val = -1;
            else fail("each value must be 1 or -1");
            if (cnt >= n) fail("too many values");
            f[++cnt] = (signed char)val;
            i = j;
        }
    }
    if (cnt != n) fail("expected exactly n values");
    if (f[1] != 1) fail("f(1) must be 1");
    // smallest prime factor sieve
    vector<int> spf(n + 1, 0);
    for (long long i = 2; i <= n; i++)
        if (spf[i] == 0)
            for (long long j = i; j <= n; j += i)
                if (spf[j] == 0) spf[j] = (int)i;
    for (long long i = 2; i <= n; i++) {
        int p = spf[i];
        if (p != i && f[i] != f[p] * f[i / p]) fail("function is not completely multiplicative");
    }
    long long s = 0, M = 0;
    for (long long i = 1; i <= n; i++) {
        s += f[i];
        M = max(M, llabs(s));
    }
    double P;
    if (M == 0) P = 100.0;
    else {
        double Lx = 60.0 * (double)R / (double)M;
        if (Lx <= 60.0) P = Lx;
        else P = min(100.0, 60.0 + log((double)R / (double)M));
    }
    printf("valid M=%lld R=%lld\n", M, R);
    finish(P);
}
