// Checker for problem 247: make A = B with operations (i<j): A_i <- A_j - 1, A_j <- A_i + 1.
//
// Feasibility (used to judge "No" answers when no stored reference exists, and cross-checked
// against the stored references, which agree on all official tests):
//   N = 2: reachable states are exactly A and (A2-1, A1+1) (the operation is an involution).
//   N >= 3: reachable iff sum(A) = sum(B). The sum is invariant, and for i < j < k the four
//   operations (i,k),(i,j),(j,k),(i,j) map (a_i,a_j,a_k) to (a_i-1,a_j,a_k+1); the reversed
//   sequence does the opposite, so units can be moved between positions 1 and N and every
//   position can be reached through swaps, giving every vector with the same sum.
#include <algorithm>
#include <cctype>
#include <exception>

#include "common.h"

using namespace chk;

// Stored reference operation counts m_std (owner-supplied), keyed by input fingerprint;
// -1 marks an impossible instance. Tests 1..20 in numeric order.
static bool table_mstd(uint64_t fp, long long& mstd) {
    static const struct {
        uint64_t fp;
        long long m;
    } T[] = {
        // @@TABLE@@
        {0xca558b2cddf7ce98ULL, 649},  // test 1
        {0x123189a48e750fcaULL, 913},  // test 2
        {0x3761fe8e58c5da58ULL, 1074},  // test 3
        {0xf3f48450446aaba8ULL, 1255},  // test 4
        {0x6b1d51352d9938f7ULL, 1228},  // test 5
        {0x1f406ab6f19cf04bULL, 1105},  // test 6
        {0x7f76173919bdd622ULL, 805},  // test 7
        {0x42a4d981a8d08247ULL, 1024},  // test 8
        {0x4f85785e669622c5ULL, 1104},  // test 9
        {0xf11f37c90583cd37ULL, 982},  // test 10
        {0x3d199dfd9ca9c085ULL, -1},  // test 11
        {0x66b0d8912b0d0861ULL, -1},  // test 12
        {0x0d573b212db6126cULL, -1},  // test 13
        {0x6c5fd5a882b0db7cULL, -1},  // test 14
        {0x7cfd1a4d8cc377ddULL, -1},  // test 15
        {0x590dec40c31456f2ULL, 147},  // test 16
        {0xe708e298e5401805ULL, 503},  // test 17
        {0x13750f3c0eed49b7ULL, 18},  // test 18
        {0x1000a71932e12412ULL, 43},  // test 19
        {0xe42aecd6797621c1ULL, 2944},  // test 20
    };
    for (auto& e : T)
        if (e.fp == fp) {
            mstd = e.m;
            return true;
        }
    return false;
}

static std::string lower(std::string s) {
    for (char& c : s) c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
    return s;
}

static void run(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check <input> <output> [reference]");
    std::vector<long long> in;
    if (!read_input_ints(argv[1], in) || in.empty()) finish(0, "cannot read input");
    const long long N = in[0];
    if (N < 2 || static_cast<long long>(in.size()) < 1 + 2 * N) finish(0, "bad input");
    std::vector<long long> A(in.begin() + 1, in.begin() + 1 + N), B(in.begin() + 1 + N, in.begin() + 1 + 2 * N);

    bool feasible;
    if (N == 2) {
        feasible = (A == B) || (A[1] - 1 == B[0] && A[0] + 1 == B[1]);
    } else {
        long long sa = 0, sb = 0;
        for (long long i = 0; i < N; ++i) {
            sa += A[static_cast<size_t>(i)];
            sb += B[static_cast<size_t>(i)];
        }
        feasible = sa == sb;
    }

    // Reference: ref file (if its fingerprint matches), else embedded table, else fallback.
    const uint64_t fp = input_fingerprint(argv[1]);
    long long mstd = 0;
    bool have = false;
    std::string src;
    if (argc >= 4 && ref_lookup(argv[3], "fingerprint") == hex64(fp)) {
        const std::string v = ref_lookup(argv[3], "mstd");
        long long t;
        if (v == "impossible") {
            mstd = -1;
            have = true;
        } else if (parse_int(v, t) && t >= 0) {
            mstd = t;
            have = true;
        }
        if (have) src = "ref file";
    }
    if (!have && table_mstd(fp, mstd)) {
        have = true;
        src = "embedded table";
    }
    if (!have) {
        // Never used on the official tests: no stored reference for this input.
        if (!feasible) {
            mstd = -1;
        } else {
            // crude scale: 4 operations per unit of value moved across each boundary
            long long flow = 0, pre = 0;
            for (long long i = 0; i < N; ++i) {
                pre += A[static_cast<size_t>(i)] - B[static_cast<size_t>(i)];
                flow += pre < 0 ? -pre : pre;
            }
            mstd = std::max(1LL, 4 * flow);
        }
        src = "fallback";
        std::printf("warning: no stored reference for this input; using %s\n",
                    mstd < 0 ? "computed infeasibility" : "a crude computed m_std");
    }
    const bool possible = mstd >= 0;
    if (possible != feasible) std::printf("warning: stored reference disagrees with the computed feasibility\n");

    Output out(argv[2]);
    if (!out.ok()) reject("cannot open output");
    const std::string word = lower(out.next_word("Yes/No"));
    if (word == "no") {
        out.expect_end();
        if (possible) finish(0, "WRONG: answered No but the instance is solvable (" + src + ")");
        finish(100, "OK: correct No (" + src + ")");
    }
    if (word != "yes") reject("first token must be Yes or No");
    if (!possible) finish(0, "WRONG: answered Yes on an impossible instance (" + src + ")");

    const long long m = out.next_int_in("M", 0, INT64_MAX);
    if (mstd == 0 && m > 0) finish(0, "m_std = 0 and M > 0: 0 points");
    if (mstd > 0 && static_cast<__int128>(m) >= static_cast<__int128>(2) * mstd) finish(0, "M >= 2*m_std: 0 points regardless of validity");

    std::vector<long long> cur = A;
    for (long long k = 0; k < m; ++k) {
        const long long i = out.next_int_in("i", 1, N);
        const long long j = out.next_int_in("j", 1, N);
        if (!(i < j)) reject("operation " + std::to_string(k + 1) + " needs i < j");
        const long long ai = cur[static_cast<size_t>(i - 1)], aj = cur[static_cast<size_t>(j - 1)];
        cur[static_cast<size_t>(i - 1)] = aj - 1;
        cur[static_cast<size_t>(j - 1)] = ai + 1;
    }
    out.expect_end();
    if (cur != B) reject("after the operations A != B");

    double P;
    if (m == 0) {
        P = 100.0;
    } else {
        const double md = static_cast<double>(m), sd = static_cast<double>(mstd);
        const double low = 60.0 * std::max(0.0, (2.0 * sd - md) / sd);
        P = combine(low, sd / md);
    }
    char msg[160];
    std::snprintf(msg, sizeof msg, "OK m=%lld m_std=%lld (%s)", m, mstd, src.c_str());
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
