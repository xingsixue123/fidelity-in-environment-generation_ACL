#include <algorithm>
#include <array>
#include <cmath>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <string>
#include <vector>

struct Square {
    double x, y, angle;
    std::array<std::array<double, 2>, 4> corners;
};

Square make_square(double x, double y, double degrees) {
    double radians = degrees * M_PI / 180.0;
    double cosine = std::cos(radians), sine = std::sin(radians);
    Square square{x, y, degrees, {}};
    const double dx[4] = {-0.5, 0.5, 0.5, -0.5};
    const double dy[4] = {-0.5, -0.5, 0.5, 0.5};
    for (int i = 0; i < 4; ++i) {
        square.corners[i][0] = x + dx[i] * cosine - dy[i] * sine;
        square.corners[i][1] = y + dx[i] * sine + dy[i] * cosine;
    }
    return square;
}

void projections(const Square &square, double ax, double ay, double &lo,
                 double &hi) {
    lo = hi = square.corners[0][0] * ax + square.corners[0][1] * ay;
    for (int i = 1; i < 4; ++i) {
        double value = square.corners[i][0] * ax + square.corners[i][1] * ay;
        lo = std::min(lo, value);
        hi = std::max(hi, value);
    }
}

bool separated(const Square &a, const Square &b, double epsilon) {
    double axes[4][2] = {
        {a.corners[1][0] - a.corners[0][0], a.corners[1][1] - a.corners[0][1]},
        {a.corners[3][0] - a.corners[0][0], a.corners[3][1] - a.corners[0][1]},
        {b.corners[1][0] - b.corners[0][0], b.corners[1][1] - b.corners[0][1]},
        {b.corners[3][0] - b.corners[0][0], b.corners[3][1] - b.corners[0][1]}};
    for (const auto &axis : axes) {
        double alo, ahi, blo, bhi;
        projections(a, axis[0], axis[1], alo, ahi);
        projections(b, axis[0], axis[1], blo, bhi);
        if (ahi <= blo + epsilon || bhi <= alo + epsilon) return true;
    }
    return false;
}

int main(int argc, char **argv) {
    if (argc != 4) {
        std::cout << "POINTS 0\n";
        return 0;
    }
    std::ifstream input(argv[1]), output(argv[2]), reference(argv[3]);
    if (!input || !output || !reference) {
        std::cout << "POINTS 0\n";
        return 0;
    }
    long long count;
    double stored;
    if (!(input >> count) || !(reference >> stored) || stored <= 0.0) {
        std::cout << "POINTS 0\n";
        return 0;
    }
    double claimed;
    if (!(output >> claimed) || !std::isfinite(claimed) || claimed <= 0.0 ||
        count < 1) {
        std::cout << "POINTS 0\n";
        return 0;
    }

    std::vector<Square> squares;
    squares.reserve(count);
    const double epsilon = 1e-7;
    for (long long i = 0; i < count; ++i) {
        double x, y, angle;
        if (!(output >> x >> y >> angle) || !std::isfinite(x) ||
            !std::isfinite(y) || !std::isfinite(angle) || !(angle >= 0.0) ||
            !(angle < 180.0)) {
            std::cout << "POINTS 0\n";
            return 0;
        }
        squares.push_back(make_square(x, y, angle));
        for (const auto &corner : squares.back().corners) {
            if (corner[0] < -epsilon || corner[0] > claimed + epsilon ||
                corner[1] < -epsilon || corner[1] > claimed + epsilon) {
                std::cout << "POINTS 0\n";
                return 0;
            }
        }
    }
    std::string extra;
    if (output >> extra) {
        std::cout << "POINTS 0\n";
        return 0;
    }
    for (size_t i = 0; i < squares.size(); ++i) {
        for (size_t j = i + 1; j < squares.size(); ++j) {
            if (!separated(squares[i], squares[j], epsilon)) {
                std::cout << "POINTS 0\n";
                return 0;
            }
        }
    }

    double points;
    long long integer_root = (long long)std::sqrt((double)count);
    while (integer_root * integer_root < count) ++integer_root;
    while (integer_root * integer_root > count) --integer_root;
    if (count > 0 && integer_root * integer_root == count) {
        points = claimed <= std::sqrt((double)count) + 1e-12 ? 100.0 : 0.0;
    } else {
        double low = 60.0 * stored / claimed;
        if (low <= 60.0) {
            points = std::max(0.0, low);
        } else {
            points = std::min(100.0, 60.0 + std::log(stored / claimed));
        }
    }
    std::cout << std::fixed << std::setprecision(12) << "POINTS " << points
              << '\n';
    return 0;
}
