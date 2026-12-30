#include "reader.hpp"
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <string>
#include <vector>

struct Node {
    int l, r;
    uint32_t prio;
    int sz;
    int sum;
    int min_pref;
    int8_t val; // +1 for '(', -1 for ')'
};

class ParenTreap {
public:
    explicit ParenTreap(size_t reserve_nodes) : root_(0), rng_(0x9e3779b97f4a7c15ULL) {
        pool_.reserve(reserve_nodes + 16);
        pool_.push_back({0, 0, 0, 0, 0, 0, 0}); // dummy node 0
    }

    int size() const { return pool_[root_].sz; }

    void build(const std::string& s) {
        // O(n) Cartesian tree construction using monotonic stack on priority
        int n = static_cast<int>(s.size());
        std::vector<int> st;
        st.reserve(static_cast<size_t>(n));
        for (int i = 0; i < n; i++) {
            int8_t v = (s[static_cast<size_t>(i)] == '(') ? 1 : -1;
            int u = alloc_node(v);
            int last = 0;
            while (!st.empty() && pool_[st.back()].prio < pool_[u].prio) {
                last = st.back();
                st.pop_back();
                pull(last);
            }
            pool_[u].l = last;
            if (!st.empty()) {
                pool_[st.back()].r = u;
            }
            st.push_back(u);
        }
        while (!st.empty()) {
            int u = st.back();
            st.pop_back();
            pull(u);
            if (st.empty()) root_ = u;
        }
    }

    int8_t get(int pos) const {
        int u = root_;
        while (u) {
            int lsz = pool_[pool_[u].l].sz;
            if (pos < lsz) u = pool_[u].l;
            else if (pos == lsz) return pool_[u].val;
            else { pos -= lsz + 1; u = pool_[u].r; }
        }
        return 0;
    }

    void insert(int pos, int8_t v) {
        int a = 0, b = 0;
        split(root_, pos, a, b);
        int u = alloc_node(v);
        root_ = merge(merge(a, u), b);
    }

    void erase(int pos) {
        int a = 0, b = 0, c = 0;
        split(root_, pos, a, b);
        split(b, 1, b, c);
        if (b) free_list_.push_back(b);
        root_ = merge(a, c);
    }

    // Requires get(pos) == +1; returns index of matching ')' or -1 if none.
    int find_match(int pos) {
        int a = 0, b = 0;
        split(root_, pos + 1, a, b);
        int res = -1;
        if (b && pool_[b].min_pref <= -1) {
            int off = find_first_neg1(b);
            if (off >= 0) res = pos + 1 + off;
        }
        root_ = merge(a, b);
        return res;
    }

    void dump(std::string& out) const {
        out.clear();
        out.reserve(static_cast<size_t>(size()));
        std::vector<int> st;
        int cur = root_;
        while (cur || !st.empty()) {
            while (cur) {
                st.push_back(cur);
                cur = pool_[cur].l;
            }
            cur = st.back();
            st.pop_back();
            out.push_back(pool_[cur].val == 1 ? '(' : ')');
            cur = pool_[cur].r;
        }
    }

private:
    std::vector<Node> pool_;
    std::vector<int> free_list_;
    int root_;
    uint64_t rng_;

    inline uint32_t next_prio() {
        rng_ ^= rng_ >> 12;
        rng_ ^= rng_ << 25;
        rng_ ^= rng_ >> 27;
        return static_cast<uint32_t>((rng_ * 0x2545F4914F6CDD1DULL) >> 32);
    }

    inline int alloc_node(int8_t v) {
        int u;
        if (!free_list_.empty()) {
            u = free_list_.back();
            free_list_.pop_back();
        } else {
            u = static_cast<int>(pool_.size());
            pool_.push_back({});
        }
        pool_[u] = {0, 0, next_prio(), 1, v, (v < 0 ? v : 0), v};
        return u;
    }

    inline void pull(int u) {
        int l = pool_[u].l, r = pool_[u].r;
        int lsz = pool_[l].sz;
        int lsum = pool_[l].sum;
        int lmin = pool_[l].min_pref;
        int rsz = pool_[r].sz;
        int rsum = pool_[r].sum;
        int rmin = pool_[r].min_pref;
        pool_[u].sz = lsz + 1 + rsz;
        pool_[u].sum = lsum + pool_[u].val + rsum;
        int mid = lsum + pool_[u].val;
        int mp = lmin < mid ? lmin : mid;
        if (mid + rmin < mp) mp = mid + rmin;
        pool_[u].min_pref = mp;
    }

    void split(int u, int k, int& a, int& b) {
        if (!u) { a = b = 0; return; }
        int lsz = pool_[pool_[u].l].sz;
        if (k <= lsz) {
            split(pool_[u].l, k, a, pool_[u].l);
            b = u;
        } else {
            split(pool_[u].r, k - lsz - 1, pool_[u].r, b);
            a = u;
        }
        pull(u);
    }

    int merge(int a, int b) {
        if (!a || !b) return a ? a : b;
        if (pool_[a].prio > pool_[b].prio) {
            pool_[a].r = merge(pool_[a].r, b);
            pull(a);
            return a;
        } else {
            pool_[b].l = merge(a, pool_[b].l);
            pull(b);
            return b;
        }
    }

    int find_first_neg1(int u) const {
        int acc = 0, idx = 0;
        while (u) {
            int l = pool_[u].l;
            if (l && acc + pool_[l].min_pref <= -1) {
                u = l;
            } else {
                if (l) {
                    acc += pool_[l].sum;
                    idx += pool_[l].sz;
                }
                acc += pool_[u].val;
                if (acc == -1) return idx;
                idx += 1;
                u = pool_[u].r;
            }
        }
        return -1;
    }
};

int main(int argc, char** argv) {
    if (argc < 4) fail_zero("Usage: check <in> <out> <ref>");

    BoundedReader in(argv[1], 512ULL << 20);
    if (!in.isOpen()) fail_zero("Cannot open input file");
    int64_t n = 0;
    if (!in.readInt64(n) || n < 1 || n > 1000000) fail_zero("Invalid n in input");

    std::string s1, s2;
    size_t expect_len = static_cast<size_t>(2 * n);
    if (!in.readString(s1, expect_len + 1) || !in.readString(s2, expect_len + 1)) {
        fail_zero("Invalid strings in input");
    }
    if (s1.size() != expect_len || s2.size() != expect_len) {
        fail_zero("Input string lengths do not match 2n");
    }

    BoundedReader out(argv[2], 128ULL << 20);
    if (!out.isOpen()) fail_zero("Cannot open output file");

    int64_t Q = 0;
    if (!out.readInt64(Q)) fail_zero("Missing Q");
    if (Q < 0 || Q > 3 * n) fail_zero("Q out of [0, 3n]");

    ParenTreap tr(expect_len + 8);
    tr.build(s1);

    int op5_cnt = 0, op6_cnt = 0;
    for (int64_t step = 0; step < Q; step++) {
        int64_t op = 0, x = 0;
        if (!out.readInt64(op) || !out.readInt64(x)) fail_zero("Missing op or x");
        if (op < 1 || op > 6) fail_zero("Operation number out of [1, 6]");
        int len = tr.size();

        if (op == 1) {
            // (((A)B)C) -> ((A)B)(C)
            if (x < 0 || x + 2 >= len) fail_zero("Op 1 position out of range");
            int xi = static_cast<int>(x);
            if (tr.get(xi) != 1 || tr.get(xi + 1) != 1 || tr.get(xi + 2) != 1) {
                fail_zero("Op 1 pattern mismatch");
            }
            int m1 = tr.find_match(xi + 1);
            if (m1 < 0) fail_zero("Op 1 match failed");
            tr.erase(xi);
            tr.insert(m1, 1);
        } else if (op == 2) {
            // ((A)(B)C) -> ((A)B)(C)
            if (x < 0 || x + 1 >= len) fail_zero("Op 2 position out of range");
            int xi = static_cast<int>(x);
            if (tr.get(xi) != 1 || tr.get(xi + 1) != 1) fail_zero("Op 2 pattern mismatch");
            int m0 = tr.find_match(xi);
            int m1 = tr.find_match(xi + 1);
            if (m0 < 0 || m1 < 0) fail_zero("Op 2 match failed");
            int p2 = m1 + 1;
            if (p2 >= m0 || tr.get(p2) != 1) fail_zero("Op 2 missing (B)");
            int m2 = tr.find_match(p2);
            if (m2 < 0 || m2 >= m0) fail_zero("Op 2 invalid (B)");
            tr.erase(p2);
            tr.insert(m2, 1);
        } else if (op == 3) {
            // (A)((B)C) -> ((A)B)(C)
            if (x < 0 || x >= len) fail_zero("Op 3 position out of range");
            int xi = static_cast<int>(x);
            if (tr.get(xi) != 1) fail_zero("Op 3 expected '(' at x");
            int m1 = tr.find_match(xi);
            if (m1 < 0) fail_zero("Op 3 match failed");
            int p0 = m1 + 1;
            if (p0 + 1 >= len || tr.get(p0) != 1 || tr.get(p0 + 1) != 1) {
                fail_zero("Op 3 missing ((B)C)");
            }
            int m2 = tr.find_match(p0 + 1);
            if (m2 < 0) fail_zero("Op 3 invalid (B)");
            tr.erase(p0 + 1);
            tr.erase(p0);
            tr.insert(m2 - 1, 1);
            tr.insert(xi, 1);
        } else if (op == 4) {
            // (A)(B)(C) -> ((A)B)(C)
            if (x < 0 || x >= len) fail_zero("Op 4 position out of range");
            int xi = static_cast<int>(x);
            if (tr.get(xi) != 1) fail_zero("Op 4 expected '(' at x");
            int m1 = tr.find_match(xi);
            if (m1 < 0) fail_zero("Op 4 match failed");
            int p2 = m1 + 1;
            if (p2 >= len || tr.get(p2) != 1) fail_zero("Op 4 missing (B)");
            int m2 = tr.find_match(p2);
            if (m2 < 0) fail_zero("Op 4 invalid (B)");
            int p3 = m2 + 1;
            if (p3 >= len || tr.get(p3) != 1) fail_zero("Op 4 missing (C)");
            tr.erase(p2);
            tr.insert(xi, 1);
        } else if (op == 5) {
            if (op5_cnt >= 2) fail_zero("Op 5 used more than 2 times");
            if (x < 0 || x > len) fail_zero("Op 5 position out of range");
            int xi = static_cast<int>(x);
            op5_cnt++;
            tr.insert(xi, 1);
            tr.insert(xi + 1, -1);
        } else { // op == 6
            if (op6_cnt >= 2) fail_zero("Op 6 used more than 2 times");
            if (x < 0 || x + 1 >= len) fail_zero("Op 6 position out of range");
            int xi = static_cast<int>(x);
            if (tr.get(xi) != 1 || tr.get(xi + 1) != -1) fail_zero("Op 6 target is not \"()\"");
            op6_cnt++;
            tr.erase(xi + 1);
            tr.erase(xi);
        }
    }
    if (!out.expectEOF()) fail_zero("Extra trailing output");

    std::string final_s;
    tr.dump(final_s);
    if (final_s != s2) fail_zero("Final string does not match s2");

    if (Q == 0) emit_points(100.0);

    double dn = static_cast<double>(n);
    double dQ = static_cast<double>(Q);
    double a = 1.9 * dn;
    double P_low = 60.0 * std::max(0.0, (3.0 * dn - dQ) / (1.1 * dn));
    double pts = 0.0;
    if (P_low <= 60.0) {
        pts = std::max(0.0, P_low);
    } else {
        double r = a / dQ;
        pts = std::min(100.0, 60.0 + std::log(r));
    }
    emit_points(pts);
}
