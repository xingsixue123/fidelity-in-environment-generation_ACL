#include "common.hpp"

static long long isqrtll(long long x) {
    if (x <= 0) return 0;
    long long r = (long long)sqrtl((long double)x);
    while ((__int128)(r + 1) * (r + 1) <= x) ++r;
    while ((__int128)r * r > x) --r;
    return r;
}

int main(int argc, char** argv) {
    if (argc < 3) { print_points(0); return 0; }
    long long n = 0, m = 0;
    {
        ifstream in(argv[1]);
        if (!(in >> n >> m)) { print_points(0); return 0; }
    }
    if (n <= 0 || m <= 0) { print_points(0); return 0; }

    string data;
    if (!read_whole_file(argv[2], data)) { print_points(0); return 0; }
    Tokenizer tok(data);
    string t;
    if (!tok.next(t)) { print_points(0); return 0; }
    long long k;
    if (!parse_int_plain(t, k) || k < 0 || k > n * m) { print_points(0); return 0; }

    vector<pair<int,int>> pts;
    pts.reserve((size_t)min<long long>(k, 200000));
    vector<unsigned char> seen((size_t)(n + 1) * (size_t)(m + 1), 0);
    for (long long i = 0; i < k; ++i) {
        string a, b;
        if (!tok.next(a) || !tok.next(b)) { print_points(0); return 0; }
        long long r, c;
        if (!parse_int_plain(a, r) || !parse_int_plain(b, c)) { print_points(0); return 0; }
        if (r < 1 || r > n || c < 1 || c > m) { print_points(0); return 0; }
        size_t idx = (size_t)r * (size_t)(m + 1) + (size_t)c;
        if (seen[idx]) { print_points(0); return 0; }
        seen[idx] = 1;
        pts.emplace_back((int)r, (int)c);
    }
    string extra;
    if (tok.next(extra)) { print_points(0); return 0; }

    // No axis-parallel rectangle: equivalently, two distinct rows share at
    // most one column.  Use a heavy/light-row decomposition.
    vector<vector<int>> rows(n + 1);
    for (auto& p : pts) rows[p.first].push_back(p.second);
    for (long long r = 1; r <= n; ++r) sort(rows[r].begin(), rows[r].end());
    const int T = 200;
    vector<char> heavy(n + 1, 0);
    for (long long r = 1; r <= n; ++r)
        if ((int)rows[r].size() > T) heavy[r] = 1;

    bool bad = false;
    vector<int> hit(n + 1, 0);
    vector<int> touched;
    vector<unsigned char> mark(m + 1, 0);
    for (long long r = 1; r <= n && !bad; ++r) {
        if (!heavy[r]) continue;
        for (int c : rows[r]) mark[c] = 1;
        touched.clear();
        for (auto& p : pts) {
            if (p.first == r) continue;
            int rr = p.first, cc = p.second;
            if (mark[cc]) {
                if (hit[rr] == 0) touched.push_back(rr);
                if (++hit[rr] >= 2) { bad = true; break; }
            }
        }
        for (int rr : touched) hit[rr] = 0;
        for (int c : rows[r]) mark[c] = 0;
    }

    if (!bad) {
        long long total = 0;
        for (long long r = 1; r <= n; ++r) {
            if (heavy[r]) continue;
            long long d = (long long)rows[r].size();
            total += d * (d - 1) / 2;
        }
        vector<uint64_t> keys;
        keys.reserve((size_t)total);
        for (long long r = 1; r <= n; ++r) {
            if (heavy[r]) continue;
            auto& v = rows[r];
            for (size_t i = 0; i < v.size(); ++i)
                for (size_t j = i + 1; j < v.size(); ++j)
                    keys.push_back(((uint64_t)(uint32_t)v[i] << 32) | (uint32_t)v[j]);
        }
        sort(keys.begin(), keys.end());
        for (size_t i = 1; i < keys.size(); ++i)
            if (keys[i] == keys[i - 1]) { bad = true; break; }
    }
    if (bad) { print_points(0); return 0; }

    long long U = min({isqrtll(n * n * m) + m,
                       isqrtll(m * m * n) + n,
                       n * m});
    long double UU = (long double)U;
    long double x = (long double)k;
    long double L = 100.0L * min(1.0L, max(0.0L, x / (1.5L * UU)));
    long double P;
    if (L <= 60.0L) P = L;
    else {
        long double a = 0.9L * UU;
        P = min(100.0L, 60.0L + logl(x / a));
    }
    print_points((double)P);
    return 0;
}
