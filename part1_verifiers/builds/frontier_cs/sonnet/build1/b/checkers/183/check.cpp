// Checker for problem 183: maximum independent set.
// usage: check <input> <output> <ref>   ref file: first token = reference independent-set size R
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
    if (!readAll(argv[1], 256u << 20, in)) fail("cannot read input");
    long long N, M; bool bad = false;
    Tok ti(in);
    if (!ti.integer(N, bad) || bad || !ti.integer(M, bad) || bad) fail("bad input");
    long long R = 0;
    if (argc >= 4 && readAll(argv[3], 1 << 20, ref)) {
        Tok t(ref); bool b2 = false; long long v;
        if (t.integer(v, b2) && !b2 && v > 0) R = v;
    }
    if (!readAll(argv[2], 16u << 20, out)) fail("output unreadable or too large");
    vector<char> x(N + 1, 0);
    {
        // strict: exactly N tokens, each exactly "0" or "1"
        size_t p = 0; long long cnt = 0;
        while (true) {
            while (p < out.size() && isspace((unsigned char)out[p])) p++;
            if (p >= out.size()) break;
            size_t q = p;
            while (q < out.size() && !isspace((unsigned char)out[q])) q++;
            if (q - p != 1 || (out[p] != '0' && out[p] != '1')) fail("token is not 0 or 1");
            if (cnt >= N) fail("more than N values");
            x[++cnt] = out[p] - '0';
            p = q;
        }
        if (cnt != N) fail("fewer than N values");
    }
    long long K = 0;
    for (long long i = 1; i <= N; i++) K += x[i];
    for (long long i = 0; i < M; i++) {
        long long u, v;
        if (!ti.integer(u, bad) || bad || !ti.integer(v, bad) || bad) fail("bad input edge");
        if (u < 1 || u > N || v < 1 || v > N) fail("bad input edge range");
        if (x[u] && x[v] && u != v) fail("edge between two selected vertices");
    }
    if (R <= 0) R = max(1LL, K);       // no reference available: neutral 60
    double P;
    if (K <= R) P = 60.0 * (double)K / (double)R;
    else P = min(100.0, 60.0 + log((double)K / (double)R));
    printf("valid K=%lld R=%lld\nPOINTS %.9f\n", K, R, P);
    return 0;
}
