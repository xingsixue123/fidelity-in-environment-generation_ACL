#include "../checker_common.h"

using namespace std;
using checker::Input;

int main(int argc, char **argv) {
    if (argc != 4) return checker::result(0, "bad checker invocation");
    Input input(argv[1]), output(argv[2]);
    int n;
    if (!input.integer(n) || n < 2 || n > 1000000) return checker::result(0, "bad input");
    vector<array<double, 3>> centers(n);
    double radius = numeric_limits<double>::infinity();
    for (auto &center : centers) {
        for (double &coordinate : center) {
            if (!output.real(coordinate) || coordinate < -1e-12 || coordinate > 1.0 + 1e-12)
                return checker::result(0, "bad coordinate");
            coordinate = max(0.0, min(1.0, coordinate));
            radius = min(radius, min(coordinate, 1.0 - coordinate));
        }
    }
    if (!output.done()) return checker::result(0, "extra output");
    for (int i = 0; i < n; ++i) {
        for (int j = i + 1; j < n; ++j) {
            double dx = centers[i][0] - centers[j][0];
            double dy = centers[i][1] - centers[j][1];
            double dz = centers[i][2] - centers[j][2];
            radius = min(radius, 0.5 * sqrt(dx * dx + dy * dy + dz * dz));
            if (radius == 0) break;
        }
        if (radius == 0) break;
    }
    Input reference(argv[3]);
    double baseline, target;
    if (!reference.real(baseline) || !reference.real(target) || target <= 0)
        return checker::result(0, "bad reference");
    if (target <= baseline + 1e-15)
        return checker::result(radius + 1e-18 >= target ? 60 : 0);
    double low = 60.0 * max(0.0, (radius - baseline) / (target - baseline));
    return checker::result(checker::logarithmic_score(low, radius / target));
}
