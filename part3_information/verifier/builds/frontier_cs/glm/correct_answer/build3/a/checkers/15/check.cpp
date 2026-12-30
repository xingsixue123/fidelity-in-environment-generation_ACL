#include <algorithm>
#include <fstream>
#include <iostream>
#include <numeric>
#include <vector>
#include <cmath>

using namespace std;

static void fail() {
    cout << "POINTS 0\n";
    exit(0);
}

static void apply(vector<int> &p, int x, int y) {
    int n = p.size();
    vector<int> result;
    result.reserve(n);
    result.insert(result.end(), p.end() - y, p.end());
    result.insert(result.end(), p.begin() + x, p.end() - y);
    result.insert(result.end(), p.begin(), p.begin() + x);
    p = result;
}

int main(int argc, char **argv) {
    if (argc != 4) fail();
    ifstream in(argv[1]), out(argv[2]), ref(argv[3]);
    if (!in || !out || !ref) fail();
    int n;
    if (!(in >> n) || n < 3 || n > 1000) fail();
    vector<int> start(n);
    for (int i = 0; i < n; ++i) {
        if (!(in >> start[i]) || start[i] < 1 || start[i] > n) fail();
    }
    vector<int> count(n + 1, 0);
    for (int value : start) if (++count[value] != 1) fail();
    string extra;
    if (in >> extra) fail();
    vector<int> best(n);
    for (int i = 0; i < n; ++i) {
        if (!(ref >> best[i])) fail();
    }
    vector<int> identity(n);
    iota(identity.begin(), identity.end(), 1);

    long long operationCount;
    if (!(out >> operationCount) || operationCount < 0 || operationCount > 4LL * n) fail();
    vector<int> current = start;
    for (long long i = 0; i < operationCount; ++i) {
        long long x, y;
        if (!(out >> x >> y) || x < 1 || y < 1 || x + y >= n) fail();
        apply(current, (int)x, (int)y);
    }
    string trailing;
    if (out >> trailing) fail();
    if (current != best && !(n > 3 && current == identity)) fail();

    long long x = operationCount, reference = 2LL * n + 1;
    double points;
    if (x == 0) points = 100.0;
    else {
        double lower = 60.0 * max(0.0, (4.0 * n - x) / (2.0 * n - 1.0));
        points = (lower <= 60.0) ? lower : min(100.0, 60.0 + log((double)reference / x));
    }
    points = max(0.0, min(100.0, points));
    cout << "POINTS " << points << '\n';
}
