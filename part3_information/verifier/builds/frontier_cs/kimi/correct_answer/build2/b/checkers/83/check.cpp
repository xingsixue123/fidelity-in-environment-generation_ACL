#include "../common.hpp"
#include <vector>

int main(int argc, char **argv) {
    try {
        if (argc != 4) return points(0);
        Tokens input(argv[1]), output(argv[2]);
        long long n;
        if (!input.open() || !output.open() || !input.integer(n) || n < 1 || n > 1000000) return points(0);
        std::vector<signed char> value(n + 1);
        for (int i = 1; i <= n; ++i) {
            long long current;
            if (!output.integer(current) || (current != -1 && current != 1)) return points(0);
            value[i] = static_cast<signed char>(current);
        }
        if (!output.finished() || value[1] != 1) return points(0);

        std::vector<int> smallest(n + 1);
        for (int i = 2; i <= n; ++i) {
            if (!smallest[i]) {
                smallest[i] = i;
                if (static_cast<long long>(i) * i <= n) {
                    for (long long j = 1LL * i * i; j <= n; j += i) {
                        if (!smallest[j]) smallest[j] = i;
                    }
                }
            }
        }
        int prefix = 0, maximum = 0;
        for (int i = 1; i <= n; ++i) {
            if (i >= 2) {
                int prime = smallest[i];
                if (value[i] != value[prime] * value[i / prime]) return points(0);
            }
            prefix += value[i];
            maximum = std::max(maximum, std::abs(prefix));
        }
        std::ifstream reference(argv[3]);
        long long target;
        if (!(reference >> target) || target <= 0) return points(0);
        return points(minimize_score(maximum, target, 60.0 * target / maximum));
    } catch (...) {
        return points(0);
    }
}
