#include <cmath>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <vector>

using namespace std;

static bool validate_function(istream &in, int n, const vector<int> &spf, long long &maximum) {
    maximum = 0;
    if (n == 0) return false;
    vector<int> function(n + 1);
    if (!(in >> function[1]) || function[1] != 1) return false;
    long long sum = 1;
    maximum = 1;
    for (int value = 2; value <= n; ++value) {
        if (!(in >> function[value])) return false;
        if (function[value] != -1 && function[value] != 1) return false;
        if (spf[value] != value && function[value] != function[spf[value]] * function[value / spf[value]]) {
            return false;
        }
        sum += function[value];
        maximum = max(maximum, llabs(sum));
    }
    in >> ws;
    return in.eof();
}

int main(int argc, char **argv) {
    if (argc != 4) {
        cout << "POINTS 0.000000000000\n";
        return 0;
    }

    ifstream input(argv[1]), output(argv[2]), reference(argv[3]);
    int n = 0;
    if (!input || !output || !reference || !(input >> n) || n < 1) {
        cout << "POINTS 0.000000000000\n";
        return 0;
    }

    vector<int> spf(n + 1);
    for (int value = 1; value <= n; ++value) spf[value] = value;
    for (int value = 2; (long long)value * value <= n; ++value) {
        if (spf[value] == value) {
            for (long long multiple = (long long)value * value; multiple <= n; multiple += value) {
                if (spf[multiple] == (int)multiple) spf[multiple] = value;
            }
        }
    }

    long long submitted_maximum = 0, reference_maximum = 0;
    if (!validate_function(output, n, spf, submitted_maximum) ||
        !validate_function(reference, n, spf, reference_maximum) ||
        reference_maximum <= 0) {
        cout << "POINTS 0.000000000000\n";
        return 0;
    }

    double lower = 60.0 * reference_maximum / submitted_maximum;
    double points = lower <= 60.0
        ? lower
        : min(100.0, 60.0 + log((double)reference_maximum / submitted_maximum));
    cout << "POINTS " << fixed << setprecision(12) << points << '\n';
}
