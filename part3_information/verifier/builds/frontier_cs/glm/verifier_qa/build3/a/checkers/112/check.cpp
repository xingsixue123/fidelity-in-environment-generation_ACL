#include "../scoring.hpp"
#include <fstream>
#include <string>
#include <vector>

using namespace std;

int main(int argc, char** argv) {
    try {
        if (argc != 4) throw GraderError("checker arguments");
        ifstream input(argv[1]), output(argv[2]), reference(argv[3]);
        if (!input || !output || !reference) throw GraderError("cannot open input/output/reference");
        Reader in(input, 1 << 10), out(output, 8 << 20), ref(reference, 1 << 12);
        long long n = in.next_ll(2, 1000);
        double claimed = out.next_double();
        vector<double> x(n), y(n), z(n);
        for (long long i = 0; i < n; i++) {
            x[i] = out.next_double();
            y[i] = out.next_double();
            z[i] = out.next_double();
        }
        out.expect_eof();
        for (long long i = 0; i < n; i++) {
            double radius2 = x[i] * x[i] + y[i] * y[i] + z[i] * z[i];
            if (radius2 > 1.0 + 1e-9 * max(1.0, radius2)) throw OutputError("point outside sphere");
        }
        double actual = numeric_limits<double>::infinity();
        for (long long i = 0; i < n; i++) {
            for (long long j = i + 1; j < n; j++) {
                double dx = x[i] - x[j], dy = y[i] - y[j], dz = z[i] - z[j];
                actual = min(actual, sqrt(dx*dx + dy*dy + dz*dz));
            }
        }
        if (n == 1) actual = 0;
        double tolerance = 1e-6 * max({1.0, abs(claimed), abs(actual)});
        if (abs(claimed - actual) > tolerance) throw OutputError("claimed minimum distance mismatch");

        string token;
        if (!ref.next(token)) throw GraderError("missing reference distance");
        double R = 0;
        size_t pos = 0;
        try {
            R = stod(token, &pos);
        } catch (...) {
            throw GraderError("bad reference distance");
        }
        if (pos != token.size() || !isfinite(R) || R <= 0) throw GraderError("bad reference distance");
        double low = 60.0 * claimed / R;
        double points;
        if (low <= 60) points = low;
        else points = min(100.0, 60.0 + log(claimed / R));
        print_points(points);
    } catch (const OutputError& e) {
        cerr << "invalid: " << e.what() << '\n';
        print_points(0);
    } catch (const exception& e) {
        cerr << "grader error: " << e.what() << '\n';
        return 2;
    }
}
