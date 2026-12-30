#include <bits/stdc++.h>
using namespace std;
using ll = long long;
using ld = long double;

static bool parseInt(const string &s, ll &v) {
    if (s.empty()) return false;
    size_t i = 0;
    bool neg = false;
    if (s[0] == '-') { neg = true; i = 1; if (i == (size_t)s.size()) return false; }
    else if (s[0] == '+') return false;
    if (s[i] == '0' && i + 1 != s.size()) return false; // leading zero
    __int128 x = 0;
    for (; i < s.size(); ++i) {
        if (s[i] < '0' || s[i] > '9') return false;
        x = x * 10 + (s[i] - '0');
        if (x > (__int128)4e18) return false;
    }
    if (neg) {
        if (x == 0) return false; // -0
        x = -x;
    }
    v = (ll)x;
    return true;
}


struct SafeReader {
    istream &in;
    explicit SafeReader(istream &i) : in(i) {}
    bool next(string &s) {
        s.clear();
        int c;
        while ((c = in.get()) != EOF && isspace((unsigned char)c)) {}
        if (c == EOF) return false;
        size_t cnt = 0;
        do {
            if (s.size() < 10000) s.push_back((char)c);
            ++cnt;
            c = in.get();
        } while (c != EOF && !isspace((unsigned char)c));
        if (cnt > 10000) s = "+";
        return true;
    }
};

static void zero() { cout << "POINTS 0\n"; }

int main(int argc, char **argv) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    if (argc < 3) { zero(); return 0; }
    ifstream fin(argv[1]);
    ifstream fout(argv[2]);
    if (!fin || !fout) { zero(); return 0; }
    {
        fout.seekg(0, ios::end);
        streamoff osz = fout.tellg();
        fout.seekg(0, ios::beg);
        if (osz > (streamoff)(64LL << 20)) { zero(); return 0; }
    }
    SafeReader OUT(fout);
    auto nextTok = [&](string &s) -> bool { return OUT.next(s); };

    ll n, m;
    string tok;
    if (!(fin >> tok) || !parseInt(tok, n)) { zero(); return 0; }
    if (!(fin >> tok) || !parseInt(tok, m)) { zero(); return 0; }
    if (n <= 0 || m <= 0 || (__int128)n * m > 100000) { zero(); return 0; }

    string kt;
    ll k;
    if (!(fout >> kt) || !parseInt(kt, k)) { zero(); return 0; }
    if (k < 0 || k > n * m) { zero(); return 0; }

    vector<vector<int>> rows(n + 1);
    set<pair<int,int>> seen;
    for (ll i = 0; i < k; ++i) {
        string a, b;
        ll r, c;
        if (!(fout >> a) || !parseInt(a, r)) { zero(); return 0; }
        if (!(fout >> b) || !parseInt(b, c)) { zero(); return 0; }
        if (r < 1 || r > n || c < 1 || c > m) { zero(); return 0; }
        if (!seen.insert({(int)r, (int)c}).second) { zero(); return 0; }
        rows[r].push_back((int)c);
    }
    if (nextTok(tok)) { zero(); return 0; } // trailing junk

    // rectangle check: two rows sharing at least two columns
    for (int r = 1; r <= n; ++r) {
        auto &v = rows[r];
        if ((int)v.size() > 1) {
            sort(v.begin(), v.end());
            for (size_t i = 0; i + 1 < v.size(); ++i)
                if (v[i] == v[i+1]) { zero(); return 0; }
        }
    }
    {
        // A rectangle exists iff two rows share at least two columns.
        // Intersect row lists if n <= m, otherwise intersect column lists.
        if (n <= m) {
            for (int r = 1; r <= n; ++r)
                sort(rows[r].begin(), rows[r].end());
            for (int r1 = 1; r1 <= n; ++r1) {
                for (int r2 = r1 + 1; r2 <= n; ++r2) {
                    auto &A = rows[r1];
                    auto &B = rows[r2];
                    size_t i = 0, j = 0;
                    int common = 0;
                    while (i < A.size() && j < B.size()) {
                        if (A[i] == B[j]) { if (++common >= 2) { zero(); return 0; } ++i; ++j; }
                        else if (A[i] < B[j]) ++i;
                        else ++j;
                    }
                }
            }
        } else {
            vector<vector<int>> colRows(m + 1);
            for (int r = 1; r <= n; ++r)
                for (int c : rows[r]) colRows[c].push_back(r);
            for (int c1 = 1; c1 <= m; ++c1) {
                for (int c2 = c1 + 1; c2 <= m; ++c2) {
                    auto &A = colRows[c1];
                    auto &B = colRows[c2];
                    size_t i = 0, j = 0;
                    int common = 0;
                    while (i < A.size() && j < B.size()) {
                        if (A[i] == B[j]) { if (++common >= 2) { zero(); return 0; } ++i; ++j; }
                        else if (A[i] < B[j]) ++i;
                        else ++j;
                    }
                }
            }
        }
    }

    ld nn = (ld)n, mm = (ld)m;
    ld t1 = nn * sqrtl(mm) + mm;
    ld t2 = mm * sqrtl(nn) + nn;
    ld t3 = (ld)n * (ld)m;
    ld U = floorl(min(min(t1, t2), t3) + 1e-12L);
    if (U <= 0) { zero(); return 0; }

    ld x = (ld)k;
    ld L = 100.0L * min((ld)1, max((ld)0, x / (1.5L * U)));
    ld P;
    if (L <= 60.0L) P = L;
    else {
        ld a = 0.9L * U;
        ld r = x / a;
        P = min((ld)100, 60.0L + logl(r));
    }
    if (P < 0) P = 0;
    if (P > 100) P = 100;
    if (!isfinite((double)P)) P = 0;
    cout.setf(ios::fixed); cout << setprecision(12) << "POINTS " << (double)P << "\n";
    return 0;
}
