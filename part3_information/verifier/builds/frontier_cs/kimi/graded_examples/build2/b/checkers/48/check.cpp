#include "../common.hpp"
int main(int argc, char **argv) {
    if (argc != 4) return reject();
    try {
        TokenReader input(argv[1]), output(argv[2]);
        long long n;
        if (!input.integer(n) || !input.done() || n < 2 || n > 1000000) return reject();
        if (n > 10000) return reject();
        std::vector<std::array<double,3>> centers(n);
        double radius = std::numeric_limits<double>::infinity();
        for (auto &center : centers) {
            for (double &value : center) {
                if (!output.real(value)) return reject();
                if (value < -1e-12 || value > 1.0 + 1e-12) return reject();
                value = std::max(0.0,std::min(1.0,value));
                radius = std::min(radius,std::min(value,1.0-value));
            }
        }
        if (!output.done()) return reject();
        for (int i = 0; i < n; ++i) for (int j = 0; j < i; ++j) {
            double dx = centers[i][0]-centers[j][0], dy = centers[i][1]-centers[j][1], dz = centers[i][2]-centers[j][2];
            radius = std::min(radius,0.5*std::sqrt(dx*dx+dy*dy+dz*dz));
        }
        long long grid = std::max(1.0,std::ceil(std::cbrt(static_cast<double>(n))));
        while (grid*grid*grid < n) ++grid;
        while ((grid-1)*(grid-1)*(grid-1) >= n) --grid;
        double baseline = 0.5/grid;
        double target = 0.5*std::pow(2.0,1.0/6.0)/std::cbrt(static_cast<double>(n));
        if (target <= baseline + 1e-15) return award(radius + 1e-18 >= target ? 60 : 0);
        double low = 60.0*std::max(0.0,(radius-baseline)/(target-baseline));
        return award(low <= 60 ? low : upper_max(radius,target));
    } catch (...) { return reject(); }
}
