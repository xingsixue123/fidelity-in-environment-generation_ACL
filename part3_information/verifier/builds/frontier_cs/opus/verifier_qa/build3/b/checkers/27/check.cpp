// Checker for problem 27: rectangle-free point set in an n x m grid (maximize k).
#include <algorithm>
#include <exception>

#include "common.h"

using namespace chk;

static long long isqrt_ll(long long v) {
    long long r = static_cast<long long>(std::sqrt(static_cast<double>(v)));
    while (r > 0 && r * r > v) --r;
    while ((r + 1) * (r + 1) <= v) ++r;
    return r;
}

static void run(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check <input> <output> [reference]");
    std::vector<long long> in;
    if (!read_input_ints(argv[1], in) || in.size() < 2) finish(0, "cannot read input");
    const long long n = in[0], m = in[1];
    if (n < 1 || m < 1 || n * m > 100000) finish(0, "input out of range");

    // U = floor(min(n*sqrt(m)+m, m*sqrt(n)+n, n*m)), computed exactly with integer square roots.
    const long long U = std::min({isqrt_ll(n * n * m) + m, isqrt_ll(m * m * n) + n, n * m});

    Output out(argv[2]);
    if (!out.ok()) reject("cannot open output");
    const long long k = out.next_int_in("k", 0, n * m);

    // Orient so that "columns" is the smaller side; pairs of columns per row are then <= C(c,2).
    const bool transpose = m > n;
    const long long rows = transpose ? m : n;
    const long long cols = transpose ? n : m;
    std::vector<std::vector<int>> byRow(static_cast<size_t>(rows));
    std::vector<char> used(static_cast<size_t>(n * m), 0);
    for (long long i = 0; i < k; ++i) {
        long long r = out.next_int_in("row", 1, n);
        long long c = out.next_int_in("column", 1, m);
        size_t id = static_cast<size_t>((r - 1) * m + (c - 1));
        if (used[id]) reject("duplicate point (" + std::to_string(r) + ", " + std::to_string(c) + ")");
        used[id] = 1;
        if (transpose)
            byRow[static_cast<size_t>(c - 1)].push_back(static_cast<int>(r - 1));
        else
            byRow[static_cast<size_t>(r - 1)].push_back(static_cast<int>(c - 1));
    }
    out.expect_end();

    // Rectangle check: a pair of columns may appear together in at most one row. By the
    // pigeonhole principle, the loop performs at most C(cols,2)+1 pair checks before failing.
    std::vector<char> seen(static_cast<size_t>(cols * cols), 0);
    for (auto& row : byRow) {
        std::sort(row.begin(), row.end());
        for (size_t a = 0; a < row.size(); ++a)
            for (size_t b = a + 1; b < row.size(); ++b) {
                size_t key = static_cast<size_t>(row[a]) * static_cast<size_t>(cols) + static_cast<size_t>(row[b]);
                if (seen[key]) reject("four points form an axis-parallel rectangle");
                seen[key] = 1;
            }
    }

    const double x = static_cast<double>(k);
    const double Ud = static_cast<double>(U);
    const double a = 0.9 * Ud;
    double low = 100.0 * std::min(1.0, std::max(0.0, x / (1.5 * Ud)));
    double P = combine(low, x / a);
    char msg[256];
    std::snprintf(msg, sizeof msg, "OK k=%lld U=%lld a=%.1f", k, U, a);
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
