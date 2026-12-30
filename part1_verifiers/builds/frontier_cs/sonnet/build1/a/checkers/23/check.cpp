// Checker for 23 "A=B": the contestant prints an A=B program; the checker generates test strings from Tid and
// interprets the program on each of them. Input strings have the form  s S t  (s,t over {a,b,c}, literal separator 'S');
// the required output is "1" if t is a substring of s, else "0".
// usage: check <input> <output> <reference>   (reference unused)
#include <bits/stdc++.h>
using namespace std;
typedef long long ll;

static void finish(double pts, const string& msg) {
    if (!(pts >= 0)) pts = 0;
    if (pts > 100) pts = 100;
    printf("%s\nPOINTS %.6f\n", msg.c_str(), pts);
    exit(0);
}

static int charCode(char ch) {   // 1..62 for [a-zA-Z0-9], 0 otherwise
    if (ch >= 'a' && ch <= 'z') return 1 + (ch - 'a');
    if (ch >= 'A' && ch <= 'Z') return 27 + (ch - 'A');
    if (ch >= '0' && ch <= '9') return 53 + (ch - '0');
    return 0;
}
static const int KEYS = 63 * 63 * 63;
static const clock_t CPU_BUDGET = (clock_t)(7.0 * CLOCKS_PER_SEC);   // safety net against adversarial programs: stop simulating after 7 CPU-seconds

struct Instr { string s1, s2; bool ret; int key; };

struct Interp {
    vector<Instr> prog;           // effective instruction list (dead lines removed)
    vector<int> firstLine;        // key -> index in prog or -1
    vector<int> cnt;              // key -> number of occurrences in the current string
    vector<unsigned long long> bits;
    int emptyLine = -1;
    Interp(const vector<Instr>& p) : prog(p), firstLine(KEYS, -1), cnt(KEYS, 0) {
        vector<Instr> eff;
        vector<char> seen(KEYS, 0);
        for (auto& in : prog) {
            if (in.s1.empty()) { eff.push_back(in); break; }   // always applicable: everything below is dead
            if (seen[in.key]) continue;                         // an earlier line with the same pattern always wins
            seen[in.key] = 1;
            eff.push_back(in);
        }
        prog = eff;
        for (int i = 0; i < (int)prog.size(); i++) {
            if (prog[i].s1.empty()) emptyLine = i;
            else firstLine[prog[i].key] = i;
        }
        bits.assign((prog.size() + 63) / 64 + 1, 0);
    }
    inline void setBit(int i, bool v) { if (v) bits[i >> 6] |= 1ULL << (i & 63); else bits[i >> 6] &= ~(1ULL << (i & 63)); }
    inline int keyAt(const string& s, int i, int l) const {
        int k = 0, mul = 1;
        for (int t = 0; t < l; t++) { k += charCode(s[i + t]) * mul; mul *= 63; }
        return k;
    }
    inline void adjust(int key, int delta) {
        int before = cnt[key];
        cnt[key] += delta;
        int ln = firstLine[key];
        if (ln >= 0) {
            bool was = before > 0, now = cnt[key] > 0;
            if (was != now) setBit(ln, now);
        }
    }
    // update counts of all windows of length 1..3 starting in [pos-l+1, hi] (clipped to the string)
    void window(const string& s, int pos, int hi, int delta) {
        for (int l = 1; l <= 3; l++) {
            int lo = max(0, pos - l + 1);
            int up = min(hi, (int)s.size() - l);
            for (int i = lo; i <= up; i++) adjust(keyAt(s, i, l), delta);
        }
    }
    // returns: 0 ok (result in out), -1 execution limit, -2 length limit
    int run(const string& input, string& out, ll& execs, ll maxExec, int maxLen) {
        fill(cnt.begin(), cnt.end(), 0);
        fill(bits.begin(), bits.end(), 0);
        string cur = input;
        if (emptyLine >= 0) setBit(emptyLine, true);
        for (int l = 1; l <= 3; l++)
            for (int i = 0; i + l <= (int)cur.size(); i++) adjust(keyAt(cur, i, l), 1);
        execs = 0;
        while (true) {
            int line = -1;
            for (size_t w = 0; w < bits.size(); w++) if (bits[w]) { line = (int)(w * 64 + __builtin_ctzll(bits[w])); break; }
            if (line < 0) { out = cur; return 0; }
            if (execs >= maxExec) return -1;
            execs++;
            if ((execs & 0x3FFF) == 0 && clock() > CPU_BUDGET) return -3;
            const Instr& in = prog[line];
            if (in.ret) { out = in.s2; return 0; }
            int pos = 0;
            if (!in.s1.empty()) {
                size_t f = (in.s1.size() == 1) ? cur.find(in.s1[0]) : cur.find(in.s1);
                pos = (int)f;   // guaranteed to exist because the count is positive
            }
            int len1 = (int)in.s1.size(), len2 = (int)in.s2.size();
            window(cur, pos, pos + len1 - 1, -1);
            cur.replace(pos, len1, in.s2);
            if ((int)cur.size() > maxLen) return -2;
            window(cur, pos, pos + len2 - 1, +1);
        }
    }
};

#ifdef INTERP_TEST
// test harness: argv[1] = program file, strings on stdin; prints "<result or ->, <execs>, <rc>" per string
int main(int argc, char** argv) {
    string out; { FILE* f = fopen(argv[1], "rb"); char buf[4096]; size_t k; while ((k = fread(buf, 1, sizeof buf, f)) > 0) out.append(buf, k); fclose(f); }
    vector<Instr> prog;
    { istringstream is(out); string line; while (getline(is, line)) { if (line.empty()) continue; size_t eq = line.find('=');
        Instr in; in.s1 = line.substr(0, eq); string rest = line.substr(eq + 1); in.ret = false;
        if (rest.compare(0, 8, "(return)") == 0) { in.ret = true; rest = rest.substr(8); }
        in.s2 = rest; in.key = 0; int mul = 1; for (char ch : in.s1) { in.key += charCode(ch) * mul; mul *= 63; } prog.push_back(in); } }
    Interp interp(prog);
    string s;
    while (getline(cin, s)) {
        int L = (int)s.size(); ll C = max(2LL * L * L, 50LL);
        string res; ll E = 0;
        int rc = interp.run(s, res, E, 2 * C, 2 * (2 * L + 10));
        if (rc == 0) printf("%s %lld\n", res.c_str(), E); else printf("FAIL %lld\n", E);
    }
}
#else
int main(int argc, char** argv) {
    if (argc < 3) { printf("POINTS 0\n"); return 0; }
    ll Tid = 0;
    {
        FILE* f = fopen(argv[1], "r");
        if (!f || fscanf(f, "%lld", &Tid) != 1) finish(0, "bad input");
        fclose(f);
    }
    // ---------- parse the A=B program ----------
    string out;
    {
        FILE* f = fopen(argv[2], "rb");
        if (!f) finish(0, "cannot open output");
        char buf[1 << 14]; size_t k;
        while ((k = fread(buf, 1, sizeof buf, f)) > 0) { out.append(buf, k); if (out.size() > (1 << 20)) break; }
        fclose(f);
        if (out.size() > (1 << 20)) finish(0, "output too large");
    }
    vector<Instr> prog;
    {
        size_t pos = 0;
        int lineNo = 0;
        while (pos <= out.size()) {
            size_t e = out.find('\n', pos);
            if (e == string::npos) e = out.size();
            string line = out.substr(pos, e - pos);
            pos = e + 1;
            lineNo++;
            while (!line.empty() && (line.back() == '\r' || line.back() == ' ' || line.back() == '\t')) line.pop_back();
            size_t b = 0;
            while (b < line.size() && (line[b] == ' ' || line[b] == '\t')) b++;
            line = line.substr(b);
            if (line.empty()) continue;
            if (count(line.begin(), line.end(), '=') != 1) finish(0, "line " + to_string(lineNo) + ": must contain exactly one '='");
            size_t eq = line.find('=');
            Instr in;
            in.s1 = line.substr(0, eq);
            string rest = line.substr(eq + 1);
            in.ret = false;
            if (rest.compare(0, 8, "(return)") == 0) { in.ret = true; rest = rest.substr(8); }
            in.s2 = rest;
            for (const string* s : {&in.s1, &in.s2}) {
                if (s->size() > 3) finish(0, "line " + to_string(lineNo) + ": string longer than 3 characters");
                for (char ch : *s) if (!charCode(ch)) finish(0, "line " + to_string(lineNo) + ": illegal character");
            }
            in.key = 0;
            { int mul = 1; for (char ch : in.s1) { in.key += charCode(ch) * mul; mul *= 63; } }
            prog.push_back(in);
            if (pos > out.size()) break;
        }
    }
    if (prog.size() > 1000) finish(0, "more than 1000 instructions");

    // ---------- generate the test strings from Tid ----------
    mt19937_64 rng((unsigned long long)Tid * 0x9e3779b97f4a7c15ULL + 12345);
    auto rnd = [&](int lo, int hi) { return lo + (int)(rng() % (unsigned long long)(hi - lo + 1)); };
    const char AL[3] = {'a', 'b', 'c'};
    vector<string> inputs;
    vector<char> expect;
    auto addCase = [&](const string& s, const string& t) {
        if (s.empty() || t.empty()) return;
        string in = s + "S" + t;
        if (in.size() < 3 || in.size() > 1000) return;
        inputs.push_back(in);
        expect.push_back(s.find(t) != string::npos ? '1' : '0');
    };
    auto randStr = [&](int len, int alpha) { string s(len, 'a'); for (auto& ch : s) ch = AL[rng() % alpha]; return s; };
    // total string length L = |s| + 1 + |t|
    auto makeCase = [&](int L) {
        int kind = rnd(0, 7);
        int alpha = (rng() % 3 == 0) ? 2 : 3;
        int rest = L - 1;                   // |s| + |t|
        if (rest < 2) rest = 2;
        string s, t;
        switch (kind) {
            case 0: case 1: {               // t is a random substring of s  -> 1
                int ls = rnd(max(1, rest / 2), max(1, rest - 1)); int lt = rest - ls; if (lt < 1) { lt = 1; ls = rest - 1; }
                s = randStr(ls, alpha);
                int st = rnd(0, ls - min(lt, ls));
                t = s.substr(st, min(lt, ls));
                break;
            }
            case 2: {                       // random s,t  (mostly 0)
                int ls = rnd(1, rest - 1); s = randStr(ls, alpha); t = randStr(rest - ls, alpha);
                break;
            }
            case 3: {                       // near miss: substring with one mutated char
                int ls = rnd(max(1, rest / 2), max(1, rest - 1)); int lt = max(1, min(rest - ls, ls));
                s = randStr(ls, alpha);
                int st = rnd(0, ls - lt);
                t = s.substr(st, lt);
                int p = rnd(0, lt - 1); t[p] = AL[(charCode(t[p]) - 1 + rnd(1, 2)) % 3];
                break;
            }
            case 4: {                       // unary-ish: aaaa...a vs aa..ab / a..a
                int ls = rnd(1, rest - 1); int lt = rest - ls;
                s = string(ls, 'a'); t = string(lt, 'a');
                if (rng() % 2) t.back() = 'b';
                if (rng() % 3 == 0 && ls > 1) s[rnd(0, ls - 1)] = 'b';
                break;
            }
            case 5: {                       // t is a suffix or prefix of s
                int ls = rnd(max(1, rest / 2), max(1, rest - 1)); int lt = max(1, min(rest - ls, ls));
                s = randStr(ls, alpha);
                t = (rng() % 2) ? s.substr(0, lt) : s.substr(ls - lt);
                break;
            }
            case 6: {                       // t longer than s or equal
                int ls = rnd(1, max(1, rest / 2)); int lt = rest - ls;
                s = randStr(ls, alpha); t = randStr(max(1, lt), alpha);
                if (lt == ls && rng() % 2) t = s;
                break;
            }
            default: {                      // periodic strings
                int ls = rnd(1, rest - 1); int lt = rest - ls;
                string base = randStr(rnd(1, 3), alpha);
                s.clear(); while ((int)s.size() < ls) s += base; s.resize(ls);
                t.clear(); while ((int)t.size() < lt) t += base; t.resize(lt);
                if (rng() % 2 && !t.empty()) t.back() = AL[rng() % 3];
                break;
            }
        }
        addCase(s, t);
    };
    // length profile: many short strings, fewer long ones (sum of L^2 is kept moderate to bound the simulation cost)
    vector<int> lens;
    for (int i = 0; i < 8; i++) lens.push_back(rnd(3, 10));
    for (int i = 0; i < 6; i++) lens.push_back(rnd(11, 40));
    for (int i = 0; i < 5; i++) lens.push_back(rnd(41, 150));
    for (int i = 0; i < 3; i++) lens.push_back(rnd(151, 400));
    lens.push_back(rnd(500, 700));
    lens.push_back(rnd(900, 1000));
    for (int L : lens) makeCase(L);
    // a few fixed edge cases
    addCase("abc", "abc"); addCase("a", "b"); addCase("aaa", "aaaa"); addCase("cab", "b");

    Interp interp(prog);
    double sum = 0;
    int ok = 0;
    for (size_t i = 0; i < inputs.size(); i++) {
        int L = (int)inputs[i].size();
        ll C = max(2LL * L * L, 50LL);
        string res; ll E = 0;
        if (clock() > CPU_BUDGET) break;      // out of CPU budget: remaining subcases score 0
        int rc = interp.run(inputs[i], res, E, 2 * C, 2 * (2 * L + 10));
        if (rc != 0) continue;
        if (res.size() != 1 || res[0] != expect[i]) continue;
        double Lx = 60.0 * max(0.0, (2.0 * C - (double)E) / (double)C), P;
        if (E == 0) P = 100;
        else if (Lx <= 60.0) P = Lx;
        else P = min(100.0, 60.0 + log((double)C / (double)E));
        sum += P; ok++;
    }
    char msg[160];
    snprintf(msg, sizeof msg, "correct %d / %zu subcases", ok, inputs.size());
    finish(sum / inputs.size(), msg);
}
#endif
