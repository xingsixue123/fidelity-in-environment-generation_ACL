#include "common.hpp"
#include <array>

using namespace std;

static long long cube_root_ceiling(long long n) {
    long long estimate = static_cast<long long>(cbrtl((long double)n));
    estimate = max(1LL, estimate - 2);
    while (estimate * estimate * estimate < n) ++estimate;
    return estimate;
}

int main(int argc, char** argv) {
    if (argc != 4) reject("checker arguments");
    ifstream input(argv[1]);
    ifstream output(argv[2]);
    if (!input || !output) reject("cannot open files");

    long long n;
    next_integer_token(input, n, "sphere count");
    if (n < 2 || n > 1000000) reject("bad input");

    vector<array<long double, 3>> centers;
    centers.reserve(n);
    std::string token;
    for (long long index = 0; index < n; ++index) {
        double coordinate[3];
        for (int dimension = 0; dimension < 3; ++dimension) {
            if (!(output >> token) || !parse_real(token, coordinate[dimension])) {
                reject("bad center coordinate");
            }
        }
        array<long double, 3> center;
        for (int dimension = 0; dimension < 3; ++dimension) {
            if (coordinate[dimension] < -1e-12 || coordinate[dimension] > 1.0 + 1e-12) {
                reject("center outside cube");
            }
            center[dimension] = min(1.0L, max(0.0L, (long double)coordinate[dimension]));
        }
        centers.push_back(center);
    }
    std::string extra;
    if (output >> extra) reject("trailing output");

    long double face_radius = numeric_limits<long double>::infinity();
    for (const auto& center : centers) {
        face_radius = min(face_radius, center[0]);
        face_radius = min(face_radius, 1.0L - center[0]);
        face_radius = min(face_radius, center[1]);
        face_radius = min(face_radius, 1.0L - center[1]);
        face_radius = min(face_radius, center[2]);
        face_radius = min(face_radius, 1.0L - center[2]);
    }
    long double minimum_squared_distance = numeric_limits<long double>::infinity();
    for (size_t i = 0; i < centers.size(); ++i) {
        for (size_t j = 0; j < i; ++j) {
            long double dx = centers[i][0] - centers[j][0];
            long double dy = centers[i][1] - centers[j][1];
            long double dz = centers[i][2] - centers[j][2];
            minimum_squared_distance = min(minimum_squared_distance, dx * dx + dy * dy + dz * dz);
        }
    }
    long double rho = min(face_radius, 0.5L * sqrtl(minimum_squared_distance));

    long long side = cube_root_ceiling(n);
    long double baseline = round((1.0L / (2.0L * side)) * 1e12L) / 1e12L;
    long double reference = round(powl(4.0L * sqrtl(2.0L) * n, -1.0L / 3.0L) * 1e12L) / 1e12L;
    long double points;
    if (reference <= baseline + 1e-15L) {
        points = (rho + 1e-18L >= reference) ? 60.0L : 0.0L;
    } else {
        long double low = 60.0L * max(0.0L, (rho - baseline) / (reference - baseline));
        if (low <= 60.0L) points = low;
        else points = min(100.0L, 60.0L + logl(rho / reference));
    }
    cout << "POINTS " << points << '\n';
}
