// Checker for problem 205: transform bracket sequence s1 into s2 with few operations.
//
// Every operation 1-4 is a constant number of single-character moves (derived from the patterns):
//   Op1 p(((A)B)C)q -> p((A)B)(C)q : needs s[x..x+2]="(((", e=match(x+1); erase x, insert '(' at e.
//   Op2 p((A)(B)C)q -> p((A)B)(C)q : needs s[x]=s[x+1]='(', e2=match(x+1), s[e2+1]='(',
//                                    e3=match(e2+1); erase e2+1, insert '(' at e3.
//   Op3 p(A)((B)C)q -> p((A)B)(C)q : needs s[x]='(', e1=match(x), s[e1+1]=s[e1+2]='(',
//                                    e3=match(e1+2); insert '(' at e3+1, erase e1+2, erase e1+1,
//                                    insert '(' at x.
//   Op4 p(A)(B)(C)q -> p((A)B)(C)q : needs s[x]='(', e1=match(x), s[e1+1]='(', e2=match(e1+1),
//                                    s[e2+1]='('; erase e1+1, insert '(' at x.
//   Op5 insert "()" so that it starts at x (0<=x<=len), at most twice.
//   Op6 remove "()" at x (s[x]='(', s[x+1]=')'), at most twice.
// Because the whole string is always balanced, these conditions are exactly "the pattern occurs
// with its leftmost '(' at x"; A, B, C are then automatically balanced.
// The string is kept in an implicit treap with subtree sums and minimum prefix sums so that
// character access, insertion, deletion and matching-bracket queries take O(log n).
#include <algorithm>
#include <chrono>
#include <exception>
#include <random>

#include "common.h"

using namespace chk;

namespace treap {
std::vector<int> L, R, sz, sm, mn, val;
std::vector<uint32_t> pr;
// Priorities only affect speed, never the result; seed them unpredictably so no output can be
// tailored to unbalance the treap.
uint32_t rng_state = 2463534242u;
void seed_rng() {
    uint32_t s = static_cast<uint32_t>(std::chrono::steady_clock::now().time_since_epoch().count());
    try {
        std::random_device rd;
        s ^= rd();
    } catch (...) {
    }
    rng_state = s ? s : 2463534242u;
}
uint32_t rnd() {
    rng_state ^= rng_state << 13;
    rng_state ^= rng_state >> 17;
    rng_state ^= rng_state << 5;
    return rng_state;
}
const int INF = 1 << 29;
int make(int v) {
    L.push_back(0);
    R.push_back(0);
    sz.push_back(1);
    sm.push_back(v);
    mn.push_back(v);
    val.push_back(v);
    pr.push_back(rnd());
    return static_cast<int>(val.size()) - 1;
}
void init(size_t cap) {
    seed_rng();
    for (auto* v : {&L, &R, &sz, &sm, &mn, &val}) {
        v->clear();
        v->reserve(cap + 1);
    }
    pr.clear();
    pr.reserve(cap + 1);
    // node 0 = empty
    L.push_back(0);
    R.push_back(0);
    sz.push_back(0);
    sm.push_back(0);
    mn.push_back(INF);
    val.push_back(0);
    pr.push_back(0);
}
inline void pull(int t) {
    const int l = L[t], r = R[t];
    sz[t] = sz[l] + 1 + sz[r];
    sm[t] = sm[l] + val[t] + sm[r];
    int m = mn[l];
    const int here = sm[l] + val[t];
    if (here < m) m = here;
    if (r && here + mn[r] < m) m = here + mn[r];
    mn[t] = m;
}
int merge(int a, int b) {
    if (!a) return b;
    if (!b) return a;
    if (pr[a] > pr[b]) {
        R[a] = merge(R[a], b);
        pull(a);
        return a;
    }
    L[b] = merge(a, L[b]);
    pull(b);
    return b;
}
// first k elements -> a, rest -> b
void split(int t, int k, int& a, int& b) {
    if (!t) {
        a = b = 0;
        return;
    }
    if (sz[L[t]] < k) {
        split(R[t], k - sz[L[t]] - 1, R[t], b);
        pull(t);
        a = t;
    } else {
        split(L[t], k, a, L[t]);
        pull(t);
        b = t;
    }
}
int at(int t, int k) {  // value at index k (0-based); caller guarantees 0<=k<size
    while (t) {
        const int ls = sz[L[t]];
        if (k < ls) {
            t = L[t];
        } else if (k == ls) {
            return val[t];
        } else {
            k -= ls + 1;
            t = R[t];
        }
    }
    return 0;
}
// smallest index p with (sum of the first p+1 elements) <= target, or -1
int find_first_le(int t, int target) {
    int idx = 0, acc = 0;
    while (t) {
        const int l = L[t];
        if (l && acc + mn[l] <= target) {
            t = l;
            continue;
        }
        if (acc + sm[l] + val[t] <= target) return idx + sz[l];
        acc += sm[l] + val[t];
        idx += sz[l] + 1;
        t = R[t];
    }
    return -1;
}
void collect(int t, std::vector<int>& out) {
    // iterative in-order traversal
    std::vector<int> st;
    while (t || !st.empty()) {
        while (t) {
            st.push_back(t);
            t = L[t];
        }
        t = st.back();
        st.pop_back();
        out.push_back(val[t]);
        t = R[t];
    }
}
}  // namespace treap

struct Seq {
    int root = 0;
    int len() const { return treap::sz[root]; }
    int at(int k) const { return treap::at(root, k); }
    void insert(int k, int v) {
        int a, b;
        treap::split(root, k, a, b);
        root = treap::merge(treap::merge(a, treap::make(v)), b);
    }
    void erase(int k) {
        int a, b, c;
        treap::split(root, k, a, b);
        treap::split(b, 1, b, c);
        root = treap::merge(a, c);
    }
    // index of the ')' matching the '(' at k (caller guarantees s[k]=='(')
    int match(int k) {
        int a, b;
        treap::split(root, k, a, b);
        const int rel = treap::find_first_le(b, 0);
        root = treap::merge(a, b);
        return rel < 0 ? -1 : k + rel;
    }
};

static void run(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check <input> <output> [reference]");
    Reader in(argv[1]);
    if (!in.ok()) finish(0, "cannot read input");
    std::string tn, s1, s2;
    if (in.token(tn, 32) != 1 || in.token(s1, 1 << 22) != 1 || in.token(s2, 1 << 22) != 1) finish(0, "bad input");
    long long n = 0;
    if (!parse_int(tn, n) || n < 1 || static_cast<long long>(s1.size()) != 2 * n ||
        static_cast<long long>(s2.size()) != 2 * n)
        finish(0, "bad input");

    Output out(argv[2]);
    if (!out.ok()) reject("cannot open output");
    const long long Q = out.next_int_in("Q", 0, 3 * n);

    treap::init(static_cast<size_t>(2 * n + 16));
    Seq s;
    for (char ch : s1) s.root = treap::merge(s.root, treap::make(ch == '(' ? 1 : -1));
    int used5 = 0, used6 = 0;
    const int OPEN = 1, CLOSE = -1;
    for (long long q = 1; q <= Q; ++q) {
        const long long op = out.next_int_in("op", 1, 6);
        const long long xl = out.next_int("x");
        const int len = s.len();
        auto fail = [&](const std::string& why) {
            reject("operation " + std::to_string(q) + " (op " + std::to_string(op) + " at " + std::to_string(xl) +
                   "): " + why);
        };
        if (xl < 0 || xl > len) fail("position out of range");
        const int x = static_cast<int>(xl);
        auto is_open = [&](long long p) { return p >= 0 && p < s.len() && s.at(static_cast<int>(p)) == OPEN; };
        switch (op) {
            case 1: {
                if (!(is_open(x) && is_open(x + 1) && is_open(x + 2))) fail("pattern (((A)B)C) not found");
                const int e = s.match(x + 1);
                s.erase(x);
                s.insert(e, OPEN);
                break;
            }
            case 2: {
                if (!(is_open(x) && is_open(x + 1))) fail("pattern ((A)(B)C) not found");
                const int e2 = s.match(x + 1);
                if (!is_open(e2 + 1)) fail("pattern ((A)(B)C) not found");
                const int e3 = s.match(e2 + 1);
                s.erase(e2 + 1);
                s.insert(e3, OPEN);
                break;
            }
            case 3: {
                if (!is_open(x)) fail("pattern (A)((B)C) not found");
                const int e1 = s.match(x);
                if (!(is_open(e1 + 1) && is_open(e1 + 2))) fail("pattern (A)((B)C) not found");
                const int e3 = s.match(e1 + 2);
                s.insert(e3 + 1, OPEN);
                s.erase(e1 + 2);
                s.erase(e1 + 1);
                s.insert(x, OPEN);
                break;
            }
            case 4: {
                if (!is_open(x)) fail("pattern (A)(B)(C) not found");
                const int e1 = s.match(x);
                if (!is_open(e1 + 1)) fail("pattern (A)(B)(C) not found");
                const int e2 = s.match(e1 + 1);
                if (!is_open(e2 + 1)) fail("pattern (A)(B)(C) not found");
                s.erase(e1 + 1);
                s.insert(x, OPEN);
                break;
            }
            case 5: {
                if (used5 >= 2) fail("operation 5 used more than 2 times");
                ++used5;
                s.insert(x, CLOSE);
                s.insert(x, OPEN);
                break;
            }
            case 6: {
                if (used6 >= 2) fail("operation 6 used more than 2 times");
                if (!(x + 1 < len && s.at(x) == OPEN && s.at(x + 1) == CLOSE)) fail("no \"()\" at this position");
                ++used6;
                s.erase(x);
                s.erase(x);
                break;
            }
        }
    }
    out.expect_end();

    std::vector<int> fin;
    fin.reserve(static_cast<size_t>(s.len()));
    treap::collect(s.root, fin);
    bool same = fin.size() == s2.size();
    for (size_t i = 0; same && i < fin.size(); ++i) same = (fin[i] == (s2[i] == '(' ? OPEN : CLOSE));
    if (!same) reject("final sequence differs from s2");

    double P;
    if (Q == 0) {
        P = 100.0;
    } else {
        const double nd = static_cast<double>(n), Qd = static_cast<double>(Q);
        const double low = 60.0 * std::max(0.0, (3.0 * nd - Qd) / (1.1 * nd));
        P = combine(low, 1.9 * nd / Qd);
    }
    char msg[128];
    std::snprintf(msg, sizeof msg, "OK n=%lld Q=%lld", n, Q);
    finish(P, msg);
}

int main(int argc, char** argv) {
    try {
        run(argc, argv);
    } catch (const std::exception& e) {
        finish(0, std::string("checker error: ") + e.what());
    } catch (...) {
        finish(0, "checker error");
    }
    return 0;
}
