// Checker for problem 23 (A=B: is t a substring of s?).
// usage: check <input: Tid> <contestant output: A=B program> <reference: unused>
// Prints "POINTS x" (x in [0,100]) as the last line.
#include "abinterp.h"
#include <cmath>
#include <fstream>
#include <iostream>
#include <sstream>
#include <algorithm>
using namespace std;

static void finish(double pts, const string& msg) {
    if (!(pts >= 0)) pts = 0;
    if (pts > 100) pts = 100;
    printf("%s\n", msg.c_str());
    printf("POINTS %.6f\n", pts);
    fflush(stdout);
    exit(0);
}

// ---------------------------------------------------------------- program parsing
static bool okChar(char c) {
    return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9');
}
static bool parseProgram(const string& text, vector<ab::Instr>& out, string& err) {
    size_t i = 0, lineNo = 0;
    while (i <= text.size()) {
        size_t j = text.find('\n', i);
        if (j == string::npos) j = text.size();
        string line = text.substr(i, j - i);
        i = j + 1;
        lineNo++;
        // tolerate surrounding whitespace (incl. '\r'); skip blank lines
        size_t a = 0, b = line.size();
        while (a < b && (line[a] == ' ' || line[a] == '\t' || line[a] == '\r')) a++;
        while (b > a && (line[b - 1] == ' ' || line[b - 1] == '\t' || line[b - 1] == '\r')) b--;
        line = line.substr(a, b - a);
        if (line.empty()) { if (j >= text.size()) break; continue; }
        size_t eq = line.find('=');
        if (eq == string::npos || line.find('=', eq + 1) != string::npos) {
            err = "line " + to_string(lineNo) + ": must contain exactly one '='";
            return false;
        }
        ab::Instr I;
        I.lhs = line.substr(0, eq);
        string r = line.substr(eq + 1);
        I.ret = false;
        if (r.compare(0, 8, "(return)") == 0) { I.ret = true; r = r.substr(8); }
        I.rhs = r;
        for (char c : I.lhs) if (!okChar(c)) { err = "line " + to_string(lineNo) + ": bad character in string1"; return false; }
        for (char c : I.rhs) if (!okChar(c)) { err = "line " + to_string(lineNo) + ": bad character in string2"; return false; }
        if (I.lhs.size() > 3 || I.rhs.size() > 3) { err = "line " + to_string(lineNo) + ": string longer than 3"; return false; }
        out.push_back(I);
        if (out.size() > 1000) { err = "more than 1000 instructions"; return false; }
        if (j >= text.size()) break;
    }
    return true;
}

// ---------------------------------------------------------------- deterministic RNG
struct Rng {
    uint64_t x;
    explicit Rng(uint64_t seed) : x(seed * 0x9E3779B97F4A7C15ULL + 0x1234567ULL) {}
    uint64_t next() {
        uint64_t z = (x += 0x9E3779B97F4A7C15ULL);
        z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
        z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
        return z ^ (z >> 31);
    }
    long long uni(long long lo, long long hi) { return lo + (long long)(next() % (uint64_t)(hi - lo + 1)); }
    double real() { return (next() >> 11) * (1.0 / 9007199254740992.0); }
    long long logUni(long long lo, long long hi) {  // log-uniform integer in [lo,hi]
        double v = exp(log((double)lo) + real() * (log((double)hi + 1) - log((double)lo)));
        long long r = (long long)v;
        return max(lo, min(hi, r));
    }
};

// ---------------------------------------------------------------- test generation
struct Tests {
    vector<pair<string, string>> v;
    void add(const string& s, const string& t) {
        if (s.empty() || t.empty()) return;
        size_t L = s.size() + t.size() + 1;
        if (L < 3 || L > 1000) return;
        v.push_back({s, t});
    }
};

static string randStr(Rng& r, int len, const string& alpha, bool periodic) {
    string s(len, 'a');
    if (periodic) {
        int bl = (int)r.uni(1, 4);
        string blk = randStr(r, bl, alpha, false);
        for (int i = 0; i < len; i++) s[i] = blk[i % bl];
        int muts = (int)r.uni(0, 2);
        for (int m = 0; m < muts && len > 0; m++) s[r.uni(0, len - 1)] = alpha[r.uni(0, alpha.size() - 1)];
    } else {
        for (int i = 0; i < len; i++) s[i] = alpha[r.uni(0, alpha.size() - 1)];
    }
    return s;
}

// one random pair with total length L (|s|+|t|+1 = L)
static void randomPair(Rng& r, Tests& T, int L, bool allowLonger) {
    int tot = L - 1;  // ls + lt
    int lt;
    double u = r.real();
    if (allowLonger && u < 0.35) lt = (int)r.uni(1, tot - 1);          // may exceed |s|
    else if (u < 0.6) lt = (int)r.uni(1, max(1, min(3, tot / 2)));     // short pattern
    else lt = (int)r.uni(1, max(1, tot / 2));                          // |t| <= |s|
    int ls = tot - lt;
    double ua = r.real();
    string letters = "abc";
    for (int i = 2; i > 0; i--) swap(letters[i], letters[r.uni(0, i)]);
    string alpha = ua < 0.1 ? letters.substr(0, 1) : ua < 0.4 ? letters.substr(0, 2) : letters;
    bool periodic = r.real() < 0.2;
    string s = randStr(r, ls, alpha, periodic);
    string t;
    double um = r.real();
    if (lt <= ls && um < 0.45) {  // positive: substring of s
        int p;
        double w = r.real();
        if (w < 0.15) p = 0;
        else if (w < 0.3) p = ls - lt;
        else p = (int)r.uni(0, ls - lt);
        t = s.substr(p, lt);
    } else if (lt <= ls && um < 0.7) {  // near miss: substring with one changed char
        int p = (int)r.uni(0, ls - lt);
        t = s.substr(p, lt);
        int q = r.real() < 0.5 ? lt - 1 : (int)r.uni(0, lt - 1);
        t[q] = "abc"[(t[q] - 'a' + r.uni(1, 2)) % 3];
    } else if (lt > ls && um < 0.5) {  // t contains s
        int extra = lt - ls;
        int pre = (int)r.uni(0, extra);
        t = randStr(r, pre, alpha, false) + s + randStr(r, extra - pre, alpha, false);
    } else {
        t = randStr(r, lt, periodic ? alpha : (r.real() < 0.5 ? alpha : string("abc")), periodic);
    }
    T.add(s, t);
}

static void edgeCases(Tests& T, bool allowLonger, bool large) {
    const char* small[][2] = {{"a", "a"}, {"a", "b"}, {"ab", "a"}, {"ab", "b"}, {"ab", "c"}, {"ab", "ab"},
                              {"ab", "ba"}, {"abc", "abc"}, {"abc", "cba"}, {"aaa", "aa"}, {"aab", "ab"},
                              {"aaa", "ab"}, {"abcabc", "ca"}, {"abcabc", "cc"}, {"cccb", "cb"}, {"bbbb", "bbbb"},
                              {"abababab", "abab"}, {"abababab", "abba"}, {"aaaaaaab", "aab"}, {"aaaaaaaa", "aab"}};
    for (auto& p : small) T.add(p[0], p[1]);
    if (allowLonger) {
        const char* lg[][2] = {{"a", "aa"}, {"a", "ab"}, {"ab", "abc"}, {"ab", "aba"}, {"abc", "abcabc"},
                               {"c", "cccc"}, {"aa", "aaa"}};
        for (auto& p : lg) T.add(p[0], p[1]);
    }
    if (large) {
        T.add(string(300, 'a'), string(59, 'a') + "b");
        T.add(string(299, 'a') + "b", string(59, 'a') + "b");
        T.add(string(398, 'b'), "b");
        T.add(string(398, 'b'), "c");
        string ab;
        for (int i = 0; i < 150; i++) ab += "ab";
        T.add(ab, "ba" + string(60, 'b'));
        T.add(ab.substr(0, 200), ab.substr(1, 150));
        if (allowLonger) {
            T.add("ab", string(397, 'a'));
            T.add(string(150, 'c'), string(151, 'c'));
        }
    }
}

static void exhaustive(Tests& T, int maxL) {
    for (int L = 3; L <= maxL; L++)
        for (int ls = (L - 1 + 1) / 2; ls <= L - 2; ls++) {
            int lt = L - 1 - ls;
            if (lt > ls) continue;
            long long ns = 1, nt = 1;
            for (int i = 0; i < ls; i++) ns *= 3;
            for (int i = 0; i < lt; i++) nt *= 3;
            for (long long a = 0; a < ns; a++) {
                string s(ls, 'a');
                long long x = a;
                for (int i = 0; i < ls; i++) { s[i] = 'a' + x % 3; x /= 3; }
                for (long long b = 0; b < nt; b++) {
                    string t(lt, 'a');
                    long long y = b;
                    for (int i = 0; i < lt; i++) { t[i] = 'a' + y % 3; y /= 3; }
                    T.add(s, t);
                }
            }
        }
}

// counts of random strings per length band: {count, Lmin, Lmax}
struct Band { int cnt, lo, hi; };

static Tests generate(long long tid) {
    Tests T;
    Rng r((uint64_t)tid);
    int k = (int)(tid % 100);
    auto bands = [&](const vector<Band>& bs, bool longer) {
        for (const Band& b : bs)
            for (int i = 0; i < b.cnt; i++) randomPair(r, T, (int)r.logUni(b.lo, b.hi), longer);
    };
    switch (k) {
        case 1: case 3:   // short strings
            edgeCases(T, k == 3, false);
            bands({{300, 3, 12}, {100, 12, 30}}, k == 3);
            break;
        case 2: case 4:   // short/medium strings
            edgeCases(T, k == 4, false);
            bands({{300, 3, 20}, {80, 20, 60}, {6, 60, 150}}, k == 4);
            break;
        case 5: case 6: case 9: case 10:  // long strings
            edgeCases(T, k >= 9, true);
            bands({{40, 3, 30}, {30, 30, 200}, {12, 200, 600}, {2, 900, 1000}}, k >= 9);
            break;
        case 7: case 8:   // medium strings
            edgeCases(T, true, false);
            bands({{100, 3, 30}, {60, 30, 200}, {4, 200, 400}}, true);
            break;
        default:          // exhaustive small strings + random
            edgeCases(T, false, false);
            exhaustive(T, 9);
            bands({{1000, 10, 40}, {350, 40, 150}, {3, 150, 400}}, false);
            break;
    }
    return T;
}

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check in out ref");
    long long tid = 0;
    {
        ifstream fin(argv[1]);
        if (!(fin >> tid)) tid = 0;
        if (tid < 0) tid = -tid;
    }
    string text;
    {
        FILE* f = fopen(argv[2], "rb");
        if (!f) finish(0, "cannot open output");
        const size_t CAP = 1 << 20;  // a valid program is far smaller (<=1000 short lines)
        text.resize(CAP + 1);
        size_t got = fread(&text[0], 1, CAP + 1, f);
        fclose(f);
        if (got > CAP) finish(0, "output too large");
        text.resize(got);
    }
    for (char c : text)
        if (c == '\0') finish(0, "NUL byte in output");
    vector<ab::Instr> prog;
    string err;
    if (!parseProgram(text, prog, err)) finish(0, "invalid program: " + err);

    ab::Program P;
    P.prepare(prog);
    ab::Runner R(P);
    Tests T = generate(tid);
    bool dbg = getenv("CHECK23_DEBUG") != nullptr;
    if (getenv("CHECK23_STATS")) {  // generation statistics only (development aid)
        double steps = 0, work = 0; int longer = 0, pos = 0;
        for (auto& pr : T.v) {
            double L = pr.first.size() + pr.second.size() + 1, C = max(2 * L * L, 50.0);
            steps += 2 * C; work += 2 * C * (4 * L + 20);
            longer += pr.second.size() > pr.first.size();
            pos += pr.first.find(pr.second) != string::npos;
        }
        fprintf(stderr, "k=%lld strings=%zu positive=%d longer_t=%d sum2C=%.3g sum2C*maxlen=%.3g\n",
                tid % 100, T.v.size(), pos, longer, steps, work);
    }

    double sum = 0;
    long long totalE = 0;
    for (size_t i = 0; i < T.v.size(); i++) {
        const string& s = T.v[i].first;
        const string& t = T.v[i].second;
        string in = s + "S" + t;
        long long L = (long long)in.size();
        long long C = max(2 * L * L, 50LL);
        ab::Result res = R.run(in, 2 * C, (size_t)(2 * (2 * L + 10)));
        string expect = s.find(t) != string::npos ? "1" : "0";
        auto shortIn = in.size() > 60 ? in.substr(0, 60) + "..." : in;
        if (res.st == ab::EXEC_LIMIT)
            finish(0, "string #" + to_string(i) + " (" + shortIn + ", L=" + to_string(L) + "): more than " + to_string(2 * C) + " executions");
        if (res.st == ab::LEN_LIMIT)
            finish(0, "string #" + to_string(i) + " (" + shortIn + ", L=" + to_string(L) + "): string length exceeds " + to_string(2 * (2 * L + 10)));
        if (res.out != expect)
            finish(0, "string #" + to_string(i) + " (" + shortIn + "): wrong answer, expected " + expect + ", got '" +
                          (res.out.size() > 30 ? res.out.substr(0, 30) + "..." : res.out) + "'");
        double x = (double)res.E, Cd = (double)C, p;
        double low = 60.0 * max(0.0, (2 * Cd - x) / Cd);
        if (res.E == 0) p = 100;
        else if (low <= 60) p = low;
        else p = min(100.0, 60.0 + log(Cd / x));
        sum += p;
        totalE += res.E;
        if (dbg) fprintf(stderr, "%zu %zu %s E=%lld C=%lld p=%.4f\n", s.size(), t.size(), expect.c_str(), res.E, C, p);
    }
    double pts = T.v.empty() ? 0 : sum / T.v.size();
    finish(pts, "OK: " + to_string(T.v.size()) + " strings correct, " + to_string(prog.size()) + " instructions, total executions " + to_string(totalE));
    return 0;
}
