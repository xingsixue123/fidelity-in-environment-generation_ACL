// Checker for problem 112 (SphereSpread): n points in the unit ball, maximise the minimum pairwise distance.
// Score: L = 60*X/R if <= 60, else min(100, 60+ln(X/R)), R = stored reference distance (ref file, 1st arg of
// reference; falls back to an embedded table keyed by n).
#include <bits/stdc++.h>
using namespace std;

static const size_t MAXBYTES = 16u << 20;
static bool readFile(const char* path, string& s, bool& tooBig) {
    FILE* f = fopen(path, "rb");
    if (!f) return false;
    tooBig = false;
    if (fseek(f, 0, SEEK_END) == 0) {
        long sz = ftell(f);
        if (sz >= 0) {
            if ((unsigned long)sz > MAXBYTES) { tooBig = true; fclose(f); return true; }
            s.resize((size_t)sz);
            rewind(f);
            size_t got = sz ? fread(&s[0], 1, (size_t)sz, f) : 0;
            s.resize(got);
            fclose(f);
            return true;
        }
        rewind(f);
    }
    char buf[1 << 16];
    size_t n;
    while ((n = fread(buf, 1, sizeof buf, f)) > 0) {
        if (s.size() + n > MAXBYTES) { tooBig = true; break; }
        s.append(buf, n);
    }
    fclose(f);
    return true;
}
static void fin(double pts, const string& why) {
    fprintf(stderr, "%s\n", why.c_str());
    printf("POINTS %.6f\n", pts);
    exit(0);
}
// whitespace separated real-number tokens (decimal / exponent notation only; no nan/inf/hex)
struct RTok {
    const string& s;
    size_t p = 0;
    explicit RTok(const string& str) : s(str) {}
    bool next(double& v) {
        while (p < s.size() && isspace((unsigned char)s[p])) p++;
        if (p >= s.size()) return false;
        size_t q = p;
        while (q < s.size() && !isspace((unsigned char)s[q])) q++;
        string tok = s.substr(p, q - p);
        p = q;
        if (tok.size() > 64) return false;
        for (char c : tok)
            if (!(isdigit((unsigned char)c) || c == '.' || c == '-' || c == '+' || c == 'e' || c == 'E')) return false;
        char* end = nullptr;
        double d = strtod(tok.c_str(), &end);
        if (end == tok.c_str() || *end != 0 || !std::isfinite(d)) return false;
        v = d;
        return true;
    }
    bool atEnd() {
        while (p < s.size() && isspace((unsigned char)s[p])) p++;
        return p >= s.size();
    }
};

static const struct { int n; double R; } TABLE[] = {
    {1000, 0.105173629327094},
    {999, 0.106079338378147},
    {998, 0.105390442144341},
    {997, 0.105709182611828},
    {996, 0.105833563933514},
    {995, 0.105842245854340},
    {994, 0.105696276475355},
    {993, 0.106403442484219},
    {992, 0.106341402758201},
    {991, 0.106222361759446},
    {990, 0.106563869731213},
    {123, 0.310910750922602},
    {234, 0.227764848449158},
    {345, 0.181589030877047},
    {456, 0.158766255564486},
    {567, 0.143062578122276},
    {678, 0.130011073386804},
    {789, 0.118533858296704},
    {890, 0.112044825817843},
    {527, 0.148404073832266},
};

int main(int argc, char** argv) {
    if (argc < 3) fin(0, "usage");
    FILE* fi = fopen(argv[1], "r");
    if (!fi) fin(0, "cannot open input");
    int n;
    if (fscanf(fi, "%d", &n) != 1 || n < 2) fin(0, "bad input");
    fclose(fi);

    // reference
    double R = -1;
    if (argc >= 4) {
        string rs;
        bool big;
        if (readFile(argv[3], rs, big) && !big) {
            RTok rt(rs);
            double v;
            if (rt.next(v) && v > 0) R = v;
        }
    }
    if (R <= 0) {
        for (auto& e : TABLE)
            if (e.n == n) R = e.R;
    }
    if (R <= 0) R = 1.05 / cbrt((double)n);  // rough fallback for unseen n

    string out;
    bool big;
    if (!readFile(argv[2], out, big)) fin(0, "cannot open output");
    if (big) fin(0, "output too large");
    RTok t(out);
    double claim;
    if (!t.next(claim)) fin(0, "missing min_dist");
    vector<double> P(3 * (size_t)n);
    for (size_t i = 0; i < P.size(); i++)
        if (!t.next(P[i])) fin(0, "missing / malformed coordinate");
    if (!t.atEnd()) fin(0, "trailing tokens");
    for (int i = 0; i < n; i++) {
        double r2 = P[3 * i] * P[3 * i] + P[3 * i + 1] * P[3 * i + 1] + P[3 * i + 2] * P[3 * i + 2];
        if (!(sqrt(r2) <= 1.0 + 1e-9)) fin(0, "point outside unit sphere");
    }
    double best = 1e18;
    for (int i = 0; i < n; i++)
        for (int j = i + 1; j < n; j++) {
            double dx = P[3 * i] - P[3 * j], dy = P[3 * i + 1] - P[3 * j + 1], dz = P[3 * i + 2] - P[3 * j + 2];
            double d2 = dx * dx + dy * dy + dz * dz;
            if (d2 < best) best = d2;
        }
    double X = sqrt(best);
    if (!(fabs(claim - X) <= 1e-6 * max(1.0, fabs(X)))) fin(0, "claimed min_dist does not match the actual one");
    double Pt;
    if (X <= 0) Pt = 0;
    else {
        double L = 60.0 * X / R;
        if (L <= 60.0) Pt = L;
        else Pt = min(100.0, 60.0 + log(X / R));
    }
    fprintf(stderr, "n=%d X=%.12f R=%.12f\n", n, X, R);
    printf("POINTS %.6f\n", Pt);
    return 0;
}
