#include <bits/stdc++.h>
using namespace std;

static int finish(double points) {
    if (!isfinite(points)) points = 0;
    cout << "POINTS " << setprecision(12) << max(0.0, min(100.0, points)) << '\n';
    return 0;
}

struct Point { double x, y, z; };

int main(int argc, char **argv) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    if (argc < 4) return finish(0);
    ifstream input(argv[1]), output(argv[2]), reference(argv[3]);
    int n;
    double B, R;
    if (!(input >> n) || n < 2 || !(reference >> B >> R) || !(R > 0)) return finish(0);
    vector<Point> p(n);
    for (int i = 0; i < n; ++i) {
        if (!(output >> p[i].x >> p[i].y >> p[i].z)) return finish(0);
        for (double v : {p[i].x, p[i].y, p[i].z})
            if (!isfinite(v) || v < -1e-12 || v > 1.0 + 1e-12) return finish(0);
        p[i].x = max(0.0, min(1.0, p[i].x));
        p[i].y = max(0.0, min(1.0, p[i].y));
        p[i].z = max(0.0, min(1.0, p[i].z));
    }
    string extra;
    if (output >> extra) return finish(0);

    double radius = 1.0;
    for (const auto &q : p)
        radius = min(radius, min(min(q.x, 1.0 - q.x), min(min(q.y, 1.0 - q.y), min(q.z, 1.0 - q.z))));
    double best_d2 = numeric_limits<double>::infinity();
    for (int i = 0; i < n; ++i) for (int j = i + 1; j < n; ++j) {
        double dx = p[i].x - p[j].x, dy = p[i].y - p[j].y, dz = p[i].z - p[j].z;
        best_d2 = min(best_d2, dx * dx + dy * dy + dz * dz);
    }
    radius = min(radius, 0.5 * sqrt(best_d2));
    if (!isfinite(radius) || radius < 0) return finish(0);

    if (R <= B + 1e-15) return finish(radius + 1e-18 >= R ? 60 : 0);
    double low = 60.0 * max(0.0, (radius - B) / (R - B));
    double points = low <= 60.0 ? low : min(100.0, 60.0 + log(radius / R));
    return finish(points);
}
