#include "../common.hpp"
#include <vector>

int main(int argc, char **argv) {
    if (argc < 3) return points(0);
    FILE *input_file = std::fopen(argv[1], "rb");
    long long n;
    if (!input_file || std::fscanf(input_file, "%lld", &n) != 1 || n < 3 || n > 1000) return points(0);
    std::vector<int> permutation(n);
    for (int &value : permutation) if (std::fscanf(input_file, "%d", &value) != 1) { std::fclose(input_file); return points(0); }
    std::vector<int> original = permutation;
    std::fclose(input_file);
    TokenReader output(argv[2]);
    long long operations;
    if (!output.integer(operations) || operations < 0 || operations > 4 * n) return points(0);
    for (long long operation = 0; operation < operations; ++operation) {
        long long x, y;
        if (!output.integer(x) || !output.integer(y) || x <= 0 || y <= 0 || x + y >= n) return points(0);
        std::vector<int> next;
        next.reserve(n);
        next.insert(next.end(), permutation.end() - y, permutation.end());
        next.insert(next.end(), permutation.begin() + x, permutation.end() - y);
        next.insert(next.end(), permutation.begin(), permutation.begin() + x);
        permutation.swap(next);
    }
    if (!output.finished()) return points(0);
    std::vector<int> target(n);
    for (int i = 0; i < n; ++i) target[i] = i + 1;
    if (n == 3) {
        target = original;
        std::vector<int> swapped = {original[2], original[1], original[0]};
        if (swapped < target) target = swapped;
    }
    if (permutation != target) return points(0);
    double low = 60.0 * std::max(0.0, static_cast<double>(4 * n - operations) / (2 * n - 1));
    return points(minimizing_score(operations, 2 * n + 1, low));
}
