// Checker for problem 112 (SphereSpread).  usage: check <input> <output> <reference>
// reference file: one real number R = stored reference distance for this n (60-point level).
#include <bits/stdc++.h>
using namespace std;

static void finish(double pts, const char* msg) {
    if (!(pts >= 0)) pts = 0;
    if (pts > 100) pts = 100;
    printf("%s\n", msg);
    printf("POINTS %.6f\n", pts);
    exit(0);
}

static string slurp(const char* path, size_t cap) {
    string s;
    FILE* f = fopen(path, "rb");
    if (!f) return s;
    char buf[1 << 16];
    size_t n;
    while ((n = fread(buf, 1, sizeof buf, f)) > 0) {
        s.append(buf, n);
        if (s.size() > cap) break;
    }
    fclose(f);
    return s;
}

// strict-ish real number token parse (finite only)
static bool parseReal(const string& t, double& v) {
    if (t.empty() || t.size() > 64) return false;
    for (char c : t)
        if (!(isdigit((unsigned char)c) || c == '+' || c == '-' || c == '.' || c == 'e' || c == 'E')) return false;
    char* end = nullptr;
    errno = 0;
    v = strtod(t.c_str(), &end);
    if (end == t.c_str() || *end != 0) return false;
    return std::isfinite(v);
}

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    int n = 0;
    {
        string in = slurp(argv[1], 1 << 20);
        n = atoi(in.c_str());
        if (n < 2) finish(0, "bad input");
    }
    double R = -1;
    if (argc >= 4) {
        string r = slurp(argv[3], 1 << 16);
        double v;
        istringstream is(r);
        string tok;
        if (is >> tok && parseReal(tok, v) && v > 0) R = v;
    }
    if (R <= 0) {
        // fallback: 90% of the hexagonal-packing estimate
        R = 0.9 * sqrt(8.0 * M_PI / (sqrt(3.0) * n));
    }
    string out = slurp(argv[2], (size_t)64 << 20);
    vector<string> tok;
    {
        size_t i = 0, L = out.size();
        while (i < L) {
            while (i < L && isspace((unsigned char)out[i])) i++;
            size_t j = i;
            while (j < L && !isspace((unsigned char)out[j])) j++;
            if (j > i) tok.push_back(out.substr(i, j - i));
            i = j;
            if (tok.size() > (size_t)3 * n + 5) break;
        }
    }
    if (tok.size() != (size_t)3 * n + 1) finish(0, "wrong number of tokens");
    double claim;
    if (!parseReal(tok[0], claim)) finish(0, "bad min_dist");
    vector<array<double, 3>> p(n);
    for (int i = 0; i < n; i++)
        for (int k = 0; k < 3; k++) {
            double v;
            if (!parseReal(tok[1 + 3 * i + k], v)) finish(0, "bad coordinate");
            p[i][k] = v;
        }
    for (int i = 0; i < n; i++) {
        double r2 = p[i][0] * p[i][0] + p[i][1] * p[i][1] + p[i][2] * p[i][2];
        if (!(r2 <= 1.0 + 1e-9)) finish(0, "point outside unit sphere");
    }
    double best = 1e18;
    for (int i = 0; i < n; i++)
        for (int j = 0; j < i; j++) {
            double dx = p[i][0] - p[j][0], dy = p[i][1] - p[j][1], dz = p[i][2] - p[j][2];
            double d2 = dx * dx + dy * dy + dz * dz;
            if (d2 < best) best = d2;
        }
    double X = sqrt(best);
    double tol = 1e-6 * max(1.0, fabs(X));
    if (fabs(claim - X) > tol) finish(0, "claimed min_dist does not match actual");
    double Lp = 60.0 * X / R;
    double P;
    if (Lp <= 60.0) P = Lp;
    else P = min(100.0, 60.0 + log(X / R));
    fprintf(stderr, "n=%d X=%.12f R=%.12f\n", n, X, R);
    finish(P, "ok");
}
