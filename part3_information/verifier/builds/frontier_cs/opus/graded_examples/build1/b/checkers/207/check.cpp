// Checker for problem 207 "Efficient Sorting" (sorting against Jerry's swaps).
// Usage: check <input> <contestant output> <reference file>
// Reference file: two integers "B H" = baseline value and best_value (the
// 60-point reference).  See DECISIONS.md for how they were obtained.
#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <vector>

#include "chk.h"
using namespace chk;

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check <in> <out> [ref]");
    Reader in(argv[1]);
    long long n = needInt(in, 1, 10000000, "N (input)");
    std::vector<int> a(static_cast<size_t>(n));
    for (auto& v : a) v = static_cast<int>(needInt(in, 0, n - 1, "S_i (input)"));
    long long m = needInt(in, 0, 100000000, "M (input)");
    std::vector<int> X(static_cast<size_t>(m)), Y(static_cast<size_t>(m));
    for (long long k = 0; k < m; ++k) {
        X[k] = static_cast<int>(needInt(in, 0, n - 1, "X_j (input)"));
        Y[k] = static_cast<int>(needInt(in, 0, n - 1, "Y_j (input)"));
    }

    double B = -1, H = -1;
    if (argc >= 4) {
        Reader rf(argv[3]);
        std::string t1, t2;
        double b, h;
        if (rf.ok() && rf.next(t1) && rf.next(t2) && parseReal(t1, b) && parseReal(t2, h)) {
            B = b;
            H = h;
        }
    }
    if (B <= 0 || H <= 0) {
        // Fallback (reference files are shipped): the model used for the shipped
        // values, B = 0.4101984329 * Rmin^2 * N and H = 0.136689 * Rmin^2 * N,
        // where Rmin is the minimal feasible number of rounds (binary search).
        auto needSwaps = [&](long long r) {
            std::vector<int> P = a;
            for (long long k = 0; k < r; ++k) std::swap(P[X[k]], P[Y[k]]);
            std::vector<char> vis(static_cast<size_t>(n), 0);
            long long cyc = 0;
            for (long long i = 0; i < n; ++i)
                if (!vis[i]) {
                    ++cyc;
                    for (long long j = i; !vis[j]; j = P[j]) vis[j] = 1;
                }
            return n - cyc;
        };
        long long lo = 0, hi = m;
        while (lo < hi) {
            long long mid = (lo + hi) / 2;
            if (needSwaps(mid) <= mid) hi = mid; else lo = mid + 1;
        }
        double r2n = static_cast<double>(lo) * static_cast<double>(lo) * static_cast<double>(n);
        B = 0.4101984329024592 * r2n;
        H = 0.13668899921493327 * r2n;
    }

    Reader out(argv[2]);
    if (!out.ok()) reject("cannot open output");
    long long R = needInt(out, 0, m, "R (must be in [0, M])");
    long long sum = 0;
    for (long long k = 0; k < R; ++k) {
        std::swap(a[X[k]], a[Y[k]]);
        long long u = needInt(out, 0, n - 1, "u_k");
        long long v = needInt(out, 0, n - 1, "v_k");
        std::swap(a[u], a[v]);
        sum += std::llabs(u - v);
    }
    long long V = R * sum;  // <= 6e5 * 6e5 * 2e5 < 9.2e18
    long long Vp = needInt(out, -9223372036854775807LL, 9223372036854775807LL, "V");
    needEof(out);
    for (long long i = 0; i < n; ++i)
        if (a[i] != i) {
            char b[128];
            std::snprintf(b, sizeof b, "array not sorted after %lld rounds (S[%lld] = %d)", R, i, a[i]);
            reject(b);
        }
    if (Vp != V) {
        char b[160];
        std::snprintf(b, sizeof b, "printed V=%lld differs from the actual value %lld", Vp, V);
        reject(b);
    }

    char msg[160];
    std::snprintf(msg, sizeof msg, "valid: R=%lld, sum=%lld, V=%lld (B=%.0f, H=%.0f)", R, sum, V, B, H);
    if (V == 0) finish(100, msg);
    double dv = static_cast<double>(V);
    double low;
    if (B > H)
        low = 60.0 * std::max(0.0, (B - dv) / (B - H));
    else
        low = dv < H ? 61.0 : (dv == H ? 60.0 : 0.0);  // degenerate reference (not used)
    finish(bandScore(low, H / dv), msg);
}
