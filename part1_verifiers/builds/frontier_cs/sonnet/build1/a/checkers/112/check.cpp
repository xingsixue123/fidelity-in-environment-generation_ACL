// Checker for 112 "SphereSpread": maximize the minimum pairwise distance of n points in the unit ball.
// usage: check <input> <output> <reference>
// reference file: one real number R (the stored reference minimum distance).
#include <bits/stdc++.h>
using namespace std;

static void finish(double pts, const string& msg) {
    if (!(pts >= 0)) pts = 0;
    if (pts > 100) pts = 100;
    printf("%s\n", msg.c_str());
    printf("POINTS %.6f\n", pts);
    exit(0);
}

static bool readAll(const char* path, string& s, size_t cap) {
    FILE* f = fopen(path, "rb");
    if (!f) return false;
    char buf[1 << 16];
    size_t k;
    while ((k = fread(buf, 1, sizeof buf, f)) > 0) {
        if (s.size() + k > cap) { fclose(f); s.append(buf, min(k, cap + 1 - s.size())); return true; }
        s.append(buf, k);
    }
    fclose(f);
    return true;
}

static vector<string> tokens(const string& s, size_t maxTok = (size_t)-1) {
    vector<string> t;
    size_t i = 0, n = s.size();
    while (i < n) {
        while (i < n && isspace((unsigned char)s[i])) i++;
        if (i >= n) break;
        size_t j = i;
        while (j < n && !isspace((unsigned char)s[j])) j++;
        t.push_back(s.substr(i, min<size_t>(j - i, 200)));
        if (t.size() > maxTok) break;
        i = j;
    }
    return t;
}

static bool parseDouble(const string& t, double& v) {
    if (t.empty() || t.size() > 100) return false;
    char* end = nullptr;
    errno = 0;
    v = strtod(t.c_str(), &end);
    if (end != t.c_str() + t.size()) return false;
    if (!isfinite(v)) return false;
    return true;
}

int main(int argc, char** argv) {
    if (argc < 3) { printf("POINTS 0\n"); return 0; }
    string in, out, ref;
    readAll(argv[1], in, 1 << 20);
    int n = 0;
    {
        auto t = tokens(in);
        if (t.empty()) { printf("bad input\nPOINTS 0\n"); return 0; }
        n = atoi(t[0].c_str());
    }
    double R = 0;
    if (argc >= 4) {
        readAll(argv[3], ref, 1 << 20);
        auto t = tokens(ref);
        if (!t.empty()) parseDouble(t[0], R);
    }
    if (!(R > 0)) R = 1.845 * pow((double)n, -1.0 / 3.0);  // fallback only if no reference was supplied

    if (!readAll(argv[2], out, 64u << 20) || out.size() > (64u << 20)) finish(0, "unreadable or too large output");
    auto t = tokens(out, 1 + 3LL * n + 1);
    if ((long long)t.size() != 1 + 3LL * n) finish(0, "wrong number of tokens: " + to_string(t.size()));
    double claimed;
    if (!parseDouble(t[0], claimed)) finish(0, "bad min_dist");
    vector<array<double, 3>> P(n);
    for (int i = 0; i < n; i++) {
        for (int k = 0; k < 3; k++) {
            double v;
            if (!parseDouble(t[1 + 3 * i + k], v)) finish(0, "bad coordinate");
            P[i][k] = v;
        }
        double r2 = P[i][0] * P[i][0] + P[i][1] * P[i][1] + P[i][2] * P[i][2];
        if (!isfinite(r2) || r2 > 1.0 + 1e-9) finish(0, "point " + to_string(i + 1) + " outside the unit sphere");
    }
    // exact minimum pairwise distance (n <= 1000 -> brute force)
    double best2 = 1e300;
    for (int i = 0; i < n; i++)
        for (int j = i + 1; j < n; j++) {
            double dx = P[i][0] - P[j][0], dy = P[i][1] - P[j][1], dz = P[i][2] - P[j][2];
            double d2 = dx * dx + dy * dy + dz * dz;
            if (d2 < best2) best2 = d2;
        }
    double X = sqrt(best2);
    double err = fabs(claimed - X);
    if (err > 1e-6 && err > 1e-6 * fabs(X)) finish(0, "claimed min_dist does not match the placement");
    double L = 60.0 * X / R, P_;
    if (L <= 60.0) P_ = L;
    else P_ = min(100.0, 60.0 + log(X / R));
    char msg[200];
    snprintf(msg, sizeof msg, "X=%.9f R=%.9f", X, R);
    finish(P_, msg);
}
