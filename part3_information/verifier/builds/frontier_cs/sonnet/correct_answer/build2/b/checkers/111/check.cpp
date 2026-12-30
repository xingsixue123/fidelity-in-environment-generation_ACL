// Problem 111: subset of [1,n] with pairwise-distinct XORs, size >= floor(sqrt(n/2)).
// Reference file: single integer R = size of the stored (validated) reference set.
#include "common.h"
int main(int argc, char** argv) {
    if (argc < 3) { emit_points(0); return 0; }
    FILE* fi = fopen(argv[1], "rb");
    if (!fi) reject("cannot open input");
    ll n;
    if (fscanf(fi, "%lld", &n) != 1 || n < 1) reject("bad input");
    fclose(fi);
    ll need = 0;                      // floor(sqrt(n/2)) : largest k with 2k^2 <= n
    while (2 * (need + 1) * (need + 1) <= n) need++;
    ll R = -1;
    if (argc >= 4) {
        auto v = read_all_tokens(argv[3]);
        if (!v.empty()) parse_ll(v[0].c_str(), R);
    }
    if (R < need) R = need;   // fall back / safety: the reference can never be below the guaranteed bound
    if (R < 1) R = 1;
    FILE* fo = fopen(argv[2], "rb");
    if (!fo) reject("cannot open output");
    Tok tk(fo);
    ll m;
    if (!tk.next() || tk.tooLong || !parse_ll(tk.tok, m)) reject("first token must be the integer m");
    if (m < 0 || m > n) reject("m out of range");
    ll lim = 1; while (lim <= n) lim <<= 1;          // all XORs lie in [1, lim)
    if (m * (m - 1) / 2 > lim - 1) reject("too many elements: pairwise XORs cannot all be distinct");
    std::vector<int> a;
    a.reserve(m);
    std::vector<bool> present(n + 1, false);
    for (ll i = 0; i < m; i++) {
        ll v;
        if (!tk.next() || tk.tooLong || !parse_ll(tk.tok, v)) reject("missing or malformed element");
        if (v < 1 || v > n) reject("element out of [1,n]");
        if (present[v]) reject("repeated element");
        present[v] = true;
        a.push_back((int)v);
    }
    if (!tk.atEOF()) reject("extra tokens after m elements");
    if (m < need) {
        printf("m=%lld < floor(sqrt(n/2))=%lld\n", m, need);
        reject("set smaller than the required size");
    }
    std::vector<bool> seen(lim, false);
    for (ll i = 0; i < m; i++)
        for (ll j = i + 1; j < m; j++) {
            int x = a[i] ^ a[j];
            if (seen[x]) reject("two different pairs have the same XOR");
            seen[x] = true;
        }
    double X = (double)m;
    double L = 60.0 * X / (double)R, P;
    if (L <= 60.0) P = L; else P = std::min(100.0, 60.0 + log(X / (double)R));
    printf("m=%lld need=%lld R=%lld\n", m, need, R);
    finish(P);
}
