// Checker for problem 207: Efficient Sorting (rounds x total swap distance).
// usage: check <input> <output> <ref>
// ref file: "B H"  (baseline value, best_value).
#include "chk.h"
using namespace chk;

int main(int argc, char** argv) {
    if (argc < 4) reject("usage: check in out ref");
    Reader in;
    if (!in.open(argv[1])) reject("cannot open input");
    long long N, M;
    if (!in.readInt(N) || N < 1) reject("bad input");
    std::vector<int> S((size_t)N);
    for (auto& v : S) {
        long long t;
        if (!in.readInt(t)) reject("bad input");
        v = (int)t;
    }
    if (!in.readInt(M) || M < 0) reject("bad input");
    std::vector<int> JX((size_t)M), JY((size_t)M);
    for (long long j = 0; j < M; j++) {
        long long a, b;
        if (!in.readInt(a) || !in.readInt(b)) reject("bad input");
        JX[(size_t)j] = (int)a;
        JY[(size_t)j] = (int)b;
    }

    double B = -1, H = -1;
    {
        std::vector<std::string> rf = readAllTokens(argv[3], 4);
        if (rf.size() >= 2) {
            Reader::parseDouble(rf[0], B);
            Reader::parseDouble(rf[1], H);
        }
    }

    Reader out;
    if (!out.open(argv[2])) reject("cannot open output");
    long long R;
    if (!out.readInt(R)) reject("cannot read R");
    if (R < 0 || R > M) reject("R must satisfy 0 <= R <= M");
    long long dist = 0;
    for (long long k = 0; k < R; k++) {
        long long u, v;
        if (!out.readInt(u) || !out.readInt(v)) reject("fewer than R swaps or malformed swap");
        if (u < 0 || u >= N || v < 0 || v >= N) reject("swap index out of range");
        int x = JX[(size_t)k], y = JY[(size_t)k];
        std::swap(S[(size_t)x], S[(size_t)y]);
        std::swap(S[(size_t)u], S[(size_t)v]);
        dist += (u > v) ? (u - v) : (v - u);
    }
    long long claimed;
    if (!out.readInt(claimed)) reject("missing the final line V");
    if (!out.atEOF()) reject("extra data after V");
    for (long long i = 0; i < N; i++)
        if (S[(size_t)i] != i) reject("array is not sorted after R rounds");
    long long V = R * dist;  // <= 6e5 * 6e5 * 2e5 < 9.2e18
    if (claimed != V) {
        char buf[160];
        std::snprintf(buf, sizeof buf, "printed V=%lld but the actual value is %lld", claimed, V);
        reject(buf);
    }

    double pts;
    double x = (double)V;
    if (V == 0) pts = 100.0;
    else if (!(H > 0)) {
        reject("no reference value available");
        pts = 0;
    } else if (B > H) {
        double Lw = 60.0 * std::max(0.0, (B - x) / (B - H));
        pts = (Lw <= 60.0) ? Lw : upperMin(x, H);
    } else {
        // degenerate baseline: only the reference level and above count
        pts = (x <= H) ? upperMin(x, H) : 0.0;
    }
    char buf[160];
    std::snprintf(buf, sizeof buf, "valid: R=%lld sum=%lld V=%lld B=%.0f H=%.0f", R, dist, V, B, H);
    finish(pts, buf);
}
