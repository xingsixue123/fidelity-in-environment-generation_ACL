#include <cmath>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <vector>

using namespace std;

static bool read_ll(istream &in, long long &value) {
    return static_cast<bool>(in >> value);
}

int main(int argc, char **argv) {
    if (argc != 4) {
        cout << "POINTS 0.000000000000\n";
        return 0;
    }

    ifstream input(argv[1]), output(argv[2]), reference(argv[3]);
    long long n = 0, reference_size = 0, submitted_size = 0;
    if (!input || !output || !reference || !read_ll(input, n) || n < 1 ||
        !read_ll(reference, reference_size) || reference_size <= 0 ||
        !read_ll(output, submitted_size)) {
        cout << "POINTS 0.000000000000\n";
        return 0;
    }

    if (submitted_size < 1 || submitted_size > n ||
        submitted_size > 10000) {
        cout << "POINTS 0.000000000000\n";
        return 0;
    }

    vector<char> elements((size_t)n + 1, 0);
    long long previous[10001] = {0};
    long long xor_limit = 1;
    while (xor_limit <= n) xor_limit *= 2;
    vector<char> pairwise_xors((size_t)xor_limit, 0);
    for (long long pos = 0; pos < submitted_size; ++pos) {
        long long value;
        if (!read_ll(output, value) || value < 1 || value > n ||
            elements[value]) {
            cout << "POINTS 0.000000000000\n";
            return 0;
        }
        previous[pos] = value;
        elements[value] = 1;
        for (long long previous_pos = 0; previous_pos < pos; ++previous_pos) {
            long long xor_value = value ^ previous[previous_pos];
            if (xor_value <= 0 || xor_value >= xor_limit || pairwise_xors[xor_value]) {
                cout << "POINTS 0.000000000000\n";
                return 0;
            }
            pairwise_xors[xor_value] = 1;
        }
    }

    output >> ws;
    if (!output.eof()) {
        cout << "POINTS 0.000000000000\n";
        return 0;
    }

    double ratio = (double)submitted_size / (double)reference_size;
    double lower = 60.0 * ratio;
    double points = lower <= 60.0
        ? max(0.0, lower)
        : min(100.0, 60.0 + log(ratio));
    cout << "POINTS " << fixed << setprecision(12) << points << '\n';
}
