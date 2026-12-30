#include "../common.hpp"
using namespace std;
using checker::Reader;

int main(int argc, char **argv) {
    try {
        if (argc < 4) return checker::finish(0);
        Reader input(argv[1]), output(argv[2]), reference(argv[3]);
        int n;
        if (!input.integer(n) || n < 2 || n > 1000) return checker::finish(0);
        long double claimed, stored;
        if (!reference.real(stored) || stored <= 0) return checker::finish(0, "bad reference");
        if (!output.real(claimed) || claimed < 0) return checker::finish(0, "invalid claimed distance");
        vector<array<long double,3>> points(n);
        for (auto &point : points) {
            long double norm = 0;
            for (long double &coordinate : point) {
                if (!output.real(coordinate)) return checker::finish(0, "invalid coordinate");
                norm += coordinate * coordinate;
            }
            if (!std::isfinite(norm) || norm > 1.0L + 1e-9L)
                return checker::finish(0, "point outside unit sphere");
        }
        if (!output.finished()) return checker::finish(0, "trailing output");
        long double minimum = numeric_limits<long double>::infinity();
        for (int i = 0; i < n; ++i) for (int j = i + 1; j < n; ++j) {
            long double squared = 0;
            for (int d = 0; d < 3; ++d) {
                long double delta = points[i][d] - points[j][d];
                squared += delta * delta;
            }
            minimum = min(minimum, squared);
        }
        long double actual = sqrt(max(0.0L, minimum));
        if (fabs(claimed - actual) > 1e-6L * max(1.0L, fabsl(actual)))
            return checker::finish(0, "claimed distance does not match placement");
        long double low = 60.0L * claimed / stored;
        double score = low <= 60 ? max(0.0L, low)
                                 : min(100.0L, 60.0L + log(claimed / stored));
        return checker::finish(score);
    } catch (const exception &error) { return checker::finish(0, error.what()); }
      catch (...) { return checker::finish(0); }
}
