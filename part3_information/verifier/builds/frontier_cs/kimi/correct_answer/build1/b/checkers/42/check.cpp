#include "../checker_common.h"
#include <set>

using namespace std;
using checker::Input;

struct Square {
    double x, y, cosine, sine;
};

static bool separated(const Square &a, const Square &b) {
    constexpr double eps = 1e-7;
    double dx = b.x - a.x, dy = b.y - a.y;
    auto overlap = [&](double ax, double ay) {
        double distance = abs(dx * ax + dy * ay);
        double radius_a = 0.5 * (abs(a.cosine * ax + a.sine * ay) +
                                 abs(-a.sine * ax + a.cosine * ay));
        double radius_b = 0.5 * (abs(b.cosine * ax + b.sine * ay) +
                                 abs(-b.sine * ax + b.cosine * ay));
        return radius_a + radius_b - distance;
    };
    return overlap(a.cosine, a.sine) <= eps || overlap(-a.sine, a.cosine) <= eps ||
           overlap(b.cosine, b.sine) <= eps || overlap(-b.sine, b.cosine) <= eps;
}

int main(int argc, char **argv) {
    if (argc != 4) return checker::result(0, "bad checker invocation");
    Input input(argv[1]), output(argv[2]);
    int n;
    if (!input.integer(n) || n < 1 || n > 100000) return checker::result(0, "bad input");
    double side;
    if (!output.real(side) || !(side > 0)) return checker::result(0, "bad side length");
    constexpr double eps = 1e-7;
    constexpr double pi = 3.141592653589793238462643383279502884;
    vector<Square> squares(n);
    vector<int> order(n);
    for (int i = 0; i < n; ++i) {
        double angle;
        if (!output.real(squares[i].x) || !output.real(squares[i].y) || !output.real(angle) ||
            angle < 0 || angle >= 180)
            return checker::result(0, "bad square");
        double radians = angle * pi / 180.0;
        squares[i].cosine = cos(radians);
        squares[i].sine = sin(radians);
        double half = 0.5 * (abs(squares[i].cosine) + abs(squares[i].sine));
        if (squares[i].x - half < -eps || squares[i].x + half > side + eps ||
            squares[i].y - half < -eps || squares[i].y + half > side + eps)
            return checker::result(0, "square outside container");
        order[i] = i;
    }
    if (!output.done()) return checker::result(0, "extra output");
    sort(order.begin(), order.end(), [&](int a, int b) {
        if (squares[a].x != squares[b].x) return squares[a].x < squares[b].x;
        return a < b;
    });
    const double reach = sqrt(2.0) + 2e-7;
    set<pair<double, int>> active;
    size_t remove_at = 0;
    for (size_t position = 0; position < order.size(); ++position) {
        int index = order[position];
        double x = squares[index].x, y = squares[index].y;
        while (remove_at < position && squares[order[remove_at]].x < x - reach) {
            active.erase({squares[order[remove_at]].y, order[remove_at]});
            ++remove_at;
        }
        auto it = active.lower_bound({y - reach, -1});
        for (; it != active.end() && it->first <= y + reach; ++it)
            if (!separated(squares[index], squares[it->second]))
                return checker::result(0, "overlapping squares");
        active.insert({y, index});
    }
    long long root = llround(sqrt(static_cast<double>(n)));
    if (root * root == n)
        return checker::result(side <= sqrt(static_cast<double>(n)) + 1e-12 ? 100 : 0);
    Input reference(argv[3]);
    double target;
    if (!reference.real(target) || !(target > 0)) return checker::result(0, "bad reference");
    double low = 60.0 * target / side;
    return checker::result(checker::logarithmic_score(low, target / side));
}
