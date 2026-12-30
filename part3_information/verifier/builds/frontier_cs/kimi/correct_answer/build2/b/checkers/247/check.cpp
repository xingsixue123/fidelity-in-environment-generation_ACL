#include "../common.hpp"
#include <string>
#include <vector>

int main(int argc, char **argv) {
    try {
        if (argc != 4) return points(0);
        Tokens input(argv[1]), output(argv[2]);
        long long n;
        if (!input.open() || !output.open() || !input.integer(n) || n < 2 || n > 100) return points(0);
        std::vector<long long> a(n), b(n);
        for (long long &value : a) if (!input.integer(value)) return points(0);
        for (long long &value : b) if (!input.integer(value)) return points(0);
        std::ifstream reference(argv[3]);
        long long standard;
        if (!(reference >> standard)) return points(0);
        std::string verdict;
        if (!output.next(verdict) || (verdict != "Yes" && verdict != "No")) return points(0);
        if (verdict == "No") {
            if (!output.finished()) return points(0);
            return points(standard < 0 ? 100 : 0);
        }
        if (standard < 0) return points(0);
        long long count;
        if (!output.integer(count) || count < 0 || (standard == 0 && count != 0)) return points(0);
        for (long long operation = 0; operation < count; ++operation) {
            long long i, j;
            if (!output.integer(i) || !output.integer(j) || i < 1 || i >= j || j > n) return points(0);
            long long old_i = a[i - 1], old_j = a[j - 1];
            a[i - 1] = old_j - 1;
            a[j - 1] = old_i + 1;
        }
        if (!output.finished() || a != b) return points(0);
        if (count == 0) return points(100);
        return points(minimize_score(count, standard, 60.0 * std::max(0.0, (2.0 * standard - count) / standard)));
    } catch (...) {
        return points(0);
    }
}
