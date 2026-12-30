// Problem 23: A=B.  The contestant prints an A=B program that must decide "is t a substring of s" for inputs "sSt".
// The checker generates the sub-cases from Tid (deterministically), interprets the program on each of them and scores
// every sub-case separately (mean over sub-cases).
#include "common.h"
using namespace std;
typedef unsigned long long u64;

// ----------------------------------------------------------------------------------------------------------------
// Program representation + parsing
// ----------------------------------------------------------------------------------------------------------------
struct Instr {
    string s1, s2;
    bool ret = false;
};

static bool okChar(char c) { return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9'); }

// Parses the contestant's output.  Returns false (with message) when the program violates the statement's syntax.
static bool parseProgram(const string& text, vector<Instr>& prog, string& err) {
    size_t pos = 0;
    int lineNo = 0;
    while (pos <= text.size()) {
        size_t e = text.find('\n', pos);
        if (e == string::npos) e = text.size();
        string line = text.substr(pos, e - pos);
        pos = e + 1;
        lineNo++;
        while (!line.empty() && (line.back() == '\r' || line.back() == ' ' || line.back() == '\t')) line.pop_back();
        if (line.empty()) {
            if (e >= text.size()) break;
            continue;  // blank lines are ignored
        }
        size_t eq = line.find('=');
        if (eq == string::npos || line.find('=', eq + 1) != string::npos) {
            err = "line " + to_string(lineNo) + ": must contain exactly one '='";
            return false;
        }
        Instr in;
        in.s1 = line.substr(0, eq);
        string r = line.substr(eq + 1);
        const string RET = "(return)";
        if (r.compare(0, RET.size(), RET) == 0) {
            in.ret = true;
            r = r.substr(RET.size());
        }
        in.s2 = r;
        for (char c : in.s1)
            if (!okChar(c)) {
                err = "line " + to_string(lineNo) + ": illegal character in string1";
                return false;
            }
        for (char c : in.s2)
            if (!okChar(c)) {
                err = "line " + to_string(lineNo) + ": illegal character in string2";
                return false;
            }
        if (in.s1.size() > 3 || in.s2.size() > 3) {
            err = "line " + to_string(lineNo) + ": string1/string2 longer than 3 characters";
            return false;
        }
        prog.push_back(in);
        if (prog.size() > 1000) {
            err = "more than 1000 instructions";
            return false;
        }
        if (e >= text.size()) break;
    }
    return true;
}

// ----------------------------------------------------------------------------------------------------------------
// Interpreter.  The first executable line is found through occurrence counts of all <=3-character windows.
// ----------------------------------------------------------------------------------------------------------------
struct Interp {
    const vector<Instr>& prog;
    int nl;
    vector<int> patId;                 // window code -> pattern id (or -1)
    vector<vector<int>> linesOfPat;    // pattern id -> lines
    vector<int> cnt;                   // pattern id -> occurrence count in the current string
    vector<int> pidOfLine;
    u64 app[16];                       // bitset of currently applicable lines
    static int code(const char* p, int l) {
        int c = l << 18;
        for (int i = 0; i < l; i++) {
            unsigned char ch = (unsigned char)p[i];
            int v = (ch >= 'a' && ch <= 'z') ? ch - 'a' + 1 : (ch >= 'A' && ch <= 'Z') ? ch - 'A' + 27 : ch - '0' + 53;
            c |= v << (12 - 6 * i);
        }
        return c;
    }
    Interp(const vector<Instr>& p) : prog(p) {
        nl = prog.size();
        patId.assign(4 << 18, -1);
        pidOfLine.assign(nl, -1);
        for (int i = 0; i < nl; i++) {
            if (prog[i].s1.empty()) continue;
            int c = code(prog[i].s1.data(), prog[i].s1.size());
            if (patId[c] < 0) {
                patId[c] = linesOfPat.size();
                linesOfPat.push_back({});
            }
            pidOfLine[i] = patId[c];
            linesOfPat[patId[c]].push_back(i);
        }
        cnt.assign(linesOfPat.size(), 0);
    }
    void setLines(int pid, bool on) {
        for (int ln : linesOfPat[pid]) {
            if (on) app[ln >> 6] |= 1ULL << (ln & 63);
            else app[ln >> 6] &= ~(1ULL << (ln & 63));
        }
    }
    inline void addWin(const string& s, int i, int w) {
        int pid = patId[code(s.data() + i, w)];
        if (pid >= 0 && cnt[pid]++ == 0) setLines(pid, true);
    }
    inline void remWin(const string& s, int i, int w) {
        int pid = patId[code(s.data() + i, w)];
        if (pid >= 0 && --cnt[pid] == 0) setLines(pid, false);
    }
    // windows whose content changes when region [p, p+l) is replaced
    template <class F>
    void forWins(const string& s, int p, int l, F f) {
        int len = s.size();
        for (int w = 1; w <= 3; w++) {
            int lo = max(0, p - w + 1);
            int hi = min(len - w, l > 0 ? p + l - 1 : p - 1);
            for (int i = lo; i <= hi; i++) f(i, w);
        }
    }
    enum Status { OK, TOO_MANY_STEPS, TOO_LONG, TIMEOUT };
    // Runs the program on `input`.  result = final string.  steps = executed instructions.
    Status run(const string& input, long long maxSteps, size_t maxLen, string& result, long long& steps, double cpuDeadline) {
        string s = input;
        fill(cnt.begin(), cnt.end(), 0);
        memset(app, 0, sizeof app);
        for (int i = 0; i < nl; i++)
            if (prog[i].s1.empty()) app[i >> 6] |= 1ULL << (i & 63);
        for (int w = 1; w <= 3; w++)
            for (int i = 0; i + w <= (int)s.size(); i++) addWin(s, i, w);
        steps = 0;
        while (true) {
            int line = -1;
            for (int wd = 0; wd < 16; wd++)
                if (app[wd]) {
                    line = wd * 64 + __builtin_ctzll(app[wd]);
                    break;
                }
            if (line < 0 || line >= nl) {
                result = s;
                return OK;
            }
            if (steps >= maxSteps) return TOO_MANY_STEPS;
            steps++;
            if ((steps & 8191) == 0 && cpuDeadline > 0) {
                timespec ts;
                clock_gettime(CLOCK_PROCESS_CPUTIME_ID, &ts);
                if (ts.tv_sec + ts.tv_nsec * 1e-9 > cpuDeadline) return TIMEOUT;
            }
            const Instr& in = prog[line];
            if (in.ret) {
                result = in.s2;
                return OK;
            }
            size_t p = in.s1.empty() ? 0 : s.find(in.s1);
            // (the line is applicable, so the pattern occurs)
            int l1 = in.s1.size(), l2 = in.s2.size();
            forWins(s, (int)p, l1, [&](int i, int w) { remWin(s, i, w); });
            s.replace(p, l1, in.s2);
            if (s.size() > maxLen) return TOO_LONG;
            forWins(s, (int)p, l2, [&](int i, int w) { addWin(s, i, w); });
        }
    }
};

// ----------------------------------------------------------------------------------------------------------------
// Test generation from Tid
// ----------------------------------------------------------------------------------------------------------------
struct Sub {
    string in;
    bool ans;
};

static const char SEP = 'S';

static vector<Sub> generate(long long Tid) {
    mt19937_64 rng((u64)Tid * 0x9e3779b97f4a7c15ULL + 0x1234567ULL);
    auto R = [&](int lo, int hi) { return lo + (int)(rng() % (u64)(hi - lo + 1)); };
    vector<Sub> out;
    auto add = [&](const string& s, const string& t) {
        string s2 = s, t2 = t;
        if (s2.empty() || t2.empty()) return;
        if (t2.size() > 997) t2.resize(997);
        if (s2.size() + t2.size() + 1 > 1000) s2.resize(1000 - 1 - t2.size());
        Sub x;
        x.in = s2 + SEP + t2;
        x.ans = s2.find(t2) != string::npos;
        out.push_back(x);
        return;
        (void)x;
        x.ans = s.find(t) != string::npos;
        out.push_back(x);
    };
    auto rnd = [&](int len, int sigma) {
        string r(len, 'a');
        for (auto& c : r) c = 'a' + R(0, sigma - 1);
        return r;
    };
    // fixed tiny cases (always present)
    add("a", "a");
    add("a", "b");
    add("ab", "b");
    add("ab", "ba");
    add("c", "cc");
    // small random cases: total length 3..12
    for (int k = 0; k < 6; k++) {
        int L = R(3, 12), sigma = R(1, 3);
        int lt = R(1, max(1, L - 2)), ls = L - 1 - lt;
        string s = rnd(ls, sigma), t = (R(0, 1) && ls >= lt) ? s.substr(R(0, ls - lt), lt) : rnd(lt, sigma);
        add(s, t);
    }
    // sized cases: total length L, several shapes
    const int sizes[] = {16, 25, 40, 64, 100, 150, 250, 400, 600, 800, 1000};
    int shape = R(0, 7);
    for (int L : sizes) {
        shape = (shape + 1 + R(0, 2)) % 8;
        int sigma = (shape % 4 == 3) ? 1 : (shape % 2 ? 2 : 3);
        int lt;
        switch (R(0, 3)) {
            case 0: lt = R(1, 3); break;
            case 1: lt = max(1, (int)sqrt((double)L)); break;
            case 2: lt = R(1, max(1, (L - 1) / 2)); break;
            default: lt = R(max(1, (L - 1) / 3), max(1, (L - 2) * 2 / 3)); break;
        }
        lt = max(1, min(lt, L - 2));
        int ls = L - 1 - lt;
        string s = rnd(ls, sigma), t;
        switch (shape) {
            case 0:  // substring somewhere
                t = s.substr(R(0, ls - min(lt, ls)), min(lt, ls));
                break;
            case 1:  // random t (usually absent)
                t = rnd(lt, sigma);
                break;
            case 2: {  // near miss: substring with one character flipped
                t = s.substr(R(0, ls - min(lt, ls)), min(lt, ls));
                int q = R(0, t.size() - 1);
                t[q] = 'a' + (t[q] - 'a' + 1 + R(0, 1)) % 3;
                break;
            }
            case 3:  // unary text, pattern with a different last char or a clean power
                s = string(ls, 'a');
                t = string(min(lt, ls + R(0, 1)), 'a');
                if (R(0, 1)) t.back() = 'b';
                break;
            case 4:  // pattern at the very start
                t = s.substr(0, min(lt, ls));
                break;
            case 5:  // pattern at the very end
                t = s.substr(ls - min(lt, ls));
                break;
            case 6: {  // periodic text, shifted pattern
                string per = rnd(R(2, 4), 3);
                s.clear();
                while ((int)s.size() < ls) s += per;
                s.resize(ls);
                int st = R(0, max(0, ls - lt));
                t = s.substr(st, min(lt, ls - st));
                if (R(0, 2) == 0 && !t.empty()) t.back() = 'a' + (t.back() - 'a' + 1) % 3;
                break;
            }
            default:  // pattern longer than text (when possible) or equal to the text
                if (R(0, 1)) t = s;
                else t = s + rnd(R(1, 3), sigma);
                break;
        }
        if (t.empty()) t = "a";
        add(s, t);
    }
    return out;
}

#ifdef INTERP_TEST
// test harness: argv[1] = program file; stdin: lines "<string>"; prints "<steps> <result|STATUS>" per line
int main(int argc, char** argv) {
    ifstream f(argv[1]);
    stringstream ss;
    ss << f.rdbuf();
    vector<Instr> prog;
    string err;
    if (!parseProgram(ss.str(), prog, err)) {
        printf("PARSE ERROR %s\n", err.c_str());
        return 0;
    }
    Interp I(prog);
    string line;
    long long maxSteps = argc > 2 ? atoll(argv[2]) : 100000;
    while (getline(cin, line)) {
        string res;
        long long steps;
        auto st = I.run(line, maxSteps, argc > 3 ? atoll(argv[3]) : 100000, res, steps, 0);
        if (st == Interp::OK) printf("%lld [%s]\n", steps, res.c_str());
        else printf("%lld STATUS%d\n", steps, (int)st);
    }
}
#else
static double run(int argc, char** argv) {
    if (argc < 3) fail("usage");
    Reader in(argv[1]);
    if (!in.ok()) fail("cannot open input");
    long long Tid = in.needLL("Tid");
    FILE* f = fopen(argv[2], "rb");
    if (!f) fail("cannot open output");
    string text;
    {
        char buf[1 << 16];
        size_t k;
        while ((k = fread(buf, 1, sizeof buf, f)) > 0) {
            text.append(buf, k);
            if (text.size() > 4000000) {
                fclose(f);
                fail("output far too long");
            }
        }
        fclose(f);
    }
    vector<Instr> prog;
    string err;
    if (!parseProgram(text, prog, err)) fail(err);
    vector<Sub> subs = generate(Tid);
    Interp I(prog);
    double total = 0;
    int good = 0;
    timespec ts;
    clock_gettime(CLOCK_PROCESS_CPUTIME_ID, &ts);
    double deadline = ts.tv_sec + ts.tv_nsec * 1e-9 + 7.5;  // keep well inside the 10 s CPU limit
    bool timedOut = false;
    for (size_t idx = 0; idx < subs.size(); idx++) {
        const Sub& sb = subs[idx];
        long long L = sb.in.size();
        long long C = max(2 * L * L, 50LL);
        string res;
        long long steps = 0;
        double sc = 0;
        if (timedOut) {
            printf("subcase %zu (L=%lld): skipped (checker time budget exhausted) -> 0\n", idx + 1, L);
            continue;
        }
        auto st = I.run(sb.in, 2 * C, 2 * (2 * L + 10), res, steps, deadline);
        if (st == Interp::TIMEOUT) {
            timedOut = true;
            printf("subcase %zu (L=%lld): checker time budget exhausted -> 0\n", idx + 1, L);
            continue;
        }
        if (st != Interp::OK) {
            printf("subcase %zu (L=%lld): %s -> 0\n", idx + 1, L, st == Interp::TOO_MANY_STEPS ? "too many instruction executions" : "string too long");
            continue;
        }
        string want = sb.ans ? "1" : "0";
        if (res != want) {
            printf("subcase %zu (L=%lld): wrong output '%s' (expected %s) -> 0\n", idx + 1, L, res.substr(0, 20).c_str(), want.c_str());
            continue;
        }
        double x = (double)steps;
        if (steps == 0) sc = 100;
        else {
            double Lx = 60.0 * max(0.0, (2.0 * C - x) / C);
            sc = (Lx <= 60.0) ? Lx : upperBranch((double)C, x);
        }
        printf("subcase %zu (L=%lld): ok, %lld steps (C=%lld) -> %.3f\n", idx + 1, L, steps, C, sc);
        total += sc;
        good++;
    }
    printf("%d of %zu sub-cases correct\n", good, subs.size());
    return total / max<size_t>(1, subs.size());
}
int main(int argc, char** argv) { return guardedMain([&] { return run(argc, argv); }); }
#endif
