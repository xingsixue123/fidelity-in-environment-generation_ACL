// Checker for problem 42: pack n unit squares (rotations allowed) in a square of side L.
// usage: check <input> <output> <ref>
//   ref file: one real number s(n) = stored comparison side length for non-square n
//             (if absent/empty a built-in table + the rule s(n)=2*s(ceil(n/4)) is used)
#include <bits/stdc++.h>
using namespace std;
typedef long long ll;

static void finish(double pts, const string& msg) {
    if (!(pts >= 0)) pts = 0;
    if (pts > 100) pts = 100;
    printf("%s\nPOINTS %.12f\n", msg.c_str(), pts);
    exit(0);
}

static double builtinS(ll n) {
    const double r2 = sqrt(2.0);
    static map<ll, double> base = {
        {2, 2.0}, {3, 2.0}, {4, 2.0}, {5, 2.7072}, {6, 3.0}, {7, 3.0}, {8, 3.0}, {9, 3.0},
        {10, 3.7071068}, {11, 3.8771}, {12, 4.0}, {13, 4.0}, {14, 4.0}, {15, 4.0}, {16, 4.0},
        {17, 4.6756}, {18, 3.5 + sqrt(7.0) / 2}, {19, 3 + 4 * r2 / 3}, {20, 5.0}, {21, 5.0},
        {22, 5.0}, {23, 5.0}, {24, 5.0}, {25, 5.0}, {26, 3.5 + 1.5 * r2}, {28, 3 + 2 * r2},
        {29, 5.9344}, {44, 7.0}, {55, 7.9871}, {66, 3 + 4 * r2}, {67, 8.7071068},
        {68, 7.5 + sqrt(7.0) / 2}, {74, 9.0}, {85, 5.5 + 3 * r2}, {89, 5 + 3.5 * r2}};
    if (n <= 1) return 1.0;
    auto it = base.find(n);
    if (it != base.end()) return it->second;
    if (n <= 100) return ceil(sqrt((double)n));          // unknown entry: fall back on the baseline
    return 2.0 * builtinS((n + 3) / 4);
}

struct Sq { double x, y, c, s; };

int main(int argc, char** argv) {
    if (argc < 3) { printf("POINTS 0\n"); return 0; }
    ll n = 0;
    {
        FILE* f = fopen(argv[1], "r");
        if (!f || fscanf(f, "%lld", &n) != 1 || n < 1 || n > 2000000) finish(0, "bad input");
        fclose(f);
    }
    // reference
    double sref = -1;
    if (argc >= 4) {
        FILE* f = fopen(argv[3], "r");
        double v;
        if (f) { if (fscanf(f, "%lf", &v) == 1 && v > 0 && std::isfinite(v)) sref = v; fclose(f); }
    }
    if (sref < 0) sref = builtinS(n);

    FILE* f = fopen(argv[2], "rb");
    if (!f) finish(0, "cannot open output");
    vector<double> vals;
    vals.reserve((size_t)min<ll>(3 * n + 1, 4000000));
    string cur;
    int ch;
    bool bad = false;
    auto flush = [&]() {
        if (cur.empty()) return;
        for (char c : cur)
            if (!(isdigit((unsigned char)c) || c == '+' || c == '-' || c == '.' || c == 'e' || c == 'E')) { bad = true; break; }
        if (!bad) {
            char* end = nullptr;
            double d = strtod(cur.c_str(), &end);
            if (end == cur.c_str() || *end != 0 || !std::isfinite(d)) bad = true;
            else if ((ll)vals.size() >= 3 * n + 1) bad = true;
            else vals.push_back(d);
        }
        cur.clear();
    };
    while (!bad && (ch = fgetc(f)) != EOF) {
        if (isspace(ch)) flush();
        else { cur.push_back((char)ch); if (cur.size() > 100) bad = true; }
    }
    if (!bad) flush();
    fclose(f);
    if (bad) finish(0, "malformed output");
    if ((ll)vals.size() != 3 * n + 1) finish(0, "wrong number of values");
    const double EPS = 1e-7;
    double L = vals[0];
    if (!(L > 0)) finish(0, "non-positive L");
    if (L > 1e9) finish(0, "L unreasonably large");
    vector<Sq> sq(n);
    const double PI = acos(-1.0);
    for (ll i = 0; i < n; i++) {
        double x = vals[1 + 3 * i], y = vals[2 + 3 * i], a = vals[3 + 3 * i];
        if (!(a >= 0 && a < 180)) finish(0, "angle outside [0,180)");
        double th = a * PI / 180.0;
        sq[i] = {x, y, cos(th), sin(th)};
        double h = 0.5 * (fabs(sq[i].c) + fabs(sq[i].s));
        if (x - h < -EPS || x + h > L + EPS || y - h < -EPS || y + h > L + EPS) {
            char msg[100]; snprintf(msg, sizeof msg, "square %lld outside container", i + 1);
            finish(0, msg);
        }
    }
    // broad phase: grid with cell 1.5
    const double CS = 1.5;
    struct Key { ll cx, cy; int id; };
    vector<Key> keys(n);
    for (ll i = 0; i < n; i++) keys[i] = {(ll)floor(sq[i].x / CS), (ll)floor(sq[i].y / CS), (int)i};
    sort(keys.begin(), keys.end(), [](const Key& a, const Key& b) {
        return a.cx != b.cx ? a.cx < b.cx : (a.cy != b.cy ? a.cy < b.cy : a.id < b.id);
    });
    auto cmpKey = [](const Key& a, const pair<ll, ll>& b) {
        return a.cx != b.first ? a.cx < b.first : a.cy < b.second;
    };
    auto overlapDepth = [&](const Sq& A, const Sq& B) -> double {
        // returns penetration depth (<=0 means interiors disjoint)
        double dx = B.x - A.x, dy = B.y - A.y;
        double d2 = dx * dx + dy * dy;
        if (d2 > 2.0 + 1e-9) return -1;
        double best = 1e18;
        double ax[4][2] = {{A.c, A.s}, {-A.s, A.c}, {B.c, B.s}, {-B.s, B.c}};
        for (int k = 0; k < 4; k++) {
            double ux = ax[k][0], uy = ax[k][1];
            double rA = 0.5 * (fabs(A.c * ux + A.s * uy) + fabs(-A.s * ux + A.c * uy));
            double rB = 0.5 * (fabs(B.c * ux + B.s * uy) + fabs(-B.s * ux + B.c * uy));
            double ov = rA + rB - fabs(dx * ux + dy * uy);
            if (ov < best) best = ov;
            if (best <= EPS) return best;   // separated (within tolerance) along this axis
        }
        return best;
    };
    for (ll i = 0; i < n; i++) {
        for (int ox = -1; ox <= 1; ox++)
            for (int oy = -1; oy <= 1; oy++) {
                pair<ll, ll> cell = {keys[0].cx, keys[0].cy};
                cell = {(ll)floor(sq[i].x / CS) + ox, (ll)floor(sq[i].y / CS) + oy};
                auto it = lower_bound(keys.begin(), keys.end(), cell, cmpKey);
                for (; it != keys.end() && it->cx == cell.first && it->cy == cell.second; ++it) {
                    int j = it->id;
                    if (j <= i) continue;
                    double dpt = overlapDepth(sq[i], sq[j]);
                    if (dpt > EPS) {
                        char msg[120]; snprintf(msg, sizeof msg, "squares %lld and %d overlap (depth %.3g)", i + 1, j + 1, dpt);
                        finish(0, msg);
                    }
                }
            }
    }
    // scoring
    ll r = (ll)llround(sqrt((double)n));
    bool isSquare = (r * r == n);
    double P;
    if (isSquare) {
        P = (L <= sqrt((double)n) + 1e-12) ? 100.0 : 0.0;
    } else {
        double Lx = 60.0 * sref / L;
        if (Lx <= 60.0) P = Lx;
        else P = min(100.0, 60.0 + log(sref / L));
    }
    char msg[200];
    snprintf(msg, sizeof msg, "valid: L=%.9f s=%.9f", L, sref);
    finish(P, msg);
}
