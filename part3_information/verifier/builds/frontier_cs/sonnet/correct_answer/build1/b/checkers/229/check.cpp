// Checker for problem 229: LIS after exactly 10 range additions (|d| <= x). Score from the actual LIS of the modified array.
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
    long long n, x;
    if (fscanf(fi, "%lld %lld", &n, &x) != 2) { printf("bad input\n"); finish(0); }
    vector<long long> t(n);
    for (long long i = 0; i < n; i++)
        if (fscanf(fi, "%lld", &t[i]) != 1) { printf("bad input\n"); finish(0); }
    fclose(fi);

    FILE* fo = fopen(argv[2], "rb");
    if (!fo) bad("cannot open output");
    Tok tk(fo);
    string s;
    long long claim;
    if (!tk.next(s) || !parse_ll(s, claim)) bad("first token (claimed LIS length) missing / not an integer");
    vector<long long> diff(n + 2, 0);
    for (int q = 0; q < 10; q++) {
        long long l, r, d;
        if (!tk.next(s) || !parse_ll(s, l)) bad("missing/bad l");
        if (!tk.next(s) || !parse_ll(s, r)) bad("missing/bad r");
        if (!tk.next(s) || !parse_ll(s, d)) bad("missing/bad d");
        if (l < 1 || r > n || l > r) bad("bad interval");
        if (d < -x || d > x) bad("|d| > x");
        diff[l] += d;
        diff[r + 1] -= d;
    }
    if (tk.has_more()) bad("extra tokens after the 10 operations");
    // modified array, strict LIS
    vector<long long> tails;
    tails.reserve(n);
    long long cur = 0;
    for (long long i = 1; i <= n; i++) {
        cur += diff[i];
        long long v = t[i - 1] + cur;
        auto it = lower_bound(tails.begin(), tails.end(), v);  // strict increase
        if (it == tails.end()) tails.push_back(v);
        else *it = v;
    }
    long long len = (long long)tails.size();
    long double Pl = 100.0L * len / n;
    long double P;
    if (Pl <= 60.0L) P = Pl;
    else P = min((long double)100, 60.0L + logl((long double)len / (0.6L * n)));
    printf("claimed=%lld actual=%lld n=%lld\n", claim, len, n);
    finish((double)P);
}
