// Checker for problem 213: sort a permutation with cyclic shifts of one fixed segment length x.
// usage: check <input> <output> <reference(unused)>
#include "reader.h"
using namespace std;

int main(int argc, char** argv) {
    if (argc < 3) { emit_points(0); return 0; }
    try {
        Reader in(argv[1]);
        long long nn;
        if (!in.readInt(nn) || nn < 1) { puts("bad input"); emit_points(0); return 0; }
        int n = (int)nn;
        vector<int> a(n);
        for (int i = 0; i < n; i++) { long long v; if (!in.readInt(v)) { puts("bad input"); emit_points(0); return 0; } a[i] = (int)v; }
        Reader out(argv[2], 1 << 28);
        if (!out.opened()) { puts("cannot open output"); emit_points(0); return 0; }
        long long x, m;
        if (!out.readInt(x) || !out.readInt(m)) { puts("missing header"); emit_points(0); return 0; }
        if (m < 0 || m > 230LL * n) { puts("operation count out of range"); emit_points(0); return 0; }
        if (m > 0 && (x < 1 || x > n)) { puts("segment length out of range"); emit_points(0); return 0; }
        for (long long i = 0; i < m; i++) {
            long long l, r, d;
            if (!out.readInt(l) || !out.readInt(r) || !out.readInt(d)) { puts("truncated output"); emit_points(0); return 0; }
            if (l < 1 || r > n || l > r || r - l + 1 != x || (d != 0 && d != 1)) {
                printf("bad operation %lld: %lld %lld %lld\n", i + 1, l, r, d); emit_points(0); return 0;
            }
            int L = (int)l - 1, R = (int)r - 1;
            if (d == 1) { // right shift: last element goes to the front
                int t = a[R];
                memmove(&a[L + 1], &a[L], sizeof(int) * (R - L));
                a[L] = t;
            } else { // left shift: first element goes to the back
                int t = a[L];
                memmove(&a[L], &a[L + 1], sizeof(int) * (R - L));
                a[R] = t;
            }
        }
        if (!out.atEOF()) { puts("trailing garbage"); emit_points(0); return 0; }
        if (out.overflow) { puts("output too large"); emit_points(0); return 0; }
        for (int i = 0; i < n; i++) if (a[i] != i + 1) { puts("sequence not sorted"); emit_points(0); return 0; }
        double T = (double)m, N = n;
        double P;
        if (m == 0) P = 100;
        else {
            double Lw = 60.0 * max(0.0, (230.0 * N - T) / (207.0 * N));
            if (Lw <= 60) P = Lw;
            else P = min(100.0, 60 + log(23.0 * N / T));
        }
        printf("T=%lld n=%d\n", m, n);
        emit_points(P);
    } catch (...) {
        emit_points(0);
    }
    return 0;
}
