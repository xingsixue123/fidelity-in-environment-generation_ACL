// Checker for problem 23 (A=B substring program).
// The test strings are generated deterministically from Tid (see DECISIONS.md).
#include <bits/stdc++.h>
#include "aeqb.h"
using namespace std;

static void out(double p) { if (!(p >= 0)) p = 0; if (p > 100) p = 100; printf("POINTS %.6f\n", p); fflush(stdout); exit(0); }

struct Rng {
    uint64_t x;
    explicit Rng(uint64_t s) : x(s * 0x9E3779B97F4A7C15ULL + 0x1234567ULL) {}
    uint64_t next() { uint64_t z = (x += 0x9e3779b97f4a7c15ULL); z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL; z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL; return z ^ (z >> 31); }
    long long range(long long lo, long long hi) { if (hi <= lo) return lo; return lo + (long long)(next() % (uint64_t)(hi - lo + 1)); }
    double real() { return (next() >> 11) * (1.0 / 9007199254740992.0); }
};

struct Case { string s, t; };

static string rstr(Rng& r, int n, const string& al) { string s(n, 'a'); for (auto& c : s) c = al[r.next() % al.size()]; return s; }

// build one case with |s| = n, |t| = k
static Case make(Rng& r, int n, int k, int kind) {
    static const char* ALS[3] = {"abc", "ab", "a"};
    string al = ALS[0];
    double u = r.real();
    if (u < 0.15) al = ALS[1];
    Case c;
    switch (kind) {
    case 0: // random s, random t
        c.s = rstr(r, n, al); c.t = rstr(r, k, al); break;
    case 1: // planted: t is a substring of s (needs k <= n)
        c.s = rstr(r, n, al);
        if (k <= n) { int p = r.range(0, n - k); c.t = c.s.substr(p, k); } else c.t = rstr(r, k, al);
        break;
    case 2: { // near miss: planted then one character changed
        c.s = rstr(r, n, "ab");
        if (k <= n) { int p = r.range(0, n - k); c.t = c.s.substr(p, k); } else c.t = rstr(r, k, "ab");
        int q = r.range(0, k - 1); c.t[q] = (c.t[q] == 'a') ? 'b' : (c.t[q] == 'b' ? 'c' : 'a');
        break; }
    case 3: { // periodic / unary near-miss: s = a^n, t = a^(k-1) x
        char x = "bc"[r.next() % 2];
        c.s = string(n, 'a'); c.t = string(k, 'a');
        if (r.real() < 0.6) c.t[k - 1] = x; else if (r.real() < 0.5) c.s[n - 1] = x, c.t[k - 1] = x;
        break; }
    default: // planted at the very end
        c.s = rstr(r, n, al);
        if (k <= n) c.t = c.s.substr(n - k, k); else c.t = rstr(r, k, al);
    }
    return c;
}

// split total length L into (n, k), n + 1 + k = L
static void split(Rng& r, int L, bool allowLongT, int& n, int& k) {
    int tot = L - 1;  // >= 2
    if (allowLongT) k = r.range(1, tot - 1);
    else k = r.range(1, tot / 2);
    n = tot - k;
}

static vector<Case> generate(long long tid) {
    Rng r((uint64_t)tid);
    int mode = (int)(tid % 100);
    if (mode < 1 || mode > 16) mode = 1 + (int)(tid % 16);
    // per-mode parameters: number of strings, L range, whether |t| > |s| may appear
    int cnt, Lmin, Lmax; bool longT;
    switch (mode) {
        case 1:  cnt = 40; Lmin = 3;   Lmax = 18;   longT = false; break;
        case 2:  cnt = 40; Lmin = 3;   Lmax = 36;   longT = false; break;
        case 3:  cnt = 30; Lmin = 3;   Lmax = 20;   longT = true;  break;
        case 4:  cnt = 30; Lmin = 3;   Lmax = 60;   longT = true;  break;
        case 5:  cnt = 8;  Lmin = 3;   Lmax = 1000; longT = false; break;
        case 6:  cnt = 8;  Lmin = 3;   Lmax = 1000; longT = false; break;
        case 7: case 8: case 9: case 10:
                 cnt = 8;  Lmin = 100; Lmax = 1000; longT = true;  break;
        default: cnt = 100; Lmin = 3;   Lmax = 13;   longT = false; break;  // 11..16
    }
    vector<Case> v;
    for (int i = 0; i < cnt; i++) {
        int L = r.range(Lmin, Lmax);
        int n, k; split(r, L, longT && i != 0, n, k);  // case 0 is a guaranteed positive
        int kind;
        if (i == 0) kind = 1;                       // at least one positive
        else if (i == 1) kind = 0;                  // usually negative
        else kind = (int)(r.next() % 5);
        if (longT && i == 2) { if (L < 4) L = 4; int tot = L - 1; k = max(1, min(tot - 1, (int)r.range(tot / 2 + 1, tot - 1))); n = tot - k; kind = 0; }  // |t| > |s|
        if (n < 1) { n = 1; k = L - 2; }
        if (k < 1) { k = 1; n = L - 2; }
        v.push_back(make(r, n, k, kind));
    }
    // guarantee one negative case
    bool hasNeg = false; for (auto& c : v) if (c.s.find(c.t) == string::npos) hasNeg = true;
    if (!hasNeg) { Case& c = v[1]; size_t n = c.s.size(), k = c.t.size(); c.s = string(n, 'a'); c.t = string(k, 'a'); c.t[k - 1] = 'b'; }
    return v;
}

int main(int argc, char** argv) {
    if (argc < 3) out(0);
    long long tid = 0;
    { FILE* f = fopen(argv[1], "r"); if (!f || fscanf(f, "%lld", &tid) != 1) out(0); fclose(f); }
    bool debug = getenv("AB_DEBUG") != nullptr;
    if (getenv("AB_DUMP")) {  // developer aid: print generated cases
        for (auto& c : generate(tid)) printf("%s %s\n", c.s.c_str(), c.t.c_str());
        return 0;
    }

    string prog;
    { FILE* f = fopen(argv[2], "rb"); if (!f) out(0);
      char buf[1 << 16]; size_t k;
      while ((k = fread(buf, 1, sizeof buf, f)) > 0) { prog.append(buf, k); if (prog.size() > (8u << 20)) { fclose(f); out(0); } }
      fclose(f); }
    ABProgram P;
    if (!P.parse(prog, 1000)) { if (debug) fprintf(stderr, "parse error: %s\n", P.err.c_str()); out(0); }
    if (P.ins.empty()) out(0);

    vector<Case> cases = generate(tid);
    ABRunner R(P);
    R.deadline = 8.0;  // CPU seconds; leave margin below the 10 s checker limit
    double sum = 0; size_t done = 0;
    for (size_t i = 0; i < cases.size(); i++) {
        const Case& c = cases[i];
        string in = c.s + "S" + c.t;
        long long L = in.size();
        long long C = max(2 * L * L, 50LL);
        long long maxLen = 2 * (2 * L + 10);
        string res; long long E;
        int st = R.run(in, 2 * C, (int)maxLen, res, E);
        bool ans = c.s.find(c.t) != string::npos;
        if (debug) fprintf(stderr, "case %zu: |s|=%zu |t|=%zu L=%lld ans=%d status=%d out=%s E=%lld C=%lld\n", i, c.s.size(), c.t.size(), L, ans, st, res.substr(0, 8).c_str(), E, C);
        if (st == 4) {  // checker time budget exhausted: score the strings completed so far
            if (done == 0) out(0);
            out(sum / done);
        }
        if (st != 0 || res != (ans ? "1" : "0")) out(0);
        double x = (double)E, Cd = (double)C, p;
        if (E == 0) p = 100;
        else {
            double Lx = 60.0 * max(0.0, (2 * Cd - x) / Cd);
            if (Lx <= 60) p = Lx; else p = min(100.0, 60.0 + log(Cd / x));
        }
        sum += p; done++;
    }
    out(sum / cases.size());
}
