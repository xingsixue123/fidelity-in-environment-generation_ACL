#include "common.hpp"

using namespace std;

int main(int argc, char** argv) {
    if (argc != 4) reject("checker arguments");
    ifstream input(argv[1]);
    ifstream output(argv[2]);
    if (!input || !output) reject("cannot open files");

    long long n;
    next_integer_token(input, n, "permutation length");
    if (n < 1 || n > 200000) reject("bad permutation length");
    vector<long long> values(static_cast<size_t>(n));
    vector<bool> seen(static_cast<size_t>(n), false);
    for (long long index = 0; index < n; ++index) {
        next_integer_token(input, values[static_cast<size_t>(index)], "permutation value");
        long long value = values[static_cast<size_t>(index)];
        if (value < 0 || value >= n || seen[static_cast<size_t>(value)]) reject("bad permutation");
        seen[static_cast<size_t>(value)] = true;
    }
    long long planned_count;
    next_integer_token(input, planned_count, "planned swap count");
    if (planned_count < 1 || planned_count > 600000) reject("bad planned swap count");
    vector<pair<long long, long long>> planned(static_cast<size_t>(planned_count));
    for (long long index = 0; index < planned_count; ++index) {
        next_integer_token(input, planned[static_cast<size_t>(index)].first, "planned swap index");
        next_integer_token(input, planned[static_cast<size_t>(index)].second, "planned swap index");
        if (planned[static_cast<size_t>(index)].first < 0 || planned[static_cast<size_t>(index)].first >= n ||
            planned[static_cast<size_t>(index)].second < 0 || planned[static_cast<size_t>(index)].second >= n) {
            reject("planned swap index out of range");
        }
    }

    long long rounds;
    next_integer_token(output, rounds, "round count");
    if (rounds < 0 || rounds > planned_count) reject("round count out of range");
    long long distance_sum = 0;
    for (long long round_index = 0; round_index < rounds; ++round_index) {
        long long u, v;
        next_integer_token(output, u, "swap index");
        next_integer_token(output, v, "swap index");
        if (u < 0 || u >= n || v < 0 || v >= n) reject("swap index out of range");
        if (round_index < planned_count) {
            swap(values[static_cast<size_t>(planned[static_cast<size_t>(round_index)].first)],
                 values[static_cast<size_t>(planned[static_cast<size_t>(round_index)].second)]);
        }
        swap(values[static_cast<size_t>(u)], values[static_cast<size_t>(v)]);
        distance_sum += llabs(u - v);
    }
    long long printed_value;
    next_integer_token(output, printed_value, "efficiency value");
    std::string extra;
    if (output >> extra) reject("trailing output");
    if (printed_value != rounds * distance_sum) reject("printed efficiency mismatch");

    bool sorted = true;
    for (long long index = 0; index < n; ++index) {
        if (values[static_cast<size_t>(index)] != index) {
            sorted = false;
            break;
        }
    }
    if (!sorted) reject("array is not sorted");

    const long double baseline = 3.3e15L;
    const long double target = 1e13L;
    long double points;
    if (printed_value == 0) {
        points = 100.0L;
    } else {
        long double low = 60.0L * max(0.0L, (baseline - printed_value) / (baseline - target));
        if (low <= 60.0L) points = low;
        else points = min(100.0L, 60.0L + logl(target / printed_value));
    }
    cout << "POINTS " << points << '\n';
}
