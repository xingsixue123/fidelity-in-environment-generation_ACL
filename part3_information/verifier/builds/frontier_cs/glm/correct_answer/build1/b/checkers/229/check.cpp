#include <algorithm>
#include <cmath>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <vector>

using namespace std;

int main(int argc, char **argv) {
    if (argc != 4) {
        cout << "POINTS 0.000000000000\n";
        return 0;
    }

    ifstream input(argv[1]), output(argv[2]), reference(argv[3]);
    long long n = 0, x = 0;
    if (!input || !output || !(input >> n >> x) || n < 1 || x < 0 || x > 1000000000LL) {
        cout << "POINTS 0.000000000000\n";
        return 0;
    }

    vector<long long> values(n);
    for (long long &value : values) {
        if (!(input >> value) || value < 1 || value > 1000000000LL) {
            cout << "POINTS 0.000000000000\n";
            return 0;
        }
    }

    long long claimed_length = 0;
    vector<long long> delta(n + 1, 0);
    if (!(output >> claimed_length) || claimed_length < 1 || claimed_length > n) {
        cout << "POINTS 0.000000000000\n";
        return 0;
    }
    for (int operation = 0; operation < 10; ++operation) {
        long long l = 0, r = 0, d = 0;
        if (!(output >> l >> r >> d) || l < 1 || r < l || r > n || d < -x || d > x) {
            cout << "POINTS 0.000000000000\n";
            return 0;
        }
        delta[l - 1] += d;
        delta[r] -= d;
    }
    output >> ws;
    if (!output.eof()) {
        cout << "POINTS 0.000000000000\n";
        return 0;
    }

    long long running_delta = 0;
    vector<long long> modified(n);
    for (int index = 0; index < n; ++index) {
        running_delta += delta[index];
        modified[index] = values[index] + running_delta;
    }

    vector<long long> tails;
    for (long long value : modified) {
        auto position = lower_bound(tails.begin(), tails.end(), value);
        if (position == tails.end()) tails.push_back(value);
        else *position = value;
    }

    if ((long long)tails.size() != claimed_length) {
        cout << "POINTS 0.000000000000\n";
        return 0;
    }

    double points = 100.0 * (double)claimed_length / (double)n;
    if (points > 60.0) {
        double ratio = (double)claimed_length / (0.6 * (double)n);
        points = min(100.0, 60.0 + log(ratio));
    }
    cout << "POINTS " << fixed << setprecision(12) << points << '\n';
}
