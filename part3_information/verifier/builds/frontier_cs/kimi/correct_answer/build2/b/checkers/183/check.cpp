#include "../common.hpp"
#include <utility>
#include <vector>

int main(int argc, char **argv) {
    try {
        if (argc != 4) return points(0);
        Tokens input(argv[1]), output(argv[2]);
        long long n, m;
        if (!input.open() || !output.open() || !input.integer(n) || !input.integer(m) || n < 0 || m < 0) return points(0);
        std::vector<std::pair<int, int>> edges;
        edges.reserve(m);
        for (long long i = 0; i < m; ++i) {
            long long u, v;
            if (!input.integer(u) || !input.integer(v) || u < 1 || u > n || v < 1 || v > n) return points(0);
            edges.push_back({static_cast<int>(u - 1), static_cast<int>(v - 1)});
        }
        std::vector<unsigned char> selected(n);
        long long count = 0;
        for (long long i = 0; i < n; ++i) {
            long long bit;
            if (!output.integer(bit) || (bit != 0 && bit != 1)) return points(0);
            selected[i] = static_cast<unsigned char>(bit);
            count += bit;
        }
        if (!output.finished()) return points(0);
        for (auto [u, v] : edges) if (selected[u] && selected[v]) return points(0);

        std::ifstream reference(argv[3]);
        long long target;
        if (!(reference >> target) || target <= 0) return points(0);
        double lower = 60.0 * count / target;
        return points(maximize_score(count, target, lower));
    } catch (...) {
        return points(0);
    }
}
