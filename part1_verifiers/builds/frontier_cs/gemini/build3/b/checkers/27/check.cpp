#include "reader.hpp"
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <vector>

int main(int argc, char** argv) {
    if (argc < 4) fail_zero("Usage: check <in> <out> <ref>");

    BoundedReader in(argv[1], 512ULL << 20);
    if (!in.isOpen()) fail_zero("Cannot open input file");
    int64_t n = 0, m = 0;
    if (!in.readInt64(n) || !in.readInt64(m) || n <= 0 || m <= 0 || n * m > 10000000LL) {
        fail_zero("Invalid input file");
    }

    BoundedReader out(argv[2], 128ULL << 20);
    if (!out.isOpen()) fail_zero("Cannot open output file");

    int64_t k = 0;
    if (!out.readInt64(k)) fail_zero("Missing k");
    if (k < 0 || k > n * m) fail_zero("k out of range");

    bool swapped = (n > m);
    int64_t R = swapped ? m : n; // R <= C, so R <= sqrt(n*m) <= 316 for n*m <= 1e5
    int64_t C = swapped ? n : m;

    std::vector<std::vector<int>> cols(static_cast<size_t>(C));
    for (int64_t i = 0; i < k; i++) {
        int64_t r = 0, c = 0;
        if (!out.readInt64(r) || !out.readInt64(c)) fail_zero("Missing point coordinates");
        if (r < 1 || r > n || c < 1 || c > m) fail_zero("Point coordinates out of range");
        int rr = static_cast<int>((swapped ? c : r) - 1);
        int cc = static_cast<int>((swapped ? r : c) - 1);
        cols[static_cast<size_t>(cc)].push_back(rr);
    }
    if (!out.expectEOF()) fail_zero("Extra trailing output");

    // Check distinctness within each column and rectangle-freeness across columns.
    // Every inner-loop iteration either sets a new (r1, r2) pair or immediately rejects!
    std::vector<int> last_col(static_cast<size_t>(R), -1);
    std::vector<uint8_t> pair_seen(static_cast<size_t>(R * R), 0);

    for (int64_t c = 0; c < C; c++) {
        auto& v = cols[static_cast<size_t>(c)];
        for (int r : v) {
            if (last_col[static_cast<size_t>(r)] == static_cast<int>(c)) {
                fail_zero("Duplicate point");
            }
            last_col[static_cast<size_t>(r)] = static_cast<int>(c);
        }
        size_t sz = v.size();
        for (size_t i = 0; i < sz; i++) {
            int r1 = v[i];
            for (size_t j = i + 1; j < sz; j++) {
                int r2 = v[j];
                int lo = (r1 < r2) ? r1 : r2;
                int hi = (r1 < r2) ? r2 : r1;
                size_t idx = static_cast<size_t>(lo) * static_cast<size_t>(R) + static_cast<size_t>(hi);
                if (pair_seen[idx]) fail_zero("Axis-parallel rectangle found");
                pair_seen[idx] = 1;
            }
        }
    }

    double dn = static_cast<double>(n);
    double dm = static_cast<double>(m);
    double U = std::floor(std::min({dn * std::sqrt(dm) + dm, dm * std::sqrt(dn) + dn, dn * dm}));
    double a = 0.9 * U;
    double x = static_cast<double>(k);
    double L = 100.0 * std::min(1.0, std::max(0.0, x / (1.5 * U)));
    double pts = 0.0;
    if (L <= 60.0) {
        pts = L;
    } else {
        double r = x / a;
        pts = std::min(100.0, 60.0 + std::log(r));
    }
    emit_points(pts);
}
