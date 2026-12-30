#include "common.hpp"
#include <numbers>
#include <unordered_map>

using namespace std;

static const long double EPS = 1e-7L;

struct Square {
    long double x, y, angle;
    long double cos_v, sin_v;
};

struct PairHash {
    size_t operator()(const pair<long long, long long>& value) const {
        size_t result = hash<long long>{}(value.first);
        result ^= hash<long long>{}(value.second) + 0x9e3779b97f4a7c15ULL + (result << 6) + (result >> 2);
        return result;
    }
};

static const long double BASE_VALUES[] = {
    0, 0, 0, 0, 0, 2.7072L, 0, 0, 0, 0, 3.7071067811865475L,
    0, 0, 0, 0, 0, 0, 4.6756L, 0, 4.885618083164127L, 0,
    0, 0, 0, 0, 0, 5.621320343559643L, 0, 5.82842712474619L, 5.9344L,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 7.0L,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 7.9871L, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 8.65685424949238L, 8.707106781186548L,
    8.822875655532295L, 0, 0, 0, 0, 0, 9.0L, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 9.742640687119286L, 0, 0, 0, 9.949747468305834L
};

static long double comparison_side(int n, unordered_map<int, long double>& memo) {
    auto found = memo.find(n);
    if (found != memo.end()) return found->second;
    if (n <= 100) {
        long double value = BASE_VALUES[n];
        memo.emplace(n, value);
        return value;
    }
    int next = (n + 3) / 4;
    long double value = 2.0L * comparison_side(next, memo);
    memo.emplace(n, value);
    return value;
}

static bool pair_accepted(const Square& a, const Square& b) {
    const long double normals_x[4] = {a.cos_v, -a.sin_v, b.cos_v, -b.sin_v};
    const long double normals_y[4] = {a.sin_v, a.cos_v, b.sin_v, b.cos_v};
    for (int axis = 0; axis < 4; ++axis) {
        long double ux = normals_x[axis], uy = normals_y[axis];
        long double center_a = a.x * ux + a.y * uy;
        long double center_b = b.x * ux + b.y * uy;
        long double half_a = 0.5L * (fabsl(a.cos_v * ux + a.sin_v * uy) +
                                     fabsl(-a.sin_v * ux + a.cos_v * uy));
        long double half_b = 0.5L * (fabsl(b.cos_v * ux + b.sin_v * uy) +
                                     fabsl(-b.sin_v * ux + b.cos_v * uy));
        long double overlap = min(center_a + half_a, center_b + half_b) -
                              max(center_a - half_a, center_b - half_b);
        if (overlap <= EPS) return true;
    }
    return false;
}

int main(int argc, char** argv) {
    if (argc != 4) reject("checker arguments");
    ifstream input(argv[1]);
    ifstream output(argv[2]);
    if (!input || !output) reject("cannot open files");

    long long n;
    next_integer_token(input, n, "square count");
    if (n < 1 || n > 100000) reject("bad input");

    std::string token;
    if (!(output >> token)) reject("missing L");
    long double L;
    {
        double parsed;
        if (!parse_real(token, parsed)) reject("bad L");
        L = parsed;
    }
    vector<Square> squares;
    squares.reserve(n);
    for (long long index = 0; index < n; ++index) {
        double x, y, angle;
        if (!(output >> token) || !parse_real(token, x)) reject("bad x");
        if (!(output >> token) || !parse_real(token, y)) reject("bad y");
        if (!(output >> token) || !parse_real(token, angle)) reject("bad angle");
        if (angle < 0.0 || angle >= 180.0) reject("angle out of range");
        Square square;
        square.x = x;
        square.y = y;
        square.angle = angle;
        long double radians = angle * 3.14159265358979323846264338327950288L / 180.0L;
        square.cos_v = cosl(radians);
        square.sin_v = sinl(radians);
        squares.push_back(square);
    }
    std::string extra;
    if (output >> extra) reject("trailing output");

    for (const Square& square : squares) {
        long double half_width = 0.5L * (fabsl(square.cos_v) + fabsl(square.sin_v));
        if (square.x - half_width < -EPS || square.x + half_width > L + EPS ||
            square.y - half_width < -EPS || square.y + half_width > L + EPS) {
            reject("square outside container");
        }
    }

    const long double grid_cell_size = 1.5L;
    unordered_map<pair<long long, long long>, vector<int>, PairHash> buckets;
    buckets.reserve(squares.size() * 2);
    for (size_t i = 0; i < squares.size(); ++i) {
        const long long ix = static_cast<long long>(floorl(squares[i].x / grid_cell_size));
        const long long iy = static_cast<long long>(floorl(squares[i].y / grid_cell_size));
        for (long long dx = -1; dx <= 1; ++dx) {
            for (long long dy = -1; dy <= 1; ++dy) {
                auto found = buckets.find({ix + dx, iy + dy});
                if (found == buckets.end()) continue;
                for (int j : found->second) {
                    if (!pair_accepted(squares[i], squares[static_cast<size_t>(j)])) {
                        reject("squares overlap");
                    }
                }
            }
        }
        buckets[{ix, iy}].push_back(static_cast<int>(i));
    }

    long long root = sqrtl((long double)n);
    long double points;
    if (root * root == n) {
        points = (L <= (long double)root + 1e-12L) ? 100.0L : 0.0L;
    } else {
        unordered_map<int, long double> memo;
        long double reference = comparison_side(static_cast<int>(n), memo);
        long double low = 60.0L * reference / L;
        if (low <= 60.0L) points = low;
        else points = min(100.0L, 60.0L + logl(reference / L));
    }
    cout << "POINTS " << points << '\n';
}
