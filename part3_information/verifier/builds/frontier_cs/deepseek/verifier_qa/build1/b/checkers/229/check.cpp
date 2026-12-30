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

    string tok; ll n, x;
    if (!(fin >> tok) || !parseInt(tok, n)) { zero(); return 0; }
    if (!(fin >> tok) || !parseInt(tok, x)) { zero(); return 0; }
    if (n < 1 || n > 200000 || x < 0 || x > 1000000000LL) { zero(); return 0; }
    vector<long long> t(n);
    for (ll i = 0; i < n; ++i) {
        if (!(fin >> tok) || !parseInt(tok, t[i])) { zero(); return 0; }
    }

    ll claim;
    if (!(nextTok(tok)) || !parseInt(tok, claim)) { zero(); return 0; }
    if (claim < 0 || claim > n) { zero(); return 0; }
    for (int k = 0; k < 10; ++k) {
        ll l, r, d;
        if (!(nextTok(tok)) || !parseInt(tok, l)) { zero(); return 0; }
        if (!(nextTok(tok)) || !parseInt(tok, r)) { zero(); return 0; }
        if (!(nextTok(tok)) || !parseInt(tok, d)) { zero(); return 0; }
        if (l < 1 || r < l || r > n) { zero(); return 0; }
        if (d < -x || d > x) { zero(); return 0; }
        for (ll i = l - 1; i <= r - 1; ++i) t[i] += d;
    }
    if (nextTok(tok)) { zero(); return 0; }

    // Strict LIS
    vector<long long> tails;
    tails.reserve(n);
    for (ll i = 0; i < n; ++i) {
        auto it = lower_bound(tails.begin(), tails.end(), t[i]);
        if (it == tails.end()) tails.push_back(t[i]);
        else *it = t[i];
    }
    ll lis = (ll)tails.size();
    if (claim != lis) { zero(); return 0; }

    long double low = 100.0L * (long double)lis / (long double)n;
    long double P;
    if (low <= 60.0L) P = max((long double)0.0L, low);
    else {
        long double a = 0.6L * (long double)n;
        P = min((long double)100.0L, 60.0L + logl((long double)lis / a));
    }
    if (P < 0) P = 0;
    if (P > 100) P = 100;
    if (!isfinite((double)P)) P = 0;
    cout.setf(ios::fixed); cout << setprecision(12) << "POINTS " << (double)P << "\n";
    return 0;
}
