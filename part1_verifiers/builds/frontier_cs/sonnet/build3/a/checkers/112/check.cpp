// Checker for problem 112 (SphereSpread / Tammes).  usage: check <input> <contestant output> <reference file: best known min distance>
#include <bits/stdc++.h>
using namespace std;

static void finish(double p, const string& msg) {
    if (!(p >= 0)) p = 0;
    if (p > 100) p = 100;
    string m = msg; for (char& ch : m) if ((unsigned char)ch < 32 || (unsigned char)ch > 126) ch = '?';
    if (m.size() > 600) m.resize(600);
    printf("%s\nPOINTS %.6f\n", m.c_str(), p);
    exit(0);
}
// Parses a decimal floating point token strictly (digits, sign, '.', exponent only: no nan/inf/hex).
static bool parseDouble(const string& t, double& v) {
    if (t.empty() || t.size() > 64) return false;
    for (char c : t) if (!(isdigit((unsigned char)c) || c == '+' || c == '-' || c == '.' || c == 'e' || c == 'E')) return false;
    char* end = nullptr; errno = 0;
    double x = strtod(t.c_str(), &end);
    if (end != t.c_str() + t.size()) return false;
    if (!isfinite(x)) return false;
    v = x; return true;
}
static vector<string> tokens(const char* path, bool& tooBig, size_t maxTokens) {
    vector<string> out; tooBig = false;
    FILE* f = fopen(path, "rb"); if (!f) return out;
    string cur; size_t total = 0; int c;
    while ((c = fgetc(f)) != EOF) {
        if (++total > (16u << 20)) { tooBig = true; break; }
        if (c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\v' || c == '\f') { if (!cur.empty()) { out.push_back(cur); cur.clear(); if (out.size() > maxTokens) { tooBig = true; break; } } }
        else { cur.push_back((char)c); if (cur.size() > 100) { tooBig = true; break; } }
    }
    if (!cur.empty()) out.push_back(cur);
    fclose(f); return out;
}
static double minDist(const vector<array<double,3>>& P) {
    int n = P.size(); double best = 1e18;
    for (int i = 0; i < n; i++) for (int j = i + 1; j < n; j++) {
        double dx = P[i][0] - P[j][0], dy = P[i][1] - P[j][1], dz = P[i][2] - P[j][2];
        best = min(best, dx * dx + dy * dy + dz * dz);
    }
    return sqrt(best);
}

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    FILE* fi = fopen(argv[1], "r"); if (!fi) finish(0, "cannot open input");
    int n; if (fscanf(fi, "%d", &n) != 1 || n < 2) finish(0, "bad input");
    // reference distance
    double R = -1;
    if (argc >= 4) { FILE* fr = fopen(argv[3], "r"); if (fr) { double r; if (fscanf(fr, "%lf", &r) == 1 && isfinite(r) && r > 0) R = r; fclose(fr); } }
    if (R <= 0) {   // fallback: Fibonacci spiral placement
        vector<array<double,3>> P(n); const double ga = M_PI * (3.0 - sqrt(5.0));
        for (int i = 0; i < n; i++) { double z = 1.0 - 2.0 * (i + 0.5) / n, r = sqrt(max(0.0, 1 - z * z)), th = ga * i; P[i] = {r * cos(th), r * sin(th), z}; }
        R = minDist(P);
    }
    bool big; auto tk = tokens(argv[2], big, 1 + 3 * (size_t)n + 16);
    if (big) finish(0, "output too large / token too long");
    if ((long long)tk.size() != 1 + 3LL * n) finish(0, "expected 1+3n numbers, got " + to_string(tk.size()));
    double claimed; if (!parseDouble(tk[0], claimed)) finish(0, "malformed min_dist");
    vector<array<double,3>> P(n);
    for (int i = 0; i < n; i++) for (int k = 0; k < 3; k++) {
        double v; if (!parseDouble(tk[1 + 3 * i + k], v)) finish(0, "malformed coordinate");
        P[i][k] = v;
    }
    for (int i = 0; i < n; i++) {
        long double r2 = (long double)P[i][0] * P[i][0] + (long double)P[i][1] * P[i][1] + (long double)P[i][2] * P[i][2];
        if (sqrtl(r2) > 1.0L + 1e-9L) finish(0, "point " + to_string(i + 1) + " outside the unit sphere");
    }
    double X = minDist(P);
    if (fabs(claimed - X) > 1e-6 * max(1.0, fabs(X))) { char b[200]; snprintf(b, sizeof b, "claimed min_dist %.12g differs from actual %.12g", claimed, X); finish(0, b); }
    double L = 60.0 * X / R, Pt;
    if (L <= 60.0) Pt = L; else Pt = min(100.0, 60.0 + log(X / R));
    char b[200]; snprintf(b, sizeof b, "ok X=%.10f R=%.10f", X, R);
    finish(Pt, b);
}
