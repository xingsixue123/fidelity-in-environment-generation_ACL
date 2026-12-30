#include "../common.hpp"
int main(int argc, char **argv) {
    if (argc != 4) return reject();
    try {
        TokenReader input(argv[1]), output(argv[2]), reference(argv[3]);
        long long n, m, stored_reference;
        if (!input.integer(n) || !input.integer(m) || n < 0 || m < 0) return reject();
        std::vector<std::pair<int,int>> edges(m);
        for (auto &edge : edges) {
            long long u, v;
            if (!input.integer(u) || !input.integer(v)) return reject();
            edge = {static_cast<int>(u - 1), static_cast<int>(v - 1)};
        }
        if (!input.done() || !reference.integer(stored_reference) || stored_reference <= 0) return reject();
        std::vector<char> selected(n);
        long long count = 0;
        for (int i = 0; i < n; ++i) {
            long long value;
            if (!output.integer(value) || (value != 0 && value != 1)) return reject();
            selected[i] = static_cast<char>(value);
            count += value;
        }
        if (!output.done()) return reject();
        for (auto [u, v] : edges) if (selected[u] && selected[v]) return reject();
        double low = 60.0 * count / stored_reference;
        return award(low <= 60.0 ? low : upper_max(count, stored_reference));
    } catch (...) { return reject(); }
}
