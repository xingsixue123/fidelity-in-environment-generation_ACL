#include "../common.hpp"
#include <vector>

int main(int argc, char **argv) {
    if (argc < 3) return points(0);
    FILE *input_file = std::fopen(argv[1], "rb");
    long long n;
    if (!input_file || std::fscanf(input_file, "%lld", &n) != 1 || n < 1 || n > 1000) return points(0);
    std::vector<int> permutation(n);
    for (int &value : permutation) if (std::fscanf(input_file, "%d", &value) != 1) { std::fclose(input_file); return points(0); }
    std::fclose(input_file);
    TokenReader output(argv[2]);
    long long length, operations;
    if (!output.integer(length) || !output.integer(operations) || length < 1 || length > n || operations < 0 || operations > 230 * n) return points(0);
    for (long long operation = 0; operation < operations; ++operation) {
        long long left, right, direction;
        if (!output.integer(left) || !output.integer(right) || !output.integer(direction) || left < 1 || right > n || right - left + 1 != length || (direction != 0 && direction != 1)) return points(0);
        int begin = left - 1, end = right - 1;
        if (direction == 0) {
            int first = permutation[begin];
            for (int i = begin; i < end; ++i) permutation[i] = permutation[i + 1];
            permutation[end] = first;
        } else {
            int last = permutation[end];
            for (int i = end; i > begin; --i) permutation[i] = permutation[i - 1];
            permutation[begin] = last;
        }
    }
    if (!output.finished()) return points(0);
    for (int i = 0; i < n; ++i) if (permutation[i] != i + 1) return points(0);
    double low = 60.0 * std::max(0.0, static_cast<double>(230 * n - operations) / (207 * n));
    return points(minimizing_score(operations, 23 * n, low));
}
