#include "../common.hpp"
#include <set>

using checker::Tokens;
constexpr double EPS = 1e-7;

struct Square {
    double x, y, cosine, sine;
    double minX, maxX, minY, maxY;
};

double projectionRadius(const Square &square, double ax, double ay) {
    double ux = square.cosine, uy = square.sine;
    double vx = -square.sine, vy = square.cosine;
    return 0.5 * (std::abs(ux * ax + uy * ay) + std::abs(vx * ax + vy * ay));
}

bool separated(const Square &a, const Square &b) {
    const double axes[4][2] = {
        {a.cosine, a.sine}, {-a.sine, a.cosine},
        {b.cosine, b.sine}, {-b.sine, b.cosine}
    };
    for (const auto &axis : axes) {
        double ax = axis[0], ay = axis[1];
        double ac = a.x * ax + a.y * ay;
        double bc = b.x * ax + b.y * ay;
        double ar = projectionRadius(a, ax, ay);
        double br = projectionRadius(b, ax, ay);
        double overlap = std::min(ac + ar, bc + br) - std::max(ac - ar, bc - br);
        if (overlap <= EPS) return true;
    }
    return false;
}

double run(const char *inputPath, const char *outputPath, const char *referencePath) {
    std::ifstream input(inputPath);
    long long n;
    if (!(input >> n)) return 0;
    std::ifstream reference(referencePath);
    double comparison;
    if (!(reference >> comparison)) return 0;

    Tokens output(outputPath);
    double side;
    if (!output.real(side) || !(side > 0)) return 0;
    std::vector<Square> squares(n);
    for (long long i = 0; i < n; ++i) {
        double angle;
        Square &square = squares[i];
        if (!output.real(square.x) || !output.real(square.y) || !output.real(angle)) return 0;
        if (!(angle >= 0 && angle < 180)) return 0;
        double radians = angle * std::acos(-1.0) / 180.0;
        square.cosine = std::cos(radians);
        square.sine = std::sin(radians);
        double half = 0.5 * (std::abs(square.cosine) + std::abs(square.sine));
        square.minX = square.x - half;
        square.maxX = square.x + half;
        square.minY = square.y - half;
        square.maxY = square.y + half;
        if (square.minX < -EPS || square.minY < -EPS || square.maxX > side + EPS || square.maxY > side + EPS) return 0;
    }
    if (!output.done()) return 0;

    std::vector<int> order(n);
    for (int i = 0; i < n; ++i) order[i] = i;
    std::sort(order.begin(), order.end(), [&](int a, int b) {
        if (squares[a].minX != squares[b].minX) return squares[a].minX < squares[b].minX;
        return a < b;
    });
    using Active = std::set<std::pair<double, int>>;
    Active active;
    std::vector<Active::iterator> iterators(n);
    std::vector<unsigned char> inserted(n, 0);
    std::size_t expired = 0;
    for (int current : order) {
        const Square &a = squares[current];
        while (expired < order.size() && squares[order[expired]].minX <= a.minX) {
            int previous = order[expired++];
            if (inserted[previous] && squares[previous].maxX + EPS < a.minX) {
                active.erase(iterators[previous]);
            }
        }
        auto it = active.lower_bound({a.minY - std::sqrt(2.0) - EPS, -1});
        for (; it != active.end() && it->first <= a.maxY + EPS; ++it) {
            const Square &b = squares[it->second];
            if (b.maxX + EPS >= a.minX && b.maxY + EPS >= a.minY && a.maxY + EPS >= b.minY && !separated(a, b)) return 0;
        }
        iterators[current] = active.insert({a.minY, current}).first;
        inserted[current] = 1;
    }

    long long root = std::llround(std::sqrt(static_cast<double>(n)));
    if (root * root == n) return side <= std::sqrt(static_cast<double>(n)) + 1e-12 ? 100.0 : 0.0;
    double low = 60.0 * comparison / side;
    if (low <= 60.0) return low;
    return std::min(100.0, 60.0 + std::log(comparison / side));
}

int main(int argc, char **argv) { return checker::entry(argc, argv, run); }
