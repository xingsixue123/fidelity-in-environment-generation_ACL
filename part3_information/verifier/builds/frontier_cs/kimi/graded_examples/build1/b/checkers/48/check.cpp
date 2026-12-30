#include <bits/stdc++.h>
using namespace std;

int main(int argc, char **argv) {
    double points = 0;
    try {
        if (argc != 4) throw 0;
        ifstream input(argv[1]);
        int n;
        if (!(input >> n) || n < 2 || n > 1000000) throw 0;
        ifstream reference_file(argv[3]);
        double baseline, reference;
        if (!(reference_file >> baseline >> reference) || !isfinite(baseline) || !isfinite(reference)) throw 0;
        ifstream output(argv[2]);
        vector<array<double,3>> center(n);
        string token;
        auto real = [&](double &value) {
            if (!(output >> token) || token.size() > 1000) return false;
            char *end = nullptr;
            errno = 0;
            value = strtod(token.c_str(), &end);
            return end != token.c_str() && *end == 0 && isfinite(value);
        };
        double radius = 1;
        for (int i = 0; i < n; ++i) {
            for (int axis = 0; axis < 3; ++axis) {
                if (!real(center[i][axis]) || center[i][axis] < -1e-12 || center[i][axis] > 1 + 1e-12) throw 0;
                radius = min(radius, min(center[i][axis], 1 - center[i][axis]));
            }
        }
        if (output >> token) throw 0;
        double minimum_squared = numeric_limits<double>::infinity();
        for (int i = 0; i < n; ++i) {
            for (int j = 0; j < i; ++j) {
                double dx = center[i][0] - center[j][0];
                double dy = center[i][1] - center[j][1];
                double dz = center[i][2] - center[j][2];
                double squared = dx * dx + dy * dy + dz * dz;
                if (squared < minimum_squared) minimum_squared = squared;
            }
        }
        radius = min(radius, 0.5 * sqrt(minimum_squared));
        if (reference <= baseline + 1e-15) {
            points = radius + 1e-18 >= reference ? 60 : 0;
        } else {
            double low = 60.0 * max(0.0, (radius - baseline) / (reference - baseline));
            points = low <= 60 ? low : min(100.0, 60.0 + log(radius / reference));
        }
    } catch (...) { points = 0; }
    printf("POINTS %.6f\n", points);
    return 0;
}
