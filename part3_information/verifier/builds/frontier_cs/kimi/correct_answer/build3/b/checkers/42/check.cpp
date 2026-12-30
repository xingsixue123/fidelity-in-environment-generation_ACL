#include <bits/stdc++.h>
using namespace std;

static int finish(double points) {
    if (!isfinite(points)) points = 0;
    cout << "POINTS " << setprecision(12) << max(0.0, min(100.0, points)) << '\n';
    return 0;
}

struct Square {
    double x, y, angle, c, s;
};

static bool separated(const Square &a, const Square &b) {
    const double eps = 1e-7;
    double dx = b.x - a.x, dy = b.y - a.y;
    auto clear_axis = [&](double ax, double ay) {
        double distance = fabs(dx * ax + dy * ay);
        double ra = 0.5 * (fabs(a.c * ax + a.s * ay) + fabs(-a.s * ax + a.c * ay));
        double rb = 0.5 * (fabs(b.c * ax + b.s * ay) + fabs(-b.s * ax + b.c * ay));
        return ra + rb - distance <= eps;
    };
    return clear_axis(a.c, a.s) || clear_axis(-a.s, a.c) ||
           clear_axis(b.c, b.s) || clear_axis(-b.s, b.c);
}

int main(int argc, char **argv) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    if (argc < 4) return finish(0);
    ifstream input(argv[1]), output(argv[2]), reference(argv[3]);
    int n;
    double comparison;
    if (!(input >> n) || n < 1 || !(reference >> comparison)) return finish(0);
    double L;
    if (!(output >> L) || !isfinite(L) || L <= 0) return finish(0);
    vector<Square> squares(n);
    const double pi = acos(-1.0);
    for (int i = 0; i < n; ++i) {
        auto &q = squares[i];
        if (!(output >> q.x >> q.y >> q.angle) || !isfinite(q.x) || !isfinite(q.y) ||
            !isfinite(q.angle) || q.angle < 0 || q.angle >= 180) return finish(0);
        double radians = q.angle * pi / 180.0;
        q.c = cos(radians);
        q.s = sin(radians);
        double h = 0.5 * (fabs(q.c) + fabs(q.s));
        if (q.x - h < -1e-7 || q.x + h > L + 1e-7 ||
            q.y - h < -1e-7 || q.y + h > L + 1e-7) return finish(0);
    }
    string extra;
    if (output >> extra) return finish(0);

    vector<int> order(n);
    iota(order.begin(), order.end(), 0);
    sort(order.begin(), order.end(), [&](int i, int j) {
        if (squares[i].x != squares[j].x) return squares[i].x < squares[j].x;
        return i < j;
    });
    const double range = sqrt(2.0) + 3e-7;
    set<pair<double,int>> active;
    size_t left = 0;
    for (int ii : order) {
        const auto &q = squares[ii];
        while (left < order.size() && q.x - squares[order[left]].x > range) {
            int old = order[left++];
            active.erase({squares[old].y, old});
        }
        auto it = active.lower_bound({q.y - range, -1});
        while (it != active.end() && it->first <= q.y + range) {
            if (!separated(q, squares[it->second])) return finish(0);
            ++it;
        }
        active.insert({q.y, ii});
    }

    long long root = llround(sqrt((double)n));
    if (root * root == n) return finish(L <= sqrt((double)n) + 1e-12 ? 100 : 0);
    if (!(comparison > 0) || !isfinite(comparison)) return finish(0);
    double low = 60.0 * comparison / L;
    double points = low <= 60.0 ? low : min(100.0, 60.0 + log(comparison / L));
    return finish(points);
}
