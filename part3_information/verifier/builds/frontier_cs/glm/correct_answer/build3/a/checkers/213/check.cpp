#include <algorithm>
#include <cmath>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <numeric>
#include <string>
#include <vector>

using namespace std;

static void fail() {
    cout << "POINTS 0\n";
    exit(0);
}

int main(int argc, char **argv) {
    if (argc != 4) fail();
    ifstream in(argv[1]), out(argv[2]);
    if (!in || !out) fail();
    int n;
    if (!(in >> n) || n < 1 || n > 1000) fail();
    vector<int> current(n), target(n);
    for (int i = 0; i < n; ++i) {
        if (!(in >> current[i]) || current[i] < 1 || current[i] > n) fail();
        target[i] = i + 1;
    }
    vector<int> seen(n + 1, 0);
    for (int value : current) if (++seen[value] != 1) fail();
    string extra;
    if (in >> extra) fail();

    long long segment;
    long long operationLimit = 230LL * n;
    if (!(out >> segment) || segment < 1 || segment > n) fail();
    long long operations;
    if (!(out >> operations) || operations < 0 || operations > operationLimit) fail();
    for (long long i = 0; i < operations; ++i) {
        long long left, right, direction;
        if (!(out >> left >> right >> direction) || left < 1 || right > n || left > right ||
            right - left + 1 != segment || (direction != 0 && direction != 1)) fail();
        int l = (int)left - 1, r = (int)right;
        if (direction == 0) {
            int saved = current[l];
            for (int j = l; j + 1 < r; ++j) current[j] = current[j + 1];
            current[r - 1] = saved;
        } else {
            int saved = current[r - 1];
            for (int j = r - 1; j > l; --j) current[j] = current[j - 1];
            current[l] = saved;
        }
    }
    string trailing;
    if (out >> trailing) fail();
    if (current != target) fail();

    long long t = operations, reference = 23LL * n;
    double points;
    if (t == 0) points = 100.0;
    else {
        double low = 60.0 * max(0.0, (230.0 * n - t) / (207.0 * n));
        points = (low <= 60.0) ? max(0.0, low) : min(100.0, 60.0 + log((double)reference / t));
    }
    cout << "POINTS " << fixed << setprecision(10) << max(0.0, min(100.0, points)) << '\n';
}
