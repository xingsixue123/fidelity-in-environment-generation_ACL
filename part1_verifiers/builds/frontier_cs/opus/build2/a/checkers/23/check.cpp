// Checker for problem 23 (A=B program deciding whether t is a substring of s).
// Reference file (generated offline from Tid by tools/gen23.py):  K, then K lines "<input string> <0|1>".
// Every subcase is simulated; a wrong answer or a violated limit on any subcase makes the program invalid
// (score 0). Otherwise each subcase is scored from its execution count E and the file score is the mean.
#include "common.h"
#include <algorithm>
#include <cstring>
using namespace chk;

struct Rule { std::string lhs, rhs; bool ret; };

static int symCode(unsigned char c) {   // 0..61 for [a-zA-Z0-9], -1 otherwise
    if (c >= 'a' && c <= 'z') return c - 'a';
    if (c >= 'A' && c <= 'Z') return 26 + (c - 'A');
    if (c >= '0' && c <= '9') return 52 + (c - '0');
    return -1;
}
static const int A1 = 62, A2 = 62 * 62, A3 = 62 * 62 * 62;

// ------------------------------------------------------------------------------------------ simulator
struct Sim {
    const std::vector<Rule>& rules;
    int emptyRule = -1;                     // first rule with empty lhs (always applicable)
    std::vector<int> rule1, rule2, rule3;   // pattern code -> first rule index having this lhs (-1 none)
    std::vector<int> cnt1, cnt2, cnt3;      // occurrence counts of every substring of length 1..3
    std::vector<uint64_t> active;           // bitset over rule indices: first rule of a pattern that occurs
    std::vector<char> buf;
    int len = 0;

    explicit Sim(const std::vector<Rule>& r) : rules(r) {
        rule1.assign(A1, -1); rule2.assign(A2, -1); rule3.assign(A3, -1);
        for (int i = 0; i < (int)rules.size(); ++i) {
            const std::string& l = rules[i].lhs;
            if (l.empty()) { if (emptyRule < 0) emptyRule = i; continue; }
            int code = 0;
            for (unsigned char ch : l) code = code * 62 + symCode(ch);
            std::vector<int>& tab = (l.size() == 1) ? rule1 : (l.size() == 2) ? rule2 : rule3;
            if (tab[code] < 0) tab[code] = i;
        }
        cnt1.assign(A1, 0); cnt2.assign(A2, 0); cnt3.assign(A3, 0);
        active.assign((rules.size() + 63) / 64 + 1, 0);
    }
    inline void touch(int k, int code, int delta) {
        std::vector<int>& cnt = (k == 1) ? cnt1 : (k == 2) ? cnt2 : cnt3;
        std::vector<int>& tab = (k == 1) ? rule1 : (k == 2) ? rule2 : rule3;
        int before = cnt[code];
        cnt[code] = before + delta;
        int r = tab[code];
        if (r >= 0) {
            if (before == 0 && delta > 0) active[r >> 6] |= (1ULL << (r & 63));
            else if (before + delta == 0) active[r >> 6] &= ~(1ULL << (r & 63));
        }
    }
    // add (delta=+1) or remove (delta=-1) all substrings starting in [from, to] (clipped to the string)
    void account(int from, int to, int delta) {
        if (from < 0) from = 0;
        for (int s = from; s <= to && s < len; ++s) {
            int code = 0;
            for (int k = 1; k <= 3 && s + k <= len; ++k) {
                code = code * 62 + symCode((unsigned char)buf[s + k - 1]);
                touch(k, code, delta);
            }
        }
    }
    // returns: 1 correct, 0 wrong answer, -1 step limit exceeded, -2 length limit exceeded
    int run(const std::string& input, const std::string& expect, long long maxSteps, long long maxLen, long long& E) {
        len = (int)input.size();
        buf.assign((size_t)maxLen + 8, 0);
        std::memcpy(buf.data(), input.data(), input.size());
        std::fill(cnt1.begin(), cnt1.end(), 0);
        std::fill(cnt2.begin(), cnt2.end(), 0);
        std::fill(cnt3.begin(), cnt3.end(), 0);
        std::fill(active.begin(), active.end(), 0);
        account(0, len - 1, +1);
        E = 0;
        const int W = (int)active.size();
        while (true) {
            int r = -1;
            for (int w = 0; w < W; ++w)
                if (active[w]) { r = w * 64 + __builtin_ctzll(active[w]); break; }
            if (emptyRule >= 0 && (r < 0 || emptyRule < r)) r = emptyRule;
            if (r < 0) break;                       // no applicable instruction: program ends
            if (++E > maxSteps) return -1;
            const Rule& R = rules[r];
            if (R.ret) {
                return (R.rhs == expect) ? 1 : 0;
            }
            const int lp = (int)R.lhs.size(), lq = (int)R.rhs.size();
            int pos = 0;
            if (lp > 0) {
                // leftmost occurrence: scan (memchr) for the rarest character of the pattern, then verify
                int j = 0;
                for (int t = 1; t < lp; ++t)
                    if (cnt1[symCode((unsigned char)R.lhs[t])] < cnt1[symCode((unsigned char)R.lhs[j])]) j = t;
                const char ch = R.lhs[j];
                int start = j;
                pos = -1;
                while (start < len) {
                    const char* p = (const char*)std::memchr(buf.data() + start, ch, (size_t)(len - start));
                    if (!p) break;
                    int at = (int)(p - buf.data());
                    int cand = at - j;
                    if (cand + lp <= len && std::memcmp(buf.data() + cand, R.lhs.data(), (size_t)lp) == 0) { pos = cand; break; }
                    start = at + 1;
                }
                if (pos < 0) return 0;   // cannot happen (counts say it occurs); treat defensively
            }
            if ((long long)len - lp + lq > maxLen) return -2;
            account(pos - 2, pos + lp - 1, -1);
            if (lp != lq) std::memmove(buf.data() + pos + lq, buf.data() + pos + lp, (size_t)(len - pos - lp));
            if (lq) std::memcpy(buf.data() + pos, R.rhs.data(), (size_t)lq);
            len += lq - lp;
            account(pos - 2, pos + lq - 1, +1);
        }
        return (len == (int)expect.size() && std::memcmp(buf.data(), expect.data(), (size_t)len) == 0) ? 1 : 0;
    }
};

static bool validPart(const std::string& s) {
    if (s.size() > 3) return false;
    for (unsigned char c : s) if (symCode(c) < 0) return false;
    return true;
}

int main(int argc, char** argv) {
    if (argc < 4) finish(0, "usage: check <input> <output> <ref>  (the reference file holds the test strings)");
    // ---------------- test strings
    Reader rf(argv[3]);
    long long K;
    if (!rf.readInt(K, 1, 1000)) finish(0, "bad reference file (missing test strings)");
    std::vector<std::string> inputs(K), answers(K);
    for (long long i = 0; i < K; ++i) {
        bool tl;
        if (!rf.token(inputs[i], 100000, &tl) || !rf.token(answers[i], 4, &tl)) finish(0, "bad reference file");
    }

    // ---------------- parse the program
    Reader out(argv[2]);
    std::vector<Rule> rules;
    std::string line;
    bool tooLong = false;
    long long lineNo = 0;
    while (out.line(line, 200, &tooLong)) {
        ++lineNo;
        if (tooLong) fail("line " + std::to_string(lineNo) + " is too long to be an instruction");
        size_t a = 0, b = line.size();
        while (a < b && (line[a] == ' ' || line[a] == '\t' || line[a] == '\r')) ++a;
        while (b > a && (line[b - 1] == ' ' || line[b - 1] == '\t' || line[b - 1] == '\r')) --b;
        if (a == b) continue;   // blank line: ignored
        std::string s = line.substr(a, b - a);
        size_t eq = s.find('=');
        if (eq == std::string::npos || s.find('=', eq + 1) != std::string::npos)
            fail("line " + std::to_string(lineNo) + " must contain exactly one '='");
        Rule R;
        R.lhs = s.substr(0, eq);
        R.rhs = s.substr(eq + 1);
        R.ret = false;
        if (R.rhs.compare(0, 8, "(return)") == 0) { R.ret = true; R.rhs = R.rhs.substr(8); }
        if (!validPart(R.lhs) || !validPart(R.rhs))
            fail("line " + std::to_string(lineNo) + " has an invalid string1/string2 (length <= 3 over [a-zA-Z0-9])");
        rules.push_back(R);
        if (rules.size() > 1000) fail("more than 1000 instructions");
    }

    // ---------------- run every subcase
    Sim sim(rules);
    double sum = 0;
    std::string detail;
    for (long long i = 0; i < K; ++i) {
        long long L = (long long)inputs[i].size();
        long long C = std::max(2 * L * L, 50LL);
        long long maxSteps = 2 * C, maxLen = 2 * (2 * L + 10);
        long long E = 0;
        int res = sim.run(inputs[i], answers[i], maxSteps, maxLen, E);
        std::string tag = "subcase " + std::to_string(i + 1) + " (L=" + std::to_string(L) + ")";
        if (res == -1) fail(tag + ": more than " + std::to_string(maxSteps) + " instruction executions");
        if (res == -2) fail(tag + ": string length exceeded " + std::to_string(maxLen));
        if (res == 0) fail(tag + ": wrong output");
        double P;
        if (E == 0) P = 100.0;
        else {
            double Lp = 60.0 * std::max(0.0, (2.0 * C - (double)E) / (double)C);
            P = bandScore(Lp, (double)C / (double)E);
        }
        sum += P;
        char b2[96];
        std::snprintf(b2, sizeof b2, " [L=%lld E=%lld P=%.3f]", L, E, P);
        detail += b2;
    }
    finish(sum / (double)K, "OK" + detail);
}
