#include "../common.hpp"
struct Square {
    double x, y, cosine, sine;
};
struct Key {
    uint64_t x, y;
    bool operator==(const Key &other) const { return x == other.x && y == other.y; }
};
struct KeyHash {
    size_t operator()(const Key &key) const {
        uint64_t h = key.x ^ (key.y + 0x9e3779b97f4a7c15ULL + (key.x << 6) + (key.x >> 2));
        h ^= h >> 30; h *= 0xbf58476d1ce4e5b9ULL; h ^= h >> 27;
        return static_cast<size_t>(h);
    }
};
static uint64_t bits(double value) { uint64_t result; std::memcpy(&result, &value, sizeof(result)); return result; }
static bool separated(const Square &a, const Square &b) {
    constexpr double EPS = 1e-7;
    double dx = b.x - a.x, dy = b.y - a.y;
    double axes[4][2] = {{a.cosine,a.sine},{-a.sine,a.cosine},{b.cosine,b.sine},{-b.sine,b.cosine}};
    for (auto &axis : axes) {
        double ra = 0.5 * (std::abs(axis[0]*a.cosine + axis[1]*a.sine) +
                           std::abs(axis[0]*(-a.sine) + axis[1]*a.cosine));
        double rb = 0.5 * (std::abs(axis[0]*b.cosine + axis[1]*b.sine) +
                           std::abs(axis[0]*(-b.sine) + axis[1]*b.cosine));
        if (std::abs(dx*axis[0] + dy*axis[1]) >= ra + rb - EPS) return true;
    }
    return false;
}
int main(int argc, char **argv) {
    if (argc != 4) return reject();
    try {
        TokenReader input(argv[1]), output(argv[2]), reference(argv[3]);
        long long n;
        double side, comparison;
        if (!input.integer(n) || !input.done() || n < 1 || n > 100000) return reject();
        long long root = std::llround(std::sqrt(static_cast<double>(n)));
        bool exactSquare=root*root==n;
        comparison=1;
        if (!exactSquare && (!reference.real(comparison) || !(comparison > 0))) return reject();
        if (!output.real(side) || !(side > 0)) return reject();
        std::vector<Square> squares;
        squares.reserve(n);
        constexpr double EPS = 1e-7;
        constexpr double PI = 3.141592653589793238462643383279502884;
        constexpr double CELL = 1.4142145623730951;
        std::unordered_map<Key,std::vector<int>,KeyHash> grid;
        grid.reserve(static_cast<size_t>(n * 1.3 + 10));
        for (int i = 0; i < n; ++i) {
            double x, y, angle;
            if (!output.real(x) || !output.real(y) || !output.real(angle) ||
                angle < 0 || angle >= 180) return reject();
            double radians = angle * PI / 180.0;
            Square current{x,y,std::cos(radians),std::sin(radians)};
            double extent = 0.5 * (std::abs(current.cosine) + std::abs(current.sine));
            if (x < extent - EPS || y < extent - EPS || x > side - extent + EPS || y > side - extent + EPS) return reject();
            double gx = std::floor(x / CELL), gy = std::floor(y / CELL);
            if (gx==0) gx=0; if (gy==0) gy=0;
            std::vector<Key> keys;
            for (int dx = -1; dx <= 1; ++dx) for (int dy = -1; dy <= 1; ++dy) {
                Key key{bits(gx + dx),bits(gy + dy)};
                if (std::find(keys.begin(),keys.end(),key) == keys.end()) keys.push_back(key);
                auto found = grid.find(key);
                if (found == grid.end()) continue;
                if (found->second.size() > 128) return reject();
                for (int other : found->second) {
                    double cx = x - squares[other].x, cy = y - squares[other].y;
                    if (cx*cx + cy*cy <= 2.000001 && !separated(current,squares[other])) return reject();
                }
            }
            Key own{bits(gx),bits(gy)};
            auto &bucket = grid[own];
            if (bucket.size() > 128) return reject();
            bucket.push_back(i);
            squares.push_back(current);
        }
        if (!output.done()) return reject();
        if (exactSquare) return award(side <= std::sqrt(static_cast<double>(n)) + 1e-12 ? 100 : 0);
        double low = 60.0 * comparison / side;
        return award(low <= 60.0 ? low : upper_min(side,comparison));
    } catch (...) { return reject(); }
}
