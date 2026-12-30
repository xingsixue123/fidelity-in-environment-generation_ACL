// Problem 229: LIS after 10 range additions.  No reference file needed (a = 0.6 n).
#include "common.h"
int main(int argc, char** argv) {
    if (argc < 3) { emit_points(0); return 0; }
    FILE* fi = fopen(argv[1], "rb");
    if (!fi) reject("cannot open input");
    ll n, x;
    if (fscanf(fi, "%lld %lld", &n, &x) != 2) reject("bad input");
    std::vector<ll> t(n);
    for (ll i = 0; i < n; i++) if (fscanf(fi, "%lld", &t[i]) != 1) reject("bad input");
    fclose(fi);
    FILE* fo = fopen(argv[2], "rb");
    if (!fo) reject("cannot open output");
    Tok tk(fo);
    ll claimed;
    if (!tk.next() || tk.tooLong || !parse_ll(tk.tok, claimed)) reject("first line must be an integer");
    std::vector<ll> diff(n + 2, 0);
    for (int q = 0; q < 10; q++) {
        ll l, r, d;
        if (!tk.next() || tk.tooLong || !parse_ll(tk.tok, l)) reject("missing/bad l");
        if (!tk.next() || tk.tooLong || !parse_ll(tk.tok, r)) reject("missing/bad r");
        if (!tk.next() || tk.tooLong || !parse_ll(tk.tok, d)) reject("missing/bad d");
        if (l < 1 || r > n || l > r) reject("bad interval");
        if (d < -x || d > x) reject("|d| exceeds x");
        diff[l] += d;
        diff[r + 1] -= d;
    }
    if (!tk.atEOF()) reject("extra tokens (expected exactly 10 operations)");
    // apply and compute strict LIS
    std::vector<ll> tails;
    ll cur = 0;
    for (ll i = 0; i < n; i++) {
        cur += diff[i + 1];
        ll v = t[i] + cur;
        auto it = std::lower_bound(tails.begin(), tails.end(), v);
        if (it == tails.end()) tails.push_back(v); else *it = v;
    }
    ll len = (ll)tails.size();
    if (claimed != len) {
        printf("claimed LIS %lld but actual LIS is %lld\n", claimed, len);
        reject("claimed LIS length does not match the array after the operations");
    }
    double a = 0.6 * (double)n;
    double Pl = 100.0 * (double)len / (double)n;
    double P;
    if (Pl <= 60.0) P = Pl;
    else P = std::min(100.0, 60.0 + log((double)len / a));
    printf("n=%lld LIS=%lld\n", n, len);
    finish(P);
}
