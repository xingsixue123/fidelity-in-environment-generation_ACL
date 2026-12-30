// Problem 23 (A=B): the contestant's output is an A=B program. The checker derives a set of test strings from Tid
// (the single integer of the input file), runs the program on each of them with a faithful A=B interpreter and
// scores every string separately (mean over strings).
#include "ckcommon.h"
#if defined(__SSE2__)
#include <emmintrin.h>
#endif
using namespace std;
typedef unsigned long long u64;

// ------------------------------------------------------------------ test generation
struct Case { string in, expect; };

static vector<Case> generate(u64 tid) {
    mt19937_64 rng(tid * 0x9E3779B97F4A7C15ULL + 0x1234567ULL);
    auto R = [&](u64 n) { return (u64)(rng() % n); };
    auto rnd = [&](int len, int alpha) { string s; for (int i = 0; i < len; i++) s.push_back((char)('a' + R(alpha))); return s; };
    // length schedule: many short strings, a few long ones
    const int Ls[] = {3, 4, 5, 6, 8, 11, 16, 24, 40, 65, 110, 180, 300, 520, 800, 1000, 1000};
    vector<Case> cs;
    for (int L : Ls) {
        int type = (int)R(8);
        if (L == 3) type = (int)R(3);
        int total = L - 1;                       // |s| + |t|
        int lt, ls;
        string s, t;
        int alpha = (R(3) == 0) ? 2 : 3;
        switch (type) {
            case 0: {  // random strings
                lt = 1 + (int)R(max(1, total / 2));
                ls = total - lt;
                s = rnd(ls, alpha); t = rnd(lt, alpha);
                if (lt > 1 && R(2)) t = t.substr(0, min<int>(lt, 1 + (int)R(4))), ls = total - (int)t.size(), s = rnd(ls, alpha);
                break;
            }
            case 1: {  // t is a random substring of s
                lt = 1 + (int)R(max(1, total / 2));
                ls = total - lt;
                s = rnd(ls, alpha);
                int pos = (int)R(ls - lt + 1);
                t = s.substr(pos, lt);
                break;
            }
            case 2: {  // near miss: substring with one mutated character
                lt = 1 + (int)R(max(1, total / 2));
                ls = total - lt;
                s = rnd(ls, alpha);
                int pos = (int)R(ls - lt + 1);
                t = s.substr(pos, lt);
                int k = (int)R(lt);
                t[k] = (char)('a' + (t[k] - 'a' + 1 + R(alpha - 1)) % alpha);
                break;
            }
            case 3: {  // periodic text, periodic pattern (maybe broken at the end)
                int per = 1 + (int)R(4);
                string u = rnd(per, alpha);
                lt = 1 + (int)R(max(1, total / 2));
                ls = total - lt;
                for (int i = 0; i < ls; i++) s.push_back(u[i % per]);
                int off = (int)R(per);
                for (int i = 0; i < lt; i++) t.push_back(u[(i + off) % per]);
                if (R(2) && lt >= 1) { int k = lt - 1 - (int)R(min(lt, 3)); t[k] = (char)('a' + (t[k] - 'a' + 1) % 3); }
                break;
            }
            case 4: {  // pattern is a suffix or a prefix of the text
                lt = 1 + (int)R(max(1, total / 2));
                ls = total - lt;
                s = rnd(ls, alpha);
                t = R(2) ? s.substr(ls - lt) : s.substr(0, lt);
                break;
            }
            case 5: {  // pattern longer than the text
                ls = 1 + (int)R(max(1, total / 2));
                lt = total - ls;
                s = rnd(ls, alpha); t = rnd(lt, alpha);
                if (lt <= ls) { t = rnd(ls, alpha) + "a"; s = s.substr(0, max(1, (int)s.size() - 0)); }
                // make sizes consistent with L
                while ((int)(s.size() + t.size()) > total) { if (t.size() > 1) t.pop_back(); else s.pop_back(); }
                while ((int)(s.size() + t.size()) < total) t.push_back('a');
                break;
            }
            case 6: {  // unary text, unary pattern possibly followed by a different letter
                lt = 1 + (int)R(max(1, total / 2));
                ls = total - lt;
                s = string(ls, 'a');
                t = string(lt, 'a');
                if (R(2)) t.back() = 'b';
                break;
            }
            default: {  // pattern equals text (or is very close)
                ls = max(1, total / 2); lt = total - ls;
                s = rnd(ls, alpha);
                t = s;
                while ((int)t.size() < lt) t.push_back('b');
                if ((int)t.size() > lt) t.resize(lt);
                if (R(3) == 0 && !t.empty()) t[R(t.size())] = 'c';
                break;
            }
        }
        if (s.empty()) s = "a";
        if (t.empty()) t = "a";
        Case c;
        c.in = s + "S" + t;
        c.expect = (s.find(t) != string::npos) ? "1" : "0";
        cs.push_back(c);
    }
    return cs;
}

// ------------------------------------------------------------------ A=B program
struct Instr {
    int la = 0, lb = 0;
    unsigned char a[3] = {0, 0, 0}, b[3] = {0, 0, 0};
    bool ret = false;
};

static int codeOf(char ch) {
    if (ch >= 'a' && ch <= 'z') return 1 + (ch - 'a');
    if (ch >= 'A' && ch <= 'Z') return 27 + (ch - 'A');
    if (ch >= '0' && ch <= '9') return 53 + (ch - '0');
    return 0;
}
static inline int keyCode(const unsigned char* p, int len) {
    int k = len << 18;
    for (int i = 0; i < len; i++) k |= (int)p[i] << (6 * i);
    return k;
}

static bool parseProgram(const string& text, vector<Instr>& prog, string& err) {
    size_t pos = 0;
    while (pos <= text.size()) {
        size_t e = text.find('\n', pos);
        if (e == string::npos) e = text.size();
        string ln = text.substr(pos, e - pos);
        pos = e + 1;
        size_t a = 0, b = ln.size();
        while (a < b && isspace((unsigned char)ln[a])) a++;
        while (b > a && isspace((unsigned char)ln[b - 1])) b--;
        ln = ln.substr(a, b - a);
        if (ln.empty()) { if (e >= text.size()) break; continue; }
        if (prog.size() >= 1000) { err = "more than 1000 instructions"; return false; }
        size_t eq = ln.find('=');
        if (eq == string::npos || ln.find('=', eq + 1) != string::npos) { err = "an instruction must contain exactly one '='"; return false; }
        string l = ln.substr(0, eq), r = ln.substr(eq + 1);
        Instr in;
        if (r.compare(0, 8, "(return)") == 0) { in.ret = true; r = r.substr(8); }
        if (l.size() > 3 || r.size() > 3) { err = "string1 / string2 longer than 3"; return false; }
        for (char ch : l) if (!codeOf(ch)) { err = "illegal character in string1"; return false; }
        for (char ch : r) if (!codeOf(ch)) { err = "illegal character in string2"; return false; }
        in.la = (int)l.size(); in.lb = (int)r.size();
        for (int i = 0; i < in.la; i++) in.a[i] = (unsigned char)codeOf(l[i]);
        for (int i = 0; i < in.lb; i++) in.b[i] = (unsigned char)codeOf(r[i]);
        prog.push_back(in);
        if (e >= text.size()) break;
    }
    return true;
}

// ------------------------------------------------------------------ interpreter
struct Interp {
    const vector<Instr>& prog;
    int nKeys = 0;
    vector<int> keyId;            // key code -> id (or -1)
    vector<int> instrOfKey;       // key id -> first instruction having that string1
    vector<int> instrKey;         // instruction -> key id
    vector<int> cnt;              // occurrences of each key in the current string
    u64 active[16];               // bitset over instruction indices
    vector<unsigned char> buf;
    int len = 0;

    Interp(const vector<Instr>& p) : prog(p), keyId(1 << 20, -1) {
        instrKey.assign(prog.size(), -1);
        for (size_t i = 0; i < prog.size(); i++) {
            int k = keyCode(prog[i].a, prog[i].la);
            if (keyId[k] < 0) { keyId[k] = nKeys++; instrOfKey.push_back((int)i); }
            instrKey[i] = keyId[k];
        }
        cnt.assign(nKeys, 0);
    }
    inline void inc(int k) { int id = keyId[k]; if (id < 0) return; if (cnt[id]++ == 0) { int i = instrOfKey[id]; active[i >> 6] |= 1ULL << (i & 63); } }
    inline void dec(int k) { int id = keyId[k]; if (id < 0) return; if (--cnt[id] == 0) { int i = instrOfKey[id]; active[i >> 6] &= ~(1ULL << (i & 63)); } }
    // apply f(key) to every window (start s, length 1..3, inside the current string) that overlaps the region [p, q)
    // (for an empty region q == p: every window that straddles the junction p), i.e. s < q and s + w > p
    template <class F>
    inline void windows(int p, int q, F f) {
        for (int s = max(0, p - 2); s <= q - 1 && s < len; s++) {
            for (int w = 1; w <= 3; w++) {
                if (s + w > len) break;
                if (s + w <= p) continue;
                f(keyCode(&buf[s], w));
            }
        }
    }

    // leftmost start of string1 of instruction I (I.la >= 1) in the current string, or -1
    inline int findLeft(const Instr& I) {
        const unsigned char* base = buf.data();
        int lastStart = len - I.la;
        if (lastStart < 0) return -1;
        if (I.la == 1) {
            const void* f = memchr(base, I.a[0], lastStart + 1);
            return f ? (int)((const unsigned char*)f - base) : -1;
        }
        int s = 0;
#if defined(__SSE2__)
        {
            __m128i v0 = _mm_set1_epi8((char)I.a[0]), v1 = _mm_set1_epi8((char)I.a[1]);
            for (; s + 16 <= lastStart + 1; s += 16) {
                __m128i x0 = _mm_loadu_si128((const __m128i*)(base + s));
                __m128i x1 = _mm_loadu_si128((const __m128i*)(base + s + 1));
                int m = _mm_movemask_epi8(_mm_and_si128(_mm_cmpeq_epi8(x0, v0), _mm_cmpeq_epi8(x1, v1)));
                while (m) {
                    int c = s + __builtin_ctz(m);
                    m &= m - 1;
                    if (I.la == 2 || base[c + 2] == I.a[2]) return c;
                }
            }
        }
#endif
        for (; s <= lastStart; s++) {
            if (base[s] != I.a[0] || base[s + 1] != I.a[1]) continue;
            if (I.la == 2 || base[s + 2] == I.a[2]) return s;
        }
        return -1;
    }

    // returns: 0 = ok (out filled), 1 = exceeded instruction limit, 2 = exceeded length limit
    int run(const string& input, long long maxExec, int maxLen, string& out, long long& execs, double deadline) {
        len = (int)input.size();
        buf.assign(maxLen + 64, 0);
        for (int i = 0; i < len; i++) buf[i] = (unsigned char)codeOf(input[i]);
        fill(cnt.begin(), cnt.end(), 0);
        memset(active, 0, sizeof active);
        for (int s = 0; s < len; s++) for (int w = 1; w <= 3 && s + w <= len; w++) inc(keyCode(&buf[s], w));
        // empty string1 instructions always match
        for (size_t i = 0; i < prog.size(); i++) if (prog[i].la == 0) active[i >> 6] |= 1ULL << (i & 63);
        // note: an instruction with empty string1 can only be shadowed by an earlier instruction, handled by the bit order
        execs = 0;
        while (true) {
            int ins = -1;
            for (int w = 0; w < 16; w++) if (active[w]) { ins = (w << 6) + __builtin_ctzll(active[w]); break; }
            if (ins < 0) break;
            const Instr& I = prog[ins];
            if (++execs > maxExec) return 1;
            if ((execs & 0xFFFF) == 0 && (double)clock() / CLOCKS_PER_SEC > deadline) return 3;
            // locate leftmost occurrence
            int p = 0;
            if (I.la > 0) {
                p = findLeft(I);
                if (p < 0) return 4;  // internal inconsistency (cannot happen)
            }
            if (I.ret) { out.clear(); for (int i = 0; i < I.lb; i++) { int c = I.b[i]; out.push_back(c <= 26 ? 'a' + c - 1 : (c <= 52 ? 'A' + c - 27 : '0' + c - 53)); } return 0; }
            int newLen = len - I.la + I.lb;
            if (newLen > maxLen) return 2;
            // remove windows overlapping the replaced area
            windows(p, p + I.la, [&](int k) { dec(k); });
            if (I.la != I.lb) memmove(&buf[p + I.lb], &buf[p + I.la], len - (p + I.la));
            for (int i = 0; i < I.lb; i++) buf[p + i] = I.b[i];
            len = newLen;
            windows(p, p + I.lb, [&](int k) { inc(k); });
        }
        out.clear();
        for (int i = 0; i < len; i++) { int c = buf[i]; out.push_back(c <= 26 ? 'a' + c - 1 : (c <= 52 ? 'A' + c - 27 : '0' + c - 53)); }
        return 0;
    }
};

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    Reader in;
    if (!in.open(argv[1])) finish(0, "cannot open input");
    long long tid;
    if (!in.readInt(tid)) finish(0, "bad input");
    Reader out;
    if (!out.open(argv[2], 1 << 20)) finish(0, "cannot open output");
    string text, chunk;
    {
        string ln;
        while (out.line(ln, 1 << 16)) { if (ln.size() > (1 << 16)) finish(0, "line too long"); text += ln; text += '\n'; if (text.size() > (1 << 20)) finish(0, "program too large"); }
    }
    if (out.overflow) finish(0, "program too large");
    vector<Instr> prog;
    string err;
    if (!parseProgram(text, prog, err)) finish(0, "invalid program: " + err);

    vector<Case> cases = generate((u64)tid);
    Interp interp(prog);
    double total = 0;
    int okCount = 0;
    string firstFail;
    const double DEADLINE = 8.5;  // CPU seconds; remaining cases are scored 0 if exceeded
    for (auto& c : cases) {
        long long L = (long long)c.in.size();
        long long C = max(2 * L * L, 50LL);
        long long maxExec = 2 * C;
        int maxLen = (int)(2 * (2 * L + 10));
        string res;
        long long execs = 0;
        int rc = interp.run(c.in, maxExec, maxLen, res, execs, DEADLINE);
        double pts = 0;
        if (rc == 0 && res == c.expect) {
            double x = (double)execs;
            double Lx = 60.0 * max(0.0, ((double)(2 * C) - x) / (double)C);
            pts = x <= 0 ? 100.0 : logBand(Lx, (double)C / x);
            okCount++;
        } else if (firstFail.empty()) {
            const char* why = rc == 1 ? "execution limit exceeded" : rc == 2 ? "string length limit exceeded" : rc == 3 ? "checker time budget exceeded" : rc == 4 ? "internal error" : "wrong answer";
            firstFail = string(why) + " on a string of length " + to_string(L);
        }
        total += pts;
    }
    char b[256];
    snprintf(b, sizeof b, "%d/%zu strings correct%s%s", okCount, cases.size(), firstFail.empty() ? "" : "; first failure: ", firstFail.c_str());
    finish(total / (double)cases.size(), b);
}
