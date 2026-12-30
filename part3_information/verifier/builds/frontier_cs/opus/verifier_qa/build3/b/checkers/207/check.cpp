// Checker for problem 207: sort a permutation while Jerry swaps; minimize V = R * sum |u-v|.
#include <exception>

#include "common.h"

using namespace chk;

static void run(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check <input> <output> [reference]");
    std::vector<long long> in;
    if (!read_input_ints(argv[1], in) || in.empty()) finish(0, "cannot read input");
    size_t p = 0;
    const long long N = in[p++];
    if (N < 1 || static_cast<long long>(in.size()) < 1 + N + 1) finish(0, "bad input");
    std::vector<int> S(static_cast<size_t>(N));
    for (long long i = 0; i < N; ++i) S[static_cast<size_t>(i)] = static_cast<int>(in[p++]);
    const long long M = in[p++];
    if (M < 0 || static_cast<long long>(in.size()) < static_cast<long long>(p) + 2 * M) finish(0, "bad input");
    std::vector<int> JX(static_cast<size_t>(M)), JY(static_cast<size_t>(M));
    for (long long j = 0; j < M; ++j) {
        JX[static_cast<size_t>(j)] = static_cast<int>(in[p++]);
        JY[static_cast<size_t>(j)] = static_cast<int>(in[p++]);
        if (JX[static_cast<size_t>(j)] < 0 || JX[static_cast<size_t>(j)] >= N || JY[static_cast<size_t>(j)] < 0 ||
            JY[static_cast<size_t>(j)] >= N)
            finish(0, "bad input swap");
    }
    std::vector<long long>().swap(in);

    // Baseline and target (owner-supplied; identical on all official tests).
    const double B = 3.3e15, H = 1e13;

    Output out(argv[2]);
    if (!out.ok()) reject("cannot open output");
    const long long R = out.next_int_in("R", 0, M);
    long long dist = 0;  // <= R * (N-1) <= 6e5 * 2e5, fits easily
    for (long long k = 0; k < R; ++k) {
        const int x = JX[static_cast<size_t>(k)], y = JY[static_cast<size_t>(k)];
        std::swap(S[static_cast<size_t>(x)], S[static_cast<size_t>(y)]);
        const long long u = out.next_int_in("u", 0, N - 1);
        const long long v = out.next_int_in("v", 0, N - 1);
        std::swap(S[static_cast<size_t>(u)], S[static_cast<size_t>(v)]);
        dist += (u > v) ? u - v : v - u;
    }
    const long long Vprinted = out.next_int("V");
    out.expect_end();

    for (long long i = 0; i < N; ++i)
        if (S[static_cast<size_t>(i)] != i) reject("array is not sorted after " + std::to_string(R) + " rounds");
    const __int128 Vtrue = static_cast<__int128>(R) * dist;
    if (static_cast<__int128>(Vprinted) != Vtrue)
        reject("printed V=" + std::to_string(Vprinted) + " but R*sum|u-v| = " +
               std::to_string(static_cast<long long>(Vtrue)));

    const long long V = static_cast<long long>(Vtrue);
    double P;
    if (V == 0) {
        P = 100.0;
    } else {
        const double Vd = static_cast<double>(V);
        const double low = 60.0 * std::max(0.0, (B - Vd) / (B - H));
        P = combine(low, H / Vd);
    }
    char msg[160];
    std::snprintf(msg, sizeof msg, "OK R=%lld sum=%lld V=%lld", R, dist, V);
    finish(P, msg);
}

int main(int argc, char** argv) {
    try {
        run(argc, argv);
    } catch (const std::exception& e) {
        finish(0, std::string("checker error: ") + e.what());
    } catch (...) {
        finish(0, "checker error");
    }
    return 0;
}
