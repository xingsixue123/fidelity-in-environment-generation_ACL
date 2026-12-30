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

    string tok; ll n;
    if (!(fin >> tok) || !parseInt(tok, n)) { zero(); return 0; }
    if (n < 1 || n > 1000000) { zero(); return 0; }

    vector<signed char> f(n + 1);
    for (ll i = 1; i <= n; ++i) {
        ll v;
        if (!(nextTok(tok)) || !parseInt(tok, v)) { zero(); return 0; }
        if (v != 1 && v != -1) { zero(); return 0; }
        f[i] = (signed char)v;
    }
    if (nextTok(tok)) { zero(); return 0; }
    if (f[1] != 1) { zero(); return 0; }

    vector<bool> isPrime(n + 1, true);
    if (n >= 0) isPrime[0] = false;
    if (n >= 1) isPrime[1] = false;
    for (ll i = 2; i * i <= n; ++i)
        if (isPrime[i])
            for (ll j = i * i; j <= n; j += i) isPrime[j] = false;

    for (ll p = 2; p <= n; ++p) {
        if (!isPrime[p]) continue;
        int fp = f[p];
        for (ll m = 1; m * p <= n; ++m) {
            if ((int)f[m * p] != (int)f[m] * fp) { zero(); return 0; }
        }
    }

    long long s = 0, M = 0;
    for (ll i = 1; i <= n; ++i) {
        s += f[i];
        if (llabs(s) > M) M = llabs(s);
    }

    long double R = 7.0L;
    // reference file overrides / provides the stored value
    if (argc >= 4) {
        ifstream fref(argv[3]);
        string rt;
        ll rv;
        if (fref && (fref >> rt) && parseInt(rt, rv) && rv > 0) R = (long double)rv;
    }

    long double x = (long double)M;
    long double P;
    if (x <= 0) P = 100.0L;
    else {
        long double low = 60.0L * R / x;
        if (low <= 60.0L) P = low;
        else P = min((long double)100.0L, 60.0L + logl(R / x));
    }
    if (P < 0) P = 0;
    if (P > 100) P = 100;
    if (!isfinite((double)P)) P = 0;
    cout.setf(ios::fixed); cout << setprecision(12) << "POINTS " << (double)P << "\n";
    return 0;
}
