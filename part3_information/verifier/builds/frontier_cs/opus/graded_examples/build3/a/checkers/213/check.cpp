// Checker for problem 213 (Sequence Shift).
#include <bits/stdc++.h>
#include "tokreader.h"
using namespace std;

int main(int argc, char** argv) {
    if (argc < 3) emit_points(0);
    FILE* fi = fopen(argv[1], "r");
    if (!fi) emit_points(0);
    int n; if (fscanf(fi, "%d", &n) != 1) emit_points(0);
    vector<int> a(n);
    for (int i = 0; i < n; i++) if (fscanf(fi, "%d", &a[i]) != 1) emit_points(0);
    fclose(fi);

    TokReader R(argv[2]);
    long long x, m;
    if (!R.readInt(x)) emit_points(0);
    if (x < 1 || x > n) emit_points(0);
    if (!R.readInt(m)) emit_points(0);
    if (m < 0 || m > 230LL * n) emit_points(0);
    for (long long i = 0; i < m; i++) {
        long long l, r, d;
        if (!R.readInt(l) || !R.readInt(r) || !R.readInt(d)) emit_points(0);
        if (l < 1 || r > n || l > r || r - l + 1 != x || (d != 0 && d != 1)) emit_points(0);
        int L = (int)l - 1, Rr = (int)r - 1;
        if (L == Rr) continue;
        if (d == 0) {  // left shift: leftmost goes to rightmost
            int t = a[L];
            memmove(&a[L], &a[L + 1], sizeof(int) * (Rr - L));
            a[Rr] = t;
        } else {       // right shift: rightmost goes to leftmost
            int t = a[Rr];
            memmove(&a[L + 1], &a[L], sizeof(int) * (Rr - L));
            a[L] = t;
        }
    }
    if (!R.atEOF()) emit_points(0);
    for (int i = 0; i < n; i++) if (a[i] != i + 1) emit_points(0);
    double T = (double)m;
    if (m == 0) emit_points(100);
    double Plow = 60.0 * max(0.0, (230.0 * n - T) / (207.0 * n));
    if (Plow <= 60) emit_points(max(0.0, Plow));
    emit_points(min(100.0, 60.0 + log(23.0 * n / T)));
}
