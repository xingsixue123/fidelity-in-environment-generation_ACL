#include "../common.hpp"
int main(int argc, char **argv) {
    if (argc != 4) return reject();
    try {
        TokenReader input(argv[1]), output(argv[2]), reference(argv[3]);
        long long n, m, stored_reference;
        if (!input.integer(n) || !input.done() || !reference.integer(stored_reference) || stored_reference <= 0) return reject();
        if (!output.integer(m) || m < 0 || m > n) return reject();
        long long required = static_cast<long long>(std::sqrt(static_cast<long double>(n) / 2.0L));
        while ((required + 1) * (required + 1) * 2 <= n) ++required;
        while (required * required * 2 > n) --required;
        if (m < required) return reject();
        std::vector<int> values;
        values.reserve(m);
        std::unordered_set<int> elements;
        elements.reserve(m * 2 + 1);
        std::unordered_set<int> xors;
        xors.reserve(static_cast<size_t>(m * (m - 1) / 2) * 1.3 + 1);
        for (long long i = 0; i < m; ++i) {
            long long value;
            if (!output.integer(value) || value < 1 || value > n || !elements.insert(value).second) return reject();
            for (int previous : values) {
                int current = static_cast<int>(previous ^ value);
                if (!xors.insert(current).second) return reject();
            }
            values.push_back(static_cast<int>(value));
        }
        if (!output.done()) return reject();
        double low = 60.0 * m / stored_reference;
        return award(low <= 60.0 ? low : upper_max(m, stored_reference));
    } catch (...) { return reject(); }
}
