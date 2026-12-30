#include <algorithm>
#include <cmath>
#include <deque>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <set>
#include <vector>

using namespace std;

static bool read_double(istream &in, double &value) {
    in >> ws;
    if (!in) return false;
    char next = in.peek();
    if (next == EOF) return false;
    string token;
    token.reserve(48);
    while (in.get(next)) {
        if (isspace((unsigned char)next) && !token.empty()) break;
        if (!isspace((unsigned char)next)) token.push_back(next);
        else in.putback(next);
        if (token.size() >= 64) return false;
        if (in.peek() == EOF) break;
    }
    if (token.empty()) return false;
    if (token.size() == 64 && in.peek() != EOF && !isspace((unsigned char)in.peek())) {
        return false;
    }
    const char *start = token.c_str();
    char *end = nullptr;
    value = strtod(start, &end);
    return end == start + token.size() && isfinite(value);
}

static bool separated(const double x1, const double y1, const double c1, const double s1,
                      const double x2, const double y2, const double c2, const double s2,
                      const double eps) {
    const double dx = x2 - x1, dy = y2 - y1;
    auto overlap = [&](double ax, double ay) {
        const double radius1 = 0.5 * (abs(c1 * ax + s1 * ay) + abs(-s1 * ax + c1 * ay));
        const double radius2 = 0.5 * (abs(c2 * ax + s2 * ay) + abs(-s2 * ax + c2 * ay));
        return radius1 + radius2 - abs(dx * ax + dy * ay);
    };
    if (overlap(c1, s1) <= eps) return true;
    if (overlap(-s1, c1) <= eps) return true;
    if (overlap(c2, s2) <= eps) return true;
    if (overlap(-s2, c2) <= eps) return true;
    return false;
}

int main(int argc, char **argv) {
    if (argc != 4) {
        cout << "POINTS 0.000000000000\n";
        return 0;
    }

    ifstream input(argv[1]), output(argv[2]), reference(argv[3]);
    long long n = 0;
    if (!input || !output || !reference || !(input >> n) || n < 1 || n > 100000LL) {
        cout << "POINTS 0.000000000000\n";
        return 0;
    }

    long long root = (long long)sqrt((double)n);
    while (root * root < n) ++root;
    while (root > 1 && (root - 1) * (root - 1) >= n) --root;
    const bool square_n = root * root == n;
    double comparison_length = 0.0;
    if (!read_double(reference, comparison_length) || comparison_length <= 0.0) {
        cout << "POINTS 0.000000000000\n";
        return 0;
    }
    if (square_n) comparison_length = sqrt((double)n);

    double claimed_length = 0.0;
    if (!read_double(output, claimed_length) || claimed_length <= 0.0) {
        cout << "POINTS 0.000000000000\n";
        return 0;
    }

    vector<double> x(n), y(n), angle(n), cosine(n), sine(n);
    const double eps = 1e-7;
    for (int index = 0; index < n; ++index) {
        if (!read_double(output, x[index]) || !read_double(output, y[index]) ||
            !read_double(output, angle[index]) || angle[index] < 0.0 || angle[index] >= 180.0) {
            cout << "POINTS 0.000000000000\n";
            return 0;
        }
        cosine[index] = cos(angle[index] * acos(-1.0) / 180.0);
        sine[index] = sin(angle[index] * acos(-1.0) / 180.0);
        double half_width = 0.5 * (fabs(cosine[index]) + fabs(sine[index]));
        if (x[index] - half_width < -eps || x[index] + half_width > claimed_length + eps ||
            y[index] - half_width < -eps || y[index] + half_width > claimed_length + eps) {
            cout << "POINTS 0.000000000000\n";
            return 0;
        }
    }
    output >> ws;
    if (!output.eof()) {
        cout << "POINTS 0.000000000000\n";
        return 0;
    }

    vector<int> order(n);
    for (int index = 0; index < n; ++index) order[index] = index;
    sort(order.begin(), order.end(), [&](int a, int b) {
        if (x[a] != x[b]) return x[a] < x[b];
        return y[a] < y[b];
    });
    set<pair<double,int>> active;
    deque<int> active_order;
    for (int current : order) {
        while (!active_order.empty()) {
            int previous = active_order.front();
            if (x[current] - x[previous] <= 1.5) break;
            active.erase({y[previous], previous});
            active_order.pop_front();
        }
        auto it = active.lower_bound({y[current] - 1.5, -1});
        bool valid = true;
        for (; it != active.end() && it->first <= y[current] + 1.5; ++it) {
            if (!separated(x[current], y[current], cosine[current], sine[current],
                           x[it->second], y[it->second], cosine[it->second], sine[it->second],
                           eps)) {
                valid = false;
                break;
            }
        }
        if (!valid) {
            cout << "POINTS 0.000000000000\n";
            return 0;
        }
        active.insert({y[current], current});
        active_order.push_back(current);
    }

    double lower = 60.0 * comparison_length / claimed_length;
    double points;
    if (lower <= 60.0) points = lower;
    else points = min(100.0, 60.0 + log(comparison_length / claimed_length));
    cout << "POINTS " << fixed << setprecision(12) << points << '\n';
}
