// Checker for problem 207 (Efficient Sorting vs Jerry).
// Usage: check <input> <contestant output> <reference file>
// Reference file: two integers "B H" (baseline V and target/best V). If missing or
// unparseable, an embedded table keyed by FNV-1a hash of the input bytes is used; if that
// also misses, B and H are recomputed on the fly (see DECISIONS.md).
#include "checklib.h"
#include <bits/stdc++.h>
using namespace std;

static uint64_t fnv1a(const char* path) {
    FILE* f = fopen(path, "rb"); if (!f) return 0;
    uint64_t h = 1469598103934665603ULL; static char buf[1 << 16]; size_t n;
    while ((n = fread(buf, 1, sizeof buf, f)) > 0) for (size_t i = 0; i < n; i++) { h ^= (unsigned char)buf[i]; h *= 1099511628211ULL; }
    fclose(f); return h;
}
struct Emb { uint64_t hash; long long B, H; };
static const Emb EMB[] = {
#include "ref_table.inc"
};

int N, M;
vector<int> S0, JX, JY;

// number of swaps needed to sort the array obtained by applying Jerry's first R swaps to S0
static long long neededSwaps(int R, vector<int>* outF = nullptr) {
    vector<int> a(S0);
    for (int k = 0; k < R; k++) swap(a[JX[k]], a[JY[k]]);
    vector<char> seen(N, 0); long long cyc = 0;
    for (int i = 0; i < N; i++) if (!seen[i]) { cyc++; int j = i; while (!seen[j]) { seen[j] = 1; j = a[j]; } }
    if (outF) *outF = a;
    return (long long)N - cyc;
}
// Fallback reference: B = plain IOI-style solution at minimal R; H = R*(N-c) (every swap of cost 1).
static void fallbackRef(long long& B, long long& H) {
    int lo = 0, hi = M;
    if (neededSwaps(M) > M) { B = H = -1; return; }
    while (lo < hi) { int mid = lo + (hi - lo) / 2; if (neededSwaps(mid) <= mid) hi = mid; else lo = mid + 1; }
    int R = lo; vector<int> F; long long need = neededSwaps(R, &F);
    H = (long long)R * need;
    // plain plan: for i = 0..N-1, while F[i] != i swap final positions i and where value i is.
    vector<int> whereF(N); for (int i = 0; i < N; i++) whereF[F[i]] = i;
    vector<pair<int,int>> plan;
    for (int i = 0; i < N; i++) if (F[i] != i) {
        int j = whereF[i]; plan.push_back({i, j});
        int vi = F[i]; F[j] = vi; whereF[vi] = j; F[i] = i; whereF[i] = i;
    }
    // posOf[q] = position (at the current time) of the content that ends at final position q
    // when only Jerry's remaining swaps are applied; atPos is its inverse.
    vector<int> posOf(N), atPos(N);
    vector<int> track(N); iota(track.begin(), track.end(), 0);
    for (int k = 0; k < R; k++) swap(track[JX[k]], track[JY[k]]);
    for (int q = 0; q < N; q++) posOf[q] = track[q];
    for (int q = 0; q < N; q++) atPos[posOf[q]] = q;
    long long sum = 0;
    for (int k = 0; k < R; k++) {
        int x = JX[k], y = JY[k];
        int fx = atPos[x], fy = atPos[y]; swap(atPos[x], atPos[y]); posOf[fx] = y; posOf[fy] = x;
        if (k < (int)plan.size()) sum += llabs((long long)posOf[plan[k].first] - posOf[plan[k].second]);
    }
    B = (long long)R * sum;
}

int main(int argc, char** argv) {
    if (argc < 4) chk::finish(0, "usage: check <input> <output> <reference>");
    chk::Reader in; if (!in.open(argv[1], false)) chk::finish(0, "INTERNAL ERROR: cannot open input");
    N = (int)in.readInt(1, 10000000, "N");
    S0.resize(N);
    for (int i = 0; i < N; i++) S0[i] = (int)in.readInt(0, N - 1, "S_i");
    M = (int)in.readInt(0, 100000000, "M");
    JX.resize(M); JY.resize(M);
    for (int k = 0; k < M; k++) { JX[k] = (int)in.readInt(0, N - 1, "X_j"); JY[k] = (int)in.readInt(0, N - 1, "Y_j"); }

    // ---- reference values ----
    long long B = -1, H = -1; bool haveRef = false; string refSrc;
    {
        FILE* rf = fopen(argv[3], "r");
        if (rf) { long long b, h; if (fscanf(rf, "%lld %lld", &b, &h) == 2 && b >= 0 && h >= 0) { B = b; H = h; haveRef = true; refSrc = "ref file"; } fclose(rf); }
        if (!haveRef) {
            uint64_t hs = fnv1a(argv[1]);
            for (const Emb& e : EMB) if (e.hash == hs) { B = e.B; H = e.H; haveRef = true; refSrc = "embedded table"; }
        }
        if (!haveRef) { fallbackRef(B, H); haveRef = B >= 0; refSrc = "computed fallback"; }
    }

    // ---- contestant output ----
    chk::Reader out; out.open(argv[2], true);
    long long R = out.readInt(0, M, "R");
    vector<int> a(S0);
    long long sum = 0;
    for (long long k = 0; k < R; k++) {
        long long u = out.readInt(0, N - 1, "u_k");
        long long v = out.readInt(0, N - 1, "v_k");
        swap(a[JX[k]], a[JY[k]]);
        swap(a[u], a[v]);
        sum += (u > v ? u - v : v - u);
    }
    long long claimedV = out.readInt(LLONG_MIN, LLONG_MAX, "V");
    out.expectEof();
    for (int i = 0; i < N; i++) if (a[i] != i) chk::invalid(chk::fmt("array is not sorted after %lld rounds (position %d holds %d)", R, i, a[i]));
    // R <= 600000 and sum <= 1.2e11 in the official limits, so R*sum fits in int64; guard anyway.
    __int128 Vt = (__int128)R * sum;
    if (Vt > (__int128)LLONG_MAX) chk::invalid("V overflows");
    long long V = (long long)Vt;
    if (claimedV != V) chk::invalid(chk::fmt("claimed V=%lld but R*sum|u-v| = %lld*%lld = %lld", claimedV, R, sum, V));

    if (V == 0) chk::finish(100.0, chk::fmt("OK V=0 (R=%lld)", R));
    if (!haveRef) chk::finish(0.0, "INTERNAL ERROR: no reference available");
    double P;
    if (B > H) {
        double Plow = 60.0 * max(0.0, (double)(B - V) / (double)(B - H));
        double r = H > 0 ? (double)H / (double)V : 0.0;
        P = (Plow > 60.0 && H > 0) ? chk::bandScore(Plow, r) : min(Plow, 60.0);
    } else {
        // degenerate reference (B <= H): matching/beating H earns the upper band, otherwise 0.
        if (H > 0 && V <= H) P = chk::bandScore(60.0 + 1e-9, (double)H / (double)V);
        else P = 0.0;
        if (H > 0 && V == H) P = 60.0;
    }
    chk::finish(P, chk::fmt("OK R=%lld sum=%lld V=%lld B=%lld H=%lld (%s)", R, sum, V, B, H, refSrc.c_str()));
}
