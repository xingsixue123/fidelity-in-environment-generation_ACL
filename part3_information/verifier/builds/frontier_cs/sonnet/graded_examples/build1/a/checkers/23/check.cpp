// Checker for problem 23 (A=B).  usage: check <input(Tid)> <output(program)> <reference>
// The checker generates the test strings from Tid (deterministic), runs the contestant's A=B program on every
// string and scores the file as the mean of per-string scores; any wrong answer / limit violation gives 0.
#include <bits/stdc++.h>
#include "abinterp.hpp"
using namespace std;
typedef unsigned long long u64;

static void finish(double pts, const char* msg) {
    if (!(pts >= 0)) pts = 0;
    if (pts > 100) pts = 100;
    printf("%s\nPOINTS %.6f\n", msg, pts);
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

// ---------------------------------------------------------------- generator
struct Rng {
    mt19937_64 g;
    explicit Rng(u64 seed) : g(seed) {}
    long long in(long long lo, long long hi) { return lo + (long long)(g() % (u64)(hi - lo + 1)); }
    bool coin(int percent) { return in(0, 99) < percent; }
};
static string rstr(Rng& R, int n, int alpha = 3) {
    string s(n, 'a');
    for (auto& c : s) c = 'a' + (char)R.in(0, alpha - 1);
    return s;
}
// make a pair (s,t) with |s|=ls, |t|=lt of the given family
static pair<string, string> mkpair(Rng& R, int ls, int lt, int fam) {
    string s, t;
    switch (fam) {
        case 0:  // plain random
            s = rstr(R, ls); t = rstr(R, lt); break;
        case 1:  // t is a substring of s (if it fits)
            s = rstr(R, ls);
            if (lt <= ls) { int p = (int)R.in(0, ls - lt); t = s.substr(p, lt); }
            else t = rstr(R, lt);
            break;
        case 2:  // near miss: substring of s with one mutated char
            s = rstr(R, ls);
            if (lt <= ls) {
                int p = (int)R.in(0, ls - lt); t = s.substr(p, lt);
                int k = (int)R.in(0, lt - 1);
                t[k] = 'a' + (char)((t[k] - 'a' + 1 + R.in(0, 1)) % 3);
            } else t = rstr(R, lt);
            break;
        case 3:  // unary-ish: s = a^ls, t = a^(lt-1) b  or a^lt
            s = string(ls, 'a');
            t = string(lt, 'a');
            if (R.coin(60)) t[lt - 1] = 'b';
            break;
        case 4:  // periodic s, t periodic
            for (int i = 0; i < ls; i++) s += "ab"[i % 2];
            for (int i = 0; i < lt; i++) t += "ab"[i % 2];
            if (R.coin(50) && lt > 0) t[lt - 1] = 'c';
            break;
        case 5:  // binary alphabet random (many partial matches)
            s = rstr(R, ls, 2); t = rstr(R, lt, 2); break;
        case 6:  // t is a prefix or suffix of s
            s = rstr(R, ls);
            if (lt <= ls) t = R.coin(50) ? s.substr(0, lt) : s.substr(ls - lt);
            else t = rstr(R, lt);
            break;
        case 7:  // t = s or contains s
            s = rstr(R, ls);
            t = (lt >= ls) ? s + rstr(R, lt - ls) : s.substr(0, lt);
            break;
        default:
            s = rstr(R, ls); t = rstr(R, lt);
    }
    return {s, t};
}

static const int LS_TINY = 7;
static vector<string> genTests(long long Tid) {
    Rng R((u64)Tid * 0x9E3779B97F4A7C15ULL + 12345);
    int idx = (int)(Tid % 100);
    vector<string> out;
    auto add = [&](int ls, int lt, int fam) {
        auto p = mkpair(R, ls, lt, fam);
        out.push_back(p.first + "S" + p.second);
    };
    // every file starts with a few basic strings (short t that does / does not occur): these are the usual
    // places where sloppy programs go wrong
    add(3, 1, 1); add(4, 2, 1); add(5, 3, 1); add(4, 1, 2);
    switch (idx) {
        case 11: case 12: case 13: case 14: case 15: case 16:   // many tiny strings, |t| <= |s|
            // stratified over (|s|,|t|) so that the mean is stable across seeds
            for (int ls = 1; ls <= LS_TINY; ls++)
                for (int lt = 1; lt <= ls; lt++)
                    for (int rep = 0; rep < 12; rep++) add(ls, lt, rep % 3);
            break;
        case 1:   // small strings, |t| <= |s|
            for (int i = 0; i < 40; i++) {
                int ls = (int)R.in(4, 11), lt = (int)R.in(1, ls);
                add(ls, lt, (int)R.in(0, 6));
            }
            break;
        case 2:   // somewhat larger, |t| <= |s|
            for (int i = 0; i < 40; i++) {
                int ls = (int)R.in(6, 20), lt = (int)R.in(1, ls);
                add(ls, lt, (int)R.in(0, 6));
            }
            break;
        case 3:   // exhaustive tiny strings including |t| > |s|
            for (int ls = 1; ls <= 3; ls++)
                for (int lt = 1; lt <= 3; lt++)
                    for (int rep = 0; rep < 3; rep++) add(ls, lt, (int)R.in(0, 2));
            for (int i = 0; i < 20; i++) add((int)R.in(1, 8), (int)R.in(1, 8), (int)R.in(0, 2));
            break;
        case 4:   // random lengths up to ~80, t may be longer than s
            for (int i = 0; i < 30; i++) add((int)R.in(1, 40), (int)R.in(1, 40), (int)R.in(0, 7));
            break;
        case 5:   // long s, short t
            for (int i = 0; i < 4; i++) {
                int lt = (int)R.in(10, 90);
                add(996 - lt, lt, (int)R.in(0, 2));
            }
            break;
        case 6:   // long balanced-ish strings
            for (int i = 0; i < 6; i++) {
                int ls = (int)R.in(450, 800), lt = (int)R.in(40, 160);
                add(ls, lt, (int)R.in(0, 2));
            }
            break;
        case 7:   // structured (unary / periodic / binary) strings, up to L~600, t may be longer than s
            for (int i = 0; i < 6; i++) {
                int ls = (int)R.in(50, 300), lt = (int)R.in(50, 300);
                add(ls, lt, 3 + (i % 3));
            }
            for (int i = 0; i < 10; i++) add((int)R.in(1, 12), (int)R.in(1, 12), 3 + (i % 3));
            break;
        case 8:   // extremes: maximal length, extreme splits
            add(998, 1, 0);
            add(1, 998, 0);
            add(500, 499, 1);
            add(2, 2, 0); add(1, 1, 0); add(1, 1, 1);
            add(3, 5, 7); add(5, 5, 7);
            break;
        case 9:   // t equal to / containing s, prefix / suffix cases
            for (int i = 0; i < 12; i++) {
                int ls = (int)R.in(1, 40), lt = (int)R.in(1, 40);
                add(ls, lt, i % 2 ? 7 : 6);
            }
            add(300, 300, 7);
            break;
        default:  // 10 and any other Tid: broad mixture
            for (int i = 0; i < 24; i++) {
                int ls = (int)R.in(1, 60), lt = (int)R.in(1, 60);
                add(ls, lt, (int)R.in(0, 7));
            }
            add((int)R.in(400, 600), (int)R.in(300, 400), (int)R.in(0, 2));
            break;
    }
    return out;
}

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    long long Tid = atoll(slurp(argv[1], 1 << 12).c_str());
    vector<string> tests = genTests(Tid);
    if (getenv("AB_DUMP")) {
        for (auto& s : tests) printf("%s\n", s.c_str());
        return 0;
    }
    string out = slurp(argv[2], 1 << 22);
    vector<string> lines;
    {
        size_t pos = 0;
        while (pos < out.size()) {
            size_t e = out.find('\n', pos);
            if (e == string::npos) e = out.size();
            string ln = out.substr(pos, e - pos);
            while (!ln.empty() && isspace((unsigned char)ln.back())) ln.pop_back();
            if (!ln.empty()) lines.push_back(ln);
            pos = e + 1;
        }
    }
    if (lines.size() > 1000) finish(0, "more than 1000 instructions");
    ABProgram prog;
    string err = prog.parse(lines);
    if (!err.empty()) finish(0, err.c_str());
    ABRunner run(prog);
    double sum = 0;
    clock_t t0 = clock();
    for (auto& in : tests) {
        size_t k = in.find('S');
        string s = in.substr(0, k), t = in.substr(k + 1);
        string expect = s.find(t) != string::npos ? "1" : "0";
        long long L = (long long)in.size();
        long long C = max(2 * L * L, 50LL);
        run.reset();
        ABResult r = run.run(in, 2 * C, (size_t)(2 * (2 * L + 10)));
        if (r.status == 1) finish(0, "too many instruction executions");
        if (r.status == 2) finish(0, "string became too long");
        if (r.out != expect) finish(0, "wrong answer");
        double x = (double)r.steps, P;
        double Lx = 60.0 * max(0.0, (2.0 * C - x) / C);
        if (Lx <= 60.0) P = Lx;
        else P = min(100.0, 60.0 + log((double)C / x));
        sum += P;
        if ((double)(clock() - t0) / CLOCKS_PER_SEC > 8.0) finish(0, "checker time budget exceeded");
    }
    fprintf(stderr, "tests=%zu\n", tests.size());
    finish(sum / tests.size(), "ok");
}
