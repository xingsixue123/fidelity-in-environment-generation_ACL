#include <bits/stdc++.h>
#include "scoring.hpp"
using namespace std;

int main(int argc, char **argv) {
    if (argc != 4) {
        print_points(0);
        return 0;
    }
    ifstream in(argv[1]), out(argv[2]);
    vector<long long> a;
    long long v;
    while (in >> v) a.push_back(v);
    vector<long long> b;
    while (out >> v) b.push_back(v);

    if (a.size() < 3) {
        print_points(0);
        return 0;
    }
    long long n = a[1], m = a[2];
    if (n <= 0 || m < 0 || a.size() != 3 + 2 * m) {
        print_points(0);
        return 0;
    }
    vector<vector<bool>> adj(n + 1, vector<bool>(n + 1, false));
    for (long long i = 0; i < m; i++) {
        long long x = a[3 + 2 * i], y = a[4 + 2 * i];
        if (x < 1 || y < 1 || x >= y || x > n || y > n) {
            print_points(0);
            return 0;
        }
        adj[x][y] = adj[y][x] = true;
    }

    if (b.empty()) {
        print_points(0);
        return 0;
    }
    long long k = b[0];
    if (k < 1 || k > 240 || b.size() != 1 + k + k * k) {
        print_points(0);
        return 0;
    }
    for (long long i = 0; i < k; i++) {
        if (b[1 + i] != k) {
            print_points(0);
            return 0;
        }
    }
    vector<vector<int>> c(k, vector<int>(k));
    vector<bool> seen(n + 1, false);
    for (long long i = 0; i < k; i++) {
        for (long long j = 0; j < k; j++) {
            long long x = b[1 + k + i * k + j];
            if (x < 1 || x > n) {
                print_points(0);
                return 0;
            }
            c[i][j] = static_cast<int>(x);
            seen[x] = true;
        }
    }
    for (long long i = 1; i <= n; i++) {
        if (!seen[i]) {
            print_points(0);
            return 0;
        }
    }

    vector<vector<bool>> found(n + 1, vector<bool>(n + 1, false));
    for (long long i = 0; i < k; i++) {
        for (long long j = 0; j < k; j++) {
            if (i + 1 < k) {
                int x = c[i][j], y = c[i + 1][j];
                if (x != y) {
                    if (!adj[x][y]) {
                        print_points(0);
                        return 0;
                    }
                    found[x][y] = found[y][x] = true;
                }
            }
            if (j + 1 < k) {
                int x = c[i][j], y = c[i][j + 1];
                if (x != y) {
                    if (!adj[x][y]) {
                        print_points(0);
                        return 0;
                    }
                    found[x][y] = found[y][x] = true;
                }
            }
        }
    }
    for (long long i = 0; i < m; i++) {
        int x = static_cast<int>(a[3 + 2 * i]);
        int y = static_cast<int>(a[4 + 2 * i]);
        if (!found[x][y]) {
            print_points(0);
            return 0;
        }
    }

    long long l = 60 * max(0LL, (6 * n - k) * 1000000LL / (45 * n));
    double points;
    if (l <= 60 * 1000000LL) {
        points = static_cast<double>(l) / 1000000.0;
    } else {
        points = std::min(100.0, 60.0 + std::log(1.5 * n / k));
    }
    print_points(points);
    return 0;
}
