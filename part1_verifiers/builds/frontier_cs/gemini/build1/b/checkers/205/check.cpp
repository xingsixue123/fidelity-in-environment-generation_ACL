#include "safe_io.h"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <string>
#include <vector>

namespace {

struct Node {
    int l = 0, r = 0;
    int sz = 1;
    int8_t val = 0; // +1 for '(', -1 for ')'
    int sum = 0;
    int min_pref = 0;
    uint32_t prio = 0;
};

struct Treap {
    std::vector<Node> t;
    uint64_t rng = 0x9e3779b97f4a7c15ULL;

    explicit Treap(size_t reserve_n) {
        t.reserve(reserve_n + 16);
        Node nil{};
        nil.sz = 0;
        nil.val = 0;
        nil.sum = 0;
        nil.min_pref = 1e9;
        t.push_back(nil); // index 0 = null
    }

    uint32_t next_prio() {
        rng ^= rng >> 12;
        rng ^= rng << 25;
        rng ^= rng >> 27;
        return static_cast<uint32_t>((rng * 0x2545F4914F6CDD1DULL) >> 32);
    }

    int new_node(int8_t v) {
        Node nd;
        nd.l = nd.r = 0;
        nd.sz = 1;
        nd.val = v;
        nd.sum = v;
        nd.min_pref = v;
        nd.prio = next_prio();
        t.push_back(nd);
        return static_cast<int>(t.size()) - 1;
    }

    inline void pull(int u) {
        if (!u) return;
        int lc = t[u].l, rc = t[u].r;
        t[u].sz = t[lc].sz + 1 + t[rc].sz;
        t[u].sum = t[lc].sum + t[u].val + t[rc].sum;
        int mp = t[lc].sum + t[u].val;
        if (lc) mp = std::min(mp, t[lc].min_pref);
        if (rc) mp = std::min(mp, t[lc].sum + t[u].val + t[rc].min_pref);
        t[u].min_pref = mp;
    }

    // Build treap from string in O(N) using Cartesian tree stack
    int build(const std::string& s) {
        std::vector<int> st;
        st.reserve(s.size());
        for (char c : s) {
            int cur = new_node(c == '(' ? 1 : -1);
            int last = 0;
            while (!st.empty() && t[st.back()].prio < t[cur].prio) {
                last = st.back();
                st.pop_back();
                pull(last);
            }
            t[cur].l = last;
            if (!st.empty()) {
                t[st.back()].r = cur;
            }
            st.push_back(cur);
        }
        while (st.size() > 1) {
            pull(st.back());
            st.pop_back();
        }
        int root = st.empty() ? 0 : st[0];
        pull(root);
        return root;
    }

    void split(int u, int k, int& a, int& b) {
        if (!u) {
            a = b = 0;
            return;
        }
        int lsz = t[t[u].l].sz;
        if (k <= lsz) {
            split(t[u].l, k, a, t[u].l);
            b = u;
            pull(u);
        } else {
            split(t[u].r, k - lsz - 1, t[u].r, b);
            a = u;
            pull(u);
        }
    }

    int merge(int a, int b) {
        if (!a || !b) return a ? a : b;
        if (t[a].prio > t[b].prio) {
            t[a].r = merge(t[a].r, b);
            pull(a);
            return a;
        } else {
            t[b].l = merge(a, t[b].l);
            pull(b);
            return b;
        }
    }

    int8_t char_at(int root, int pos) const {
        int u = root;
        while (u) {
            int lsz = t[t[u].l].sz;
            if (pos < lsz) {
                u = t[u].l;
            } else if (pos == lsz) {
                return t[u].val;
            } else {
                pos -= lsz + 1;
                u = t[u].r;
            }
        }
        return 0;
    }

    int match_open(int& root, int pos) {
        int L = 0, R = 0;
        split(root, pos, L, R);
        int ans = -1;
        if (R && t[R].min_pref <= 0) {
            int u = R;
            int cur = 0;
            int offset = 0;
            while (u) {
                int lc = t[u].l;
                if (lc && cur + t[lc].min_pref <= 0) {
                    u = lc;
                } else {
                    cur += t[lc].sum + t[u].val;
                    int my_pos = offset + t[lc].sz;
                    if (cur <= 0) {
                        ans = pos + my_pos;
                        break;
                    }
                    offset = my_pos + 1;
                    u = t[u].r;
                }
            }
        }
        root = merge(L, R);
        return ans;
    }

    int remove_node(int& root, int pos) {
        int L = 0, M = 0, R = 0;
        split(root, pos, L, R);
        split(R, 1, M, R);
        root = merge(L, R);
        t[M].l = t[M].r = 0;
        pull(M);
        return M;
    }

    void insert_node(int& root, int pos, int node_id) {
        int L = 0, R = 0;
        split(root, pos, L, R);
        t[node_id].l = t[node_id].r = 0;
        pull(node_id);
        root = merge(merge(L, node_id), R);
    }

    void to_string(int root, std::string& out) const {
        out.clear();
        out.reserve(t[root].sz);
        std::vector<int> st;
        st.reserve(64);
        int u = root;
        while (u || !st.empty()) {
            while (u) {
                st.push_back(u);
                u = t[u].l;
            }
            u = st.back();
            st.pop_back();
            out.push_back(t[u].val == 1 ? '(' : ')');
            u = t[u].r;
        }
    }
};

} // namespace

int main(int argc, char** argv) {
    if (argc < 3) finish_points(0.0, "usage: checker <in> <out> [ref]");

    SafeReader in(argv[1]);
    if (!in.ok()) finish_points(0.0, "failed to open input");

    int64_t n = 0;
    if (!in.read_i64(n) || n < 1 || n > 1000000) {
        finish_points(0.0, "invalid n in input");
    }
    std::string s1, s2;
    size_t expected_len = static_cast<size_t>(2 * n);
    if (!in.read_token(s1, expected_len + 10) || !in.read_token(s2, expected_len + 10)) {
        finish_points(0.0, "invalid s1/s2 in input");
    }
    if (s1.size() != expected_len || s2.size() != expected_len) {
        finish_points(0.0, "input string length mismatch");
    }

    SafeReader out(argv[2]);
    if (!out.ok()) finish_points(0.0, "failed to open output");

    int64_t Q = 0;
    if (!out.read_i64(Q)) finish_points(0.0, "missing Q");
    if (Q < 0 || Q > 3 * n) finish_points(0.0, "Q out of range");

    Treap tr(expected_len + 8);
    int root = tr.build(s1);
    int len = static_cast<int>(expected_len);
    int cnt5 = 0, cnt6 = 0;

    for (int64_t step = 0; step < Q; step++) {
        int64_t op = 0, x64 = 0;
        if (!out.read_i64(op) || !out.read_i64(x64)) {
            finish_points(0.0, "unexpected EOF reading operation");
        }
        if (op < 1 || op > 6) finish_points(0.0, "invalid op number");
        if (x64 < 0 || x64 > len) finish_points(0.0, "x out of range");
        int x = static_cast<int>(x64);

        if (op == 1) {
            // (((A)B)C) -> ((A)B)(C)
            if (x + 2 >= len) finish_points(0.0, "op1 out of bounds");
            if (tr.char_at(root, x) != 1 || tr.char_at(root, x + 1) != 1 || tr.char_at(root, x + 2) != 1) {
                finish_points(0.0, "op1 pattern mismatch");
            }
            int r2 = tr.match_open(root, x + 1);
            if (r2 < 0) finish_points(0.0, "op1 match failed");
            int nd = tr.remove_node(root, x);
            tr.insert_node(root, r2, nd);
        } else if (op == 2) {
            // ((A)(B)C) -> ((A)B)(C)
            if (x + 1 >= len) finish_points(0.0, "op2 out of bounds");
            if (tr.char_at(root, x) != 1 || tr.char_at(root, x + 1) != 1) {
                finish_points(0.0, "op2 pattern mismatch");
            }
            int r1 = tr.match_open(root, x);
            int r2 = tr.match_open(root, x + 1);
            if (r1 < 0 || r2 < 0 || r2 + 1 >= r1 || tr.char_at(root, r2 + 1) != 1) {
                finish_points(0.0, "op2 inner pattern mismatch");
            }
            int r3 = tr.match_open(root, r2 + 1);
            if (r3 < 0 || r3 >= r1) finish_points(0.0, "op2 r3 match failed");
            int nd = tr.remove_node(root, r2 + 1);
            tr.insert_node(root, r3, nd);
        } else if (op == 3) {
            // (A)((B)C) -> ((A)B)(C)
            if (x >= len || tr.char_at(root, x) != 1) {
                finish_points(0.0, "op3 pattern mismatch");
            }
            int r1 = tr.match_open(root, x);
            if (r1 < 0 || r1 + 2 >= len || tr.char_at(root, r1 + 1) != 1 || tr.char_at(root, r1 + 2) != 1) {
                finish_points(0.0, "op3 right pattern mismatch");
            }
            int r3 = tr.match_open(root, r1 + 2);
            if (r3 < 0) finish_points(0.0, "op3 r3 match failed");
            int nd2 = tr.remove_node(root, r1 + 2);
            int nd1 = tr.remove_node(root, r1 + 1);
            tr.insert_node(root, x, nd1);
            tr.insert_node(root, r3, nd2);
        } else if (op == 4) {
            // (A)(B)(C) -> ((A)B)(C)
            if (x >= len || tr.char_at(root, x) != 1) {
                finish_points(0.0, "op4 pattern mismatch");
            }
            int r1 = tr.match_open(root, x);
            if (r1 < 0 || r1 + 1 >= len || tr.char_at(root, r1 + 1) != 1) {
                finish_points(0.0, "op4 second group mismatch");
            }
            int r2 = tr.match_open(root, r1 + 1);
            if (r2 < 0 || r2 + 1 >= len || tr.char_at(root, r2 + 1) != 1) {
                finish_points(0.0, "op4 third group mismatch");
            }
            int nd = tr.remove_node(root, r1 + 1);
            tr.insert_node(root, x, nd);
        } else if (op == 5) {
            // Insert "()" at x
            if (++cnt5 > 2) finish_points(0.0, "op5 limit exceeded");
            if (x < 0 || x > len) finish_points(0.0, "op5 out of bounds");
            int o = tr.new_node(1);
            int c = tr.new_node(-1);
            tr.insert_node(root, x, o);
            tr.insert_node(root, x + 1, c);
            len += 2;
        } else if (op == 6) {
            // Remove "()" at x
            if (++cnt6 > 2) finish_points(0.0, "op6 limit exceeded");
            if (x < 0 || x + 1 >= len) finish_points(0.0, "op6 out of bounds");
            if (tr.char_at(root, x) != 1 || tr.char_at(root, x + 1) != -1) {
                finish_points(0.0, "op6 not empty pair");
            }
            tr.remove_node(root, x + 1);
            tr.remove_node(root, x);
            len -= 2;
        }
    }

    if (!out.expect_eof()) {
        finish_points(0.0, "extra trailing tokens");
    }

    if (len != static_cast<int>(expected_len)) {
        finish_points(0.0, "final length mismatch");
    }
    std::string res;
    tr.to_string(root, res);
    if (res != s2) {
        finish_points(0.0, "final string does not equal s2");
    }

    // Scoring
    if (Q == 0) {
        finish_points(100.0);
    }
    double dn = static_cast<double>(n);
    double a = 1.9 * dn;
    double p_low = 60.0 * std::max(0.0, (3.0 * dn - static_cast<double>(Q)) / (1.1 * dn));
    double P = 0.0;
    if (p_low <= 60.0) {
        P = std::max(0.0, p_low);
    } else {
        double r = a / static_cast<double>(Q);
        P = std::min(100.0, 60.0 + std::log(r));
    }
    finish_points(P);
    return 0;
}
