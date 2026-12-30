// Problem 207: Efficient Sorting (Jerry game). Usage: check <input> <output> <ref>   (ref: "B H")
#include "common.h"

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    int N, M;
    vector<int> S, X, Y;
    {
        FILE* f = fopen(argv[1], "r");
        if (!f || fscanf(f, "%d", &N) != 1) finish(0, "bad input file");
        S.resize(N);
        for (int i = 0; i < N; ++i) if (fscanf(f, "%d", &S[i]) != 1) finish(0, "bad input file");
        if (fscanf(f, "%d", &M) != 1) finish(0, "bad input file");
        X.resize(M); Y.resize(M);
        for (int i = 0; i < M; ++i) if (fscanf(f, "%d %d", &X[i], &Y[i]) != 2) finish(0, "bad input file");
        fclose(f);
    }
    long double B = -1, H = -1;
    if (argc >= 4) {
        vector<string> rt;
        if (readRefTokens(argv[3], rt) && rt.size() >= 2) {
            long long b, h;
            if (parseInt(rt[0], b) && parseInt(rt[1], h) && b >= 0 && h >= 0) { B = b; H = h; }
        }
    }
    Buf ob = readFile(argv[2], 64u << 20);
    if (!ob.ok) fail("cannot open output");
    if (ob.tooBig) fail("output too large");
    Toks tk(ob);
    string_view t;
    long long R;
    if (!tk.next(t) || !parseInt(t, R)) fail("R is not an integer");
    if (R < 0 || R > M) fail("R out of range [0, M]");
    vector<int> a = S;
    long long D = 0;
    for (long long k = 0; k < R; ++k) {
        long long u, v;
        if (!tk.next(t) || !parseInt(t, u)) fail("missing/invalid u");
        if (!tk.next(t) || !parseInt(t, v)) fail("missing/invalid v");
        if (u < 0 || u >= N || v < 0 || v >= N) fail("swap index out of range");
        swap(a[X[k]], a[Y[k]]);
        swap(a[u], a[v]);
        D += llabs(u - v);
    }
    long long claimed;
    if (!tk.next(t) || !parseInt(t, claimed)) fail("missing final V line");
    if (!tk.atEnd()) fail("extra tokens after V");
    for (int i = 0; i < N; ++i) if (a[i] != i) fail("array not sorted after R rounds");
    __int128 Vw = (__int128)R * D;
    if (Vw > (__int128)LLONG_MAX) fail("V overflow");
    long long V = (long long)Vw;
    if (claimed != V) {
        char m[200];
        snprintf(m, sizeof m, "claimed V=%lld but R*sum=%lld", claimed, V);
        fail(m);
    }
    double P;
    if (V == 0) P = 100.0;
    else {
        if (H < 0 || B < 0) fail("missing reference");   // never happens for official cases
        long double v = (long double)V;
        if (B <= H) {
            P = (v <= H) ? min(100.0L, 60.0L + logl(H > 0 ? H / v : 1.0L)) : 0.0;
        } else {
            long double Pl = 60.0L * max(0.0L, (B - v) / (B - H));
            if (Pl <= 60.0L) P = (double)Pl;
            else P = (double)min(100.0L, 60.0L + logl(H / v));
        }
    }
    char msg[300];
    snprintf(msg, sizeof msg, "valid: R=%lld D=%lld V=%lld B=%.0Lf H=%.0Lf", R, D, V, B, H);
    finish(P, msg);
}
