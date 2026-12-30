#include <bits/stdc++.h>
using namespace std;

int main(int argc, char **argv) {
    if (argc != 4) { cout << "POINTS 0\n"; return 0; }
    ifstream in(argv[1]);
    int n;
    if (!(in >> n) || n < 1) { cout << "POINTS 0\n"; return 0; }
    vector<int> a(n);
    for (int &v : a) in >> v;
    ifstream out(argv[2]);
    long long x,m;
    if (!(out >> x >> m) || x < 1 || x > n || m < 0 || m > 230LL*n) { cout << "POINTS 0\n"; return 0; }
    for (long long i = 0; i < m; ++i) {
        long long l,r;
        int d;
        if (!(out >> l >> r >> d) || l < 1 || r > n || r-l+1 != x || (d != 0 && d != 1)) { cout << "POINTS 0\n"; return 0; }
        --l; --r;
        if (d == 0) rotate(a.begin()+l,a.begin()+l+1,a.begin()+r+1);
        else rotate(a.begin()+l,a.begin()+r,a.begin()+r+1);
    }
    string extra;
    if (out >> extra) { cout << "POINTS 0\n"; return 0; }
    for (int i = 0; i < n; ++i) if (a[i] != i+1) { cout << "POINTS 0\n"; return 0; }
    double points;
    if (m == 0) points = 100;
    else {
        double low = 60.0*max(0.0,(230.0*n-m)/(207.0*n));
        points = low <= 60 ? low : min(100.0,60.0+log(23.0*n/m));
    }
    cout << setprecision(12) << "POINTS " << points << '\n';
}
