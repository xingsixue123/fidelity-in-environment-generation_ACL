// Checker for problem 23 (A=B program deciding whether t is a substring of s, input "sSt").
//
// The checker generates the test strings itself from Tid (deterministic splitmix64 generator, see
// gen_cases), runs the submitted A=B program on each with an efficient interpreter, and scores every
// string separately. Any wrong answer / limit violation makes the whole file score 0 (the statement
// says the program is correct iff it is correct on every string); otherwise the file score is the
// mean of the per-string scores.
#include <bits/stdc++.h>
#include "common.h"
using namespace std;

// ---------------------------------------------------------------- generator
struct SM {
    uint64_t x;
    uint64_t next() { uint64_t z = (x += 0x9E3779B97F4A7C15ULL); z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL; z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL; return z ^ (z >> 31); }
    long long range(long long lo, long long hi) { if (hi <= lo) return lo; return lo + (long long)(next() % (uint64_t)(hi - lo + 1)); }
};
struct Case { string s, t; int ans; };

static string rnd_str(SM& g, int len, int alpha) {
    string r(len, 'a');
    for (auto& ch : r) ch = (char)('a' + g.range(0, alpha - 1));
    return r;
}
// Builds a case with total length L = |s| + |t| + 1 (3 <= L <= 1000) of the requested kind.
//   kind 0: positive (t is a substring of s)          kind 1: near-miss negative (one char mutated)
//   kind 2: random s and t (either answer)            kind 3: |t| > |s| (answer 0)
//   kind 4: periodic s, t a substring or a mutated substring
static Case make_case(SM& g, int L, int kind) {
    Case c;
    if (L < 3) L = 3;
    int body = L - 1;  // |s| + |t| >= 2
    if (kind == 3 && (body - 1) / 2 < 1) kind = 2;  // cannot have 1 <= |s| < |t|
    int alpha = g.range(1, 10) <= 2 ? 2 : 3;
    if (kind == 3) {
        int ls = (int)g.range(1, (body - 1) / 2);      // ls < body - ls
        int lt = body - ls;
        c.s = rnd_str(g, ls, alpha); c.t = rnd_str(g, lt, alpha);
    } else {
        int maxT = (kind == 2) ? body - 1 : body / 2;  // substring kinds need |t| <= |s|
        int lt;
        int pick = (int)g.range(0, 9);
        if (pick < 4) lt = (int)g.range(1, min(5, maxT));
        else if (pick < 7) lt = (int)g.range(1, max(1, min(maxT, body / 8)));
        else lt = (int)g.range(1, maxT);
        int ls = body - lt;
        if (kind == 4) {
            int per = (int)g.range(1, 4);
            string unit = rnd_str(g, per, alpha);
            c.s.clear();
            while ((int)c.s.size() < ls) c.s += unit;
            c.s.resize(ls);
        } else c.s = rnd_str(g, ls, alpha);
        if (kind == 2) c.t = rnd_str(g, lt, alpha);
        else {
            int pos;
            int w = (int)g.range(0, 5);
            if (w == 0) pos = 0;
            else if (w == 1) pos = ls - lt;
            else pos = (int)g.range(0, ls - lt);
            c.t = c.s.substr(pos, lt);
            if (kind == 1 || (kind == 4 && g.range(0, 1))) {
                // mutate one character so that t is (if possible) no longer a substring
                for (int attempt = 0; attempt < 12; attempt++) {
                    string tt = c.t;
                    int p = (int)g.range(0, lt - 1);
                    tt[p] = (char)('a' + (tt[p] - 'a' + g.range(1, 2)) % 3);
                    if (c.s.find(tt) == string::npos || attempt == 11) { c.t = tt; break; }
                }
            }
        }
    }
    c.ans = c.s.find(c.t) != string::npos ? 1 : 0;
    return c;
}
static vector<Case> gen_cases(uint64_t tid) {
    SM g{tid * 0x2545F4914F6CDD1DULL + 0x1234567ULL};
    vector<Case> v;
    // fixed tiny edge cases (a random subset of 4)
    static const char* fixedS[] = {"a", "a", "ab", "a", "abc", "cba", "aa", "b", "abab", "c"};
    static const char* fixedT[] = {"a", "b", "ab", "aa", "c", "abc", "aa", "bb", "ba", "c"};
    vector<int> idx(10);
    iota(idx.begin(), idx.end(), 0);
    for (int i = 9; i > 0; i--) swap(idx[i], idx[g.range(0, i)]);
    for (int i = 0; i < 4; i++) {
        Case c; c.s = fixedS[idx[i]]; c.t = fixedT[idx[i]];
        c.ans = c.s.find(c.t) != string::npos; v.push_back(c);
    }
    // small random: L in [3,12]
    for (int i = 0; i < 4; i++) v.push_back(make_case(g, (int)g.range(3, 12), (int)g.range(0, 4)));
    // medium: L in [13,200]
    for (int i = 0; i < 6; i++) v.push_back(make_case(g, (int)g.range(13, 200), i % 5));
    // large: L in [201,999]
    for (int i = 0; i < 4; i++) v.push_back(make_case(g, (int)g.range(201, 999), (int)g.range(0, 4)));
    // maximal: L = 1000, one positive and one near-miss negative
    v.push_back(make_case(g, 1000, 0));
    v.push_back(make_case(g, 1000, g.range(0, 1) ? 1 : 4));
    return v;
}

// ---------------------------------------------------------------- program parsing
struct Instr { string a, b; bool ret; };

static int code_of(unsigned char ch) {
    if (ch >= 'a' && ch <= 'z') return ch - 'a';
    if (ch >= 'A' && ch <= 'Z') return 26 + ch - 'A';
    if (ch >= '0' && ch <= '9') return 52 + ch - '0';
    return -1;
}

// ---------------------------------------------------------------- interpreter
struct Interp {
    // effective instruction list (see build)
    vector<Instr> prog;
    int emptyIdx = -1;               // index of first instruction with empty pattern (always applicable)
    vector<int> pidOfInstr;          // pattern id for nonempty-pattern instructions
    vector<int> instrOfPid;          // instruction index for each pattern id
    vector<string> pat;              // pattern strings by id
    vector<int> rare;                // (unused cache)
    vector<int16_t> keyToPid;        // pattern key -> pid
    static int key_of(const char* p, int k) {
        int c0 = code_of(p[0]);
        if (k == 1) return c0;
        int c1 = code_of(p[1]);
        if (k == 2) return 62 + c0 * 62 + c1;
        int c2 = code_of(p[2]);
        return 62 + 3844 + (c0 * 62 + c1) * 62 + c2;
    }
    static const int NKEYS = 62 + 3844 + 238328;

    void build(const vector<Instr>& full) {
        keyToPid.assign(NKEYS, -1);
        prog.clear(); pidOfInstr.clear(); instrOfPid.clear(); pat.clear(); emptyIdx = -1;
        for (auto& in : full) {
            if (in.a.empty()) { prog.push_back(in); pidOfInstr.push_back(-1); emptyIdx = (int)prog.size() - 1; break; }
            int key = key_of(in.a.data(), (int)in.a.size());
            if (keyToPid[key] >= 0) continue;  // a previous instruction has the same pattern: never fires
            keyToPid[key] = (int16_t)pat.size();
            pat.push_back(in.a);
            prog.push_back(in);
            pidOfInstr.push_back((int)pat.size() - 1);
            instrOfPid.push_back((int)prog.size() - 1);
        }
    }

    // run state
    vector<char> buf;
    int len = 0;
    vector<int> cnt;
    vector<uint64_t> act;
    vector<int> lb, lbTime;
    vector<long long> charCnt;
    // modification log as suffix-minimum stack of (time, w)
    vector<pair<long long,int>> mstack;
    long long now = 0;

    inline void touch(int pos, int delta) {
        // all substrings (k=1..3) starting at pos
        for (int k = 1; k <= 3; k++) {
            if (pos + k > len) break;
            int key = key_of(&buf[pos], k);
            int p = keyToPid[key];
            if (p < 0) continue;
            int before = cnt[p];
            cnt[p] += delta;
            if ((before > 0) != (cnt[p] > 0)) {
                int ins = instrOfPid[p];
                act[ins >> 6] ^= (1ULL << (ins & 63));
            }
        }
    }
    void log_mod(int w) {
        now++;
        while (!mstack.empty() && mstack.back().second >= w) mstack.pop_back();
        mstack.push_back({now, w});
    }
    int min_w_since(long long t) {  // min w over modifications with time > t; INT_MAX if none
        // mstack times increasing, values increasing; first entry with time > t holds the minimum
        int lo = 0, hi = (int)mstack.size();
        while (lo < hi) { int mid = (lo + hi) / 2; if (mstack[mid].first > t) hi = mid; else lo = mid + 1; }
        if (lo == (int)mstack.size()) return INT_MAX;
        return mstack[lo].second;
    }
    int find_leftmost(int p) {
        int start = lb[p];
        int mw = min_w_since(lbTime[p]);
        if (mw < start) start = mw;
        if (start < 0) start = 0;
        const string& s = pat[p];
        int k = (int)s.size();
        // choose the rarest character of the pattern
        int off = 0;
        long long best = LLONG_MAX;
        for (int i = 0; i < k; i++) {
            long long c = charCnt[(unsigned char)s[i]];
            if (c < best) { best = c; off = i; }
        }
        char rc = s[off];
        int pos = start + off;
        while (pos < len) {
            const void* hit = memchr(&buf[pos], rc, (size_t)(len - pos));
            if (!hit) break;
            int h = (int)((const char*)hit - buf.data());
            int q = h - off;
            if (q >= 0 && q + k <= len && memcmp(&buf[q], s.data(), k) == 0) {
                if (q >= start) { lb[p] = q; lbTime[p] = now; return q; }
            }
            pos = h + 1;
        }
        // fallback (should not happen): full scan
        for (int q = 0; q + k <= len; q++)
            if (memcmp(&buf[q], s.data(), k) == 0) { lb[p] = q; lbTime[p] = now; return q; }
        return -1;
    }

    // returns: 0 ok (result/execs filled), or error code with message
    int run(const string& input, long long maxExec, long long maxLen, string& result, long long& execs, string& err) {
        int P = (int)pat.size();
        buf.assign((size_t)maxLen + 8, 0);
        len = (int)input.size();
        if (len > maxLen) { err = "input longer than the length limit"; return 1; }
        memcpy(buf.data(), input.data(), len);
        cnt.assign(P, 0);
        act.assign(((int)prog.size() + 63) / 64 + 1, 0);
        lb.assign(P, 0); lbTime.assign(P, 0);
        charCnt.assign(256, 0);
        mstack.clear(); now = 0;
        for (int i = 0; i < len; i++) { touch(i, +1); charCnt[(unsigned char)buf[i]]++; }
        execs = 0;
        int nwords = (int)act.size();
        while (true) {
            int first = -1;
            for (int w = 0; w < nwords; w++) if (act[w]) { first = w * 64 + __builtin_ctzll(act[w]); break; }
            int chosen;
            if (emptyIdx >= 0 && (first < 0 || emptyIdx < first)) chosen = emptyIdx;
            else chosen = first;
            if (chosen < 0) { result.assign(buf.data(), len); return 0; }
            if ((execs & 0xFFFF) == 0 && (double)clock() / CLOCKS_PER_SEC > 8.5) {
                err = "checker CPU budget exhausted (program too slow to simulate)"; return 4;
            }
            if (execs >= maxExec) { err = "execution limit exceeded"; return 2; }
            execs++;
            const Instr& in = prog[chosen];
            if (in.ret) { result = in.b; return 0; }
            int q = 0;
            if (!in.a.empty()) {
                q = find_leftmost(pidOfInstr[chosen]);
                if (q < 0) { err = "internal error: occurrence not found"; return 3; }
            }
            int la = (int)in.a.size(), lbn = (int)in.b.size();
            int newLen = len - la + lbn;
            if (newLen > maxLen) { err = "string length limit exceeded"; return 2; }
            int w = max(0, q - 2);
            for (int i = w; i < min(len, q + la); i++) touch(i, -1);
            for (int i = q; i < q + la; i++) charCnt[(unsigned char)buf[i]]--;
            if (la != lbn) memmove(&buf[q + lbn], &buf[q + la], (size_t)(len - q - la));
            memcpy(&buf[q], in.b.data(), lbn);
            len = newLen;
            for (int i = q; i < q + lbn; i++) charCnt[(unsigned char)buf[i]]++;
            for (int i = w; i < min(len, q + lbn); i++) touch(i, +1);
            log_mod(w);
        }
    }
};

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check <in> <out> [ref]");
    Reader in, out;
    if (!in.open(argv[1])) finish(0, "cannot open input");
    if (!out.open(argv[2])) reject("cannot open output");
    string t;
    long long tid;
    if (!in.token(t) || !parse_ll(t, tid) || tid < 0) finish(0, "bad input Tid");

    // ---- parse the program
    vector<Instr> progv;
    string line;
    bool toolong = false;
    long long lineNo = 0;
    while (out.getline(line, 256, &toolong)) {
        lineNo++;
        // trim surrounding whitespace
        size_t b = 0, e = line.size();
        while (b < e && Reader::isws((unsigned char)line[b])) b++;
        while (e > b && Reader::isws((unsigned char)line[e - 1])) e--;
        if (b == e && !toolong) continue;  // blank line
        if (toolong) reject("line " + to_string(lineNo) + " is too long");
        string L = line.substr(b, e - b);
        if (count(L.begin(), L.end(), '=') != 1) reject("line " + to_string(lineNo) + " must contain exactly one '='");
        size_t eq = L.find('=');
        Instr ins;
        ins.a = L.substr(0, eq);
        string rhs = L.substr(eq + 1);
        ins.ret = false;
        if (rhs.compare(0, 8, "(return)") == 0) { ins.ret = true; rhs = rhs.substr(8); }
        ins.b = rhs;
        for (char ch : ins.a) if (code_of((unsigned char)ch) < 0) reject("line " + to_string(lineNo) + ": invalid character in string1");
        for (char ch : ins.b) if (code_of((unsigned char)ch) < 0) reject("line " + to_string(lineNo) + ": invalid character in string2");
        if (ins.a.size() > 3 || ins.b.size() > 3) reject("line " + to_string(lineNo) + ": strings must have length at most 3");
        progv.push_back(ins);
        if (progv.size() > 1000) reject("more than 1000 instructions");
    }

    Interp vm;
    vm.build(progv);
    vector<Case> cases = gen_cases((uint64_t)tid);
    double sum = 0;
    long long totalExec = 0;
    for (size_t i = 0; i < cases.size(); i++) {
        const Case& c = cases[i];
        string input = c.s + "S" + c.t;
        long long L = (long long)input.size();
        long long C = max(2 * L * L, 50LL);
        long long maxExec = 2 * C;
        long long maxLen = 2 * (2 * L + 10);
        string result, err;
        long long E = 0;
        int rc = vm.run(input, maxExec, maxLen, result, E, err);
        string tag = "string " + to_string(i + 1) + " (length " + to_string(L) + ")";
        if (rc != 0) reject(tag + ": " + err);
        string expect = c.ans ? "1" : "0";
        if (result != expect)
            reject(tag + ": wrong output '" + result.substr(0, 20) + "', expected " + expect);
        totalExec += E;
        double P;
        if (E == 0) P = 100;
        else P = band_points(60.0 * max(0.0, (2.0 * C - E) / (double)C), (double)C / (double)E);
        sum += P;
    }
    char buf[200];
    snprintf(buf, sizeof buf, "OK all %zu strings correct, total executions %lld", cases.size(), totalExec);
    finish(sum / cases.size(), buf);
}
