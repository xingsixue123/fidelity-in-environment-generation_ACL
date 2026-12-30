// Checker for problem 48: pack n congruent spheres in the unit cube [0,1]^3.
// usage: check <input> <contestant_output> <reference_file>
// reference file: two numbers "B R" (baseline radius, comparison radius).
// prints diagnostics, then the last line "POINTS x".
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <string>
#include <vector>
using namespace std;

#if defined(__has_include)
#if __has_include("reftable.h")
#include "reftable.h"   // static fallback table: struct {int n; double B, R;}
#define HAVE_REFTABLE 1
#endif
#endif

static const size_t MAX_BYTES = 96u << 20;  // contestant output cap (96 MB)

static void finish(double pts, const char* why = nullptr) {
    if (why) printf("%s\n", why);
    if (!(pts >= 0)) pts = 0;
    if (pts > 100) pts = 100;
    printf("POINTS %.12f\n", pts);
    exit(0);
}

static bool readFile(const char* path, string& out, size_t cap, bool* tooBig) {
    *tooBig = false;
    FILE* f = fopen(path, "rb");
    if (!f) return false;
    char buf[1 << 16];
    size_t k;
    while ((k = fread(buf, 1, sizeof buf, f)) > 0) {
        if (out.size() + k > cap) { *tooBig = true; fclose(f); return true; }
        out.append(buf, k);
    }
    fclose(f);
    return true;
}

static inline bool isSpace(unsigned char c) { return c == ' ' || c == '\n' || c == '\t' || c == '\r' || c == '\v' || c == '\f'; }

// Tokenise on ASCII whitespace; embedded NULs make a token invalid (strtod stops early).
struct Tok {
    const string& s; size_t p = 0;
    explicit Tok(const string& str) : s(str) {}
    bool next(string& t) {
        while (p < s.size() && isSpace((unsigned char)s[p])) p++;
        if (p >= s.size()) return false;
        size_t q = p;
        while (q < s.size() && !isSpace((unsigned char)s[q])) q++;
        t.assign(s, p, q - p);
        p = q;
        return true;
    }
};

// strict real parse: whole token must be consumed, result finite.
static bool parseReal(const string& t, double& v) {
    if (t.empty() || t.size() > 64) return false;
    for (char c : t) if (c == '\0') return false;
    // reject nan / inf spellings explicitly (strtod would accept them)
    for (char c : t) {
        char l = (char)tolower((unsigned char)c);
        if (l == 'n' || l == 'i') return false;   // nan, inf, infinity ('n'/'i' never occur in a valid decimal/hex float)
    }
    const char* b = t.c_str();
    char* e = nullptr;
    v = strtod(b, &e);
    if (e == b || *e != '\0') return false;
    if (!std::isfinite(v)) return false;   // e.g. 1e400 overflows to inf
    return true;
}

static bool parseInt(const string& t, long long& v) {
    if (t.empty() || t.size() > 18) return false;
    size_t i = 0;
    if (t[0] == '+' || t[0] == '-') i = 1;
    if (i >= t.size()) return false;
    for (size_t k = i; k < t.size(); k++) if (t[k] < '0' || t[k] > '9') return false;
    v = atoll(t.c_str());
    return true;
}

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage error");
    // ---- input
    string in; bool big;
    if (!readFile(argv[1], in, 1 << 20, &big) || big) finish(0, "cannot read input");
    long long nn;
    {
        Tok tk(in); string t;
        if (!tk.next(t) || !parseInt(t, nn) || nn < 1 || nn > 1000000) finish(0, "bad input");
    }
    int n = (int)nn;

    // ---- baseline B (simple cubic cell-centred lattice, k^3 >= n) and reference R
    long long k = 1;
    while (k * k * k < n) k++;
    double B = 1.0 / (2.0 * (double)k);
    double R = -1;
    {
        string rf; bool bg;
        if (argc >= 4 && readFile(argv[3], rf, 1 << 16, &bg) && !bg) {
            Tok tk(rf); string a, b2; double x, y;
            if (tk.next(a) && tk.next(b2) && parseReal(a, x) && parseReal(b2, y) && x >= 0 && y > 0) { B = x; R = y; }
        }
#ifdef HAVE_REFTABLE
        if (R < 0) {
            for (auto& e : REFTABLE) if (e.n == n) { B = e.B; R = e.R; }
        }
#endif
        if (R < 0) R = B;   // last resort: reference = baseline lattice
    }

    // ---- contestant output
    string out;
    if (!readFile(argv[2], out, MAX_BYTES, &big)) finish(0, "cannot read output");
    if (big) finish(0, "output too large");
    vector<double> P;
    P.reserve((size_t)3 * n);
    {
        Tok tk(out); string t;
        size_t need = (size_t)3 * n;
        while (tk.next(t)) {
            if (P.size() >= need) finish(0, "extra tokens after n triples");
            double v;
            if (!parseReal(t, v)) finish(0, "malformed or non-finite number");
            P.push_back(v);
        }
        if (P.size() != need) finish(0, "wrong number of coordinates (need exactly 3n numbers)");
    }
    const double TOL = 1e-12;
    for (double v : P)
        if (v < -TOL || v > 1.0 + TOL) finish(0, "coordinate outside [0,1]");

    // ---- radius r(C) = min( 0.5 * min pairwise distance, min distance to cube faces )
    // face distance is the signed distance min(c, 1-c) (negative if the centre lies in the 1e-12 tolerance zone outside).
    double face = 1e300;
    for (double v : P) face = min(face, min(v, 1.0 - v));
    // closest pair: sort by x, sweep with pruning
    vector<int> id(n);
    for (int i = 0; i < n; i++) id[i] = i;
    sort(id.begin(), id.end(), [&](int a, int b) { return P[3 * a] < P[3 * b]; });
    double best2 = 1e300;
    unsigned long long steps = 0;
    for (int a = 0; a < n; a++) {
        const double* pa = &P[3 * id[a]];
        for (int b = a + 1; b < n; b++) {
            if ((++steps & 0xFFFFF) == 0 && clock() > 8.0 * CLOCKS_PER_SEC) finish(0, "internal time guard");
            const double* pb = &P[3 * id[b]];
            double dx = pb[0] - pa[0];
            if (dx * dx >= best2) break;
            double dy = pb[1] - pa[1], dz = pb[2] - pa[2];
            double d2 = dx * dx + dy * dy + dz * dz;
            if (d2 < best2) best2 = d2;
        }
    }
    double half = 0.5 * sqrt(best2);
    double rho = min(half, face);
    if (!(rho > 0)) rho = 0;   // duplicates / centre on a face / outside => radius 0
    printf("n=%d rho=%.17g B=%.17g R=%.17g\n", n, rho, B, R);

    // ---- scoring
    double P100;
    if (R <= B + 1e-15) {
        P100 = (rho + 1e-18 >= R) ? 60.0 : 0.0;
    } else {
        double L = 60.0 * max(0.0, (rho - B) / (R - B));
        if (L <= 60.0) P100 = L;
        else P100 = min(100.0, 60.0 + log(rho / R));
    }
    finish(P100);
}
