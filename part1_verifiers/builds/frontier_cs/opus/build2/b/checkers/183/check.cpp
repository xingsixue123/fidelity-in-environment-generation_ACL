// Checker for problem 183: Maximum Independent Set.
// Usage: check <input> <contestant output> <reference file>
// Reference file: first token R (> 0) = stored reference independent-set size.
#include "tok.h"
#include <vector>
using namespace std;

int main(int argc, char** argv) {
    if (argc < 4) chk::invalid("usage: check <in> <out> <ref>");

    // ---- reference value ----
    long long R = -1;
    {
        chk::Reader rr;
        if (!rr.open(argv[3]) || !rr.readInt(R, 1, 1000000000LL)) {
            printf("REFERENCE ERROR: cannot read positive R from reference file\n");
            chk::finish(0.0);
        }
    }

    // ---- input graph (trusted) ----
    chk::Reader in;
    if (!in.open(argv[1])) chk::invalid("cannot open input");
    long long N, M;
    if (!in.readInt(N, 1, 10000000) || !in.readInt(M, 0, 100000000)) chk::invalid("bad input header");
    vector<int> eu(M), ev(M);
    for (long long i = 0; i < M; i++) {
        long long u, v;
        if (!in.readInt(u, 1, N) || !in.readInt(v, 1, N)) chk::invalid("bad input edge");
        eu[i] = (int)u; ev[i] = (int)v;
    }

    // ---- contestant output ----
    chk::Reader out;
    if (!out.open(argv[2])) chk::invalid("cannot open contestant output");
    vector<char> x(N + 1, 0);
    long long K = 0;
    std::string t;
    for (long long i = 1; i <= N; i++) {
        if (!out.next(t)) {
            if (out.toolong) chk::invalid("token too long");
            printf("INVALID: expected %lld values, got only %lld\n", N, i - 1);
            chk::finish(0.0);
        }
        long long v;
        if (!chk::Reader::parseInt(t, v) || (v != 0 && v != 1)) {
            printf("INVALID: value #%lld is not 0 or 1\n", i);
            chk::finish(0.0);
        }
        x[i] = (char)v;
        K += v;
    }
    if (out.hasMore()) chk::invalid("extra tokens after the N values");

    for (long long i = 0; i < M; i++) {
        if (eu[i] != ev[i] && x[eu[i]] && x[ev[i]]) {
            printf("INVALID: vertices %d and %d are both selected but adjacent\n", eu[i], ev[i]);
            chk::finish(0.0);
        }
    }

    double P_low = 60.0 * (double)K / (double)R;
    double P = (K > 0) ? chk::bandScore(P_low, (double)K / (double)R) : 0.0;
    printf("K=%lld R=%lld P_low=%.6f\n", K, R, P_low);
    chk::finish(P);
}
