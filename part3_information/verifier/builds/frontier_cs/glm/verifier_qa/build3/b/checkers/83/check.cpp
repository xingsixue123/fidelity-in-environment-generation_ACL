#include "common.hpp"
#include <cstdint>

using namespace std;

int main(int argc, char** argv) {
    if (argc != 4) reject("checker arguments");
    ifstream input(argv[1]);
    ifstream output(argv[2]);
    if (!input || !output) reject("cannot open files");

    long long n;
    next_integer_token(input, n, "function length");
    if (n < 1 || n > 1000000) reject("bad input");

    vector<int> smallest_prime(static_cast<size_t>(n) + 1, 0);
    for (long long i = 2; i <= n; ++i) {
        if (smallest_prime[i] == 0) {
            for (long long j = i; j <= n; j += i) {
                if (smallest_prime[j] == 0) smallest_prime[j] = static_cast<int>(i);
            }
        }
    }

    vector<int8_t> values(static_cast<size_t>(n) + 1);
    std::string token;
    for (long long i = 1; i <= n; ++i) {
        long long value;
        next_integer_token(output, value, "function value");
        if (value != 1 && value != -1) reject("function value is not unit magnitude");
        values[static_cast<size_t>(i)] = static_cast<int8_t>(value);
    }
    std::string extra;
    if (output >> extra) reject("trailing output");
    if (values[1] != 1) reject("f(1) must be 1");

    for (long long i = 4; i <= n; ++i) {
        int p = smallest_prime[static_cast<size_t>(i)];
        if (values[static_cast<size_t>(i)] != values[static_cast<size_t>(i / p)] * values[static_cast<size_t>(p)]) {
            reject("function is not completely multiplicative");
        }
    }

    long long prefix = 0, maximum = 0;
    for (long long i = 1; i <= n; ++i) {
        prefix += values[static_cast<size_t>(i)];
        maximum = max(maximum, abs(prefix));
    }

    const long double reference = 7.0L;
    long double low = 60.0L * reference / maximum;
    long double points;
    if (low <= 60.0L) points = low;
    else points = min(100.0L, 60.0L + logl(reference / maximum));
    cout << "POINTS " << points << '\n';
}
