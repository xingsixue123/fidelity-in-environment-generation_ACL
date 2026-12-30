// Checker for problem 183 (maximum independent set).
// Usage: check <input> <contestant output> <reference>
// Reference file: "R <stored reference independent-set size>".
#include "cklib.h"
#include <vector>
using namespace ck;

int main(int argc, char** argv) {
    if (argc < 3) judgeError("usage: check in out ref");
    Reader in(argv[1]);
    if (!in.ok()) judgeError("cannot open input");
    long long N = inInt(in, "N"), M = inInt(in, "M");
    if (N < 1 || N > 10000000 || M < 0 || M > 100000000) judgeError("bad N/M");
    std::vector<int> eu(M), ev(M);
    for (long long i = 0; i < M; ++i) {
        long long u = inInt(in, "u"), v = inInt(in, "v");
        if (u < 1 || u > N || v < 1 || v > N) judgeError("edge endpoint out of range");
        eu[i] = (int)u; ev[i] = (int)v;
    }
    long long R = 0;
    {
        std::string v;
        if (argc >= 4 && refLookup(argv[3], "R", v)) {
            if (!parseInt(v, 1, N, R)) judgeError("bad R in reference file");
        } else judgeError("reference file missing R");
    }

    Reader out(argv[2]);
    if (!out.ok()) reject("cannot open contestant output");
    std::vector<char> x(N + 1, 0);
    long long K = 0;
    for (long long i = 1; i <= N; ++i) {
        long long b = needInt(out, 0, 1, "x_i (must be 0 or 1)");
        x[i] = (char)b;
        K += b;
    }
    needEOF(out);
    for (long long i = 0; i < M; ++i)
        if (x[eu[i]] && x[ev[i]])
            reject("vertices " + std::to_string(eu[i]) + " and " + std::to_string(ev[i]) + " are both selected but adjacent");

    double plow = 60.0 * (double)K / (double)R;
    double P = (plow <= 60.0) ? std::max(0.0, plow) : upperBand((double)K / (double)R);
    finish(P, "OK K=" + std::to_string(K) + " R=" + std::to_string(R));
}
