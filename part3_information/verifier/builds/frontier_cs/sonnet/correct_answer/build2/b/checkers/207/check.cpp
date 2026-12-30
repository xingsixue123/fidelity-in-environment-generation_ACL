// Problem 207: Efficient Sorting game.  Reference file: "B H" (baseline and best/target efficiency values).
#include "common.h"
int main(int argc, char** argv) {
    if (argc < 3) { emit_points(0); return 0; }
    FILE* fi = fopen(argv[1], "rb");
    if (!fi) reject("cannot open input");
    Tok ti(fi);
    ll N, M;
    auto rd = [&](ll& v) { if (!ti.next() || !parse_ll(ti.tok, v)) reject("bad input file"); };
    rd(N);
    std::vector<int> S(N);
    for (ll i = 0; i < N; i++) { ll v; rd(v); S[i] = (int)v; }
    rd(M);
    std::vector<int> X(M), Y(M);
    for (ll i = 0; i < M; i++) { ll a, b; rd(a); rd(b); X[i] = (int)a; Y[i] = (int)b; }
    fclose(fi);
    double B = -1, H = -1;
    if (argc >= 4) {
        auto v = read_all_tokens(argv[3]);
        if (v.size() >= 2) { parse_double(v[0].c_str(), B); parse_double(v[1].c_str(), H); }
    }
    FILE* fo = fopen(argv[2], "rb");
    if (!fo) reject("cannot open output");
    Tok tk(fo);
    ll R;
    if (!tk.next() || tk.tooLong || !parse_ll(tk.tok, R)) reject("first token must be R");
    if (R < 0 || R > M) reject("R out of [0,M]");
    ll cost = 0;
    for (ll k = 0; k < R; k++) {
        ll u, v;
        if (!tk.next() || tk.tooLong || !parse_ll(tk.tok, u)) reject("missing/bad u");
        if (!tk.next() || tk.tooLong || !parse_ll(tk.tok, v)) reject("missing/bad v");
        if (u < 0 || u >= N || v < 0 || v >= N) reject("swap index out of range");
        std::swap(S[X[k]], S[Y[k]]);   // Jerry
        std::swap(S[u], S[v]);          // contestant
        cost += (u > v) ? (u - v) : (v - u);
    }
    ll claimedV;
    if (!tk.next() || tk.tooLong || !parse_ll(tk.tok, claimedV)) reject("missing final V line");
    if (!tk.atEOF()) reject("extra tokens after V");
    for (ll i = 0; i < N; i++) if (S[i] != i) reject("array not sorted after R rounds");
    // V = R * cost  (<= 6e5 * 6e5 * 2e5 = 7.2e16, fits in 64 bits)
    ll V = R * cost;
    if (claimedV != V) { printf("claimed V=%lld actual V=%lld\n", claimedV, V); reject("declared V does not match R * total swap distance"); }
    printf("R=%lld cost=%lld V=%lld B=%.6g H=%.6g\n", R, cost, V, B, H);
    if (V == 0) finish(100.0);
    if (!(H > 0)) H = 1;
    if (!(B > H)) B = 2 * H;           // degenerate reference: keep the formula well defined
    double Pl = 60.0 * std::max(0.0, (B - (double)V) / (B - H));
    double P;
    if (Pl <= 60.0) P = Pl;
    else P = std::min(100.0, 60.0 + log(H / (double)V));
    finish(P);
}
