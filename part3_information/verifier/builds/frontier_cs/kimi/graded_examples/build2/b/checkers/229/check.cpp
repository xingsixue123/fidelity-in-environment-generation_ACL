#include "../common.hpp"
int main(int argc, char **argv) {
    if (argc != 4) return reject();
    try {
        TokenReader input(argv[1]), output(argv[2]);
        long long n, x;
        if (!input.integer(n) || !input.integer(x) || n < 1 || n > 200000 || x < 0) return reject();
        std::vector<long long> temperature(n), difference(n + 1, 0);
        for (auto &value : temperature) if (!input.integer(value)) return reject();
        if (!input.done()) return reject();
        long long claimed;
        if (!output.integer(claimed)) return reject();
        for (int operation = 0; operation < 10; ++operation) {
            long long left, right, delta;
            if (!output.integer(left) || !output.integer(right) || !output.integer(delta) ||
                left < 1 || right < left || right > n || delta < -x || delta > x) return reject();
            difference[left - 1] += delta;
            difference[right] -= delta;
        }
        if (!output.done()) return reject();
        long long addition = 0;
        std::vector<long long> tails;
        for (int i = 0; i < n; ++i) {
            addition += difference[i];
            temperature[i] += addition;
            auto position = std::lower_bound(tails.begin(), tails.end(), temperature[i]);
            if (position == tails.end()) tails.push_back(temperature[i]);
            else *position = temperature[i];
        }
        if (claimed != static_cast<long long>(tails.size())) return reject();
        double length = tails.size();
        double low = 100.0 * length / n;
        return award(low <= 60.0 ? low : upper_max(length, 0.6 * n));
    } catch (...) { return reject(); }
}
