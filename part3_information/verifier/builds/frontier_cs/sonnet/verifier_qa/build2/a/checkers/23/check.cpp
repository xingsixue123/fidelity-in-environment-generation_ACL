#pragma GCC optimize("O3")
// Checker for problem 23 (A=B).
// usage: check <input (Tid)> <contestant output (the A=B program)> <reference (unused)>
//
// The contestant's A=B program is parsed strictly (see DECISIONS.md), then run on every string of the
// test set regenerated from Tid. All strings must be answered correctly within the execution-step and
// string-length limits, otherwise the file scores 0; the file score is the mean per-string score.
#include <bits/stdc++.h>
using namespace std;
typedef long long ll;
typedef unsigned long long u64;

static void finish(double pts, const string& msg) {
    printf("%s\n", msg.c_str());
    if (pts < 0) pts = 0;
    if (pts > 100) pts = 100;
    printf("POINTS %.6f\n", pts);
    exit(0);
}

// ---------------------------------------------------------------- program parsing
struct Instr { string a, b; bool ret; };

static int cmap[256];
static void initCmap() {
    memset(cmap, 0, sizeof cmap);
    int k = 1;
    for (char c = 'a'; c <= 'z'; c++) cmap[(unsigned char)c] = k++;
    for (char c = 'A'; c <= 'Z'; c++) cmap[(unsigned char)c] = k++;
    for (char c = '0'; c <= '9'; c++) cmap[(unsigned char)c] = k++;
}
static bool isAlnum(char c) { return cmap[(unsigned char)c] != 0; }

static vector<Instr> parseProgram(const string& raw, string& err) {
    vector<Instr> prog;
    if (raw.empty()) return prog;                 // no instructions at all
    string content = raw;
    // a single terminating newline is tolerated; every other line (even an empty one) must be an instruction
    if (content.back() == '\n') content.pop_back();
    size_t p = 0;
    int lineNo = 0;
    while (true) {
        size_t e = content.find('\n', p);
        string line = content.substr(p, e == string::npos ? string::npos : e - p);
        lineNo++;
        if (!line.empty() && line.back() == '\r') line.pop_back();   // CRLF
        // validate
        size_t eq = line.find('=');
        if (eq == string::npos) { err = "line " + to_string(lineNo) + ": no '='"; return {}; }
        if (line.find('=', eq + 1) != string::npos) { err = "line " + to_string(lineNo) + ": more than one '='"; return {}; }
        string a = line.substr(0, eq), b = line.substr(eq + 1);
        if (a.size() > 3) { err = "line " + to_string(lineNo) + ": string1 longer than 3"; return {}; }
        for (char c : a) if (!isAlnum(c)) { err = "line " + to_string(lineNo) + ": bad character in string1"; return {}; }
        bool ret = false;
        const string R = "(return)";
        if (b.compare(0, R.size(), R) == 0) { ret = true; b = b.substr(R.size()); }
        if (b.size() > 3) { err = "line " + to_string(lineNo) + ": string2 longer than 3"; return {}; }
        for (char c : b) if (!isAlnum(c)) { err = "line " + to_string(lineNo) + ": bad character in string2"; return {}; }
        prog.push_back({a, b, ret});
        if (prog.size() > 1000) { err = "more than 1000 instructions"; return {}; }
        if (e == string::npos) break;
        p = e + 1;
    }
    return prog;
}

// ---------------------------------------------------------------- interpreter
static const int INF16 = 32767;
struct Interp {
    vector<Instr> prog;
    vector<int16_t> tbl;           // pattern code -> first line index
    int e0 = INF16;                // first line with empty string1
    vector<vector<uint8_t>> s2;    // replacement codes
    vector<int> len1;
    vector<uint8_t> cur;
    vector<int16_t> bl;
    int len = 0;

    void build(const vector<Instr>& p) {
        prog = p;
        tbl.assign(63 * 63 * 63, (int16_t)INF16);
        s2.resize(p.size()); len1.resize(p.size());
        for (size_t i = 0; i < p.size(); i++) {
            for (char c : p[i].b) s2[i].push_back((uint8_t)cmap[(unsigned char)c]);
            len1[i] = p[i].a.size();
            if (p[i].a.empty()) { if (e0 == INF16) e0 = (int)i; continue; }
            int code = 0; int mult = 1;
            int c1 = cmap[(unsigned char)p[i].a[0]];
            int c2 = p[i].a.size() > 1 ? cmap[(unsigned char)p[i].a[1]] : 0;
            int c3 = p[i].a.size() > 2 ? cmap[(unsigned char)p[i].a[2]] : 0;
            code = (c1 * 63 + c2) * 63 + c3; (void)mult;
            if (tbl[code] == INF16) tbl[code] = (int16_t)i;
        }
        cur.assign(8192, 0); bl.assign(8192, (int16_t)INF16);
    }
    inline int16_t computeBl(int i) const {
        int c1 = cur[i];
        int v = tbl[c1 * 3969];
        if (i + 1 < len) {
            int c2 = cur[i + 1];
            int t = tbl[(c1 * 63 + c2) * 63];
            if (t < v) v = t;
            if (i + 2 < len) {
                int t3 = tbl[(c1 * 63 + c2) * 63 + cur[i + 2]];
                if (t3 < v) v = t3;
            }
        }
        return (int16_t)v;
    }
    // status: 0 ok (result in out), 1 too many steps, 2 string too long, 3 time budget exhausted
    int run(const string& in, ll maxSteps, int maxLen, string& out, ll& steps, double deadline) {
        len = (int)in.size();
        for (int i = 0; i < len; i++) cur[i] = (uint8_t)cmap[(unsigned char)in[i]];
        for (int i = 0; i < len; i++) bl[i] = computeBl(i);
        steps = 0;
        while (true) {
            int16_t m = INF16;
            for (int i = 0; i < len; i++) if (bl[i] < m) m = bl[i];
            int line, pos, l1;
            if (e0 < m) { line = e0; pos = 0; l1 = 0; }
            else if (m == INF16) break;
            else {
                line = m;
                pos = 0; while (bl[pos] != m) pos++;
                l1 = len1[line];
            }
            if (steps >= maxSteps) return 1;
            steps++;
            if ((steps & 0xFFFF) == 0 && (double)clock() / CLOCKS_PER_SEC > deadline) return 3;
            if (prog[line].ret) {
                out = prog[line].b;
                return 0;
            }
            int l2 = (int)s2[line].size();
            int nl = len - l1 + l2;
            if (nl > maxLen) return 2;
            if (l1 != l2) {
                memmove(&cur[pos + l2], &cur[pos + l1], len - pos - l1);
                memmove(&bl[pos + l2], &bl[pos + l1], (len - pos - l1) * sizeof(int16_t));
            }
            for (int k = 0; k < l2; k++) cur[pos + k] = s2[line][k];
            len = nl;
            int lo = max(0, pos - 2), hi = min(len, pos + l2);
            for (int i = lo; i < hi; i++) bl[i] = computeBl(i);
        }
        // normal termination: output is the current string
        static const char* rev = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789";
        out.clear();
        for (int i = 0; i < len; i++) out.push_back(rev[cur[i] - 1]);
        return 0;
    }
};

// ---------------------------------------------------------------- test-set generation
struct StrSet {
    ll count = 0;
    function<pair<string, string>(ll)> get;
    bool shuffled = false;
};

static string repeatc(char c, int n) { return string(n, c); }

static StrSet makeSet(ll Tid) {
    int k = (int)(Tid % 100);
    ll seed = Tid / 100;
    int fam = ((k - 1) % 16 + 16) % 16 + 1;   // 1..16
    mt19937_64 rng((u64)seed * 1000003ULL + (u64)fam * 7919ULL + 12345ULL);
    auto rnd = [&](int lo, int hi) { return lo + (int)(rng() % (u64)(hi - lo + 1)); };
    auto randStr = [&](int len) { string s; for (int i = 0; i < len; i++) s.push_back("abc"[rnd(0, 2)]); return s; };
    auto fixed = [&](vector<pair<string, string>> v) {
        StrSet S; S.count = v.size();
        S.get = [v](ll i) { return v[i]; };
        return S;
    };
    if (fam == 1) {
        return fixed({{"a", "b"}, {"abab", "abb"}, {"abc", "abc"}, {"cabcab", "bca"}});
    } else if (fam == 2) {
        vector<pair<string, string>> v;
        for (int i = 0; i < 100; i++) {
            string s = randStr(10);
            int st = rnd(0, 9), ln = rnd(1, 10 - st);
            string t = s.substr(st, ln);
            if (rnd(0, 99) < 60) {
                int p = rnd(0, (int)t.size() - 1);
                char c;
                do { c = "abc"[rnd(0, 2)]; } while (c == t[p]);
                t[p] = c;
            }
            v.push_back({s, t});
        }
        return fixed(v);
    } else if (fam == 3 || fam == 4) {
        string w = randStr(10);
        vector<pair<string, string>> v;
        for (int i = 0; i < 10; i++)
            for (int j = 0; j < 10; j++) {
                if (fam == 3) v.push_back({w.substr(i), w.substr(j)});         // suffix pairs
                else v.push_back({w.substr(0, i + 1), w.substr(0, j + 1)});    // prefix pairs
            }
        return fixed(v);
    } else if (fam == 5) {
        return fixed({{repeatc('c', 99) + "a", repeatc('c', 9) + "b"},
                      {repeatc('c', 99) + "a", repeatc('c', 9) + "a"},
                      {"a" + repeatc('c', 99), "b" + repeatc('c', 9)},
                      {"a" + repeatc('c', 99), "a" + repeatc('c', 9)}});
    } else if (fam == 6) {
        string s = randStr(500);
        string t = s.substr(125, 250);
        string t2 = t;
        { int p = rnd(0, 249); char c; do { c = "abc"[rnd(0, 2)]; } while (c == t2[p]); t2[p] = c; }
        // make sure the mutated one really is a non-substring (a mutation could create another occurrence)
        for (int tries = 0; s.find(t2) != string::npos && tries < 100; tries++) {
            t2 = t; int p = rnd(0, 249); char c; do { c = "abc"[rnd(0, 2)]; } while (c == t2[p]); t2[p] = c;
        }
        return fixed({{repeatc('c', 599) + "a", repeatc('c', 99) + "b"},
                      {repeatc('c', 599) + "a", repeatc('c', 99) + "a"},
                      {s, t}, {s, t2}});
    } else {
        // exhaustive blocks: all ordered pairs of {a,b,c}-strings of lengths 1..6, ten consecutive blocks
        static vector<string> all;
        all.clear();
        for (int len = 1; len <= 6; len++) {
            int tot = 1; for (int i = 0; i < len; i++) tot *= 3;
            for (int x = 0; x < tot; x++) {
                string s(len, 'a'); int y = x;
                for (int i = len - 1; i >= 0; i--) { s[i] = "abc"[y % 3]; y /= 3; }
                all.push_back(s);
            }
        }
        ll M = all.size();            // 1092
        ll total = M * M;
        int blk = fam - 7;            // 0..9
        ll lo = total * blk / 10, hi = total * (blk + 1) / 10;
        ll size = hi - lo;
        ll stride = 7919;
        while (__gcd(stride, size) != 1) stride += 2;
        StrSet S; S.count = size; S.shuffled = true;
        S.get = [lo, size, stride, M](ll q) {
            ll idx = lo + (ll)(((__int128)q * stride) % size);
            return make_pair(all[idx / M], all[idx % M]);
        };
        return S;
    }
}

int main(int argc, char** argv) {
    if (argc < 3) { printf("usage\nPOINTS 0\n"); return 0; }
    initCmap();
    ll Tid;
    {
        ifstream in(argv[1]);
        if (!(in >> Tid)) { printf("bad input\nPOINTS 0\n"); return 0; }
    }
    string raw;
    {
        FILE* f = fopen(argv[2], "rb");
        if (!f) finish(0, "cannot open output");
        char tmp[1 << 14]; size_t r;
        while ((r = fread(tmp, 1, sizeof tmp, f)) > 0) {
            raw.append(tmp, r);
            if (raw.size() > (1 << 20)) { fclose(f); finish(0, "program text far too large"); }
        }
        fclose(f);
    }
    string err;
    vector<Instr> prog = parseProgram(raw, err);
    if (!err.empty()) finish(0, "invalid program: " + err);
    Interp I;
    I.build(prog);
    StrSet S = makeSet(Tid);
#ifndef DEADLINE_SEC
#define DEADLINE_SEC 8.0
#endif
    const double DEADLINE = DEADLINE_SEC;   // CPU seconds
    double sum = 0; ll done = 0;
    bool timeUp = false;
    string out;
    for (ll q = 0; q < S.count; q++) {
        if ((q & 63) == 0 && (double)clock() / CLOCKS_PER_SEC > DEADLINE) { timeUp = true; break; }
        auto pr = S.get(q);
        const string& s = pr.first; const string& t = pr.second;
        string in = s + "S" + t;
        ll L = in.size();
        ll C = max(2 * L * L, 50LL);
        ll maxSteps = 2 * C;
        int maxLen = (int)(2 * (2 * L + 10));
        ll steps;
        int st = I.run(in, maxSteps, maxLen, out, steps, DEADLINE);
        if (st == 3) { timeUp = true; break; }
        if (st == 1) finish(0, "too many executions on input " + in.substr(0, 60));
        if (st == 2) finish(0, "string grew too long on input " + in.substr(0, 60));
        string expect = (s.find(t) != string::npos) ? "1" : "0";
        if (out != expect) finish(0, "wrong answer '" + out.substr(0, 20) + "' on input " + in.substr(0, 60));
        double x = (double)steps, c = (double)C;
        double Lx = 60.0 * max(0.0, (2 * c - x) / c);
        double P;
        if (steps == 0) P = 100;
        else if (Lx <= 60.0) P = Lx;
        else P = min(100.0, 60.0 + log(c / x));
        sum += P; done++;
    }
    if (done == 0) finish(0, "no string could be verified within the time budget");
    char buf[200];
    snprintf(buf, sizeof buf, "all %lld/%lld strings correct%s, family %d", done, (ll)S.count, timeUp ? " (time budget exhausted; remaining strings unverified)" : "", (int)((Tid % 100)));
    finish(sum / done, buf);
}
