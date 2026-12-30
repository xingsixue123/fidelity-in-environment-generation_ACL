// Checker for problem 112 (SphereSpread: maximise the minimum pairwise distance of n points in the unit ball).
// usage: check <input> <contestant output> <reference file; first token = R, the stored reference distance>
#include <bits/stdc++.h>
using namespace std;
// ---------- streaming token reader (whitespace separated, bounded) ----------
struct Reader {
    FILE* f;
    unsigned char buf[1 << 16];
    size_t pos = 0, len = 0;
    unsigned long long total = 0;
    bool over = false;  // exceeded byte cap
    unsigned long long cap = 400ull << 20;  // max bytes consumed
    explicit Reader(FILE* ff) : f(ff) {}
    int get() {
        if (pos == len) {
            if (!f) return -1;
            len = fread(buf, 1, sizeof buf, f);
            pos = 0;
            if (len == 0) return -1;
            total += len;
            if (total > cap) { over = true; len = 0; return -1; }
        }
        return buf[pos++];
    }
    int peek() {
        int c = get();
        if (c >= 0) --pos;
        return c;
    }
    static bool isws(int c) { return c == ' ' || c == '\n' || c == '\t' || c == '\r' || c == '\v' || c == '\f'; }
    // reads next token (<= maxlen chars). returns false at EOF / too long / over
    bool token(string& t, size_t maxlen = 64) {
        t.clear();
        int c;
        while ((c = get()) >= 0 && isws(c)) {}
        if (c < 0) return false;
        while (c >= 0 && !isws(c)) {
            if (t.size() >= maxlen) return false;
            t.push_back((char)c);
            c = get();
        }
        return true;
    }
    bool integer(long long& v) {
        string t;
        if (!token(t, 24)) return false;
        size_t i = 0;
        bool neg = false;
        if (t[0] == '+' || t[0] == '-') { neg = t[0] == '-'; i = 1; }
        if (i >= t.size() || t.size() - i > 18) return false;
        long long r = 0;
        for (; i < t.size(); i++) {
            if (t[i] < '0' || t[i] > '9') return false;
            r = r * 10 + (t[i] - '0');
        }
        v = neg ? -r : r;
        return true;
    }
    // true iff only whitespace remains (and the cap was not hit)
    bool cleanEnd() {
        int c;
        while ((c = get()) >= 0 && isws(c)) {}
        return c < 0 && !over;
    }
};

static void finish(double pts, const char* why) {
    if (why && *why) printf("%s\n", why);
    if (pts < 0) pts = 0;
    if (pts > 100) pts = 100;
    printf("POINTS %.6f\n", pts);
    exit(0);
}
static void gradererr(const char* msg) {
    fprintf(stderr, "GRADER ERROR: %s\n", msg);
    printf("GRADER ERROR: %s\n", msg);
    exit(3);
}


// strict real-number token: [+-]? (digits [. digits*] | . digits) ([eE][+-]?digits)?
static bool parseReal(const string& t, double& v) {
    size_t i = 0, n = t.size();
    if (i < n && (t[i] == '+' || t[i] == '-')) i++;
    size_t d1 = 0, d2 = 0;
    while (i < n && isdigit((unsigned char)t[i])) { i++; d1++; }
    if (i < n && t[i] == '.') { i++; while (i < n && isdigit((unsigned char)t[i])) { i++; d2++; } }
    if (d1 + d2 == 0) return false;
    if (i < n && (t[i] == 'e' || t[i] == 'E')) {
        i++;
        if (i < n && (t[i] == '+' || t[i] == '-')) i++;
        size_t d3 = 0;
        while (i < n && isdigit((unsigned char)t[i])) { i++; d3++; }
        if (d3 == 0) return false;
    }
    if (i != n) return false;
    char* end;
    v = strtod(t.c_str(), &end);
    return *end == 0 && std::isfinite(v);
}
static bool realTok(Reader& r, double& v) {
    string t;
    if (!r.token(t, 100)) return false;
    return parseReal(t, v);
}
int main(int argc, char** argv) {
    if (argc < 3) gradererr("usage");
    FILE* fi = fopen(argv[1], "rb");
    if (!fi) gradererr("cannot open input");
    Reader in(fi);
    long long n;
    if (!in.integer(n) || n < 2 || n > 100000) gradererr("bad input n");

    // stored reference distance R: first value of the reference output; missing / non-positive => grader failure
    double R = 0;
    {
        if (argc < 4) gradererr("reference file argument missing");
        FILE* fr = fopen(argv[3], "rb");
        if (!fr) gradererr("reference file missing");
        Reader rr(fr);
        if (!realTok(rr, R) || !(R > 0)) gradererr("reference value missing or non-positive");
    }

    FILE* fo = fopen(argv[2], "rb");
    if (!fo) finish(0, "cannot open output");
    Reader out(fo);
    double claimed;
    if (!realTok(out, claimed)) finish(0, "invalid: cannot read min_dist");
    vector<array<double, 3>> p(n);
    for (long long i = 0; i < n; i++)
        for (int k = 0; k < 3; k++)
            if (!realTok(out, p[i][k])) finish(0, "invalid: point coordinates truncated or malformed");
    if (!out.cleanEnd()) finish(0, "invalid: extra non-whitespace output after the answer (or output too large)");
    for (long long i = 0; i < n; i++) {
        double s = p[i][0] * p[i][0] + p[i][1] * p[i][1] + p[i][2] * p[i][2];
        if (!(s <= 1.0 + 1e-9)) finish(0, "invalid: a point lies outside the unit sphere");
    }
    double best = 1e300;
    for (long long i = 0; i < n; i++)
        for (long long j = i + 1; j < n; j++) {
            double dx = p[i][0] - p[j][0], dy = p[i][1] - p[j][1], dz = p[i][2] - p[j][2];
            double d2 = dx * dx + dy * dy + dz * dz;
            if (d2 < best) best = d2;
        }
    double actual = sqrt(best);
    if (!(fabs(claimed - actual) <= 1e-6 * max(1.0, fabs(actual)))) {
        printf("claimed %.10f actual %.10f\n", claimed, actual);
        finish(0, "invalid: claimed min_dist does not match the actual minimum distance");
    }
    double X = claimed;
    double L = 60.0 * X / R;
    double P;
    if (X <= 0) P = 0;
    else if (L <= 60.0) P = L;
    else P = min(100.0, 60.0 + log(X / R));
    printf("n=%lld X=%.8f R=%.8f\n", n, X, R);
    finish(P, "");
}
