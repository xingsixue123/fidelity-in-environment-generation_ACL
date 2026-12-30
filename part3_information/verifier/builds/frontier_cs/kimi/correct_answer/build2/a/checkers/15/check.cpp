#include <bits/stdc++.h>
using namespace std;

int main(int argc, char **argv) {
    if (argc != 4) { cout << "POINTS 0\n"; return 0; }
    ifstream in(argv[1]);
    int n;
    if (!(in >> n)) { cout << "POINTS 0\n"; return 0; }
    vector<int> original(n), p;
    for (int &v : original) in >> v;
    p = original;
    ifstream out(argv[2]);
    long long m;
    if (!(out >> m) || m < 0 || m > 4LL*n) { cout << "POINTS 0\n"; return 0; }
    for (long long i = 0; i < m; ++i) {
        long long x, y;
        if (!(out >> x >> y) || x <= 0 || y <= 0 || x+y >= n) { cout << "POINTS 0\n"; return 0; }
        vector<int> next;
        next.reserve(n);
        next.insert(next.end(), p.end()-y, p.end());
        next.insert(next.end(), p.begin()+x, p.end()-y);
        next.insert(next.end(), p.begin(), p.begin()+x);
        p.swap(next);
    }
    string extra;
    if (out >> extra) { cout << "POINTS 0\n"; return 0; }
    vector<int> target;
    if (n == 3) {
        target = original;
        vector<int> other = {original[2], original[1], original[0]};
        target = min(target, other);
    } else {
        target.resize(n);
        iota(target.begin(), target.end(), 1);
    }
    if (p != target) { cout << "POINTS 0\n"; return 0; }
    double points;
    if (m == 0) points = 100;
    else {
        double low = 60.0 * max(0.0, (4.0*n-m) / (2.0*n-1.0));
        points = low <= 60.0 ? low : min(100.0, 60.0 + log((2.0*n+1.0)/m));
    }
    cout << setprecision(12) << "POINTS " << points << '\n';
}
