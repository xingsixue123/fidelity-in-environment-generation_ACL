// Checker for problem 205: parenthesis sequence transformation (ops 1-6).
// The current string is kept as a list of ~700-char blocks with (sum, min-prefix) summaries: each operation is a
// bracket-match lookup plus one or two single-character moves, O(sqrt(n)).
// usage: check <input> <output> <ref(unused)>
#include "tok.h"
#include <algorithm>

static void finish(double p, const char* msg) {
    if (!(p >= 0)) p = 0;
    if (p > 100) p = 100;
    if (msg && *msg) printf("%s\n", msg);
    printf("POINTS %.6f\n", p);
    exit(0);
}

static const int INF = 1000000000;
// Block list ("rope"): the string is stored as a list of small blocks, each with (sum, min prefix).
struct Rope {
    static const int B = 700;
    std::vector<std::vector<signed char>> blk;
    std::vector<int> bsum, bmin;
    int len = 0;
    void build(const std::string& s) {
        blk.clear(); bsum.clear(); bmin.clear();
        len = (int)s.size();
        for (size_t i = 0; i < s.size(); i += B) {
            size_t e = std::min(s.size(), i + (size_t)B);
            std::vector<signed char> v;
            v.reserve(B + 64);
            for (size_t k = i; k < e; k++) v.push_back(s[k] == '(' ? 1 : -1);
            blk.push_back(std::move(v));
        }
        if (blk.empty()) blk.push_back(std::vector<signed char>());
        bsum.assign(blk.size(), 0); bmin.assign(blk.size(), INF);
        for (size_t b = 0; b < blk.size(); b++) recompute((int)b);
    }
    void recompute(int b) {
        int s = 0, m = INF;
        for (signed char v : blk[b]) { s += v; if (s < m) m = s; }
        bsum[b] = s; bmin[b] = m;
    }
    void locate(int i, int& b, int& off) const {
        int cum = 0, nb = (int)blk.size();
        for (b = 0; b < nb; b++) {
            int sz = (int)blk[b].size();
            if (i < cum + sz) { off = i - cum; return; }
            cum += sz;
        }
        b = nb - 1; off = (int)blk[b].size();
    }
    int charAt(int i) const {
        int b, off; locate(i, b, off);
        return blk[b][off];
    }
    void erase(int i) {
        int b, off; locate(i, b, off);
        blk[b].erase(blk[b].begin() + off);
        recompute(b); len--;
    }
    void insert(int i, int c) {
        int b, off; locate(i, b, off);
        blk[b].insert(blk[b].begin() + off, (signed char)c);
        len++;
        if ((int)blk[b].size() > 4 * B) {
            std::vector<signed char> second(blk[b].begin() + blk[b].size() / 2, blk[b].end());
            blk[b].resize(blk[b].size() / 2);
            blk.insert(blk.begin() + b + 1, std::move(second));
            bsum.insert(bsum.begin() + b + 1, 0);
            bmin.insert(bmin.begin() + b + 1, INF);
            recompute(b); recompute(b + 1);
        } else recompute(b);
    }
    // s[i] must be '(' ; returns index of the matching ')' or -1
    int match(int i) const {
        int b, off; locate(i, b, off);
        int idx = i;  // global index of block position
        int bal = 0;
        // scan rest of current block starting at off
        {
            const auto& v = blk[b];
            for (int k = off; k < (int)v.size(); k++) {
                bal += v[k];
                if (bal == 0) return idx + (k - off);
            }
            idx += (int)v.size() - off;
        }
        for (int nb = b + 1; nb < (int)blk.size(); nb++) {
            const auto& v = blk[nb];
            if (v.empty()) continue;
            if (bal + bmin[nb] <= 0) {
                for (int k = 0; k < (int)v.size(); k++) {
                    bal += v[k];
                    if (bal == 0) return idx + k;
                }
                return -1;  // unreachable
            }
            bal += bsum[nb];
            idx += (int)v.size();
        }
        return -1;
    }
    std::string toString() const {
        std::string r;
        r.reserve(len + 8);
        for (auto& v : blk) for (signed char c : v) r.push_back(c == 1 ? '(' : ')');
        return r;
    }
};
static Rope R;
// move the character at index i to index j of the string obtained after removing it
static void moveChar(int i, int j) {
    int c = R.charAt(i);
    R.erase(i);
    R.insert(j, c);
}
static bool applyOp(int op, long long x) {
    int len = R.len;
    if (op == 5) {
        if (x < 0 || x > len) return false;
        R.insert((int)x, -1);
        R.insert((int)x, 1);
        return true;
    }
    if (op == 6) {
        if (x < 0 || x + 1 >= len) return false;
        if (R.charAt((int)x) != 1 || R.charAt((int)x + 1) != -1) return false;
        R.erase((int)x);
        R.erase((int)x);
        return true;
    }
    if (x < 0 || x >= len) return false;
    int xi = (int)x;
    if (R.charAt(xi) != 1) return false;
    if (op == 1) {
        if (xi + 2 >= len || R.charAt(xi + 1) != 1 || R.charAt(xi + 2) != 1) return false;
        int e = R.match(xi + 1);
        if (e < 0) return false;
        moveChar(xi, e);
        return true;
    }
    if (op == 2) {
        if (xi + 1 >= len || R.charAt(xi + 1) != 1) return false;
        int m1 = R.match(xi + 1);
        if (m1 < 0 || m1 + 1 >= len || R.charAt(m1 + 1) != 1) return false;
        int p = m1 + 1;
        int e = R.match(p);
        if (e < 0) return false;
        moveChar(p, e);
        return true;
    }
    if (op == 3) {
        int m = R.match(xi);
        if (m < 0 || m + 2 >= len) return false;
        int q = m + 1;
        if (R.charAt(q) != 1 || R.charAt(q + 1) != 1) return false;
        int e1 = R.match(q + 1);
        if (e1 < 0) return false;
        moveChar(q + 1, e1);   // second '(' jumps over B and its ')'
        moveChar(q, xi);       // first '(' jumps in front of (A)
        return true;
    }
    if (op == 4) {
        int m1 = R.match(xi);
        if (m1 < 0 || m1 + 1 >= len || R.charAt(m1 + 1) != 1) return false;
        int p = m1 + 1;
        int m2 = R.match(p);
        if (m2 < 0 || m2 + 1 >= len || R.charAt(m2 + 1) != 1) return false;
        moveChar(p, xi + 1);
        return true;
    }
    return false;
}

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    TokReader in;
    if (!in.load(argv[1], 64u << 20)) finish(0, "cannot read input");
    long long n;
    std::string s1, s2;
    if (!in.nextInt(n) || n < 1 || n > 2000000 || !in.next(s1) || !in.next(s2)) finish(0, "bad input");
    if ((long long)s1.size() != 2 * n || (long long)s2.size() != 2 * n) finish(0, "bad input lengths");
    for (char ch : s1) if (ch != '(' && ch != ')') finish(0, "bad input chars");
    for (char ch : s2) if (ch != '(' && ch != ')') finish(0, "bad input chars");

    TokReader out;
    if (!out.load(argv[2], 64u << 20)) finish(0, "cannot read output / too big");
    long long Q;
    if (!out.nextInt(Q)) finish(0, "bad Q");
    if (Q < 0 || Q > 3 * n) finish(0, "Q out of range (must be 0..3n)");
    std::vector<int> ops((size_t)Q);
    std::vector<long long> xs((size_t)Q);
    int c5 = 0, c6 = 0;
    for (long long i = 0; i < Q; i++) {
        long long op, x;
        if (!out.nextInt(op) || !out.nextInt(x)) finish(0, "missing/bad operation line");
        if (op < 1 || op > 6) finish(0, "op out of range");
        if (op == 5 && ++c5 > 2) finish(0, "op 5 used more than twice");
        if (op == 6 && ++c6 > 2) finish(0, "op 6 used more than twice");
        ops[i] = (int)op; xs[i] = x;
    }
    if (!out.atEnd()) finish(0, "extra tokens");

    R.build(s1);

    for (long long i = 0; i < Q; i++) {
        if (!applyOp(ops[i], xs[i])) {
            char msg[100];
            snprintf(msg, sizeof msg, "operation %lld (op %d at %lld) not applicable", i + 1, ops[i], xs[i]);
            finish(0, msg);
        }
    }
    // compare with s2
    if (R.toString() != s2) finish(0, "final string differs from s2");
    double P;
    if (Q == 0) {
        P = 100;
    } else {
        double Pl = 60.0 * std::max(0.0, (3.0 * n - (double)Q) / (1.1 * (double)n));
        if (Pl <= 60.0) P = Pl;
        else P = std::min(100.0, 60.0 + std::log(1.9 * (double)n / (double)Q));
    }
    char msg[100];
    snprintf(msg, sizeof msg, "Q=%lld n=%lld (ref 1.9n=%.1f)", Q, n, 1.9 * (double)n);
    finish(P, msg);
}
