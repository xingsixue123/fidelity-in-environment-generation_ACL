#include "../common.hpp"

int main(int argc, char** argv) {
    try {
        if (argc != 4) return emit_points(0);
        std::ifstream input(argv[1]);
        int length;
        input >> length;
        std::vector<int> sequence(length);
        for (int& value : sequence) input >> value;
        if (!input) return emit_points(0);
        std::vector<char> data;
        if (!load_output(argv[2], data)) return emit_points(0);
        TokenReader reader(data);
        long long segment, operations;
        if (!reader.integer(segment) || !reader.integer(operations) || segment < 1 || segment > length ||
            operations < 0 || operations > 230LL * length) return emit_points(0);
        for (long long operation = 0; operation < operations; ++operation) {
            long long left, right, direction;
            if (!reader.integer(left) || !reader.integer(right) || !reader.integer(direction) ||
                left < 1 || right > length || right - left + 1 != segment ||
                (direction != 0 && direction != 1)) return emit_points(0);
            --left; --right;
            if (direction == 0) std::rotate(sequence.begin() + left, sequence.begin() + left + 1, sequence.begin() + right + 1);
            else std::rotate(sequence.begin() + left, sequence.begin() + right, sequence.begin() + right + 1);
        }
        if (!reader.finished()) return emit_points(0);
        for (int index = 0; index < length; ++index) if (sequence[index] != index + 1) return emit_points(0);
        const double low = 60.0 * std::max(0.0, (230.0 * length - operations) / (207.0 * length));
        return emit_points(minimizing_score(operations, 23.0 * length, low));
    } catch (...) {
        return emit_points(0);
    }
}
