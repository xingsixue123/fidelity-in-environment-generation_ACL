// Checker for problem 112 (SphereSpread).
// usage: check <input> <contestant output> <reference>
// reference file: its first token is R, the stored reference minimum distance (must be > 0, else
// this is a grader failure: exit code 2 and no POINTS line).
// Output: min_dist, then n lines of "x y z". Whitespace is free, extra non-whitespace output => invalid.
#include <bits/stdc++.h>
using namespace std;

static void finish(double pts, const string& msg) {
    printf("%s\n", msg.c_str());
    if (pts < 0) pts = 0;
    if (pts > 100) pts = 100;
    printf("POINTS %.6f\n", pts);
    exit(0);
}

static bool isws(char c) { return c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\v' || c == '\f'; }

struct Tok {
    string buf; size_t p = 0;
    bool load(const char* fn, size_t cap) {
        FILE* f = fopen(fn, "rb");
        if (!f) return false;
        if (fseek(f, 0, SEEK_END) != 0) { fclose(f); return false; }
        long sz = ftell(f);
        if (sz < 0 || (size_t)sz > cap) { fclose(f); return false; }
        fseek(f, 0, SEEK_SET);
        buf.resize((size_t)sz);
        size_t got = sz > 0 ? fread(&buf[0], 1, (size_t)sz, f) : 0;
        fclose(f);
        buf.resize(got);
        return true;
    }
    void skipws() { while (p < buf.size() && isws(buf[p])) p++; }
    bool atEnd() { skipws(); return p >= buf.size(); }
    // plain decimal real: [+-]? digits [. digits] ([eE][+-]?digits)?  (also ".5" and "5.")
    bool nextReal(double& out) {
        skipws();
        if (p >= buf.size()) return false;
        size_t q = p;
        size_t e = q;
        while (e < buf.size() && !isws(buf[e])) e++;
        string t = buf.substr(q, e - q);
        size_t i = 0;
        if (i < t.size() && (t[i] == '+' || t[i] == '-')) i++;
        size_t d1 = 0, d2 = 0;
        while (i < t.size() && isdigit((unsigned char)t[i])) { i++; d1++; }
        if (i < t.size() && t[i] == '.') { i++; while (i < t.size() && isdigit((unsigned char)t[i])) { i++; d2++; } }
        if (d1 + d2 == 0) return false;
        if (i < t.size() && (t[i] == 'e' || t[i] == 'E')) {
            i++;
            if (i < t.size() && (t[i] == '+' || t[i] == '-')) i++;
            size_t d3 = 0;
            while (i < t.size() && isdigit((unsigned char)t[i])) { i++; d3++; }
            if (d3 == 0) return false;
        }
        if (i != t.size()) return false;
        char* endp = nullptr;
        double v = strtod(t.c_str(), &endp);
        if (!isfinite(v)) return false;
        p = e; out = v;
        return true;
    }
};

int main(int argc, char** argv) {
    if (argc < 3) { printf("usage\nPOINTS 0\n"); return 0; }
    // input
    long long n;
    {
        ifstream in(argv[1]);
        if (!(in >> n)) { printf("bad input\nPOINTS 0\n"); return 0; }
    }
    // reference
    double R = -1;
    {
        Tok rf;
        bool ok = argc >= 4 && rf.load(argv[3], 1 << 23) && rf.nextReal(R) && R > 0 && isfinite(R);
        if (!ok) {
            printf("GRADER FAILURE: missing or non-positive reference distance\n");
            fprintf(stderr, "GRADER FAILURE: missing or non-positive reference distance\n");
            return 2;
        }
    }
    Tok out;
    if (!out.load(argv[2], 1 << 23)) finish(0, "output unreadable or too large");
    double X;
    if (!out.nextReal(X)) finish(0, "missing/invalid min_dist");
    vector<array<long double, 3>> pt(n);
    for (long long i = 0; i < n; i++)
        for (int k = 0; k < 3; k++) {
            double v;
            if (!out.nextReal(v)) finish(0, "missing/invalid coordinate");
            pt[i][k] = v;
        }
    if (!out.atEnd()) finish(0, "extra non-whitespace output after the complete answer");
    for (long long i = 0; i < n; i++) {
        long double r2 = pt[i][0] * pt[i][0] + pt[i][1] * pt[i][1] + pt[i][2] * pt[i][2];
        if (!(r2 <= 1.0L + 1e-9L)) finish(0, "a point lies outside the unit sphere");
    }
    long double best = 1e30L;
    for (long long i = 0; i < n; i++)
        for (long long j = i + 1; j < n; j++) {
            long double dx = pt[i][0] - pt[j][0], dy = pt[i][1] - pt[j][1], dz = pt[i][2] - pt[j][2];
            long double d2 = dx * dx + dy * dy + dz * dz;
            if (d2 < best) best = d2;
        }
    double actual = (double)sqrtl(best);
    if (!(X >= 0) || fabs(X - actual) > 1e-6 * max(1.0, fabs(actual))) finish(0, "claimed min_dist does not match the actual minimum distance");
    double L = 60.0 * X / R;
    double P;
    if (L <= 60.0) P = L;
    else P = min(100.0, 60.0 + log(X / R));
    char buf[160]; snprintf(buf, sizeof buf, "valid, X=%.9f actual=%.9f R=%.9f", X, actual, R);
    finish(P, buf);
}
