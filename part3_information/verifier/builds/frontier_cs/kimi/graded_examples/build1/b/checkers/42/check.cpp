#include <bits/stdc++.h>
using namespace std;

struct Square {
    double x, y, angle;
    array<array<double,2>,4> vertex;
};

static void project(const Square &square, double ax, double ay, double &low, double &high) {
    low = high = square.vertex[0][0] * ax + square.vertex[0][1] * ay;
    for (int i = 1; i < 4; ++i) {
        double value = square.vertex[i][0] * ax + square.vertex[i][1] * ay;
        low = min(low, value);
        high = max(high, value);
    }
}

static bool separated(const Square &a, const Square &b) {
    const double axes[4][2] = {
        {a.vertex[1][0]-a.vertex[0][0], a.vertex[1][1]-a.vertex[0][1]},
        {a.vertex[2][0]-a.vertex[1][0], a.vertex[2][1]-a.vertex[1][1]},
        {b.vertex[1][0]-b.vertex[0][0], b.vertex[1][1]-b.vertex[0][1]},
        {b.vertex[2][0]-b.vertex[1][0], b.vertex[2][1]-b.vertex[1][1]}
    };
    for (auto &axis : axes) {
        double length = hypot(axis[0], axis[1]);
        double ax = axis[0] / length, ay = axis[1] / length;
        double al, ah, bl, bh;
        project(a, ax, ay, al, ah);
        project(b, ax, ay, bl, bh);
        if (ah - bl <= 1e-7 || bh - al <= 1e-7) return true;
    }
    return false;
}

struct Cell {
    long long x, y;
    bool operator==(const Cell &other) const { return x == other.x && y == other.y; }
};

struct CellHash {
    size_t operator()(Cell cell) const {
        unsigned long long x = cell.x, y = cell.y;
        return (x * 0x9e3779b97f4a7c15ULL) ^ (y + 0xbf58476d1ce4e5b9ULL + (x << 6) + (x >> 2));
    }
};

int main(int argc, char **argv) {
    double points = 0;
    try {
        if (argc != 4) throw 0;
        ifstream input(argv[1]);
        int n;
        if (!(input >> n) || n < 1 || n > 100000) throw 0;
        double reference = 0;
        ifstream reference_file(argv[3]);
        reference_file >> reference;
        ifstream output(argv[2]);
        string token;
        auto real = [&](double &value) {
            if (!(output >> token) || token.size() > 1000) return false;
            char *end = nullptr;
            errno = 0;
            value = strtod(token.c_str(), &end);
            return end != token.c_str() && *end == 0 && isfinite(value);
        };
        double side;
        if (!real(side) || side < 0) throw 0;
        vector<Square> squares(n);
        for (int i = 0; i < n; ++i) {
            if (!real(squares[i].x) || !real(squares[i].y) || !real(squares[i].angle)) throw 0;
            if (squares[i].angle < 0 || squares[i].angle >= 180) throw 0;
            double radians = squares[i].angle * acos(-1.0) / 180.0;
            double c = cos(radians), s = sin(radians);
            double extent = (abs(c) + abs(s)) / 2;
            if (squares[i].x - extent < -1e-7 || squares[i].y - extent < -1e-7 ||
                squares[i].x + extent > side + 1e-7 || squares[i].y + extent > side + 1e-7) throw 0;
            int index = 0;
            for (auto [sx, sy] : vector<pair<int,int>>{{-1,-1},{1,-1},{1,1},{-1,1}}) {
                double local_x = sx * 0.5, local_y = sy * 0.5;
                squares[i].vertex[index++] = {squares[i].x + c * local_x - s * local_y,
                                               squares[i].y + s * local_x + c * local_y};
            }
        }
        if (output >> token) throw 0;
        const double cell_size = sqrt(2.0) + 2e-7;
        unordered_map<Cell, vector<int>, CellHash> buckets;
        buckets.reserve(n * 2 + 1);
        for (int i = 0; i < n; ++i) {
            double raw_x = floor(squares[i].x / cell_size);
            double raw_y = floor(squares[i].y / cell_size);
            if (raw_x < -2e18 || raw_x > 2e18 || raw_y < -2e18 || raw_y > 2e18) throw 0;
            long long x = raw_x, y = raw_y;
            for (long long dx = -1; dx <= 1; ++dx) for (long long dy = -1; dy <= 1; ++dy) {
                auto found = buckets.find({x + dx, y + dy});
                if (found == buckets.end()) continue;
                for (int j : found->second) if (!separated(squares[i], squares[j])) throw 0;
            }
            buckets[{x, y}].push_back(i);
        }
        long long root = sqrt((long double)n);
        bool exact_square = root * root == n;
        if (exact_square) points = side <= sqrt((double)n) + 1e-12 ? 100 : 0;
        else {
            if (!(reference > 0) || !isfinite(reference)) throw 0;
            if (side == 0) points = 100;
            else {
                double low = 60.0 * reference / side;
                points = low <= 60 ? low : min(100.0, 60.0 + log(reference / side));
            }
        }
    } catch (...) { points = 0; }
    printf("POINTS %.6f\n", points);
    return 0;
}
