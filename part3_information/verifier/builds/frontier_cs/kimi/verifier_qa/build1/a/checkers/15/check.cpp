#include "../common.hpp"

int main(int argc, char** argv) {
    try {
        if (argc != 4) return emit_points(0);
        std::ifstream input(argv[1]);
        int length;
        input >> length;
        std::vector<int> original(length);
        for (int& value : original) input >> value;
        if (!input) return emit_points(0);
        std::vector<char> data;
        if (!load_output(argv[2], data)) return emit_points(0);
        TokenReader reader(data);
        long long operation_count;
        if (!reader.integer(operation_count) || operation_count < 0 || operation_count > 4LL * length)
            return emit_points(0);
        std::vector<int> current = original;
        for (long long operation = 0; operation < operation_count; ++operation) {
            long long prefix, suffix;
            if (!reader.integer(prefix) || !reader.integer(suffix) || prefix <= 0 || suffix <= 0 ||
                prefix + suffix >= length) return emit_points(0);
            std::vector<int> next;
            next.reserve(length);
            next.insert(next.end(), current.end() - suffix, current.end());
            next.insert(next.end(), current.begin() + prefix, current.end() - suffix);
            next.insert(next.end(), current.begin(), current.begin() + prefix);
            current.swap(next);
        }
        if (!reader.finished()) return emit_points(0);
        std::vector<int> target = original;
        if (length >= 4) {
            std::sort(target.begin(), target.end());
        } else {
            target = original;
            std::swap(target.front(), target.back());
            if (original < target) target = original;
        }
        if (current != target) return emit_points(0);
        const double low = 60.0 * std::max(0.0, (4.0 * length - operation_count) / (2.0 * length - 1));
        return emit_points(minimizing_score(operation_count, 2.0 * length + 1, low));
    } catch (...) {
        return emit_points(0);
    }
}
