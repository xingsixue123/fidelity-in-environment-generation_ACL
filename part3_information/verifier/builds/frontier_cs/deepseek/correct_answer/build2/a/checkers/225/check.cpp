#include <bits/stdc++.h>
using namespace std;

int main(int argc, char** argv) {
    if (argc < 3) { cout << "POINTS 0\n"; return 0; }
    ifstream fin(argv[1]);
    ifstream fout(argv[2]);
    if (!fin || !fout) { cout << "POINTS 0\n"; return 0; }
    fout.seekg(0, ios::end);
    if ((long long)fout.tellg() > 80000000LL) { cout << "POINTS 0\n"; return 0; }
    fout.seekg(0, ios::beg);

    int n, q;
    if (!(fin >> n >> q) || n < 1 || n > 4096 || q < 1 || q > 65536) {
        cout << "POINTS 0\n"; return 0;
    }
    vector<int> a(n);
    for (int i = 0; i < n; ++i) if (!(fin >> a[i])) { cout << "POINTS 0\n"; return 0; }
    vector<int> ql(q), qr(q);
    for (int i = 0; i < q; ++i) {
        if (!(fin >> ql[i] >> qr[i])) { cout << "POINTS 0\n"; return 0; }
    }

    long long cnt;
    if (!(fout >> cnt) || cnt < n || cnt > 2200000LL) { cout << "POINTS 0\n"; return 0; }
    long long ops = cnt - n;
    vector<int> lo((size_t)cnt + 1), hi((size_t)cnt + 1), c1((size_t)cnt + 1, 0), c2((size_t)cnt + 1, 0);
    for (int i = 1; i <= n; ++i) lo[i] = hi[i] = a[i - 1];
    for (long long j = 1; j <= ops; ++j) {
        int u, v;
        if (!(fout >> u >> v) || u < 1 || v < 1 || u >= n + j || v >= n + j) {
            cout << "POINTS 0\n"; return 0;
        }
        int id = (int)(n + j);
        if (hi[u] >= lo[v]) { cout << "POINTS 0\n"; return 0; }
        c1[id] = u; c2[id] = v;
        lo[id] = lo[u];
        hi[id] = hi[v];
    }
    vector<int> need(q);
    for (int i = 0; i < q; ++i) {
        if (!(fout >> need[i]) || need[i] < 1 || need[i] > cnt) {
            cout << "POINTS 0\n"; return 0;
        }
    }
    string extra;
    if (fout >> extra) { cout << "POINTS 0\n"; return 0; }

    int words = (n + 63) / 64;
    vector<uint64_t> have(words), target(words);
    vector<int> st;
    st.reserve(n + 16);
    for (int qi = 0; qi < q; ++qi) {
        fill(have.begin(), have.end(), 0ULL);
        st.clear();
        st.push_back(need[qi]);
        while (!st.empty()) {
            int id = st.back(); st.pop_back();
            if (id <= n) {
                int val = a[id - 1] - 1;
                have[val >> 6] |= 1ULL << (val & 63);
            } else {
                st.push_back(c1[id]);
                st.push_back(c2[id]);
            }
        }
        fill(target.begin(), target.end(), 0ULL);
        for (int pos = ql[qi] - 1; pos < qr[qi]; ++pos) {
            int val = a[pos] - 1;
            target[val >> 6] |= 1ULL << (val & 63);
        }
        if (have != target) { cout << "POINTS 0\n"; return 0; }
    }

    long double ans;
    if (cnt == 0) ans = 100.0L;
    else {
        long double p_low = 100.0L * (1.0L - (long double)cnt / 2200000.0L);
        if (p_low <= 60.0L) ans = max(0.0L, min(100.0L, p_low));
        else {
            long double r = 880000.0L / (long double)cnt;
            ans = max(0.0L, min(100.0L, 60.0L + logl(r)));
        }
    }
    ans = max(0.0L, min(100.0L, ans));
    cout.setf(ios::fixed); cout << setprecision(10) << "POINTS " << (double)ans << "\n";
    return 0;
}
