#include "../common.hpp"
#include <cstdint>

static std::uint64_t mix(std::uint64_t value) {
    value += 0x9e3779b97f4a7c15ULL;
    value = (value ^ (value >> 30)) * 0xbf58476d1ce4e5b9ULL;
    value = (value ^ (value >> 27)) * 0x94d049bb133111ebULL;
    return value ^ (value >> 31);
}

int main(int argc, char** argv) {
    try {
        if (argc != 4) return emit_points(0);
        std::ifstream input(argv[1]);
        int length, requirements;
        if (!(input >> length >> requirements) || length < 1 || length > 4096 || requirements < 1) return emit_points(0);
        std::vector<int> permutation(length);
        std::vector<std::uint64_t> prefix_first(length + 1), prefix_second(length + 1);
        for (int index = 0; index < length; ++index) {
            input >> permutation[index];
            prefix_first[index + 1] = prefix_first[index] + mix(static_cast<std::uint64_t>(permutation[index]) * 2 + 0x123456789ULL);
            prefix_second[index + 1] = prefix_second[index] + mix(static_cast<std::uint64_t>(permutation[index]) * 2 + 0xfedcba987ULL);
        }
        std::vector<std::pair<std::uint64_t, std::uint64_t>> needed(requirements);
        for (auto& [first, second] : needed) {
            int left, right;
            input >> left >> right;
            first = prefix_first[right] - prefix_first[left - 1];
            second = prefix_second[right] - prefix_second[left - 1];
        }
        if (!input) return emit_points(0);
        std::vector<char> data;
        if (!load_output(argv[2], data, 128 * 1024 * 1024)) return emit_points(0);
        TokenReader reader(data);
        long long count_value;
        if (!reader.integer(count_value) || count_value < length || count_value > 2200000) return emit_points(0);
        const int count = static_cast<int>(count_value);
        std::vector<std::uint16_t> minimum(count), maximum(count);
        std::vector<std::uint64_t> hash_first(count), hash_second(count);
        for (int index = 0; index < length; ++index) {
            minimum[index] = maximum[index] = static_cast<std::uint16_t>(permutation[index]);
            hash_first[index] = mix(static_cast<std::uint64_t>(permutation[index]) * 2 + 0x123456789ULL);
            hash_second[index] = mix(static_cast<std::uint64_t>(permutation[index]) * 2 + 0xfedcba987ULL);
        }
        for (int index = length; index < count; ++index) {
            long long first, second;
            if (!reader.integer(first) || !reader.integer(second) || first < 1 || second < 1 ||
                first > index || second > index) return emit_points(0);
            --first; --second;
            if (maximum[first] >= minimum[second]) return emit_points(0);
            minimum[index] = minimum[first];
            maximum[index] = maximum[second];
            hash_first[index] = hash_first[first] + hash_first[second];
            hash_second[index] = hash_second[first] + hash_second[second];
        }
        for (const auto& required : needed) {
            long long identifier;
            if (!reader.integer(identifier) || identifier < 1 || identifier > count) return emit_points(0);
            --identifier;
            if (hash_first[identifier] != required.first || hash_second[identifier] != required.second)
                return emit_points(0);
        }
        if (!reader.finished()) return emit_points(0);
        const double low = 100.0 * (1.0 - static_cast<double>(count) / 2200000.0);
        return emit_points(minimizing_score(count, 880000.0, low));
    } catch (...) {
        return emit_points(0);
    }
}
