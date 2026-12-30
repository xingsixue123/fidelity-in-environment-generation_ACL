// Checker for problem 111: subset of [1,n] with all pairwise XORs distinct (maximize its size).
#include <exception>

#include "common.h"

using namespace chk;

// Stored reference set sizes (owner-supplied), keyed by n; tests 1..10 in numeric order.
static long long table_R(long long n) {
    static const long long T[][2] = {
        {4194304, 2048}, {8388608, 2048}, {5827698, 2048}, {6358178, 2048}, {9847922, 2404},
        {6552200, 2048}, {7113992, 2048}, {4843011, 2048}, {7959139, 2048}, {9396918, 2294},
    };
    for (auto& e : T)
        if (e[0] == n) return e[1];
    return 0;
}

static void run(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check <input> <output> [reference]");
    std::vector<long long> in;
    if (!read_input_ints(argv[1], in) || in.empty()) finish(0, "cannot read input");
    const long long n = in[0];
    if (n < 1 || n > 10000000) finish(0, "input out of range");

    // Reference size R: from the ref file if it is for this n, else the embedded table.
    long long R = 0;
    std::string src;
    if (argc >= 4) {
        long long rn = 0, rr = 0;
        std::string sn = ref_lookup(argv[3], "n"), sr = ref_lookup(argv[3], "R");
        if (parse_int(sn, rn) && parse_int(sr, rr) && rn == n && rr > 0) {
            R = rr;
            src = "ref file";
        }
    }
    if (R <= 0) {
        R = table_R(n);
        src = "embedded table";
    }
    if (R <= 0) {
        long long f = 0;
        while ((f + 1) * (f + 1) * 2 <= n) ++f;  // floor(sqrt(n/2))
        R = f > 0 ? f : 1;
        src = "fallback floor(sqrt(n/2))";
    }

    Output out(argv[2]);
    if (!out.ok()) reject("cannot open output");
    const long long m = out.next_int_in("m", 0, n);

    // XOR values of numbers in [1,n] lie in [1, W-1], W = smallest power of two > n.
    long long W = 1;
    while (W <= n) W <<= 1;
    if (m >= 2 && (m * (m - 1) / 2) > W - 1) reject("too many elements: pairwise XORs cannot all be distinct");

    std::vector<uint64_t> present(static_cast<size_t>((n >> 6) + 1), 0);
    std::vector<int> a(static_cast<size_t>(m));
    for (long long i = 0; i < m; ++i) {
        const long long v = out.next_int_in("element", 1, n);
        uint64_t& w = present[static_cast<size_t>(v >> 6)];
        const uint64_t bit = 1ULL << (v & 63);
        if (w & bit) reject("duplicate element " + std::to_string(v));
        w |= bit;
        a[static_cast<size_t>(i)] = static_cast<int>(v);
    }
    out.expect_end();

    std::vector<uint64_t> seen(static_cast<size_t>((W >> 6) + 1), 0);
    for (long long i = 0; i < m; ++i)
        for (long long j = i + 1; j < m; ++j) {
            const unsigned x = static_cast<unsigned>(a[static_cast<size_t>(i)] ^ a[static_cast<size_t>(j)]);
            uint64_t& w = seen[x >> 6];
            const uint64_t bit = 1ULL << (x & 63);
            if (w & bit) reject("two pairs have the same XOR value " + std::to_string(x));
            w |= bit;
        }

    const double X = static_cast<double>(m), Rd = static_cast<double>(R);
    const double P = combine(60.0 * X / Rd, X / Rd);
    char msg[160];
    std::snprintf(msg, sizeof msg, "OK n=%lld X=%lld R=%lld (%s)", n, m, R, src.c_str());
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
