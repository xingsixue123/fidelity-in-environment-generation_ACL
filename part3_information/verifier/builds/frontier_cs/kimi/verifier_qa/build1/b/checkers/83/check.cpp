#include "../common.hpp"

#include <vector>

using checker::Tokens;

int main(int argc, char** argv) {
    if (argc < 3) return checker::reject("arguments");
    std::ifstream input(argv[1]);
    int n;
    if (!(input >> n) || n < 1) return checker::reject("input");
    Tokens output(argv[2]);
    std::vector<signed char> value(n + 1);
    long long prefix = 0, maximum = 0;
    for (int i = 1; i <= n; ++i) {
        int x;
        if (!output.integer(x) || (x != -1 && x != 1)) return checker::reject("function value");
        value[i] = static_cast<signed char>(x);
        prefix += x;
        maximum = std::max(maximum, std::llabs(prefix));
    }
    if (!output.done()) return checker::reject("trailing content");
    for (int i = 1; i <= n; ++i) {
        for (int j = 1; j <= n / i; ++j) {
            if (value[i * j] != value[i] * value[j]) return checker::reject("not multiplicative");
        }
    }
    long double reference = 7;
    long double lower = 60 * reference / maximum;
    return checker::award(checker::logarithmicScore(maximum, reference, lower, false));
}
