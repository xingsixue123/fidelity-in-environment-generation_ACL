// Checker for problem 48: n congruent spheres in the unit cube, maximise the common radius.
// usage: check <input> <contestant output> <ref>
//   ref file: "B R" (two reals): B = baseline radius, R = comparison radius (60-point level).
// Prints diagnostics, then the last line "POINTS <x>".
#include <bits/stdc++.h>
using namespace std;

static void finish(double p, const char* msg = nullptr) {
    if (msg) printf("%s\n", msg);
    if (!(p >= 0)) p = 0;
    if (p > 100) p = 100;
    printf("POINTS %.9f\n", p);
    exit(0);
}

// ---------- buffered token reader ----------
struct Reader {
    FILE* f;
    static const size_t BUFSZ = 1 << 16;
    unsigned char buf[BUFSZ];
    size_t pos = 0, len = 0;
    size_t total = 0;
    explicit Reader(FILE* ff) : f(ff) {}
    int get() {
        if (pos == len) {
            len = fread(buf, 1, BUFSZ, f);
            pos = 0;
            if (len == 0) return -1;
        }
        total++;
        return buf[pos++];
    }
    // returns 1 token read, 0 EOF, -1 token too long / contains NUL
    int token(char* out, size_t maxlen) {
        int c = get();
        while (c == ' ' || c == '\n' || c == '\t' || c == '\r' || c == '\v' || c == '\f') c = get();
        if (c < 0) return 0;
        size_t k = 0;
        while (c >= 0 && !(c == ' ' || c == '\n' || c == '\t' || c == '\r' || c == '\v' || c == '\f')) {
            if (c == 0) return -1;
            if (k + 1 >= maxlen) return -1;
            out[k++] = (char)c;
            c = get();
        }
        out[k] = 0;
        return 1;
    }
};

struct P3 { double x, y, z; };

static double best2;

static void brute(const P3* a, int lo, int hi) {
    for (int i = lo; i < hi; i++)
        for (int j = i + 1; j < hi; j++) {
            double dx = a[i].x - a[j].x, dy = a[i].y - a[j].y, dz = a[i].z - a[j].z;
            double d = dx * dx + dy * dy + dz * dz;
            if (d < best2) best2 = d;
        }
}

// closest pair by divide & conquer on x-sorted array (squared distances)
static vector<P3> tmpv;
static void rec(vector<P3>& a, int lo, int hi) {  // a sorted by x in [lo,hi)
    int m = hi - lo;
    if (m <= 24) { brute(a.data(), lo, hi); return; }
    int mid = (lo + hi) / 2;
    double midx = a[mid].x;
    rec(a, lo, mid);
    rec(a, mid, hi);
    // strip
    double w = sqrt(best2);
    tmpv.clear();
    for (int i = lo; i < hi; i++) if (fabs(a[i].x - midx) < w || a[i].x == midx) tmpv.push_back(a[i]);
    sort(tmpv.begin(), tmpv.end(), [](const P3& p, const P3& q) { return p.y < q.y; });
    for (size_t i = 0; i < tmpv.size(); i++) {
        for (size_t j = i + 1; j < tmpv.size(); j++) {
            double dy = tmpv[j].y - tmpv[i].y;
            if (dy * dy >= best2) break;
            double dx = tmpv[j].x - tmpv[i].x, dz = tmpv[j].z - tmpv[i].z;
            double d = dx * dx + dy * dy + dz * dz;
            if (d < best2) best2 = d;
        }
    }
}

static double minPairSq(vector<P3>& a) {
    int n = (int)a.size();
    best2 = INFINITY;
    if (n < 2) return best2;
    if (n <= 6000) { brute(a.data(), 0, n); return best2; }
    sort(a.begin(), a.end(), [](const P3& p, const P3& q) { return p.x < q.x; });
    // quick duplicate check (zero distance) is handled by the recursion naturally
    rec(a, 0, n);
    return best2;
}

static bool parseDouble(const char* s, double& v) {
    char* e;
    errno = 0;
    v = strtod(s, &e);
    if (e == s || *e != 0) return false;
    if (!isfinite(v)) return false;
    return true;
}

// Fallback table (same values as ref/<case>.ref); used only if the ref file is missing/unparsable.
static const struct { long long n; double B, R; } FALLBACK[] = {
    {2, 0.25, 0.31698729810778098},
    {5, 0.25, 0.26393202250020997},
    {8, 0.25, 0.25},
    {13, 0.16666666666666666, 0.20710678118654699},
    {24, 0.16666666666666666, 0.170373377286863},
    {35, 0.125, 0.150003275828512},
    {48, 0.125, 0.13995884403842801},
    {64, 0.125, 0.125},
    {100, 0.10000000000000001, 0.111382347492192},
    {171, 0.083333333333333329, 0.095371784915272997},
    {256, 0.071428571428571425, 0.084037180176719795},
    {375, 0.0625, 0.072404685744157593},
    {729, 0.055555555555555552, 0.058338930031211801},
    {1024, 0.045454545454545456, 0.052751428260683103},
    {4096, 0.03125, 0.033948987851083003},
};

int main(int argc, char** argv) {
    if (argc < 4) finish(0, "usage");
    // ---- input ----
    long long n = 0;
    {
        FILE* fi = fopen(argv[1], "rb");
        if (!fi) finish(0, "cannot open input");
        if (fscanf(fi, "%lld", &n) != 1 || n < 1 || n > 4000000) finish(0, "bad input");
        fclose(fi);
    }
    // ---- reference ----
    double B = -1, R = -1;
    {
        FILE* fr = fopen(argv[3], "rb");
        if (fr) {
            double b, r;
            if (fscanf(fr, "%lf %lf", &b, &r) == 2 && isfinite(b) && isfinite(r) && b > 0 && r > 0) { B = b; R = r; }
            fclose(fr);
        }
    }
    if (B < 0) {
        // fallback: embedded table; for unknown n baseline = cubic lattice, R = B (=> 60 iff the baseline radius is matched)
        long long k = 1;
        while (k * k * k < n) k++;
        B = 1.0 / (2.0 * (double)k);
        R = B;
        for (auto& e : FALLBACK) if (e.n == n) { B = e.B; R = e.R; }
        printf("warning: reference file missing/unparsable, using embedded table\n");
    }
    // ---- contestant output ----
    FILE* fo = fopen(argv[2], "rb");
    if (!fo) finish(0, "cannot open output");
    Reader rd(fo);
    vector<P3> pts;
    pts.reserve((size_t)n);
    char tok[128];
    for (long long i = 0; i < n; i++) {
        double c[3];
        for (int t = 0; t < 3; t++) {
            int r = rd.token(tok, sizeof tok);
            if (r == 0) finish(0, "too few numbers");
            if (r < 0) finish(0, "malformed token");
            if (!parseDouble(tok, c[t])) finish(0, "malformed number");
            if (c[t] < -1e-12 || c[t] > 1.0 + 1e-12) finish(0, "coordinate outside [0,1]");
        }
        pts.push_back({c[0], c[1], c[2]});
    }
    {
        int r = rd.token(tok, sizeof tok);
        if (r != 0) finish(0, "extra tokens after the n triples");
    }
    fclose(fo);

    // ---- radius ----
    double wall = INFINITY;
    for (auto& p : pts) {
        double m = min(min(min(p.x, 1.0 - p.x), min(p.y, 1.0 - p.y)), min(p.z, 1.0 - p.z));
        if (m < wall) wall = m;
    }
    double rho = wall;
    if (n >= 2) {
        double m2 = minPairSq(pts);
        double h = 0.5 * sqrt(m2);
        if (h < rho) rho = h;
    }
    printf("rho=%.15g B=%.15g R=%.15g\n", rho, B, R);
    if (!(rho > 0)) finish(0, "non-positive radius");
    double P;
    if (R <= B + 1e-15) {
        P = (rho + 1e-18 >= R) ? 60.0 : 0.0;
    } else {
        double L = 60.0 * max(0.0, (rho - B) / (R - B));
        if (L <= 60.0) P = L;
        else P = min(100.0, 60.0 + log(rho / R));
    }
    finish(P);
    return 0;
}
