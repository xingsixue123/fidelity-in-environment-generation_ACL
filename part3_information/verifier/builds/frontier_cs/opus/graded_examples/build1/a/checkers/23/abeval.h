// A=B program parsing and fast interpretation.
//
// The working string is stored as an ordered list of chunks (each a short std::string).
// For every distinct left-hand side that can fire (the first instruction with that lhs),
// each chunk keeps the number of occurrences that START inside it, and a global count drives
// a bitset of "currently applicable" instructions.  A step therefore costs:
// find first applicable instruction (bitset scan) + find first chunk containing its lhs +
// scan that chunk + local edit / recount.  This bounds the per-step cost independently of the
// program's patterns (no long memchr scans over frequent characters).
#pragma once
#include <string>
#include <vector>
#include <cstring>
#include <cstdint>
#include <algorithm>

namespace ab {

struct Instr { std::string lhs, rhs; bool ret; };

inline bool allowedChar(char c) {
    return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9');
}

// Parses one program line (already trimmed). Returns empty string on success, error otherwise.
inline std::string parseLine(const std::string &line, Instr &ins) {
    size_t eq = line.find('=');
    if (eq == std::string::npos) return "line without '='";
    if (line.find('=', eq + 1) != std::string::npos) return "line with more than one '='";
    std::string l = line.substr(0, eq), r = line.substr(eq + 1);
    bool ret = false;
    if (r.compare(0, 8, "(return)") == 0) { ret = true; r = r.substr(8); }
    for (char c : l) if (!allowedChar(c)) return "invalid character in string1";
    for (char c : r) if (!allowedChar(c)) return "invalid character in string2";
    if (l.size() > 3) return "string1 longer than 3";
    if (r.size() > 3) return "string2 longer than 3";
    ins.lhs = l; ins.rhs = r; ins.ret = ret;
    return "";
}

inline int code(unsigned char c) {
    if (c >= '0' && c <= '9') return 1 + (c - '0');
    if (c >= 'A' && c <= 'Z') return 11 + (c - 'A');
    if (c >= 'a' && c <= 'z') return 37 + (c - 'a');
    return 63;
}

struct Result {
    int status;          // 0 = finished normally, 1 = exec limit exceeded, 2 = length limit exceeded
    long long execs;     // number of executed instructions
    std::string output;
};

class Machine {
    static const int B = 96;  // target chunk size; chunks are kept within [B/4, 2B] when possible
    std::vector<Instr> prog;
    int P;
    std::vector<int> pid[4];      // pid[len][key] -> pattern id or -1
    std::vector<int> patInstr;    // pattern id -> instruction index
    int K = 0;
    int emptyIdx = -1;
    std::vector<long long> total;
    std::vector<uint64_t> active;
    struct Chunk { std::string s; std::vector<int> cnt; };
    std::vector<Chunk> ch;
    long long len = 0;

    void setActive(int idx, bool on) {
        if (on) active[idx >> 6] |= 1ULL << (idx & 63);
        else active[idx >> 6] &= ~(1ULL << (idx & 63));
    }
    // collect up to 3 chars starting at (k,i); returns count
    int gather(int k, int i, char out[3]) const {
        int n = 0;
        while (n < 3 && k < (int)ch.size()) {
            const std::string &s = ch[k].s;
            while (n < 3 && i < (int)s.size()) out[n++] = s[i++];
            k++; i = 0;
        }
        return n;
    }
    // add delta for all patterns starting at (k,i); if updTotal also adjust global counts
    void countAt(int k, int i, int delta, bool updTotal) {
        char c[3];
        int n = gather(k, i, c);
        uint32_t key = 0;
        for (int l = 1; l <= n; l++) {
            key = key * 64 + code((unsigned char)c[l - 1]);
            int id = pid[l][key];
            if (id < 0) continue;
            ch[k].cnt[id] += delta;
            if (updTotal) {
                long long before = total[id];
                total[id] += delta;
                if (before == 0 && total[id] > 0) setActive(patInstr[id], true);
                else if (before > 0 && total[id] == 0) setActive(patInstr[id], false);
            }
        }
    }
    void recountChunk(int k) {
        std::fill(ch[k].cnt.begin(), ch[k].cnt.end(), 0);
        for (int i = 0; i < (int)ch[k].s.size(); i++) countAt(k, i, +1, false);
    }
    void mergeNext(int k) {  // merge chunk k+1 into chunk k
        Chunk &a = ch[k];
        Chunk &b = ch[k + 1];
        a.s += b.s;
        for (int id = 0; id < K; id++) a.cnt[id] += b.cnt[id];
        ch.erase(ch.begin() + k + 1);
    }
    void split(int k) {
        Chunk nc;
        size_t half = ch[k].s.size() / 2;
        nc.s = ch[k].s.substr(half);
        nc.cnt.assign(K, 0);
        ch[k].s.resize(half);
        ch.insert(ch.begin() + k + 1, std::move(nc));
        recountChunk(k);
        recountChunk(k + 1);
    }
    Chunk newChunk(const std::string &s) { Chunk c; c.s = s; c.cnt.assign(K, 0); return c; }

public:
    explicit Machine(const std::vector<Instr> &p) : prog(p), P((int)p.size()) {
        pid[1].assign(64, -1); pid[2].assign(64 * 64, -1); pid[3].assign(64 * 64 * 64, -1);
        for (int i = 0; i < P; i++) {
            const std::string &l = prog[i].lhs;
            if (l.empty()) { if (emptyIdx < 0) emptyIdx = i; continue; }
            uint32_t key = 0;
            for (char c : l) key = key * 64 + code((unsigned char)c);
            int &slot = pid[l.size()][key];
            if (slot < 0) { slot = K++; patInstr.push_back(i); }  // later duplicates are shadowed
        }
    }
    std::string current() const {
        std::string r;
        for (auto &c : ch) r += c.s;
        return r;
    }
    Result run(const std::string &input, long long maxExec, size_t maxLen) {
        Result res{0, 0, ""};
        total.assign(K, 0);
        active.assign(P / 64 + 2, 0);
        if (emptyIdx >= 0) setActive(emptyIdx, true);
        ch.clear();
        for (size_t i = 0; i < input.size(); i += B) ch.push_back(newChunk(input.substr(i, B)));
        for (int k = 0; k < (int)ch.size(); k++)
            for (int i = 0; i < (int)ch[k].s.size(); i++) countAt(k, i, +1, true);
        len = (long long)input.size();
        if ((size_t)len > maxLen) { res.status = 2; return res; }
        while (true) {
            int idx = -1;
            for (size_t w = 0; w < active.size(); w++)
                if (active[w]) { idx = (int)(w * 64 + __builtin_ctzll(active[w])); break; }
            if (idx < 0 || idx >= P) { res.output = current(); return res; }
            if (res.execs >= maxExec) { res.status = 1; return res; }
            res.execs++;
            const Instr &ins = prog[idx];
            if (ins.ret) { res.output = ins.rhs; return res; }
            const std::string &l = ins.lhs;
            const std::string &r = ins.rhs;
            int m = (int)l.size(), rl = (int)r.size();
            int k = 0, i = 0;
            if (m > 0) {
                uint32_t key = 0;
                for (char c : l) key = key * 64 + code((unsigned char)c);
                int id = pid[m][key];
                k = -1;
                for (int q = 0; q < (int)ch.size(); q++) if (ch[q].cnt[id] > 0) { k = q; break; }
                if (k < 0) { res.status = 3; return res; }  // internal inconsistency
                const std::string &s = ch[k].s;
                int n = (int)s.size();
                i = -1;
                for (int x = 0; x < n; x++) {
                    if (s[x] != l[0]) continue;
                    if (x + m <= n) { if (memcmp(s.data() + x, l.data(), m) == 0) { i = x; break; } }
                    else {
                        char c[3];
                        int g = gather(k, x, c);
                        if (g >= m && memcmp(c, l.data(), m) == 0) { i = x; break; }
                    }
                }
                if (i < 0) { res.status = 3; return res; }
            } else if (ch.empty()) {
                ch.push_back(newChunk(""));
            }
            // make region [i, i+m) local to chunk k, and the two preceding chars too
            while (i + m > (int)ch[k].s.size()) mergeNext(k);
            while (i < 2 && k > 0) { i += (int)ch[k - 1].s.size(); mergeNext(k - 1); k--; }
            int from = std::max(0, i - 2);
            for (int x = from; x < i + m; x++) countAt(k, x, -1, true);
            ch[k].s.replace(i, m, r);
            for (int x = from; x < i + rl; x++) countAt(k, x, +1, true);
            len += rl - m;
            if ((size_t)len > maxLen) { res.status = 2; return res; }
            // rebalance
            if ((int)ch[k].s.size() > 2 * B) split(k);
            else if (ch[k].s.empty()) ch.erase(ch.begin() + k);
            else if ((int)ch[k].s.size() < B / 4 && ch.size() > 1) {
                if (k + 1 < (int)ch.size()) mergeNext(k); else mergeNext(k - 1), k--;
                if ((int)ch[k].s.size() > 2 * B) split(k);
            }
        }
    }
};

}  // namespace ab
