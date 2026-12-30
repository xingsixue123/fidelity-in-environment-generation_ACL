// A=B program parsing and a fast interpreter.
#pragma once
#include <bits/stdc++.h>

namespace abvm {

struct Instr { std::string lhs, rhs; bool ret = false; };

inline bool validChar(char c) { return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9'); }

// Parses the program text. Returns an error message, or "" on success.
inline std::string parseProgram(const std::string& text, std::vector<Instr>& prog) {
    prog.clear();
    size_t i = 0; int lineNo = 0;
    while (i <= text.size()) {
        size_t j = text.find('\n', i);
        if (j == std::string::npos) j = text.size();
        std::string line = text.substr(i, j - i);
        i = j + 1; lineNo++;
        size_t a = 0, b = line.size();
        while (a < b && isspace((unsigned char)line[a])) a++;
        while (b > a && isspace((unsigned char)line[b - 1])) b--;
        line = line.substr(a, b - a);
        if (line.empty()) { if (j == text.size()) break; continue; }
        size_t eq = line.find('=');
        if (eq == std::string::npos || line.find('=', eq + 1) != std::string::npos)
            return "line " + std::to_string(lineNo) + ": must contain exactly one '='";
        Instr in;
        in.lhs = line.substr(0, eq);
        std::string r = line.substr(eq + 1);
        if (r.compare(0, 8, "(return)") == 0) { in.ret = true; r = r.substr(8); }
        in.rhs = r;
        for (char c : in.lhs) if (!validChar(c)) return "line " + std::to_string(lineNo) + ": invalid character in string1";
        for (char c : in.rhs) if (!validChar(c)) return "line " + std::to_string(lineNo) + ": invalid character in string2";
        if (in.lhs.size() > 3 || in.rhs.size() > 3) return "line " + std::to_string(lineNo) + ": string longer than 3";
        prog.push_back(in);
        if (prog.size() > 1000) return "more than 1000 instructions";
        if (j == text.size()) break;
    }
    return "";
}

inline int cc(unsigned char c) {  // 1..62
    if (c >= '0' && c <= '9') return 1 + (c - '0');
    if (c >= 'A' && c <= 'Z') return 11 + (c - 'A');
    return 37 + (c - 'a');
}

struct Machine {
    std::vector<Instr> prog;
    int P = 0;                         // number of distinct non-empty lhs patterns
    std::vector<int> pidOf;            // pattern code -> pid (or -1)
    std::vector<int> firstRule;        // pid -> first instruction index
    std::vector<int> pidOfRule;        // instruction -> pid (-1 for empty lhs)
    int emptyRule = INT_MAX;
    std::vector<uint64_t> activeBits;  // instruction bitset
    static const int B = 128;

    explicit Machine(const std::vector<Instr>& pr) : prog(pr) {
        pidOf.assign(63 * 63 * 63 + 63 * 63 + 64, -1);
        pidOfRule.assign(prog.size(), -1);
        for (size_t i = 0; i < prog.size(); i++) {
            const std::string& l = prog[i].lhs;
            if (l.empty()) { emptyRule = std::min<int>(emptyRule, (int)i); continue; }
            int code = codeOf(l.data(), (int)l.size());
            if (pidOf[code] < 0) { pidOf[code] = P++; firstRule.push_back((int)i); }
            pidOfRule[i] = pidOf[code];
        }
        activeBits.assign((prog.size() + 63) / 64 + 1, 0);
    }
    static int codeOf(const char* s, int len) {
        int code = 0, mul = 1;
        for (int k = 0; k < len; k++) { code += cc((unsigned char)s[k]) * mul; mul *= 63; }
        return code;
    }

    // per-run state
    std::vector<char> s; int n = 0;
    std::vector<int> cnt;   // nblocks * P
    std::vector<int> gc;    // P
    int nblocks = 0;

    inline void setBit(int r) { activeBits[r >> 6] |= 1ULL << (r & 63); }
    inline void clrBit(int r) { activeBits[r >> 6] &= ~(1ULL << (r & 63)); }
    inline void addOcc(int q, int delta) {   // all tracked patterns starting at q (q in [0,n))
        int code = 0, mul = 1;
        for (int k = 0; k < 3 && q + k < n; k++) {
            code += cc((unsigned char)s[q + k]) * mul; mul *= 63;
            int pid = pidOf[code];
            if (pid >= 0) {
                cnt[(q / B) * P + pid] += delta;
                int before = gc[pid]; gc[pid] += delta;
                if (before == 0 && gc[pid] > 0) setBit(firstRule[pid]);
                else if (before > 0 && gc[pid] == 0) clrBit(firstRule[pid]);
            }
        }
    }
    inline void moveOcc(int q, int fromBlock, int toBlock) {
        int code = 0, mul = 1;
        for (int k = 0; k < 3 && q + k < n; k++) {
            code += cc((unsigned char)s[q + k]) * mul; mul *= 63;
            int pid = pidOf[code];
            if (pid >= 0) { cnt[fromBlock * P + pid]--; cnt[toBlock * P + pid]++; }
        }
    }

    struct Result { bool ok; std::string err; std::string output; long long steps; };

    Result run(const std::string& input, long long stepLimit, int lenLimit) {
        Result res{false, "", "", 0};
        int cap = lenLimit + 8;
        s.assign(cap + 8, 0);
        n = (int)input.size();
        if (n > lenLimit) { res.err = "initial string too long"; return res; }
        memcpy(s.data(), input.data(), n);
        nblocks = cap / B + 2;
        cnt.assign((size_t)nblocks * std::max(P, 1), 0);
        gc.assign(std::max(P, 1), 0);
        std::fill(activeBits.begin(), activeBits.end(), 0);
        if (emptyRule != INT_MAX) setBit(emptyRule);
        for (int q = 0; q < n; q++) addOcc(q, +1);
        long long steps = 0;
        while (true) {
            int r = -1;
            for (size_t w = 0; w < activeBits.size(); w++) if (activeBits[w]) { r = (int)(w * 64 + __builtin_ctzll(activeBits[w])); break; }
            if (r < 0) { res.ok = true; res.output.assign(s.data(), n); res.steps = steps; return res; }
            steps++;
            if (steps > stepLimit) { res.err = "execution limit exceeded"; res.steps = steps; return res; }
            const Instr& in = prog[r];
            if (in.ret) { res.ok = true; res.output = in.rhs; res.steps = steps; return res; }
            int p = 0, len1 = (int)in.lhs.size();
            if (len1 > 0) {
                int pid = pidOfRule[r];
                int b = 0;
                while (b < nblocks && cnt[b * P + pid] == 0) b++;
                if (b >= nblocks) { res.err = "internal error: occurrence index"; return res; }
                const char* L = in.lhs.data();
                p = -1;
                for (int q = b * B, e = std::min(n, (b + 1) * B); q < e; q++) {
                    if (s[q] != L[0] || q + len1 > n) continue;
                    if (len1 >= 2 && s[q + 1] != L[1]) continue;
                    if (len1 >= 3 && s[q + 2] != L[2]) continue;
                    p = q; break;
                }
                if (p < 0) { res.err = "internal error: occurrence not found"; return res; }
            }
            int len2 = (int)in.rhs.size(), delta = len2 - len1;
            // 1. remove occurrences starting in [p-2, p+len1-1]
            for (int q = std::max(0, p - 2); q < p + len1 && q < n; q++) addOcc(q, -1);
            // 2. block re-attribution of the shifted tail (positions >= p+len1)
            if (delta > 0) {
                for (int bb = (p + len1) / B + 1; bb * B - delta < n; bb++)
                    for (int q = std::max(p + len1, bb * B - delta); q < bb * B && q < n; q++) moveOcc(q, bb - 1, bb);
            } else if (delta < 0) {
                for (int bb = std::max(1, (p + len1) / B); bb * B < n; bb++)
                    for (int q = bb * B; q < bb * B - delta && q < n; q++) if (q >= p + len1) moveOcc(q, bb, bb - 1);
            }
            // 3. edit the string
            if (n + delta > lenLimit) { res.err = "string length limit exceeded"; res.steps = steps; return res; }
            if (delta != 0) memmove(s.data() + p + len2, s.data() + p + len1, n - (p + len1));
            memcpy(s.data() + p, in.rhs.data(), len2);
            n += delta;
            // 4. add occurrences starting in [p-2, p+len2-1]
            for (int q = std::max(0, p - 2); q < p + len2 && q < n; q++) addOcc(q, +1);
        }
    }
};

}  // namespace abvm
