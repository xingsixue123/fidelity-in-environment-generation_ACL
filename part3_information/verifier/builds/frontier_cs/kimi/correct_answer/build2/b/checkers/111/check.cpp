#include "../common.hpp"
#include <cstdint>
#include <unordered_set>
#include <vector>

int main(int argc, char **argv) {
    try {
        if (argc != 4) return points(0);
        Tokens input(argv[1]), output(argv[2]);
        long long n, m;
        if (!input.open() || !output.open() || !input.integer(n) || n < 1 || n > 10000000 || !output.integer(m) || m < 0 || m > n) return points(0);
        long long required = static_cast<long long>(std::sqrt(static_cast<double>(n / 2)));
        while ((required + 1) * (required + 1) <= n / 2) ++required;
        while (required * required > n / 2) --required;
        if (m < required) return points(0);

        int bits = 0;
        while ((1LL << bits) <= n && bits < 62) ++bits;
        unsigned long long xor_values = bits == 64 ? ~0ULL : ((1ULL << bits) - 1);
        unsigned __int128 pair_count = static_cast<unsigned __int128>(m) * (m - 1) / 2;
        if (pair_count > xor_values || pair_count > 25000000) return points(0);

        std::vector<int> elements(m);
        std::unordered_set<int> distinct;
        distinct.reserve(static_cast<size_t>(m) * 2 + 1);
        for (long long i = 0; i < m; ++i) {
            long long value;
            if (!output.integer(value) || value < 1 || value > n) return points(0);
            if (!distinct.insert(static_cast<int>(value)).second) return points(0);
            elements[i] = static_cast<int>(value);
        }
        if (!output.finished()) return points(0);
        std::unordered_set<uint32_t> seen;
        seen.reserve(static_cast<size_t>(pair_count) * 2 + 1);
        for (long long i = 0; i < m; ++i) {
            for (long long j = i + 1; j < m; ++j) {
                if (!seen.insert(static_cast<uint32_t>(elements[i] ^ elements[j])).second) return points(0);
            }
        }
        std::ifstream reference(argv[3]);
        long long target;
        if (!(reference >> target) || target <= 0) return points(0);
        return points(maximize_score(m, target, 60.0 * m / target));
    } catch (...) {
        return points(0);
    }
}
