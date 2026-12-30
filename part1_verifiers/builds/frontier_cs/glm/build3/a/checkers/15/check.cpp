#include <bits/stdc++.h>
using namespace std;

static void print_points(double p) {
    p = max(0.0, min(100.0, p));
    cout << fixed << setprecision(6) << p << std::endl;
    cout.flush();
}

int main(int argc, char **argv) {
    if (argc != 4) {
        print_points(0);
        return 0;
    }
    ifstream in(argv[1]), out(argv[2]);
    if (!in || !out) {
        print_points(0);
        return 0;
    }
    int n;
    if (!(in >> n) || n < 3 || n > 1000) {
        print_points(0);
        return 0;
    }
    vector<int> p(n);
    vector<int> cnt(n + 1, 0);
    for (int i = 0; i < n; i++) {
        if (!(in >> p[i]) || p[i] < 1 || p[i] > n || cnt[p[i]]++) {
            print_points(0);
            return 0;
        }
    }

    long long m;
    if (!(out >> m) || m < 0 || m > 4LL * n) {
        print_points(0);
        return 0;
    }
    vector<long long> xs(m), ys(m);
    for (long long i = 0; i < m; i++) {
        if (!(out >> xs[i] >> ys[i])) {
            print_points(0);
            return 0;
        }
    }
    long long extra;
    if (out >> extra) {
        print_points(0);
        return 0;
    }

    for (long long i = 0; i < m; i++) {
        long long x = xs[i], y = ys[i];
        if (x < 1 || y < 1 || x + y >= n) {
            print_points(0);
            return 0;
        }
        vector<int> nx;
        nx.reserve(n);
        for (long long j = n - y; j < n; j++) nx.push_back(p[j]);
        for (long long j = x; j < n - y; j++) nx.push_back(p[j]);
        for (long long j = 0; j < x; j++) nx.push_back(p[j]);
        p = nx;
    }
    for (int i = 0; i < n; i++) {
        if (p[i] != i + 1) {
            print_points(0);
            return 0;
        }
    }

    double points;
    if (m == 0) points = 100.0;
    else {
        double low = 60.0 * max(0.0, (4.0 * n - m) / (2.0 * n - 1.0));
        if (low <= 60.0) points = low;
        else points = min(100.0, 60.0 + log((2.0 * n + 1.0) / m));
    }
    print_points(points);
    return 0;
}
