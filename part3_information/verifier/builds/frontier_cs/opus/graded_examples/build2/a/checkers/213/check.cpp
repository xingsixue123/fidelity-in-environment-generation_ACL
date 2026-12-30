// Checker for 213 Sequence Shift (moqueve).
// usage: check <input> <contestant output> <reference (unused)>
#include "reader.h"
#include <vector>
#include <algorithm>

int main(int argc, char** argv) {
    if (argc < 3) finishPoints(0, "usage error");
    TokReader in;
    if (!in.load(argv[1], 1u << 26)) finishPoints(0, "cannot read input");
    long long n;
    if (!in.readInt(n) || n < 1) finishPoints(0, "bad input");
    std::vector<int> a(n);
    for (long long i = 0; i < n; i++) { long long v; in.readInt(v); a[i] = (int)v; }

    TokReader out;
    // valid output: <= 230*1000 lines of <= ~15 chars -> < 4 MB
    if (!out.load(argv[2], 64u << 20)) finishPoints(0, "cannot read output");
    if (out.tooBig) finishPoints(0, "output too large");
    long long x, m;
    if (!out.readInt(x, 1, n)) finishPoints(0, "segment length x missing or not in [1, n]");
    long long limit = 230 * n;
    if (!out.readInt(m, 0, limit)) finishPoints(0, "operation count m missing or not in [0, 230n]");
    for (long long k = 0; k < m; k++) {
        long long l, r, d;
        if (!out.readInt(l) || !out.readInt(r) || !out.readInt(d)) {
            char msg[128]; std::snprintf(msg, sizeof msg, "operation %lld: missing or malformed", k + 1);
            finishPoints(0, msg);
        }
        if (l < 1 || r > n || l > r || r - l + 1 != x || (d != 0 && d != 1)) {
            char msg[160]; std::snprintf(msg, sizeof msg, "operation %lld: invalid (l=%lld r=%lld d=%lld x=%lld)", k + 1, l, r, d, x);
            finishPoints(0, msg);
        }
        int* s = a.data() + (l - 1);
        size_t len = (size_t)x;
        if (len >= 2) {
            if (d == 0) {  // left: leftmost element moves to the rightmost position
                int t = s[0];
                std::memmove(s, s + 1, (len - 1) * sizeof(int));
                s[len - 1] = t;
            } else {       // right: rightmost element moves to the leftmost position
                int t = s[len - 1];
                std::memmove(s + 1, s, (len - 1) * sizeof(int));
                s[0] = t;
            }
        }
    }
    if (!out.eof()) finishPoints(0, "extra data after the last operation");
    for (long long i = 0; i < n; i++)
        if (a[i] != i + 1) finishPoints(0, "sequence is not sorted after the operations");
    double T = (double)m;
    if (m == 0) finishPoints(100, "ok: T=0");
    double Plow = 60.0 * std::max(0.0, (230.0 * n - T) / (207.0 * n));
    double P;
    if (Plow <= 60) P = std::max(0.0, Plow);
    else P = std::min(100.0, 60.0 + std::log(23.0 * n / T));
    char msg[128]; std::snprintf(msg, sizeof msg, "ok: n=%lld x=%lld T=%lld", n, x, m);
    finishPoints(P, msg);
}
