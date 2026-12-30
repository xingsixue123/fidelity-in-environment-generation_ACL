#include <cmath>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <vector>

using namespace std;

static int popcount64(unsigned long long value) {
    int result = 0;
    while (value) {
        value &= value - 1;
        ++result;
    }
    return result;
}

int main(int argc, char **argv) {
    if (argc != 4) {
        cout << "POINTS 0.000000000000\n";
        return 0;
    }

    ifstream input(argv[1]), output(argv[2]), reference(argv[3]);
    long long n = 0, m = 0, k = 0;
    if (!input || !output || !(input >> n >> m) || n < 1 || m < 1 ||
        n * m > 100000LL || !(output >> k) || k < 0 || k > n * m) {
        cout << "POINTS 0.000000000000\n";
        return 0;
    }

    vector<char> used((size_t)n * m, 0);
    for (long long point = 0; point < k; ++point) {
        long long row = 0, column = 0;
        if (!(output >> row >> column) || row < 1 || row > n || column < 1 || column > m ||
            used[(row - 1) * m + column - 1]) {
            cout << "POINTS 0.000000000000\n";
            return 0;
        }
        used[(row - 1) * m + column - 1] = 1;
    }
    output >> ws;
    if (!output.eof()) {
        cout << "POINTS 0.000000000000\n";
        return 0;
    }

    if (n >= 2) {
        int words = (int)((m + 63) / 64);
        vector<vector<unsigned long long>> row_bits(n, vector<unsigned long long>(words, 0));
        for (long long row = 0; row < n; ++row) {
            for (long long column = 0; column < m; ++column) {
                if (used[row * m + column]) {
                    row_bits[row][(size_t)(column >> 6)] |= 1ULL << (column & 63);
                }
            }
        }
        for (long long row1 = 0; row1 < n; ++row1) {
            for (long long row2 = row1 + 1; row2 < n; ++row2) {
                int common = 0;
                for (int word = 0; word < words; ++word) {
                    common += popcount64(row_bits[row1][word] & row_bits[row2][word]);
                    if (common >= 2) {
                        cout << "POINTS 0.000000000000\n";
                        return 0;
                    }
                }
            }
        }
    }

    double u1 = n * sqrt((double)m) + m;
    double u2 = m * sqrt((double)n) + n;
    double u3 = (double)n * m;
    double upper = floor(min(min(u1, u2), u3));
    double reference_value = 0.9 * upper;
    double lower = 100.0 * min(1.0, max(0.0, k / (1.5 * upper)));
    double points;
    if (lower <= 60.0) {
        points = lower;
    } else {
        points = min(100.0, 60.0 + log(k / reference_value));
    }
    cout << "POINTS " << fixed << setprecision(12) << points << '\n';
}
