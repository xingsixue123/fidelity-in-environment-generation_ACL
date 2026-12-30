// Checker for problem 183: Maximum Independent Set.
// usage: check <input> <output> <ref>
// ref file: one integer R (reference independent-set size).
#include "chk.h"
using namespace chk;

int main(int argc, char** argv) {
    if (argc < 4) reject("usage: check in out ref");
    Reader in;
    if (!in.open(argv[1])) reject("cannot open input");
    long long N, M;
    if (!in.readInt(N) || !in.readInt(M) || N < 1 || M < 0) reject("bad input");
    std::vector<int> eu((size_t)M), ev((size_t)M);
    for (long long i = 0; i < M; i++) {
        long long u, v;
        if (!in.readInt(u) || !in.readInt(v)) reject("bad input edges");
        eu[(size_t)i] = (int)u;
        ev[(size_t)i] = (int)v;
    }

    long long R = 0;
    {
        std::vector<std::string> rf = readAllTokens(argv[3], 4);
        if (!rf.empty()) Reader::parseInt(rf[0], R);
    }

    Reader out;
    if (!out.open(argv[2])) reject("cannot open output");
    std::vector<char> x((size_t)N + 1, 0);
    long long K = 0;
    for (long long i = 1; i <= N; i++) {
        long long v;
        if (!out.readInt(v)) reject("fewer than N values or non-integer token");
        if (v != 0 && v != 1) reject("value is not 0/1");
        x[(size_t)i] = (char)v;
        K += v;
    }
    if (!out.atEOF()) reject("extra data after N values");

    for (long long i = 0; i < M; i++) {
        int u = eu[(size_t)i], v = ev[(size_t)i];
        if (u < 1 || u > N || v < 1 || v > N) continue;  // input guaranteed valid
        if (u != v && x[(size_t)u] && x[(size_t)v]) {
            char buf[128];
            std::snprintf(buf, sizeof buf, "edge %d-%d has both endpoints selected", u, v);
            reject(buf);
        }
    }
    if (R <= 0) {
        // No reference available: should not happen for official tests.
        R = std::max(1LL, K);
    }
    double L = 60.0 * (double)K / (double)R;
    double pts = (L <= 60.0) ? std::max(0.0, L) : upperMax((double)K, (double)R);
    char buf[128];
    std::snprintf(buf, sizeof buf, "valid: K=%lld R=%lld", K, R);
    finish(pts, buf);
}
