#include <bits/stdc++.h>
using namespace std;

struct Point {
    double x, y, a;
    double c, s;
};

struct PackResult {
    double L;
    vector<Point> p;
};

static mt19937 rng(123456789);

double overlapPenalty(const Point& A, const Point& B) {
    double dx = B.x - A.x;
    double dy = B.y - A.y;

    auto overlap = [&](double ax, double ay) -> double {
        double dist = fabs(dx * ax + dy * ay);
        double ra = 0.5 * (fabs(A.c * ax + A.s * ay) + fabs(-A.s * ax + A.c * ay));
        double rb = 0.5 * (fabs(B.c * ax + B.s * ay) + fabs(-B.s * ax + B.c * ay));
        return ra + rb - dist;
    };

    double o1 = overlap(A.c, A.s);
    if (o1 <= 0.0) return 0.0;

    double o2 = overlap(-A.s, A.c);
    if (o2 <= 0.0) return 0.0;

    double o3 = overlap(B.c, B.s);
    if (o3 <= 0.0) return 0.0;

    double o4 = overlap(-B.s, B.c);
    if (o4 <= 0.0) return 0.0;

    double mn = min(min(o1, o2), min(o3, o4));
    if (mn <= 0.0) return 0.0;

    return 100.0 * mn * mn;
}

double boundaryPenalty(const Point& p, double L) {
    double h = 0.5 * (fabs(p.c) + fabs(p.s));
    double pen = 0.0;

    if (p.x < h) pen += (h - p.x) * (h - p.x);
    if (p.x > L - h) pen += (p.x - (L - h)) * (p.x - (L - h));

    if (p.y < h) pen += (h - p.y) * (h - p.y);
    if (p.y > L - h) pen += (p.y - (L - h)) * (p.y - (L - h));

    return 100.0 * pen;
}

double localPenalty(const vector<Point>& p, int id, double L) {
    int m = (int)p.size();
    double res = boundaryPenalty(p[id], L);

    for (int j = 0; j < m; ++j) {
        if (j == id) continue;
        res += overlapPenalty(p[id], p[j]);
    }

    return res;
}

double totalPenalty(const vector<Point>& p, double L) {
    int m = (int)p.size();
    double res = 0.0;

    for (int i = 0; i < m; ++i) res += boundaryPenalty(p[i], L);

    for (int i = 0; i < m; ++i) {
        for (int j = i + 1; j < m; ++j) {
            res += overlapPenalty(p[i], p[j]);
        }
    }

    return res;
}

bool validPair(const Point& A, const Point& B, double eps) {
    double dx = B.x - A.x;
    double dy = B.y - A.y;

    auto overlap = [&](double ax, double ay) -> double {
        double dist = fabs(dx * ax + dy * ay);
        double ra = 0.5 * (fabs(A.c * ax + A.s * ay) + fabs(-A.s * ax + A.c * ay));
        double rb = 0.5 * (fabs(B.c * ax + B.s * ay) + fabs(-B.s * ax + B.c * ay));
        return ra + rb - dist;
    };

    if (overlap(A.c, A.s) <= eps) return true;
    if (overlap(-A.s, A.c) <= eps) return true;
    if (overlap(B.c, B.s) <= eps) return true;
    if (overlap(-B.s, B.c) <= eps) return true;

    return false;
}

bool validAll(const vector<Point>& p, double L, double eps) {
    int m = (int)p.size();

    for (int i = 0; i < m; ++i) {
        double h = 0.5 * (fabs(p[i].c) + fabs(p[i].s));

        if (p[i].x - h < -eps) return false;
        if (p[i].x + h > L + eps) return false;
        if (p[i].y - h < -eps) return false;
        if (p[i].y + h > L + eps) return false;
    }

    for (int i = 0; i < m; ++i) {
        for (int j = i + 1; j < m; ++j) {
            if (!validPair(p[i], p[j], eps)) return false;
        }
    }

    return true;
}

void runSA(vector<Point>& p, double L, int iters,
           chrono::steady_clock::time_point deadline) {
    int m = (int)p.size();
    if (m == 0) return;

    uniform_real_distribution<double> ur(-1.0, 1.0);
    uniform_real_distribution<double> uni(0.0, 1.0);

    double T = 0.20;
    double T_end = 1e-4;
    double cooling = exp(log(T_end / T) / max(1, iters));

    double stepPos = 0.18;
    double stepAng = 0.18;

    for (int it = 0; it < iters; ++it) {
        if ((it & 1023) == 0) {
            if (chrono::steady_clock::now() > deadline) break;
        }

        int id = (int)(rng() % m);

        double ox = p[id].x;
        double oy = p[id].y;
        double oa = p[id].a;
        double oc = p[id].c;
        double os = p[id].s;

        double oldPen = localPenalty(p, id, L);

        p[id].x += ur(rng) * stepPos;
        p[id].y += ur(rng) * stepPos;
        p[id].a += ur(rng) * stepAng;

        p[id].c = cos(p[id].a);
        p[id].s = sin(p[id].a);

        double newPen = localPenalty(p, id, L);
        double delta = newPen - oldPen;

        bool accept = false;

        if (delta <= 0.0) {
            accept = true;
        } else {
            double prob = exp(-delta / T);
            if (uni(rng) < prob) accept = true;
        }

        if (!accept) {
            p[id].x = ox;
            p[id].y = oy;
            p[id].a = oa;
            p[id].c = oc;
            p[id].s = os;
        }

        T *= cooling;
    }
}

PackResult optimizeBase(int m, double limitL,
                        chrono::steady_clock::time_point deadline) {
    int k = (int)ceil(sqrt((double)m) - 1e-12);

    vector<Point> init(m);

    for (int i = 0; i < m; ++i) {
        int row = i / k;
        int col = i % k;

        init[i].x = col + 0.5;
        init[i].y = row + 0.5;
        init[i].a = 0.0;
        init[i].c = 1.0;
        init[i].s = 0.0;
    }

    PackResult best;
    best.L = k;
    best.p = init;

    if (m == k * k) return best;

    double areaLower = sqrt((double)m) - 1e-8;
    double desired = max(areaLower, limitL);

    vector<Point> cur = init;
    double L = k;

    double step = 0.20;

    int baseIters;
    if (m <= 70) baseIters = 50000;
    else if (m <= 130) baseIters = 28000;
    else baseIters = 16000;

    while (chrono::steady_clock::now() < deadline && L > desired + 1e-7 && step > 1e-5) {
        double target = max(desired, L - step);
        if (target >= L - 1e-9) break;

        vector<Point> trial = cur;

        runSA(trial, target, baseIters, deadline);

        if (!validAll(trial, target, 8e-8)) {
            runSA(trial, target, baseIters / 2, deadline);
        }

        if (validAll(trial, target, 6e-8)) {
            cur = trial;
            L = target;

            if (L < best.L) {
                best.L = L;
                best.p = cur;
            }

            step = min(0.20, step * 1.15);
        } else {
            step *= 0.5;
        }
    }

    if (!validAll(best.p, best.L, 1e-7)) {
        best.L = k;
        best.p = init;
    }

    return best;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    cin >> n;

    auto startTime = chrono::steady_clock::now();
    auto deadline = startTime + chrono::milliseconds(900);

    int root = (int)llround(sqrt((double)n));

    if (1LL * root * root == n) {
        cout.setf(ios::fixed);
        cout << setprecision(10);

        cout << (double)root << '\n';

        int cnt = 0;
        for (int y = 0; y < root; ++y) {
            for (int x = 0; x < root; ++x) {
                cout << (x + 0.5) << ' ' << (y + 0.5) << ' ' << 0.0 << '\n';
                ++cnt;
            }
        }

        return 0;
    }

    int baselineL = (int)ceil(sqrt((double)n) - 1e-12);

    double bestL = baselineL;
    bool useOptimized = false;

    int bestQ = 1;
    int bestM = n;
    double bestBaseL = 0.0;
    vector<Point> bestBaseP;

    const int MAX_BASE = 220;

    if (n <= MAX_BASE) {
        double limitBase = bestL - 0.0005;

        if (limitBase > sqrt((double)n) - 1e-7) {
            PackResult pr = optimizeBase(n, limitBase, deadline);
            double safeL = pr.L + 2e-6;

            if (safeL < bestL) {
                bestL = safeL;
                useOptimized = true;
                bestQ = 1;
                bestM = n;
                bestBaseL = pr.L;
                bestBaseP = pr.p;
            }
        }
    } else {
        struct Candidate {
            int q;
            int m;
            double lb;
        };

        vector<Candidate> cands;

        for (int q = 1; q <= baselineL + 2; ++q) {
            long long q2 = 1LL * q * q;
            if (q2 > n) break;

            int m = (int)((n + q2 - 1) / q2);

            if (m > MAX_BASE || m < 1) continue;

            double lb = q * sqrt((double)m);

            if (lb < bestL - 0.0002) {
                cands.push_back({q, m, lb});
            }
        }

        sort(cands.begin(), cands.end(), [](const Candidate& A, const Candidate& B) {
            return A.lb < B.lb;
        });

        int tried = 0;

        for (const auto& cand : cands) {
            if (chrono::steady_clock::now() > deadline) break;
            if (tried >= 4) break;

            int q = cand.q;
            int m = cand.m;

            double limitBase = (bestL - 0.0005) / q;

            if (limitBase <= sqrt((double)m) + 1e-7) continue;

            PackResult pr = optimizeBase(m, limitBase, deadline);

            double safeL = q * (pr.L + 2e-6);

            if (safeL < bestL) {
                bestL = safeL;
                useOptimized = true;
                bestQ = q;
                bestM = m;
                bestBaseL = pr.L;
                bestBaseP = pr.p;
            }

            ++tried;
        }
    }

    cout.setf(ios::fixed);
    cout << setprecision(10);

    if (!useOptimized) {
        cout << (double)baselineL << '\n';

        int cnt = 0;

        for (int y = 0; y < baselineL && cnt < n; ++y) {
            for (int x = 0; x < baselineL && cnt < n; ++x) {
                cout << (x + 0.5) << ' ' << (y + 0.5) << ' ' << 0.0 << '\n';
                ++cnt;
            }
        }

        return 0;
    }

    const double PI = acos(-1.0);
    const double delta = 1e-6;

    double baseL = bestBaseL;
    int q = bestQ;
    int m = bestM;

    double safeBaseL = baseL + 2.0 * delta;
    double fullL = q * safeBaseL;

    cout << fullL << '\n';

    int printed = 0;

    for (int by = 0; by < q && printed < n; ++by) {
        for (int bx = 0; bx < q && printed < n; ++bx) {
            int take = min(m, n - printed);

            for (int i = 0; i < take; ++i) {
                double x = bx * safeBaseL + bestBaseP[i].x + delta;
                double y = by * safeBaseL + bestBaseP[i].y + delta;

                double deg = bestBaseP[i].a * 180.0 / PI;
                deg = fmod(deg, 180.0);
                if (deg < 0.0) deg += 180.0;
                if (deg >= 180.0) deg -= 180.0;

                cout << x << ' ' << y << ' ' << deg << '\n';
            }

            printed += take;
        }
    }

    return 0;
}
