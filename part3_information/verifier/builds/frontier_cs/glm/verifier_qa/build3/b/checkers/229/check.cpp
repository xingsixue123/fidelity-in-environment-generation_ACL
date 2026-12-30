#include "common.hpp"
#include <algorithm>

using namespace std;

int main(int argc, char** argv) {
    if (argc != 4) reject("checker arguments");
    ifstream input(argv[1]);
    ifstream output(argv[2]);
    if (!input || !output) reject("cannot open files");

    long long n, limit;
    next_integer_token(input, n, "day count");
    next_integer_token(input, limit, "change limit");
    if (n < 1 || n > 200000 || limit < 0 || limit > 1000000000LL) reject("bad input");
    vector<long long> temperatures(static_cast<size_t>(n));
    for (long long index = 0; index < n; ++index) {
        next_integer_token(input, temperatures[static_cast<size_t>(index)], "temperature");
        if (temperatures[static_cast<size_t>(index)] < 1 || temperatures[static_cast<size_t>(index)] > 1000000000LL) {
            reject("temperature out of range");
        }
    }

    long long claimed_length;
    next_integer_token(output, claimed_length, "claimed LIS length");
    if (claimed_length < 0 || claimed_length > n) reject("claimed length out of range");
    for (int operation = 0; operation < 10; ++operation) {
        long long left, right, delta;
        next_integer_token(output, left, "operation left endpoint");
        next_integer_token(output, right, "operation right endpoint");
        next_integer_token(output, delta, "operation delta");
        if (left < 1 || left > n || right < left || right > n || delta < -limit || delta > limit) {
            reject("bad operation");
        }
        for (long long index = left; index <= right; ++index) {
            temperatures[static_cast<size_t>(index - 1)] += delta;
        }
    }
    std::string extra;
    if (output >> extra) reject("trailing output");

    vector<long long> compressed = temperatures;
    sort(compressed.begin(), compressed.end());
    compressed.erase(unique(compressed.begin(), compressed.end()), compressed.end());
    vector<long long> tails;
    for (long long value : temperatures) {
        auto position = lower_bound(tails.begin(), tails.end(), value);
        if (position == tails.end()) tails.push_back(value);
        else *position = value;
    }
    const long long actual_length = static_cast<long long>(tails.size());
    if (claimed_length != actual_length) reject("claimed LIS length mismatch");

    long double low = 100.0L * actual_length / n;
    long double points;
    if (low <= 60.0L) points = low;
    else points = min(100.0L, 60.0L + logl(actual_length / (0.6L * n)));
    cout << "POINTS " << points << '\n';
}
