// Checker for 207: sort a permutation against Jerry's swaps, minimise V = R * sum |u-v|
// reference file: "B H" (baseline value, best/target value). If missing, H is the value of the classical
// minimal-R cycle-decomposition solution computed here and B = 1.46647 * H.
#include "tok.h"
#include <vector>
#include <algorithm>

typedef long long ll;
static int N, M;
static std::vector<int> S0, X, Y;

static int cyclesAfter(int R) {
    std::vector<int> A = S0;
    for (int k = 0; k < R; k++) std::swap(A[X[k]], A[Y[k]]);
    std::vector<char> seen(N, 0);
    int c = 0;
    for (int i = 0; i < N; i++)
        if (!seen[i]) { c++; int j = i; while (!seen[j]) { seen[j] = 1; j = A[j]; } }
    return c;
}
// classical solution: minimal R, then sort the final arrangement with value swaps in index order
static double standardValue() {
    int lo = 0, hi = M;
    while (lo < hi) {
        int mid = (lo + hi) / 2;
        if (N - cyclesAfter(mid) <= mid) hi = mid; else lo = mid + 1;
    }
    int R = lo;
    std::vector<int> F = S0;
    for (int k = 0; k < R; k++) std::swap(F[X[k]], F[Y[k]]);
    std::vector<int> posF(N);
    for (int i = 0; i < N; i++) posF[F[i]] = i;
    std::vector<std::pair<int,int>> vs;
    for (int i = 0; i < N; i++)
        if (F[i] != i) {
            int j = posF[i];
            vs.push_back({F[i], i});
            std::swap(F[i], F[j]);
            posF[F[i]] = i; posF[F[j]] = j;
        }
    std::vector<int> A = S0, pos(N);
    for (int i = 0; i < N; i++) pos[A[i]] = i;
    ll D = 0;
    for (int k = 0; k < R; k++) {
        std::swap(A[X[k]], A[Y[k]]);
        pos[A[X[k]]] = X[k]; pos[A[Y[k]]] = Y[k];
        if (k < (int)vs.size()) {
            int u = pos[vs[k].first], v = pos[vs[k].second];
            D += std::abs(u - v);
            std::swap(A[u], A[v]);
            pos[A[u]] = u; pos[A[v]] = v;
        }
    }
    return (double)R * (double)D;
}

int main(int argc, char** argv) {
    if (argc < 3) { printf("usage\nPOINTS 0\n"); return 0; }
    {
        FILE* f = fopen(argv[1], "r");
        if (!f || fscanf(f, "%d", &N) != 1) { printf("bad input\nPOINTS 0\n"); return 0; }
        S0.resize(N);
        for (auto& x : S0) if (fscanf(f, "%d", &x) != 1) { printf("bad input\nPOINTS 0\n"); return 0; }
        if (fscanf(f, "%d", &M) != 1) { printf("bad input\nPOINTS 0\n"); return 0; }
        X.resize(M); Y.resize(M);
        for (int i = 0; i < M; i++) if (fscanf(f, "%d %d", &X[i], &Y[i]) != 2) { printf("bad input\nPOINTS 0\n"); return 0; }
        fclose(f);
    }
    double B = 0, H = 0;
    if (argc >= 4) {
        FILE* g = fopen(argv[3], "r");
        if (g) {
            double b, h;
            if (fscanf(g, "%lf %lf", &b, &h) == 2 && b > 0 && h >= 0 && b > h) { B = b; H = h; }
            fclose(g);
        }
    }
    Tok t;
    if (!t.open(argv[2])) fail("cannot open output");
    char b[64];
    if (t.next(b, sizeof b) != 1) fail("missing R");
    ll R;
    if (!parseLL(b, R)) fail("R is not an integer");
    if (R < 0 || R > M) fail("R out of range [0, M]");
    std::vector<int> A = S0;
    ll sum = 0;
    for (ll k = 0; k < R; k++) {
        std::swap(A[X[k]], A[Y[k]]);
        ll u, v;
        if (t.next(b, sizeof b) != 1 || !parseLL(b, u)) fail("missing / malformed u");
        if (t.next(b, sizeof b) != 1 || !parseLL(b, v)) fail("missing / malformed v");
        if (u < 0 || u >= N || v < 0 || v >= N) fail("index out of range");
        std::swap(A[u], A[v]);
        sum += (u > v) ? (u - v) : (v - u);
    }
    ll claimed;
    if (t.next(b, sizeof b) != 1 || !parseLL(b, claimed)) fail("missing / malformed V");
    if (!t.atEof()) fail("extra tokens after V");
    for (int i = 0; i < N; i++)
        if (A[i] != i) fail("array is not sorted after R rounds");
    __int128 Vw = (__int128)R * sum;
    ll V = (ll)Vw;
    if (claimed != V) {
        printf("claimed V=%lld but R*sum=%lld\n", claimed, V);
        fail("claimed V does not match R * (sum of distances)");
    }
    if (B <= 0) {
        H = standardValue();
        B = 1.46647 * H;
    }
    double P;
    if (V == 0) P = 100.0;
    else {
        double Pl = 60.0 * std::max(0.0, (B - (double)V) / (B - H));
        if (Pl <= 60.0) P = Pl;
        else P = std::min(100.0, 60.0 + log(H / (double)V));
    }
    printf("R=%lld sum=%lld V=%lld B=%.6g H=%.6g\n", R, sum, V, B, H);
    emit(P);
    return 0;
}
