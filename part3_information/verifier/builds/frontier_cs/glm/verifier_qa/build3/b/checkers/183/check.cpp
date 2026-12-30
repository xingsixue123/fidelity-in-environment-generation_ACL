#include "common.hpp"
#include <map>

using namespace std;

static long long reference_size(long long n, long long m) {
    static const map<pair<long long, long long>, long long> references = {
        {{10000, 100000}, 4200}, {{10000, 500000}, 4200},
        {{9892, 300000}, 4154}, {{9892, 500000}, 4154},
        {{3423, 379503}, 3000}, {{2185, 455248}, 1830},
        {{1955, 401194}, 1599}, {{8274, 299982}, 3475},
        {{8363, 277982}, 3512}, {{8363, 177982}, 3512}
    };
    auto found = references.find({n, m});
    if (found == references.end()) reject("unknown test reference");
    return found->second;
}

int main(int argc, char** argv) {
    if (argc != 4) reject("checker arguments");
    ifstream input(argv[1]);
    ifstream output(argv[2]);
    if (!input || !output) reject("cannot open files");

    long long n, m;
    next_integer_token(input, n, "vertex count");
    next_integer_token(input, m, "edge count");
    if (n < 2 || n > 10000 || m < 1 || m > 500000) reject("bad input");

    const size_t words = (static_cast<size_t>(n) + 63) / 64;
    vector<vector<uint64_t>> adjacency(static_cast<size_t>(n) + 1, vector<uint64_t>(words, 0));
    for (long long edge = 0; edge < m; ++edge) {
        long long u, v;
        next_integer_token(input, u, "edge endpoint");
        next_integer_token(input, v, "edge endpoint");
        if (u < 1 || u > n || v < 1 || v > n || u == v) reject("bad edge");
        adjacency[static_cast<size_t>(u)][static_cast<size_t>(v) / 64] |= 1ULL << (static_cast<size_t>(v) % 64);
        adjacency[static_cast<size_t>(v)][static_cast<size_t>(u) / 64] |= 1ULL << (static_cast<size_t>(u) % 64);
    }

    vector<bool> selected(static_cast<size_t>(n) + 1, false);
    long long selected_count = 0;
    for (long long vertex = 1; vertex <= n; ++vertex) {
        long long value;
        next_integer_token(output, value, "selection");
        if (value != 0 && value != 1) reject("selection is not binary");
        selected[static_cast<size_t>(vertex)] = (value == 1);
        selected_count += value;
    }
    std::string extra;
    if (output >> extra) reject("trailing output");

    for (long long u = 1; u <= n; ++u) {
        if (!selected[static_cast<size_t>(u)]) continue;
        const vector<uint64_t>& row = adjacency[static_cast<size_t>(u)];
        for (long long v = 1; v <= n; ++v) {
            if (selected[static_cast<size_t>(v)] &&
                ((row[static_cast<size_t>(v) / 64] >> (static_cast<size_t>(v) % 64)) & 1ULL)) {
                reject("selected vertices are adjacent");
            }
        }
    }

    long long reference = reference_size(n, m);
    long double low = 60.0L * static_cast<long double>(selected_count) / reference;
    long double points;
    if (low <= 60.0L) points = low;
    else points = min(100.0L, 60.0L + logl((long double)selected_count / reference));
    cout << "POINTS " << points << '\n';
}
