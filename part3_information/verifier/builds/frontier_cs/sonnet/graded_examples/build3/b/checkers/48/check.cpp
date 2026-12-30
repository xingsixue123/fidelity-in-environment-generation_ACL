// Checker for problem 48: sphere packing in the unit cube.
// usage: check <input> <output> <ref>
// B (baseline) = 1/(2*ceil(cbrt(n)))        -- simple cubic grid radius
// R (comparison) = (1/(4*sqrt(2)*n))^(1/3)  -- radius whose density equals the Kepler density pi/sqrt(18)
#include <bits/stdc++.h>
using namespace std;
typedef long long ll;

static void finish(double pts, const string& msg) {
    if (!(pts >= 0)) pts = 0;
    if (pts > 100) pts = 100;
    printf("%s\nPOINTS %.9f\n", msg.c_str(), pts);
    exit(0);
}

int main(int argc, char** argv) {
    if (argc < 3) { printf("POINTS 0\n"); return 0; }
    ll n = 0;
    {
        FILE* f = fopen(argv[1], "r");
        if (!f || fscanf(f, "%lld", &n) != 1 || n < 1 || n > 100000000) finish(0, "bad input");
        fclose(f);
    }
    FILE* f = fopen(argv[2], "rb");
    if (!f) finish(0, "cannot open output");
    vector<array<double,3>> p;
    p.reserve(min<ll>(n, 1 << 22));
    // read tokens; need exactly 3n finite doubles and nothing else
    string cur;
    int ch;
    vector<double> vals;
    bool bad = false;
    auto flush = [&]() {
        if (cur.empty()) return;
        // accept only characters valid in a real number
        for (char c : cur)
            if (!(isdigit((unsigned char)c) || c == '+' || c == '-' || c == '.' || c == 'e' || c == 'E')) { bad = true; break; }
        if (!bad) {
            char* end = nullptr;
            errno = 0;
            double d = strtod(cur.c_str(), &end);
            if (end == cur.c_str() || *end != 0 || !std::isfinite(d)) bad = true;
            else {
                if ((ll)vals.size() >= 3 * n) bad = true;   // too many numbers
                else vals.push_back(d);
            }
        }
        cur.clear();
    };
    while (!bad && (ch = fgetc(f)) != EOF) {
        if (isspace(ch)) flush();
        else {
            cur.push_back((char)ch);
            if (cur.size() > 400) bad = true;
        }
    }
    if (!bad) flush();
    fclose(f);
    if (bad) finish(0, "malformed output");
    if ((ll)vals.size() != 3 * n) finish(0, "wrong number of coordinates");
    for (ll i = 0; i < n; i++) {
        array<double,3> a = {vals[3 * i], vals[3 * i + 1], vals[3 * i + 2]};
        for (int k = 0; k < 3; k++)
            if (a[k] < -1e-12 || a[k] > 1 + 1e-12) finish(0, "coordinate outside [0,1]");
        p.push_back(a);
    }
    // geometric radius
    double fd = 1e18;
    for (auto& a : p) for (int k = 0; k < 3; k++) fd = min(fd, min(a[k], 1 - a[k]));
    double md2 = 1e18;
    if (n >= 2) {
        // sweep over x-sorted order with pruning (exact; O(n^2) worst case, fine for n<=4096)
        vector<int> idx(n);
        iota(idx.begin(), idx.end(), 0);
        sort(idx.begin(), idx.end(), [&](int a, int b) { return p[a][0] < p[b][0]; });
        for (ll ii = 0; ii < n; ii++) {
            const auto& a = p[idx[ii]];
            for (ll jj = ii + 1; jj < n; jj++) {
                const auto& b = p[idx[jj]];
                double dx = b[0] - a[0];
                if (dx * dx >= md2) break;
                double dy = a[1] - b[1], dz = a[2] - b[2];
                double d2 = dx * dx + dy * dy + dz * dz;
                if (d2 < md2) md2 = d2;
            }
        }
    }
    double half = 0.5 * sqrt(md2);
    double x = min(half, fd);
    if (x < 0) x = 0;
    // k = smallest integer with k^3 >= n
    ll k = (ll)llround(cbrt((double)n));
    while (k * k * k < n) k++;
    while (k > 1 && (k - 1) * (k - 1) * (k - 1) >= n) k--;
    double B = 1.0 / (2.0 * k);
    double R = pow(1.0 / (4.0 * sqrt(2.0) * (double)n), 1.0 / 3.0);
    double P;
    if (R <= B + 1e-15) P = (x + 1e-18 >= R) ? 60.0 : 0.0;
    else {
        double L = 60.0 * max(0.0, (x - B) / (R - B));
        if (L <= 60.0) P = L;
        else P = min(100.0, 60.0 + log(x / R));
    }
    char msg[200];
    snprintf(msg, sizeof msg, "valid: radius=%.12f B=%.12f R=%.12f", x, B, R);
    finish(P, msg);
}
