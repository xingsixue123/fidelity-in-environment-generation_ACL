// Checker for problem 42: pack n unit squares (rotation allowed) in the smallest axis-parallel square.
// usage: check <input> <contestant output> <ref>
//   input : n
//   output: L, then n lines "x y a"   (a in [0,180) degrees)
//   ref   : s(n) as decimal (comparison side length); if missing/unparsable the embedded table is used.
// Prints diagnostics then, as last line, "POINTS <x>".
#include <bits/stdc++.h>
using namespace std;

static const double EPS = 1e-7;
static const size_t MAXFILE = 64u << 20;  // contestant output cap (bytes)

static void finish(double p, const string& msg) {
    if (!(p >= 0)) p = 0;
    if (p > 100) p = 100;
    printf("%s\n", msg.c_str());
    printf("POINTS %.6f\n", p);
    fflush(stdout);
    exit(0);
}

// ---------------- embedded fallback table: s(n) for n<=100 --------------------
// (n, side) overrides; every other n<=100 uses ceil(sqrt(n)) (aligned grid).
// Values are sides of packings that were constructed and verified by this checker (see notes/42.md).
struct Ov { int n; double s; };
static const Ov OVERRIDES[] = {
    {5, 2.707106781188},
    {10, 3.707106933594},
    {17, 4.707106933594},
    {19, 4.909160156250},
    {26, 5.707106933594},
    {28, 5.908549804687},
    {29, 6.000000000000},
    {44, 7.000000000000},
    {55, 8.000000000000},
    {66, 8.707138671875},
    {67, 8.710000000000},
    {68, 8.889973144531},
    {74, 9.000000000000},
    {85, 9.837460632324},
    {89, 10.000000000000},
    {0, 0.0}};

static double baseS(int n) {
    for (const Ov* o = OVERRIDES; o->n != 0; ++o)
        if (o->n == n) return o->s;
    long long r = (long long)floor(sqrt((double)n));
    while (r * r < n) r++;
    while (r > 1 && (r - 1) * (r - 1) >= n) r--;
    return (double)r;
}
static double refS(long long n) {
    double mult = 1;
    while (n > 100) { n = (n + 3) / 4; mult *= 2; }
    return mult * baseS((int)n);
}

// ---------------- token reader ----------------
struct Reader {
    vector<char> buf;
    size_t pos = 0;
    bool load(const char* path) {
        FILE* f = fopen(path, "rb");
        if (!f) return false;
        buf.clear();
        char tmp[1 << 16];
        size_t got;
        while ((got = fread(tmp, 1, sizeof tmp, f)) > 0) {
            if (buf.size() + got > MAXFILE) { fclose(f); return false; }
            buf.insert(buf.end(), tmp, tmp + got);
        }
        fclose(f);
        return true;
    }
    // next whitespace separated token; returns false at EOF
    bool next(string& tok) {
        while (pos < buf.size() && isspace((unsigned char)buf[pos])) pos++;
        if (pos >= buf.size()) return false;
        size_t st = pos;
        while (pos < buf.size() && !isspace((unsigned char)buf[pos])) pos++;
        tok.assign(buf.begin() + st, buf.begin() + pos);
        return true;
    }
};

// strict real parse: only [0-9+-.eE], finite
static bool parseReal(const string& t, double& v) {
    if (t.empty() || t.size() > 64) return false;
    for (char c : t)
        if (!(isdigit((unsigned char)c) || c == '+' || c == '-' || c == '.' || c == 'e' || c == 'E')) return false;
    char* end = nullptr;
    errno = 0;
    v = strtod(t.c_str(), &end);
    if (end != t.c_str() + t.size()) return false;
    if (!std::isfinite(v)) return false;
    return true;
}

struct Sq { double x, y, c, s; };  // center, cos, sin of angle

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    // ---- input
    long long n = 0;
    {
        FILE* f = fopen(argv[1], "r");
        if (!f || fscanf(f, "%lld", &n) != 1 || n < 1 || n > 1000000) finish(0, "bad input file");
        fclose(f);
    }
    // ---- reference
    double sref = -1;
    {
        long long m = n; bool sq = false;
        long long r = (long long)floor(sqrt((double)m));
        while (r * r > m) r--;
        while ((r + 1) * (r + 1) <= m) r++;
        sq = (r * r == m);
        if (!sq && argc >= 4) {
            Reader rr;
            string tok;
            double v;
            if (rr.load(argv[3]) && rr.next(tok) && parseReal(tok, v) && v > 0) sref = v;
        }
        if (!sq && sref <= 0) sref = refS(n);
    }
    // ---- contestant output
    Reader rd;
    if (!rd.load(argv[2])) finish(0, "cannot read output (missing or too large)");
    string tok;
    double L;
    if (!rd.next(tok) || !parseReal(tok, L)) finish(0, "bad L");
    if (!(L > 0) || L > 1e7) finish(0, "L out of range");
    if ((double)n * 3.0 > (double)rd.buf.size()) finish(0, "output too short");
    vector<Sq> sq((size_t)n);
    const double PI = acos(-1.0);
    for (long long i = 0; i < n; i++) {
        double v[3];
        for (int k = 0; k < 3; k++) {
            if (!rd.next(tok)) finish(0, "too few numbers");
            if (!parseReal(tok, v[k])) finish(0, "malformed number");
        }
        if (!(v[2] >= 0.0 && v[2] < 180.0)) finish(0, "angle out of [0,180)");
        double th = v[2] * PI / 180.0;
        sq[i] = {v[0], v[1], cos(th), sin(th)};
    }
    if (rd.next(tok)) finish(0, "extra tokens after the n squares");

    // ---- containment: AABB half extent h = 0.5(|c|+|s|)
    for (long long i = 0; i < n; i++) {
        const Sq& q = sq[i];
        double h = 0.5 * (fabs(q.c) + fabs(q.s));
        if (!(q.x - h >= -EPS && q.x + h <= L + EPS && q.y - h >= -EPS && q.y + h <= L + EPS)) {
            char b[200];
            snprintf(b, sizeof b, "square %lld violates containment", i + 1);
            finish(0, b);
        }
    }

    // ---- non-overlap with grid hash. centre distance < sqrt2 (+eps) is needed for overlap.
    const double CELL = 1.5;
    const size_t N = (size_t)n;
    vector<pair<long long, int>> keys(N);
    auto cellOf = [&](double v) { return (long long)floor(v / CELL); };
    auto mk = [&](long long cx, long long cy) { return (cx + 1000) * 100000007LL + (cy + 1000); };
    for (size_t i = 0; i < N; i++) keys[i] = {mk(cellOf(sq[i].x), cellOf(sq[i].y)), (int)i};
    sort(keys.begin(), keys.end());
    // cap: in any valid packing a 1.5x1.5 cell can hold at most 8 centres; allow slack.
    const int CAP = 24;
    for (size_t a = 0; a < N;) {
        size_t b = a;
        while (b < N && keys[b].first == keys[a].first) b++;
        if (b - a > (size_t)CAP) finish(0, "too many squares in one region (overlap)");
        a = b;
    }
    auto findRange = [&](long long key, size_t& lo, size_t& hi) {
        auto it = lower_bound(keys.begin(), keys.end(), make_pair(key, -1));
        lo = it - keys.begin();
        hi = lo;
        while (hi < N && keys[hi].first == key) hi++;
    };
    auto overlap = [&](const Sq& A, const Sq& B) -> bool {
        // true if penetration depth > EPS
        double dx = B.x - A.x, dy = B.y - A.y;
        if (dx * dx + dy * dy >= 2.0) return false;  // circumradius sqrt(2)/2 each
        // relative rotation
        double rc = fabs(A.c * B.c + A.s * B.s), rs = fabs(A.c * B.s - A.s * B.c);
        double rb = 0.5 * (rc + rs);  // projection radius of one square onto the other's axis
        // axes of A
        double p1 = fabs(dx * A.c + dy * A.s), p2 = fabs(-dx * A.s + dy * A.c);
        if (0.5 + rb - p1 <= EPS) return false;
        if (0.5 + rb - p2 <= EPS) return false;
        double q1 = fabs(dx * B.c + dy * B.s), q2 = fabs(-dx * B.s + dy * B.c);
        if (0.5 + rb - q1 <= EPS) return false;
        if (0.5 + rb - q2 <= EPS) return false;
        return true;
    };
    for (size_t i = 0; i < N; i++) {
        long long cx = cellOf(sq[i].x), cy = cellOf(sq[i].y);
        for (long long ax = -1; ax <= 1; ax++)
            for (long long ay = -1; ay <= 1; ay++) {
                size_t lo, hi;
                findRange(mk(cx + ax, cy + ay), lo, hi);
                for (size_t t = lo; t < hi; t++) {
                    size_t j = (size_t)keys[t].second;
                    if (j <= i) continue;
                    if (overlap(sq[i], sq[j])) {
                        char b[200];
                        snprintf(b, sizeof b, "squares %zu and %zu overlap", i + 1, j + 1);
                        finish(0, b);
                    }
                }
            }
    }

    // ---- scoring
    long long r = (long long)floor(sqrt((double)n));
    while (r * r > n) r--;
    while ((r + 1) * (r + 1) <= n) r++;
    char b[300];
    if (r * r == n) {
        double P = (L <= (double)r + 1e-12) ? 100.0 : 0.0;
        snprintf(b, sizeof b, "valid n=%lld (square) L=%.12f target=%lld", n, L, r);
        finish(P, b);
    }
    double Llow = 60.0 * sref / L, P;
    if (Llow <= 60.0) P = Llow;
    else P = min(100.0, 60.0 + log(sref / L));
    snprintf(b, sizeof b, "valid n=%lld L=%.12f s=%.12f", n, L, sref);
    finish(P, b);
    return 0;
}
