#include "../common.hpp"
#include <vector>

struct SetNode {
    int minimum, maximum, count;
    unsigned long long first_hash, second_hash;
};
static unsigned long long mix(unsigned long long value) {
    value += 0x9e3779b97f4a7c15ULL;
    value = (value ^ (value >> 30)) * 0xbf58476d1ce4e5b9ULL;
    value = (value ^ (value >> 27)) * 0x94d049bb133111ebULL;
    return value ^ (value >> 31);
}
int main(int argc, char **argv) {
    if (argc < 3) return points(0);
    FILE *input_file = std::fopen(argv[1], "rb");
    long long n, q;
    if (!input_file || std::fscanf(input_file, "%lld %lld", &n, &q) != 2 || n < 1 || n > 4096 || q < 1 || q > 65536) return points(0);
    std::vector<int> permutation(n);
    std::vector<unsigned long long> prefix_first(n + 1), prefix_second(n + 1);
    for (int i = 0; i < n; ++i) {
        if (std::fscanf(input_file, "%d", &permutation[i]) != 1) { std::fclose(input_file); return points(0); }
        prefix_first[i + 1] = prefix_first[i] + mix(permutation[i] * 2ULL + 0x123456789ULL);
        prefix_second[i + 1] = prefix_second[i] + mix(permutation[i] * 2ULL + 0xfedcba987ULL);
    }
    std::vector<int> left(q), right(q);
    for (int i = 0; i < q; ++i) if (std::fscanf(input_file, "%d %d", &left[i], &right[i]) != 2) { std::fclose(input_file); return points(0); }
    std::fclose(input_file);
    TokenReader output(argv[2]);
    long long final_count;
    if (!output.integer(final_count) || final_count < n || final_count > 2200000) return points(0);
    std::vector<SetNode> nodes;
    nodes.reserve(final_count);
    for (int i = 0; i < n; ++i) nodes.push_back({permutation[i], permutation[i], 1, mix(permutation[i] * 2ULL + 0x123456789ULL), mix(permutation[i] * 2ULL + 0xfedcba987ULL)});
    for (long long current = n + 1; current <= final_count; ++current) {
        long long u, v;
        if (!output.integer(u) || !output.integer(v) || u < 1 || v < 1 || u >= current || v >= current) return points(0);
        const SetNode &a = nodes[u - 1], &b = nodes[v - 1];
        if (a.maximum >= b.minimum) return points(0);
        nodes.push_back({a.minimum, b.maximum, a.count + b.count, a.first_hash + b.first_hash, a.second_hash + b.second_hash});
    }
    for (int i = 0; i < q; ++i) {
        long long id;
        if (!output.integer(id) || id < 1 || id > final_count) return points(0);
        const SetNode &node = nodes[id - 1];
        int count = right[i] - left[i] + 1;
        unsigned long long first_hash = prefix_first[right[i]] - prefix_first[left[i] - 1];
        unsigned long long second_hash = prefix_second[right[i]] - prefix_second[left[i] - 1];
        if (node.count != count || node.first_hash != first_hash || node.second_hash != second_hash) return points(0);
    }
    if (!output.finished()) return points(0);
    double low = 100.0 * (1.0 - static_cast<double>(final_count) / 2200000.0);
    return points(minimizing_score(final_count, 880000, low));
}
