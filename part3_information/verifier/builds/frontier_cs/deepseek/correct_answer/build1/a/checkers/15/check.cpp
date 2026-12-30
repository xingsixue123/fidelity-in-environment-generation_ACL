#include <bits/stdc++.h>
using namespace std;

int main(int argc, char** argv) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    if (argc < 3) { cout << "POINTS 0\n"; return 0; }
    ifstream in(argv[1]);
    if (!in) { cout << "POINTS 0\n"; return 0; }
    int n;
    if (!(in >> n)) { cout << "POINTS 0\n"; return 0; }
    vector<int> p(n);
    for (int i = 0; i < n; i++) if (!(in >> p[i])) { cout << "POINTS 0\n"; return 0; }
    vector<int> sorted = p;
    sort(sorted.begin(), sorted.end());
    // validate permutation
    for (int i = 0; i < n; i++) if (p[i] < 1 || p[i] > n) { cout << "POINTS 0\n"; return 0; }
    {
        vector<int> q = p; sort(q.begin(), q.end());
        for (int i = 0; i < n; i++) if (q[i] != i + 1) { cout << "POINTS 0\n"; return 0; }
    }

    ifstream out(argv[2]);
    if (!out) { cout << "POINTS 0\n"; return 0; }
    {
        out.seekg(0, ios::end);
        streamoff sz = out.tellg();
        out.seekg(0, ios::beg);
        if (sz < 0 || sz > 10000000LL) { cout << "POINTS 0\n"; return 0; }
    }
    long long m;
    if (!(out >> m)) { cout << "POINTS 0\n"; return 0; }
    if (m < 0 || m > 4LL * n) { cout << "POINTS 0\n"; return 0; }
    vector<int> cur = p;
    for (long long k = 0; k < m; k++) {
        long long x, y;
        if (!(out >> x >> y)) { cout << "POINTS 0\n"; return 0; }
        if (x <= 0 || y <= 0 || x + y >= n) { cout << "POINTS 0\n"; return 0; }
        int xx = (int)x, yy = (int)y;
        vector<int> nxt;
        nxt.reserve(n);
        for (int i = n - yy; i < n; i++) nxt.push_back(cur[i]);
        for (int i = xx; i < n - yy; i++) nxt.push_back(cur[i]);
        for (int i = 0; i < xx; i++) nxt.push_back(cur[i]);
        cur.swap(nxt);
    }
    vector<int> target(n);
    if (n == 3) {
        vector<int> rev = {p[2], p[1], p[0]};
        target = min(p, rev);
    } else {
        for (int i = 0; i < n; i++) target[i] = i + 1;
    }
    if (cur != target) { cout << "POINTS 0\n"; return 0; }

    long long x = m;
    double P;
    if (x == 0) P = 100.0;
    else {
        double Lw = 60.0 * max(0.0, (4.0 * n - (double)x) / (2.0 * n - 1.0));
        if (Lw <= 60.0) P = Lw;
        else P = min(100.0, 60.0 + log((2.0 * n + 1.0) / (double)x));
    }
    if (!(P >= 0.0)) P = 0.0;
    if (P > 100.0) P = 100.0;
    cout.setf(ios::fixed); cout << setprecision(10) << "POINTS " << P << "\n";
    return 0;
}
