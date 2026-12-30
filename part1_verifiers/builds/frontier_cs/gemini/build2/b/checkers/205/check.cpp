#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <limits>
#include <string>
#include <vector>

namespace {

class FastReader {
public:
    explicit FastReader(const char* path, uint64_t max_bytes = 128ULL * 1024 * 1024)
        : max_bytes_(max_bytes) {
        fp_ = std::fopen(path, "rb");
    }
    ~FastReader() {
        if (fp_) std::fclose(fp_);
    }
    bool ok() const { return fp_ != nullptr; }

    bool read_token(std::string& out, size_t max_len = 500000) {
        out.clear();
        int c = next_char();
        while (c != EOF && is_ws(c)) {
            c = next_char();
        }
        if (c == EOF || limit_hit_) return false;
        while (c != EOF && !is_ws(c)) {
            if (c == '\0' || out.size() >= max_len) {
                limit_hit_ = true;
                return false;
            }
            out.push_back(static_cast<char>(c));
            c = next_char();
        }
        return !limit_hit_ && !out.empty();
    }

    bool read_int64(int64_t& val) {
        std::string tok;
        if (!read_token(tok, 64)) return false;
        size_t i = 0;
        bool neg = false;
        if (tok[i] == '-') {
            neg = true;
            ++i;
        } else if (tok[i] == '+') {
            ++i;
        }
        if (i >= tok.size()) return false;
        unsigned __int128 acc = 0;
        const unsigned __int128 lim = neg
            ? (static_cast<unsigned __int128>(std::numeric_limits<int64_t>::max()) + 1)
            : static_cast<unsigned __int128>(std::numeric_limits<int64_t>::max());
        for (; i < tok.size(); ++i) {
            unsigned char ch = static_cast<unsigned char>(tok[i]);
            if (ch < '0' || ch > '9') return false;
            acc = acc * 10 + (ch - '0');
            if (acc > lim) return false;
        }
        if (neg) {
            if (acc == static_cast<unsigned __int128>(std::numeric_limits<int64_t>::max()) + 1) {
                val = std::numeric_limits<int64_t>::min();
            } else {
                val = -static_cast<int64_t>(acc);
            }
        } else {
            val = static_cast<int64_t>(acc);
        }
        return true;
    }

    bool expect_eof() {
        int c = next_char();
        while (c != EOF && is_ws(c)) {
            c = next_char();
        }
        return c == EOF && !limit_hit_;
    }

private:
    static bool is_ws(int c) {
        return c == ' ' || c == '\t' || c == '\r' || c == '\n' || c == '\v' || c == '\f';
    }

    int next_char() {
        if (!fp_ || limit_hit_) return EOF;
        if (pos_ >= len_) {
            len_ = std::fread(buf_, 1, sizeof(buf_), fp_);
            pos_ = 0;
            if (len_ == 0) return EOF;
            total_ += len_;
            if (total_ > max_bytes_) {
                limit_hit_ = true;
                return EOF;
            }
        }
        return static_cast<unsigned char>(buf_[pos_++]);
    }

    FILE* fp_ = nullptr;
    char buf_[65536];
    size_t pos_ = 0;
    size_t len_ = 0;
    uint64_t total_ = 0;
    uint64_t max_bytes_;
    bool limit_hit_ = false;
};

void finish(double pts) {
    if (!std::isfinite(pts) || pts <= 0.0) {
        std::printf("POINTS 0\n");
    } else if (pts >= 100.0) {
        std::printf("POINTS 100\n");
    } else {
        std::printf("POINTS %.12f\n", pts);
    }
    std::exit(0);
}

// Implicit Treap storing parentheses (+1 for '(', -1 for ')')
// Supports O(log n) char access, insert, erase, and match(pos) (find matching ')').
struct Node {
    int l = 0, r = 0;
    uint32_t prio = 0;
    int sz = 1;
    int sum = 0;
    int min_pref = 0;
    int8_t val = 0;  // +1 for '(', -1 for ')'
};

std::vector<Node> pool;
uint32_t rng_state = 0x9e3779b9u;

uint32_t next_prio() {
    uint32_t x = rng_state;
    x ^= x << 13;
    x ^= x >> 17;
    x ^= x << 5;
    rng_state = x;
    return x;
}

int new_node(int8_t v) {
    int id = static_cast<int>(pool.size());
    Node nd;
    nd.prio = next_prio();
    nd.sz = 1;
    nd.val = v;
    nd.sum = v;
    nd.min_pref = v;
    pool.push_back(nd);
    return id;
}

inline void pull(int u) {
    if (!u) return;
    int l = pool[u].l, r = pool[u].r;
    int lsz = l ? pool[l].sz : 0;
    int rsz = r ? pool[r].sz : 0;
    int lsum = l ? pool[l].sum : 0;
    int rsum = r ? pool[r].sum : 0;
    int lmin = l ? pool[l].min_pref : 1000000000;
    int rmin = r ? pool[r].min_pref : 1000000000;
    pool[u].sz = lsz + 1 + rsz;
    pool[u].sum = lsum + pool[u].val + rsum;
    int m = lsum + pool[u].val;
    if (l && lmin < m) m = lmin;
    if (r && lsum + pool[u].val + rmin < m) m = lsum + pool[u].val + rmin;
    pool[u].min_pref = m;
}

void split(int u, int k, int& a, int& b) {
    if (!u) {
        a = b = 0;
        return;
    }
    int lsz = pool[u].l ? pool[pool[u].l].sz : 0;
    if (k <= lsz) {
        split(pool[u].l, k, a, pool[u].l);
        pull(u);
        b = u;
    } else {
        split(pool[u].r, k - lsz - 1, pool[u].r, b);
        pull(u);
        a = u;
    }
}

int merge(int a, int b) {
    if (!a || !b) return a ? a : b;
    if (pool[a].prio > pool[b].prio) {
        pool[a].r = merge(pool[a].r, b);
        pull(a);
        return a;
    } else {
        pool[b].l = merge(a, pool[b].l);
        pull(b);
        return b;
    }
}

int8_t get_at(int u, int idx) {
    while (u) {
        int lsz = pool[u].l ? pool[pool[u].l].sz : 0;
        if (idx < lsz) {
            u = pool[u].l;
        } else if (idx == lsz) {
            return pool[u].val;
        } else {
            idx -= lsz + 1;
            u = pool[u].r;
        }
    }
    return 0;
}

// Find first 0-based index in subtree u where prefix sum equals -1 (returns -1 if none)
int find_first_minus_one(int u) {
    if (!u || pool[u].min_pref > -1) return -1;
    int acc = 0;
    int idx = 0;
    while (u) {
        int l = pool[u].l;
        if (l && acc + pool[l].min_pref <= -1) {
            u = l;
        } else {
            int lsz = l ? pool[l].sz : 0;
            int lsum = l ? pool[l].sum : 0;
            acc += lsum + pool[u].val;
            if (acc == -1) return idx + lsz;
            idx += lsz + 1;
            u = pool[u].r;
        }
    }
    return -1;
}

// Returns matching ')' index for '(' at pos, or -1 on error
int find_match(int& root, int pos) {
    int a = 0, b = 0;
    split(root, pos + 1, a, b);
    int rel = find_first_minus_one(b);
    root = merge(a, b);
    return (rel == -1) ? -1 : (pos + 1 + rel);
}

// Delete single node at pos and return its node id (reusable!)
int erase_at(int& root, int pos) {
    int a = 0, b = 0, c = 0;
    split(root, pos, a, b);
    split(b, 1, b, c);
    root = merge(a, c);
    pool[b].l = pool[b].r = 0;
    pull(b);
    return b;
}

// Insert existing standalone node id at pos
void insert_node_at(int& root, int pos, int nd) {
    pool[nd].l = pool[nd].r = 0;
    pull(nd);
    int a = 0, b = 0;
    split(root, pos, a, b);
    root = merge(merge(a, nd), b);
}

// Build treap in O(n) using cartesian stack
int build_treap(const std::string& s) {
    std::vector<int> st;
    st.reserve(s.size());
    for (char ch : s) {
        int nd = new_node(ch == '(' ? 1 : -1);
        int last = 0;
        while (!st.empty() && pool[st.back()].prio < pool[nd].prio) {
            last = st.back();
            st.pop_back();
            pull(last);
        }
        pool[nd].l = last;
        if (!st.empty()) pool[st.back()].r = nd;
        st.push_back(nd);
    }
    int root = 0;
    while (!st.empty()) {
        root = st.back();
        st.pop_back();
        pull(root);
    }
    return root;
}

void dump_string(int u, std::string& out) {
    // Iterative inorder traversal to avoid any recursion stack overflow!
    std::vector<int> st;
    int cur = u;
    while (cur || !st.empty()) {
        while (cur) {
            st.push_back(cur);
            cur = pool[cur].l;
        }
        cur = st.back();
        st.pop_back();
        out.push_back(pool[cur].val == 1 ? '(' : ')');
        cur = pool[cur].r;
    }
}

}  // namespace

int main(int argc, char** argv) {
    if (argc < 4) finish(0.0);

    FastReader in(argv[1]);
    FastReader out(argv[2]);
    if (!in.ok() || !out.ok()) finish(0.0);

    int64_t n = 0;
    std::string s1, s2;
    if (!in.read_int64(n)) finish(0.0);
    if (n < 1) finish(0.0);
    size_t expected_len = static_cast<size_t>(2 * n);
    if (!in.read_token(s1, expected_len + 16) || !in.read_token(s2, expected_len + 16)) finish(0.0);
    if (s1.size() != expected_len || s2.size() != expected_len) finish(0.0);

    int64_t Q = 0;
    if (!out.read_int64(Q)) finish(0.0);
    if (Q < 0 || Q > 3 * n) finish(0.0);

    pool.reserve(expected_len + 16);
    pool.push_back(Node{});  // index 0 is null
    int root = build_treap(s1);

    int op5_cnt = 0;
    int op6_cnt = 0;

    for (int64_t qi = 0; qi < Q; ++qi) {
        int64_t op = 0, x64 = 0;
        if (!out.read_int64(op) || !out.read_int64(x64)) finish(0.0);
        int cur_len = root ? pool[root].sz : 0;

        if (op == 1) {
            // p(((A)B)C)q -> p((A)B)(C)q
            if (x64 < 0 || x64 + 2 >= cur_len) finish(0.0);
            int x = static_cast<int>(x64);
            if (get_at(root, x) != 1 || get_at(root, x + 1) != 1 || get_at(root, x + 2) != 1) finish(0.0);
            int q2 = find_match(root, x + 1);
            if (q2 < 0) finish(0.0);
            int nd = erase_at(root, x);
            insert_node_at(root, q2, nd);
        } else if (op == 2) {
            // p((A)(B)C)q -> p((A)B)(C)q
            if (x64 < 0 || x64 + 1 >= cur_len) finish(0.0);
            int x = static_cast<int>(x64);
            if (get_at(root, x) != 1 || get_at(root, x + 1) != 1) finish(0.0);
            int q2 = find_match(root, x + 1);
            if (q2 < 0 || q2 + 1 >= cur_len) finish(0.0);
            if (get_at(root, q2 + 1) != 1) finish(0.0);
            int q3 = find_match(root, q2 + 1);
            if (q3 < 0) finish(0.0);
            int nd = erase_at(root, q2 + 1);
            insert_node_at(root, q3, nd);
        } else if (op == 3) {
            // p(A)((B)C)q -> p((A)B)(C)q
            if (x64 < 0 || x64 >= cur_len) finish(0.0);
            int x = static_cast<int>(x64);
            if (get_at(root, x) != 1) finish(0.0);
            int q1 = find_match(root, x);
            if (q1 < 0 || q1 + 2 >= cur_len) finish(0.0);
            if (get_at(root, q1 + 1) != 1 || get_at(root, q1 + 2) != 1) finish(0.0);
            int q3 = find_match(root, q1 + 2);
            if (q3 < 0) finish(0.0);
            int nd1 = erase_at(root, q1 + 1);
            int nd2 = erase_at(root, q1 + 1);
            // Original q3 shifted left by 2 to q3-2; insert right after it at q3-1, then insert at x
            insert_node_at(root, q3 - 1, nd1);
            insert_node_at(root, x, nd2);
        } else if (op == 4) {
            // p(A)(B)(C)q -> p((A)B)(C)q
            if (x64 < 0 || x64 >= cur_len) finish(0.0);
            int x = static_cast<int>(x64);
            if (get_at(root, x) != 1) finish(0.0);
            int q1 = find_match(root, x);
            if (q1 < 0 || q1 + 1 >= cur_len) finish(0.0);
            if (get_at(root, q1 + 1) != 1) finish(0.0);
            int q2 = find_match(root, q1 + 1);
            if (q2 < 0 || q2 + 1 >= cur_len) finish(0.0);
            if (get_at(root, q2 + 1) != 1) finish(0.0);
            int nd = erase_at(root, q1 + 1);
            insert_node_at(root, x, nd);
        } else if (op == 5) {
            // Insert "()" at position x (0 <= x <= cur_len), max 2 times
            if (++op5_cnt > 2) finish(0.0);
            if (x64 < 0 || x64 > cur_len) finish(0.0);
            int x = static_cast<int>(x64);
            int n_open = new_node(1);
            int n_close = new_node(-1);
            insert_node_at(root, x, n_open);
            insert_node_at(root, x + 1, n_close);
        } else if (op == 6) {
            // Remove "()" at position x (0 <= x <= cur_len - 2), max 2 times
            if (++op6_cnt > 2) finish(0.0);
            if (x64 < 0 || x64 + 1 >= cur_len) finish(0.0);
            int x = static_cast<int>(x64);
            if (get_at(root, x) != 1 || get_at(root, x + 1) != -1) finish(0.0);
            erase_at(root, x);
            erase_at(root, x);
        } else {
            finish(0.0);
        }
    }

    if (!out.expect_eof()) finish(0.0);

    std::string final_s;
    final_s.reserve(expected_len);
    dump_string(root, final_s);
    if (final_s != s2) finish(0.0);

    // Scoring:
    // a = 1.9 * n
    // P_low = 60 * max(0, (3*n - Q) / (1.1*n))
    // Q == 0 -> 100
    // else if P_low <= 60 -> max(0, P_low)
    // else -> min(100, 60 + ln(a / Q))
    if (Q == 0) {
        finish(100.0);
    }
    double dn = static_cast<double>(n);
    double dQ = static_cast<double>(Q);
    double a = 1.9 * dn;
    double P_low = 60.0 * std::max(0.0, (3.0 * dn - dQ) / (1.1 * dn));
    double P = 0.0;
    if (P_low <= 60.0) {
        P = std::max(0.0, P_low);
    } else {
        double r = a / dQ;
        P = std::min(100.0, 60.0 + std::log(r));
    }
    finish(P);
    return 0;
}
