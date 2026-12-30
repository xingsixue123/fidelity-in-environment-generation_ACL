#include "../common.hpp"

#include <array>
#include <map>
#include <utility>
#include <vector>

using checker::Tokens;

struct Square {
    double x, y, angle;
    double cosine, sine;
    double radiusX, radiusY;
};

using Cell = std::pair<long double, long double>;

static bool separated(const Square& a, const Square& b) {
    constexpr double eps = 1e-7;
    if (std::abs(a.x - b.x) >= a.radiusX + b.radiusX - eps) return true;
    if (std::abs(a.y - b.y) >= a.radiusY + b.radiusY - eps) return true;
    double dx = b.x - a.x, dy = b.y - a.y;
    const std::array<std::array<double, 2>, 4> axes{{
        {a.cosine, a.sine}, {-a.sine, a.cosine},
        {b.cosine, b.sine}, {-b.sine, b.cosine}
    }};
    for (const auto& axis : axes) {
        double nx = axis[0], ny = axis[1];
        double radiusA = 0.5 * (std::abs(a.cosine * nx + a.sine * ny) +
                                std::abs(-a.sine * nx + a.cosine * ny));
        double radiusB = 0.5 * (std::abs(b.cosine * nx + b.sine * ny) +
                                std::abs(-b.sine * nx + b.cosine * ny));
        double overlap = radiusA + radiusB - std::abs(dx * nx + dy * ny);
        if (overlap <= eps) return true;
    }
    return false;
}

static long double comparisonSide(int n) {
    static const std::map<int, long double> recorded = {
        {5, 2.7072L}, {10, 3.7071067811865475L}, {17, 4.6756L},
        {19, 4.885618083164127L}, {26, 5.621320343559643L},
        {28, 5.82842712474619L}, {29, 5.9344L}, {44, 7.0L},
        {55, 7.9871L}, {66, 8.65685424949238L},
        {67, 8.707106781186548L}, {68, 8.822875655532295L},
        {74, 9.0L}, {85, 9.742640687119286L}, {89, 9.949747468305834L}
    };
    long double multiplier = 1;
    while (true) {
        auto it = recorded.find(n);
        if (it != recorded.end()) return multiplier * it->second;
        if (n <= 100) return -1;
        n = (n + 3) / 4;
        multiplier *= 2;
    }
}

int main(int argc, char** argv) {
    if (argc < 3) return checker::reject("arguments");
    std::ifstream input(argv[1]);
    int n;
    if (!(input >> n) || n < 1) return checker::reject("input");
    Tokens output(argv[2]);
    double container;
    if (!output.real(container) || container <= 0) return checker::reject("container");
    std::vector<Square> squares(n);
    constexpr double eps = 1e-7;
    constexpr double pi = 3.141592653589793238462643383279502884;
    for (int i = 0; i < n; ++i) {
        Square& s = squares[i];
        if (!output.real(s.x) || !output.real(s.y) || !output.real(s.angle))
            return checker::reject("square format");
        if (s.angle < 0 || s.angle >= 180) return checker::reject("angle");
        double radians = s.angle * pi / 180;
        s.cosine = std::cos(radians);
        s.sine = std::sin(radians);
        s.radiusX = 0.5 * (std::abs(s.cosine) + std::abs(s.sine));
        s.radiusY = s.radiusX;
        if (s.x - s.radiusX < -eps || s.y - s.radiusY < -eps ||
            s.x + s.radiusX > container + eps || s.y + s.radiusY > container + eps)
            return checker::reject("containment");
    }
    if (!output.done()) return checker::reject("trailing content");

    constexpr long double cellSize = 1.5L;
    std::map<Cell, std::vector<int>> grid;
    for (int i = 0; i < n; ++i) {
        long double cellX = std::floor(static_cast<long double>(squares[i].x) / cellSize);
        long double cellY = std::floor(static_cast<long double>(squares[i].y) / cellSize);
        std::vector<Cell> neighbors;
        for (int dx = -1; dx <= 1; ++dx) {
            for (int dy = -1; dy <= 1; ++dy) neighbors.push_back({cellX + dx, cellY + dy});
        }
        std::sort(neighbors.begin(), neighbors.end());
        neighbors.erase(std::unique(neighbors.begin(), neighbors.end()), neighbors.end());
        for (const Cell& cell : neighbors) {
            auto found = grid.find(cell);
            if (found == grid.end()) continue;
            for (int j : found->second) {
                if (!separated(squares[i], squares[j])) return checker::reject("overlap");
            }
        }
        grid[{cellX, cellY}].push_back(i);
    }

    long long root = std::llround(std::sqrt(static_cast<long double>(n)));
    while (root * root < n) ++root;
    while (root * root > n) --root;
    if (root * root == n)
        return checker::award(container <= static_cast<long double>(root) + 1e-12L ? 100 : 0);
    long double reference = comparisonSide(n);
    if (reference <= 0) return checker::reject("missing comparison");
    long double lower = 60 * reference / container;
    return checker::award(checker::logarithmicScore(container, reference, lower, false));
}
