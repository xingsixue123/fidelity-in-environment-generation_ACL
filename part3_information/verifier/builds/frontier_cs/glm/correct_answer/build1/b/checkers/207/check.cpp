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
    int n = 0, m = 0;
    if (!input || !output || !reference || !(input >> n) || n < 1 || n > 200000 ||
        !(input >> m) || m < 1 || m > 600000) {
        cout << "POINTS 0.000000000000\n";
        return 0;
    }
    vector<int> initial(n), jerry_u(m), jerry_v(m);
    for (int &value : initial) {
        if (!(input >> value) || value < 0 || value >= n) {
            cout << "POINTS 0.000000000000\n";
            return 0;
        }
    }
    for (int &value : jerry_u) {
        if (!(input >> value) || value < 0 || value >= n) {
            cout << "POINTS 0.000000000000\n";
            return 0;
        }
    }
    for (int &value : jerry_v) {
        if (!(input >> value) || value < 0 || value >= n) {
            cout << "POINTS 0.000000000000\n";
            return 0;
        }
    }

    long long baseline = 0, target = 0;
    if (!(reference >> baseline >> target) || baseline <= 0 || target < 0 ||
        baseline <= target) {
        cout << "POINTS 0.000000000000\n";
        return 0;
    }

    long long rounds = 0;
    if (!(output >> rounds) || rounds < 0 || rounds > m) {
        cout << "POINTS 0.000000000000\n";
        return 0;
    }
    vector<int> current = initial, position(n);
    for (int index = 0; index < n; ++index) position[current[index]] = index;
    long long distance_sum = 0;
    for (int round = 0; round < rounds; ++round) {
        int u = jerry_u[round], v = jerry_v[round];
        swap(current[u], current[v]);
        position[current[u]] = u;
        position[current[v]] = v;
        long long contestant_u = 0, contestant_v = 0;
        if (!(output >> contestant_u >> contestant_v) || contestant_u < 0 || contestant_u >= n ||
            contestant_v < 0 || contestant_v >= n) {
            cout << "POINTS 0.000000000000\n";
            return 0;
        }
        distance_sum += llabs(contestant_u - contestant_v);
        int i = (int)contestant_u, j = (int)contestant_v;
        swap(current[i], current[j]);
        position[current[i]] = i;
        position[current[j]] = j;
    }
    long long reported_value = 0;
    if (!(output >> reported_value)) {
        cout << "POINTS 0.000000000000\n";
        return 0;
    }
    output >> ws;
    if (!output.eof() || reported_value != distance_sum * rounds) {
        cout << "POINTS 0.000000000000\n";
        return 0;
    }
    for (int index = 0; index < n; ++index) {
        if (current[index] != index) {
            cout << "POINTS 0.000000000000\n";
            return 0;
        }
    }

    long long value = distance_sum * rounds;
    double points = value == 0 ? 100.0 : 0.0;
    if (value != 0) {
        double low = 60.0 * max(0.0, (double)(baseline - value) / (double)(baseline - target));
        if (low <= 60.0) points = low;
        else points = min(100.0, 60.0 + log((double)target / (double)value));
    }
    cout << "POINTS " << fixed << setprecision(12) << points << '\n';
}
