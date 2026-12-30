#include <bits/stdc++.h>
using namespace std;
using ll = long long;
using ld = long double;

static bool parseInt(const string &s, ll &v) {
    if (s.empty()) return false;
    size_t i = 0; bool neg = false;
    if (s[0] == '-') { neg = true; i = 1; if (i == s.size()) return false; }
    else if (s[0] == '+') return false;
    if (s[i] == '0' && i + 1 != s.size()) return false;
    __int128 x = 0;
    for (; i < s.size(); ++i) {
        if (s[i] < '0' || s[i] > '9') return false;
        x = x * 10 + (s[i] - '0');
        if (x > (__int128)4e18) return false;
    }
    if (neg) { if (x == 0) return false; x = -x; }
    v = (ll)x; return true;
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
    ifstream fin(argv[1]); ifstream fout(argv[2]);
    if (!fin || !fout) { zero(); return 0; }
    {
        fout.seekg(0, ios::end);
        streamoff osz = fout.tellg();
        fout.seekg(0, ios::beg);
        if (osz > (streamoff)(64LL << 20)) { zero(); return 0; }
    }
    SafeReader OUT(fout);
    auto nextTok = [&](string &s) -> bool { return OUT.next(s); };

    string tok; ll N;
    if (!(fin >> tok) || !parseInt(tok, N)) { zero(); return 0; }
    if (N < 1 || N > 200000) { zero(); return 0; }
    vector<int> S(N);
    vector<char> seen(N, 0);
    for (ll i = 0; i < N; ++i) {
        ll v;
        if (!(fin >> tok) || !parseInt(tok, v)) { zero(); return 0; }
        if (v < 0 || v >= N || seen[v]) { zero(); return 0; }
        seen[v] = 1;
        S[i] = (int)v;
    }
    ll M;
    if (!(fin >> tok) || !parseInt(tok, M)) { zero(); return 0; }
    if (M < 0 || M > 600000) { zero(); return 0; }
    vector<pair<int,int>> js(M);
    for (ll i = 0; i < M; ++i) {
        ll a, b;
        if (!(fin >> tok) || !parseInt(tok, a)) { zero(); return 0; }
        if (!(fin >> tok) || !parseInt(tok, b)) { zero(); return 0; }
        if (a < 0 || a >= N || b < 0 || b >= N) { zero(); return 0; }
        js[i] = {(int)a, (int)b};
    }

    ll R;
    if (!(nextTok(tok)) || !parseInt(tok, R)) { zero(); return 0; }
    if (R < 0 || R > M) { zero(); return 0; }

    __int128 sumDist = 0;
    for (ll k = 0; k < R; ++k) {
        ll u, v;
        if (!(nextTok(tok)) || !parseInt(tok, u)) { zero(); return 0; }
        if (!(nextTok(tok)) || !parseInt(tok, v)) { zero(); return 0; }
        if (u < 0 || u >= N || v < 0 || v >= N) { zero(); return 0; }
        swap(S[js[k].first], S[js[k].second]);
        swap(S[(int)u], S[(int)v]);
        sumDist += (u > v ? u - v : v - u);
    }
    ll V;
    if (!(nextTok(tok)) || !parseInt(tok, V)) { zero(); return 0; }
    if (nextTok(tok)) { zero(); return 0; }
    if (V < 0) { zero(); return 0; }

    for (ll i = 0; i < N; ++i) if (S[i] != (int)i) { zero(); return 0; }

    __int128 actual = (__int128)R * sumDist;
    if (actual != (__int128)V) { zero(); return 0; }

    long double B = 3.3e15L, H = 1e13L;
    long double P;
    if (actual == 0) P = 100.0L;
    else {
        long double v = (long double)actual;
        long double low = 60.0L * max((long double)0.0L, (B - v) / (B - H));
        if (low <= 60.0L) P = low;
        else P = min((long double)100.0L, 60.0L + logl(H / v));
    }
    if (P < 0) P = 0;
    if (P > 100) P = 100;
    if (!isfinite((double)P)) P = 0;
    cout.setf(ios::fixed); cout << setprecision(12) << "POINTS " << (double)P << "\n";
    return 0;
}
