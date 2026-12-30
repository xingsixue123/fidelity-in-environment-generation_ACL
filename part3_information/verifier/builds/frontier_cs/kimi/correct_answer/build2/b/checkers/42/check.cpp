#include "../common.hpp"
#include <numeric>
#include <vector>

struct Square {
    double x, y, angle, c, s, h;
};

struct Node {
    int index, left = -1, right = -1;
    double min_x, max_x, min_y, max_y;
};

class KDTree {
    const std::vector<Square> &squares;
    std::vector<Node> nodes;

    int build(std::vector<int> &indices, int begin, int end, int depth) {
        if (begin == end) return -1;
        int middle = begin + (end - begin) / 2;
        bool by_x = depth % 2 == 0;
        std::nth_element(indices.begin() + begin, indices.begin() + middle, indices.begin() + end,
                         [&](int a, int b) {
                             if (by_x) return squares[a].x < squares[b].x;
                             return squares[a].y < squares[b].y;
                         });
        int id = nodes.size();
        nodes.push_back(Node());
        nodes[id].index = indices[middle];
        int left = build(indices, begin, middle, depth + 1);
        int right = build(indices, middle + 1, end, depth + 1);
        nodes[id].left = left;
        nodes[id].right = right;
        const Square &p = squares[nodes[id].index];
        nodes[id].min_x = nodes[id].max_x = p.x;
        nodes[id].min_y = nodes[id].max_y = p.y;
        for (int child : {left, right}) if (child >= 0) {
            nodes[id].min_x = std::min(nodes[id].min_x, nodes[child].min_x);
            nodes[id].max_x = std::max(nodes[id].max_x, nodes[child].max_x);
            nodes[id].min_y = std::min(nodes[id].min_y, nodes[child].min_y);
            nodes[id].max_y = std::max(nodes[id].max_y, nodes[child].max_y);
        }
        return id;
    }

    static bool separated(const Square &a, const Square &b) {
        constexpr double EPS = 1e-7;
        double dx = b.x - a.x, dy = b.y - a.y;
        auto overlap = [&](double ax, double ay) {
            double distance = std::abs(dx * ax + dy * ay);
            double ra = 0.5 * (std::abs(a.c * ax + a.s * ay) + std::abs(-a.s * ax + a.c * ay));
            double rb = 0.5 * (std::abs(b.c * ax + b.s * ay) + std::abs(-b.s * ax + b.c * ay));
            return ra + rb - distance;
        };
        return overlap(a.c, a.s) <= EPS || overlap(-a.s, a.c) <= EPS ||
               overlap(b.c, b.s) <= EPS || overlap(-b.s, b.c) <= EPS;
    }

    bool query(int node, int sought, double min_x, double max_x, double min_y, double max_y) const {
        if (node < 0 || nodes[node].max_x < min_x || nodes[node].min_x > max_x ||
            nodes[node].max_y < min_y || nodes[node].min_y > max_y) return false;
        int index = nodes[node].index;
        if (index != sought && squares[index].x >= min_x && squares[index].x <= max_x &&
            squares[index].y >= min_y && squares[index].y <= max_y &&
            !separated(squares[sought], squares[index])) return true;
        return query(nodes[node].left, sought, min_x, max_x, min_y, max_y) ||
               query(nodes[node].right, sought, min_x, max_x, min_y, max_y);
    }

public:
    explicit KDTree(const std::vector<Square> &values) : squares(values) {
        nodes.reserve(values.size());
        std::vector<int> indices(values.size());
        std::iota(indices.begin(), indices.end(), 0);
        root = build(indices, 0, indices.size(), 0);
    }

    int root;

    bool has_overlap(int index) const {
        constexpr double RANGE = 1.4142135623730951 + 3e-7;
        const Square &p = squares[index];
        return query(root, index, p.x - RANGE, p.x + RANGE, p.y - RANGE, p.y + RANGE);
    }
};

int main(int argc, char **argv) {
    try {
        if (argc != 4) return points(0);
        Tokens input(argv[1]), output(argv[2]);
        long long n;
        if (!input.open() || !output.open() || !input.integer(n) || n < 1 || n > 100000) return points(0);
        double side;
        if (!output.real(side) || !std::isfinite(side) || side <= 0) return points(0);
        std::vector<Square> squares(n);
        constexpr double EPS = 1e-7;
        constexpr double PI = 3.141592653589793238462643383279502884;
        for (long long i = 0; i < n; ++i) {
            Square &p = squares[i];
            if (!output.real(p.x) || !output.real(p.y) || !output.real(p.angle) ||
                !std::isfinite(p.x) || !std::isfinite(p.y) || !std::isfinite(p.angle) ||
                p.angle < 0 || p.angle >= 180) return points(0);
            double radians = p.angle * PI / 180.0;
            p.c = std::cos(radians);
            p.s = std::sin(radians);
            p.h = 0.5 * (std::abs(p.c) + std::abs(p.s));
            if (p.x - p.h < -EPS || p.x + p.h > side + EPS ||
                p.y - p.h < -EPS || p.y + p.h > side + EPS) return points(0);
        }
        if (!output.finished()) return points(0);
        KDTree tree(squares);
        for (long long i = 0; i < n; ++i) if (tree.has_overlap(i)) return points(0);

        long long root = std::llround(std::sqrt(static_cast<double>(n)));
        if (root * root == n) return points(side <= std::sqrt(static_cast<double>(n)) + 1e-12 ? 100 : 0);
        std::ifstream reference(argv[3]);
        double target;
        if (!(reference >> target) || target <= 0) return points(0);
        if (side == 0) return points(100);
        return points(minimize_score(side, target, 60.0 * target / side));
    } catch (...) {
        return points(0);
    }
}
