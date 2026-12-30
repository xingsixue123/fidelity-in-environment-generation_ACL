#include "../common.hpp"
int main(int argc, char **argv) {
    if (argc != 4) return reject();
    try {
        TokenReader input(argv[1]), output(argv[2]), reference(argv[3]);
        long long n, stored_reference;
        if (!input.integer(n) || !input.done() || n < 1 || n > 1000000) return reject();
        if (!reference.integer(stored_reference) || stored_reference <= 0) return reject();
        std::vector<signed char> f(n + 1);
        for (int i = 1; i <= n; ++i) {
            long long value;
            if (!output.integer(value) || (value != -1 && value != 1)) return reject();
            f[i] = static_cast<signed char>(value);
        }
        if (!output.done() || f[1] != 1) return reject();
        std::vector<int> smallest(n+1,0);
        for (int i = 2; i <= n; ++i) if (!smallest[i])
            for (int j = i; j <= n; j += i) if (!smallest[j]) smallest[j]=i;
        for (int i = 2; i <= n; ++i) {
            int factor=smallest[i];
            if (f[i] != f[factor] * f[i / factor]) return reject();
        }
        int prefix = 0, maximum = 0;
        for (int i = 1; i <= n; ++i) {
            prefix += f[i];
            maximum = std::max(maximum, std::abs(prefix));
        }
        double low = 60.0 * stored_reference / maximum;
        return award(low <= 60.0 ? low : upper_min(maximum, stored_reference));
    } catch (...) { return reject(); }
}
