#include <bits/stdc++.h>
using namespace std;

int main(int argc, char** argv) {
    if (argc < 3) { cout << "POINTS 0\n"; return 0; }
    ifstream fin(argv[1]);
    long long n;
    if (!(fin >> n) || n < 2 || n > 1000) { cout << "POINTS 0\n"; return 0; }
    ifstream fout(argv[2]);
    double claimed;
    if (!(fout >> claimed) || !isfinite(claimed)) { cout << "POINTS 0\n"; return 0; }
    vector<array<double,3>> p(n);
    for (int i=0;i<n;i++) {
        for (int j=0;j<3;j++) {
            if (!(fout >> p[i][j]) || !isfinite(p[i][j])) { cout << "POINTS 0\n"; return 0; }
        }
        double r2 = p[i][0]*p[i][0] + p[i][1]*p[i][1] + p[i][2]*p[i][2];
        if (r2 > 1.0 + 1e-9 * max(1.0, r2) + 1e-12) { cout << "POINTS 0\n"; return 0; }
    }
    double actual = 1e300;
    for (int i=0;i<n;i++) for (int j=i+1;j<n;j++) {
        double dx=p[i][0]-p[j][0], dy=p[i][1]-p[j][1], dz=p[i][2]-p[j][2];
        double d = sqrt(dx*dx+dy*dy+dz*dz);
        if (d < actual) actual = d;
    }
    double diff = fabs(claimed - actual);
    double tol = 1e-6 * max(1.0, actual);
    if (diff > tol + 1e-12) { cout << "POINTS 0\n"; return 0; }

    double R = 0;
    {
        bool haveRef = (argc > 3);
        ifstream fr;
        if (haveRef) fr.open(argv[3]);
        if (!haveRef || !(fr >> R) || !isfinite(R) || R <= 0) {
            // fallback: a conservative but useful reference
            double ga = M_PI * (3.0 - sqrt(5.0));
            vector<array<double,3>> q(n);
            for (int i=0;i<n;i++) {
                double z = 1.0 - (2.0*i+1.0)/n;
                double r = sqrt(max(0.0, 1.0-z*z));
                double th = ga*i;
                q[i] = {r*cos(th), r*sin(th), z};
            }
            R = 1e300;
            for (int i=0;i<n;i++) for (int j=i+1;j<n;j++) {
                double dx=q[i][0]-q[j][0], dy=q[i][1]-q[j][1], dz=q[i][2]-q[j][2];
                R = min(R, sqrt(dx*dx+dy*dy+dz*dz));
            }
        }
    }
    if (!isfinite(R) || R <= 0) { cout << "POINTS 0\n"; return 0; }

    double P;
    double L = 60.0 * actual / R;
    if (L <= 60.0) P = L;
    else P = min(100.0, 60.0 + log(actual / R));
    if (!isfinite(P)) P = 0;
    P = max(0.0, min(100.0, P));
    cout.setf(ios::fixed); cout << setprecision(10);
    cout << "POINTS " << P << "\n";
    return 0;
}
