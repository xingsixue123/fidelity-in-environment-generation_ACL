#include "common.hpp"
using namespace grading;
int main(int argc, char **argv) { return run(argc, argv, [](char **a) -> long double {
    Reader in(a[1]), out(a[2]), ref(a[3]);
    int n = in.integer(2, 4096);
    double B = ref.real(), R = ref.real(); ref.end();
    require(B > 0 && R > 0);
    vector<array<double,3>> p(n);
    double rho = 1;
    for (auto &v : p) for (double &c : v) {
        c = out.real(); require(c >= -1e-12 && c <= 1 + 1e-12);
        rho = min({rho, c, 1 - c});
    }
    out.end();
    double closest2 = numeric_limits<double>::infinity();
    for (int i = 0; i < n; ++i) for (int j = 0; j < i; ++j) {
        double dx=p[i][0]-p[j][0], dy=p[i][1]-p[j][1], dz=p[i][2]-p[j][2];
        closest2 = min(closest2, dx*dx + dy*dy + dz*dz);
    }
    rho = max(0.0, min(rho, 0.5 * sqrt(closest2)));
    if (R <= B + 1e-15) return rho + 1e-18 >= R ? 60 : 0;
    double low = 60 * max(0.0, (rho - B) / (R - B));
    return low <= 60 ? low : min(100.0, 60 + log(rho / R));
}); }
