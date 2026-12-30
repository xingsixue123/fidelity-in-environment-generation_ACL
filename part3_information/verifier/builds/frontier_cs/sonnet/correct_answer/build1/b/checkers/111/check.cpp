// Checker for problem 111: subset S of {1..n} with pairwise-distinct XORs and |S| >= floor(sqrt(n/2)); score by |S| vs reference.
#include "tok.h"
#include <vector>
#include <algorithm>
using namespace std;

static void finish(double p) {
    if (!(p >= 0)) p = 0;
    if (p > 100) p = 100;
    printf("POINTS %.9f\n", p);
    exit(0);
}
static void bad(const char* why) {
    printf("invalid: %s\n", why);
    finish(0);
}

int main(int argc, char** argv) {
    if (argc < 3) finish(0);
    FILE* fi = fopen(argv[1], "r");
    if (!fi) { printf("cannot open input\n"); finish(0); }
    long long n;
    if (fscanf(fi, "%lld", &n) != 1) { printf("bad input\n"); finish(0); }
    fclose(fi);
    // reference size R (size of the validated reference set); fallback = the guaranteed minimum size
    long long minReq = (long long)floorl(sqrtl((long double)n / 2.0L));
    while ((minReq + 1) * (minReq + 1) * 2 <= n) minReq++;
    while (minReq > 0 && minReq * minReq * 2 > n) minReq--;
    long long R = 0;
    if (argc >= 4) {
        FILE* fr = fopen(argv[3], "r");
        if (fr) { long long v; if (fscanf(fr, "%lld", &v) == 1) R = v; fclose(fr); }
    }
    if (R < 1) R = max(1LL, minReq);

    FILE* fo = fopen(argv[2], "rb");
    if (!fo) bad("cannot open output");
    Tok tk(fo);
    string s;
    long long m;
    if (!tk.next(s) || !parse_ll(s, m)) bad("first token (m) missing / not an integer");
    if (m < 1) bad("m < 1");
    if (m < minReq) bad("m < floor(sqrt(n/2))");
    if (m > n) bad("m > n");
    // the XOR values are non-zero and < 2^B where 2^B > n; a set with distinct pair-XORs has m(m-1)/2 <= 2^B - 1
    int B = 0;
    while ((1LL << B) <= n) B++;
    long long cap = (1LL << B) - 1;
    if (m * (m - 1) / 2 > cap) bad("too many elements for distinct pairwise XORs (pigeonhole)");
    vector<int> a(m);
    vector<char> seenVal((size_t)(n + 1), 0);
    for (long long i = 0; i < m; i++) {
        long long v;
        if (!tk.next(s) || !parse_ll(s, v)) bad("missing / non-integer element");
        if (v < 1 || v > n) bad("element out of range [1,n]");
        if (seenVal[v]) bad("duplicate element");
        seenVal[v] = 1;
        a[i] = (int)v;
    }
    if (tk.has_more()) bad("extra tokens after the m elements");
    vector<unsigned long long> bits((size_t)((1LL << B) / 64 + 1), 0ULL);
    for (long long i = 0; i < m; i++)
        for (long long j = i + 1; j < m; j++) {
            unsigned x = (unsigned)(a[i] ^ a[j]);
            unsigned long long& w = bits[x >> 6];
            unsigned long long bit = 1ULL << (x & 63);
            if (w & bit) bad("two different pairs have the same XOR");
            w |= bit;
        }
    long double X = (long double)m, Rr = (long double)R;
    long double L = 60.0L * X / Rr, P;
    if (L <= 60.0L) P = L;
    else P = min((long double)100, 60.0L + logl(X / Rr));
    printf("m=%lld R=%lld minReq=%lld\n", m, R, minReq);
    finish((double)P);
}
