// Problem 183: maximum independent set.  Reference file: single integer R (stored reference set size).
#include "common.h"
int main(int argc, char** argv) {
    if (argc < 3) { emit_points(0); return 0; }
    FILE* fi = fopen(argv[1], "rb");
    if (!fi) reject("cannot open input");
    Tok ti(fi);
    ll N, M;
    auto rd = [&](ll& v) { if (!ti.next() || !parse_ll(ti.tok, v)) reject("bad input file"); };
    rd(N); rd(M);
    std::vector<int> U(M), V(M);
    for (ll i = 0; i < M; i++) { ll a, b; rd(a); rd(b); U[i] = (int)a - 1; V[i] = (int)b - 1; }
    fclose(fi);
    ll R = -1;
    if (argc >= 4) {
        auto v = read_all_tokens(argv[3]);
        if (!v.empty()) parse_ll(v[0].c_str(), R);
    }
    FILE* fo = fopen(argv[2], "rb");
    if (!fo) reject("cannot open output");
    Tok tk(fo);
    std::vector<char> x(N);
    ll K = 0;
    for (ll i = 0; i < N; i++) {
        if (!tk.next() || tk.tooLong) reject("fewer than N values");
        if (tk.tok[0] == '0' && tk.tok[1] == 0) x[i] = 0;
        else if (tk.tok[0] == '1' && tk.tok[1] == 0) { x[i] = 1; K++; }
        else reject("value is not 0/1");
    }
    if (!tk.atEOF()) reject("more than N values");
    for (ll i = 0; i < M; i++)
        if (U[i] != V[i] && x[U[i]] && x[V[i]]) {
            printf("edge (%d,%d) has both endpoints selected\n", U[i] + 1, V[i] + 1);
            reject("selected set is not independent");
        }
    printf("K=%lld R=%lld\n", K, R);
    if (R <= 0) finish(K > 0 ? 60.0 : 0.0, "no reference available");
    double Pl = 60.0 * (double)K / (double)R, P;
    if (K <= 0) P = 0;
    else if (Pl <= 60.0) P = Pl;
    else P = std::min(100.0, 60.0 + log((double)K / (double)R));
    finish(P);
}
