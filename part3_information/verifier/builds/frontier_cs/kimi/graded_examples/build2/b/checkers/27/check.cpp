#include "../common.hpp"
int main(int argc, char **argv) {
    if (argc != 4) return reject();
    try {
        TokenReader input(argv[1]), output(argv[2]);
        long long n, m, k;
        if (!input.integer(n) || !input.integer(m) || !input.done()) return reject();
        if (!output.integer(k) || k < 0 || k > n * m) return reject();
        std::vector<char> cells(static_cast<size_t>(n * m), 0);
        std::vector<std::vector<int>> rows(n), columns(m);
        for (long long index = 0; index < k; ++index) {
            long long r, c;
            if (!output.integer(r) || !output.integer(c) || r < 1 || r > n || c < 1 || c > m) return reject();
            --r; --c;
            size_t cell = static_cast<size_t>(r * m + c);
            if (cells[cell]) return reject();
            cells[cell] = 1;
            for (int other : rows[r]) {
                for (int other_row : columns[c]) {
                    if (cells[static_cast<size_t>(other_row * m + other)]) return reject();
                }
            }
            rows[r].push_back(static_cast<int>(c));
            columns[c].push_back(static_cast<int>(r));
        }
        if (!output.done()) return reject();
        long double continuous = std::min({static_cast<long double>(n) * std::sqrt(static_cast<long double>(m)) + m,
                                           static_cast<long double>(m) * std::sqrt(static_cast<long double>(n)) + n,
                                           static_cast<long double>(n * m)});
        double U = std::floor(continuous);
        double low = 100.0 * std::min(1.0, std::max(0.0, static_cast<double>(k) / (1.5 * U)));
        return award(low <= 60.0 ? low : upper_max(k, 0.9 * U));
    } catch (...) { return reject(); }
}
