#include "../common.hpp"
#include <vector>

int main(int argc, char **argv) {
    try {
        if (argc != 4) return points(0);
        Tokens input(argv[1]), output(argv[2]);
        long long n, x;
        if (!input.open() || !output.open() || !input.integer(n) || !input.integer(x) || n < 1 || x < 0) return points(0);
        std::vector<long long> temperature(n);
        for (long long &value : temperature) if (!input.integer(value)) return points(0);
        long long claimed;
        if (!output.integer(claimed)) return points(0);
        for (int operation = 0; operation < 10; ++operation) {
            long long left, right, delta;
            if (!output.integer(left) || !output.integer(right) || !output.integer(delta) ||
                left < 1 || right < left || right > n || delta < -x || delta > x) return points(0);
            for (long long i = left - 1; i < right; ++i) temperature[i] += delta;
        }
        if (!output.finished()) return points(0);
        std::vector<long long> tails;
        tails.reserve(n);
        for (long long value : temperature) {
            auto position = std::lower_bound(tails.begin(), tails.end(), value);
            if (position == tails.end()) tails.push_back(value);
            else *position = value;
        }
        long long length = static_cast<long long>(tails.size());
        if (claimed != length) return points(0);
        double lower = 100.0 * length / n;
        return points(maximize_score(length, 0.6 * n, lower));
    } catch (...) {
        return points(0);
    }
}
