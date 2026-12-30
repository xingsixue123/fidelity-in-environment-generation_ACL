// Checker for problem 229: maximize the LIS after exactly ten range additions with |d| <= x.
#include <algorithm>
#include <exception>

#include "common.h"

using namespace chk;

static void run(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check <input> <output> [reference]");
    std::vector<long long> in;
    if (!read_input_ints(argv[1], in) || in.size() < 2) finish(0, "cannot read input");
    const long long n = in[0], X = in[1];
    if (n < 1 || X < 0 || static_cast<long long>(in.size()) < 2 + n) finish(0, "bad input");
    std::vector<long long> t(in.begin() + 2, in.begin() + 2 + n);
    std::vector<long long>().swap(in);

    Output out(argv[2]);
    if (!out.ok()) reject("cannot open output");
    const long long claimed = out.next_int("LIS length");
    std::vector<long long> diff(static_cast<size_t>(n + 1), 0);
    for (int k = 1; k <= 10; ++k) {
        const long long l = out.next_int_in("l", 1, n);
        const long long r = out.next_int_in("r", 1, n);
        const long long d = out.next_int_in("d", -X, X);
        if (l > r) reject("operation " + std::to_string(k) + " has l > r");
        diff[static_cast<size_t>(l - 1)] += d;
        diff[static_cast<size_t>(r)] -= d;
    }
    out.expect_end();

    // Apply the operations and compute the strict LIS in O(n log n).
    long long run_add = 0;
    std::vector<long long> tails;
    tails.reserve(static_cast<size_t>(n));
    for (long long i = 0; i < n; ++i) {
        run_add += diff[static_cast<size_t>(i)];
        const long long v = t[static_cast<size_t>(i)] + run_add;
        auto it = std::lower_bound(tails.begin(), tails.end(), v);
        if (it == tails.end())
            tails.push_back(v);
        else
            *it = v;
    }
    const long long len = static_cast<long long>(tails.size());
    if (claimed != len)
        reject("claimed LIS " + std::to_string(claimed) + " but the LIS after the operations is " + std::to_string(len));

    const double nd = static_cast<double>(n), ld = static_cast<double>(len);
    const double P = combine(100.0 * ld / nd, ld / (0.6 * nd));
    char msg[128];
    std::snprintf(msg, sizeof msg, "OK n=%lld len=%lld", n, len);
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
