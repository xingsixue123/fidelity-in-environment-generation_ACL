// Checker for problem 183: maximum independent set (maximize |S|).
#include <algorithm>
#include <exception>

#include "common.h"

using namespace chk;

// Stored reference independent-set sizes (owner-supplied), keyed by the input fingerprint
// (FNV-1a over the input tokens); tests 1..10 in numeric order.
static long long table_R(uint64_t fp) {
    static const struct {
        uint64_t fp;
        long long R;
    } T[] = {
        // @@TABLE@@
        {0xe2872ef3869e717fULL, 4200},  // test 1
        {0x2b42fc15f3a2af01ULL, 4200},  // test 2
        {0xc8ca268d710b1e96ULL, 4154},  // test 3
        {0x24c300780feb078fULL, 4154},  // test 4
        {0x80182ea66a4ce41cULL, 3000},  // test 5
        {0x8e5a74c9c4f78436ULL, 1830},  // test 6
        {0x43288c2f7efd11fcULL, 1599},  // test 7
        {0x3a750b1ff1ec2b3fULL, 3475},  // test 8
        {0x37e573d7c61e2af7ULL, 3512},  // test 9
        {0xbcd6d577d5c1943bULL, 3512},  // test 10
    };
    for (auto& e : T)
        if (e.fp == fp) return e.R;
    return 0;
}

// Fallback reference (only if neither the ref file nor the table knows this input):
// minimum-degree greedy independent set.
static long long greedy_mis(int N, const std::vector<std::pair<int, int>>& E) {
    std::vector<std::vector<int>> adj(static_cast<size_t>(N + 1));
    for (auto& e : E) {
        adj[static_cast<size_t>(e.first)].push_back(e.second);
        adj[static_cast<size_t>(e.second)].push_back(e.first);
    }
    for (auto& v : adj) {
        std::sort(v.begin(), v.end());
        v.erase(std::unique(v.begin(), v.end()), v.end());
    }
    std::vector<int> order(static_cast<size_t>(N));
    for (int i = 0; i < N; ++i) order[static_cast<size_t>(i)] = i + 1;
    std::sort(order.begin(), order.end(),
              [&](int a, int b) { return adj[static_cast<size_t>(a)].size() < adj[static_cast<size_t>(b)].size(); });
    std::vector<char> blocked(static_cast<size_t>(N + 1), 0);
    long long cnt = 0;
    for (int v : order) {
        if (blocked[static_cast<size_t>(v)]) continue;
        ++cnt;
        blocked[static_cast<size_t>(v)] = 1;
        for (int u : adj[static_cast<size_t>(v)]) blocked[static_cast<size_t>(u)] = 1;
    }
    return cnt;
}

static void run(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check <input> <output> [reference]");
    std::vector<long long> in;
    if (!read_input_ints(argv[1], in) || in.size() < 2) finish(0, "cannot read input");
    const long long N = in[0], M = in[1];
    if (N < 1 || N > 10000000 || M < 0 || static_cast<long long>(in.size()) < 2 + 2 * M) finish(0, "bad input");
    std::vector<std::pair<int, int>> E(static_cast<size_t>(M));
    for (long long i = 0; i < M; ++i) {
        const long long u = in[static_cast<size_t>(2 + 2 * i)], v = in[static_cast<size_t>(3 + 2 * i)];
        if (u < 1 || u > N || v < 1 || v > N) finish(0, "bad input edge");
        E[static_cast<size_t>(i)] = {static_cast<int>(u), static_cast<int>(v)};
    }
    std::vector<long long>().swap(in);

    const uint64_t fp = input_fingerprint(argv[1]);
    long long R = 0;
    std::string src;
    if (argc >= 4) {
        long long rr = 0;
        if (ref_lookup(argv[3], "fingerprint") == hex64(fp) && parse_int(ref_lookup(argv[3], "R"), rr) && rr > 0) {
            R = rr;
            src = "ref file";
        }
    }
    if (R <= 0) {
        R = table_R(fp);
        src = "embedded table";
    }
    if (R <= 0) {
        R = std::max(1LL, greedy_mis(static_cast<int>(N), E));
        src = "fallback greedy";
    }

    Output out(argv[2]);
    if (!out.ok()) reject("cannot open output");
    std::vector<char> x(static_cast<size_t>(N + 1), 0);
    long long K = 0;
    for (long long i = 1; i <= N; ++i) {
        const long long v = out.next_int_in("x_i", 0, 1);
        x[static_cast<size_t>(i)] = static_cast<char>(v);
        K += v;
    }
    out.expect_end();

    for (auto& e : E)
        if (x[static_cast<size_t>(e.first)] && x[static_cast<size_t>(e.second)])
            reject("vertices " + std::to_string(e.first) + " and " + std::to_string(e.second) +
                   " are adjacent and both selected");

    const double Kd = static_cast<double>(K), Rd = static_cast<double>(R);
    const double P = combine(60.0 * Kd / Rd, Kd / Rd);
    char msg[160];
    std::snprintf(msg, sizeof msg, "OK K=%lld R=%lld (%s)", K, R, src.c_str());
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
