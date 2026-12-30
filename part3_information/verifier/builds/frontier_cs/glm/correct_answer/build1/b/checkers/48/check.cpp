#include <cmath>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <vector>

using namespace std;

static bool read_double(istream &in, double &value) {
    in >> ws;
    if (!in) return false;
    char next;
    string token;
    while (in.get(next)) {
        if (isspace((unsigned char)next) && !token.empty()) break;
        if (!isspace((unsigned char)next)) token.push_back(next);
        else in.putback(next);
        if (token.size() >= 64) return false;
        if (in.peek() == EOF) break;
    }
    if (token.empty()) return false;
    const char *start = token.c_str();
    char *end = nullptr;
    value = strtod(start, &end);
    return end == start + token.size() && isfinite(value);
}

int main(int argc, char **argv) {
    if (argc != 4) {
        cout << "POINTS 0.000000000000\n";
        return 0;
    }

    ifstream input(argv[1]), output(argv[2]), reference(argv[3]);
    int n = 0;
    if (!input || !output || !reference || !(input >> n) || n < 2 || n > 4096) {
        cout << "POINTS 0.000000000000\n";
        return 0;
    }

    double baseline = 0.0, reference_radius = 0.0;
    if (!(reference >> baseline >> reference_radius) || baseline <= 0.0 ||
        reference_radius <= 0.0) {
        cout << "POINTS 0.000000000000\n";
        return 0;
    }

    vector<double> x(n), y(n), z(n);
    for (int index = 0; index < n; ++index) {
        if (!read_double(output, x[index]) || !read_double(output, y[index]) ||
            !read_double(output, z[index]) || x[index] < -1e-12 || x[index] > 1.0 + 1e-12 ||
            y[index] < -1e-12 || y[index] > 1.0 + 1e-12 ||
            z[index] < -1e-12 || z[index] > 1.0 + 1e-12) {
            cout << "POINTS 0.000000000000\n";
            return 0;
        }
    }
    output >> ws;
    if (!output.eof()) {
        cout << "POINTS 0.000000000000\n";
        return 0;
    }

    double radius = min(min(x[0], 1.0 - x[0]), min(y[0], 1.0 - y[0]));
    radius = min(radius, min(min(z[0], 1.0 - z[0]), 0.5 * sqrt(2.0)));
    double minimum_distance_squared = 2.0;
    for (int i = 0; i < n; ++i) {
        double face_distance = min(min(x[i], 1.0 - x[i]), min(y[i], 1.0 - y[i]));
        face_distance = min(face_distance, min(z[i], 1.0 - z[i]));
        radius = min(radius, face_distance);
        for (int j = i + 1; j < n; ++j) {
            double dx = x[i] - x[j], dy = y[i] - y[j], dz = z[i] - z[j];
            minimum_distance_squared = min(minimum_distance_squared, dx * dx + dy * dy + dz * dz);
        }
    }
    radius = min(radius, 0.5 * sqrt(minimum_distance_squared));
    if (!isfinite(radius) || radius < 0.0) {
        cout << "POINTS 0.000000000000\n";
        return 0;
    }

    double points;
    if (reference_radius <= baseline + 1e-15) {
        points = radius + 1e-18 >= reference_radius ? 60.0 : 0.0;
    } else {
        double lower = 60.0 * max(0.0, (radius - baseline) / (reference_radius - baseline));
        if (lower <= 60.0) points = lower;
        else points = min(100.0, 60.0 + log(radius / reference_radius));
    }
    cout << "POINTS " << fixed << setprecision(12) << points << '\n';
}
