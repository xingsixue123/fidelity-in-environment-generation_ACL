#include "../common.hpp"
#include <vector>

int main(int argc, char **argv) {
    if (argc < 3) return points(0);
    FILE *input_file = std::fopen(argv[1], "rb");
    if (!input_file) return points(0);
    long long scenarios, n, m;
    if (std::fscanf(input_file, "%lld %lld %lld", &scenarios, &n, &m) != 3 || scenarios != 1 || n < 1 || n > 40 || m < 0) {
        std::fclose(input_file); return points(0);
    }
    std::vector<std::vector<bool>> adjacent(n + 1, std::vector<bool>(n + 1));
    for (long long i = 0; i < m; ++i) {
        long long a, b;
        if (std::fscanf(input_file, "%lld %lld", &a, &b) != 2 || a < 1 || b > n || a >= b) { std::fclose(input_file); return points(0); }
        adjacent[a][b] = adjacent[b][a] = true;
    }
    std::fclose(input_file);
    TokenReader output(argv[2]);
    long long k;
    if (!output.integer(k) || k < 1 || k > 240) return points(0);
    for (long long i = 0; i < k; ++i) {
        long long row_length;
        if (!output.integer(row_length) || row_length != k) return points(0);
    }
    std::vector<int> grid(k * k);
    std::vector<bool> seen(n + 1);
    std::vector<std::vector<bool>> realized(n + 1, std::vector<bool>(n + 1));
    for (int &cell : grid) {
        long long value;
        if (!output.integer(value) || value < 1 || value > n) return points(0);
        cell = static_cast<int>(value); seen[value] = true;
    }
    if (!output.finished()) return points(0);
    for (int color = 1; color <= n; ++color) if (!seen[color]) return points(0);
    for (int row = 0; row < k; ++row) for (int column = 0; column < k; ++column) {
        int a = grid[row * k + column];
        if (row + 1 < k) {
            int b = grid[(row + 1) * k + column];
            if (a != b && !adjacent[a][b]) return points(0);
            realized[a][b] = realized[b][a] = true;
        }
        if (column + 1 < k) {
            int b = grid[row * k + column + 1];
            if (a != b && !adjacent[a][b]) return points(0);
            realized[a][b] = realized[b][a] = true;
        }
    }
    for (int a = 1; a <= n; ++a) for (int b = a + 1; b <= n; ++b)
        if (adjacent[a][b] && !realized[a][b]) return points(0);
    double ratio = static_cast<double>(k) / n;
    double low = 60.0 * std::max(0.0, (6.0 - ratio) / 4.5);
    return points(minimizing_score(k, 1.5 * n, low));
}
