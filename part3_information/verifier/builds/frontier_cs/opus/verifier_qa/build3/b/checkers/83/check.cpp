// Checker for problem 83: completely multiplicative f with |f(i)|=1, minimize the max |prefix sum|.
#include <exception>

#include "common.h"

using namespace chk;

static void run(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check <input> <output> [reference]");
    std::vector<long long> in;
    if (!read_input_ints(argv[1], in) || in.empty()) finish(0, "cannot read input");
    const long long n = in[0];
    if (n < 1 || n > 50000000) finish(0, "input out of range");
    // Comparison function (owner-supplied): completely multiplicative, f(3)=-1, f(p)=+1 for
    // p = 1 (mod 3), f(p)=-1 for p = 2 (mod 3); its max |prefix sum| up to 10^6 is 7.
    const double R = 7.0;

    Output out(argv[2]);
    if (!out.ok()) reject("cannot open output");
    std::vector<signed char> f(static_cast<size_t>(n + 1), 0);
    for (long long i = 1; i <= n; ++i) {
        long long v = out.next_int("f(i)");
        if (v != 1 && v != -1) reject("f(" + std::to_string(i) + ") is not +1 or -1");
        f[static_cast<size_t>(i)] = static_cast<signed char>(v);
    }
    out.expect_end();

    // Complete multiplicativity <=> f(1)=1 and f(i)=f(p)*f(i/p) for every composite i, p = spf(i).
    if (f[1] != 1) reject("f(1) must be 1 for a completely multiplicative function");
    std::vector<int> spf(static_cast<size_t>(n + 1), 0);
    std::vector<int> primes;
    for (long long i = 2; i <= n; ++i) {
        if (spf[static_cast<size_t>(i)] == 0) {
            spf[static_cast<size_t>(i)] = static_cast<int>(i);
            primes.push_back(static_cast<int>(i));
        }
        for (int p : primes) {
            long long ip = i * p;
            if (p > spf[static_cast<size_t>(i)] || ip > n) break;
            spf[static_cast<size_t>(ip)] = p;
        }
    }
    for (long long i = 4; i <= n; ++i) {
        const int p = spf[static_cast<size_t>(i)];
        if (p == i) continue;
        if (f[static_cast<size_t>(i)] != f[static_cast<size_t>(p)] * f[static_cast<size_t>(i / p)])
            reject("f is not completely multiplicative at i=" + std::to_string(i) + " = " + std::to_string(p) + "*" +
                   std::to_string(i / p));
    }

    long long s = 0, M = 0;
    for (long long i = 1; i <= n; ++i) {
        s += f[static_cast<size_t>(i)];
        if (s > M) M = s;
        if (-s > M) M = -s;
    }
    double P;
    if (M == 0) {
        P = 100.0;  // unreachable: f(1)=1 forces M>=1
    } else {
        const double x = static_cast<double>(M);
        P = combine(60.0 * R / x, R / x);
    }
    char msg[128];
    std::snprintf(msg, sizeof msg, "OK n=%lld M=%lld R=7", n, M);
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
