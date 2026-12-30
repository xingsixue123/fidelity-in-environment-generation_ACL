#include "common.hpp"
#include <unordered_map>

using namespace std;

static long long reference_size(long long n) {
    static const unordered_map<long long, long long> references = {
        {4194304, 2048}, {8388608, 2048}, {5827698, 2048}, {6358178, 2048},
        {9847922, 2404}, {6552200, 2048}, {7113992, 2048}, {4843011, 2048},
        {7959139, 2048}, {9396918, 2294}
    };
    auto found = references.find(n);
    if (found == references.end()) reject("unknown test reference");
    return found->second;
}

int main(int argc, char** argv) {
    if (argc != 4) reject("checker arguments");
    ifstream input(argv[1]);
    ifstream output(argv[2]);
    if (!input || !output) reject("cannot open files");

    long long n;
    next_integer_token(input, n, "set universe");
    if (n < 1 || n > 10000000) reject("bad input");

    long long m;
    next_integer_token(output, m, "set size");
    if (m < 0 || m > n) reject("bad set size");
    long long bit_count = 1;
    while ((1LL << bit_count) <= n) ++bit_count;
    long long possible_xors = (1LL << bit_count) - 1;
    if (m > 100000 || (m * (m - 1) / 2 > possible_xors)) reject("set size impossible");

    vector<bool> seen(static_cast<size_t>(n) + 1, false);
    vector<int> values;
    values.reserve(static_cast<size_t>(m));
    for (long long index = 0; index < m; ++index) {
        long long value;
        next_integer_token(output, value, "set element");
        if (value < 1 || value > n) reject("element out of range");
        if (seen[static_cast<size_t>(value)]) reject("duplicate element");
        seen[static_cast<size_t>(value)] = true;
        values.push_back(static_cast<int>(value));
    }
    std::string extra;
    if (output >> extra) reject("trailing output");

    vector<bool> xor_seen(static_cast<size_t>(possible_xors) + 1, false);
    for (size_t i = 0; i < values.size(); ++i) {
        for (size_t j = i + 1; j < values.size(); ++j) {
            int xor_value = values[i] ^ values[j];
            if (xor_seen[static_cast<size_t>(xor_value)]) reject("duplicate pairwise XOR");
            xor_seen[static_cast<size_t>(xor_value)] = true;
        }
    }

    long long reference = reference_size(n);
    long double low = 60.0L * static_cast<long double>(m) / reference;
    long double points;
    if (low <= 60.0L) points = low;
    else points = min(100.0L, 60.0L + logl((long double)m / reference));
    cout << "POINTS " << points << '\n';
}
