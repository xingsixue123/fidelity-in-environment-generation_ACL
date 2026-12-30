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

static int caseIndex(const char *path) {
    string s(path);
    size_t slash = s.find_last_of("/\\");
    string base = (slash == string::npos ? s : s.substr(slash + 1));
    int v = 0; bool any = false;
    for (char c : base) {
        if (c >= '0' && c <= '9') { v = v * 10 + (c - '0'); any = true; }
        else break;
    }
    return any ? v : -1;
}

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
    if (n < 1 || n > 10000000) { zero(); return 0; }

    static const long long defaults[10] = {2048,2048,2048,2048,2404,2048,2048,2048,2048,2294};
    ll R = -1;
    if (argc >= 4) {
        ifstream fref(argv[3]);
        string rt; ll rv;
        if (fref && (fref >> rt) && parseInt(rt, rv) && rv > 0) R = rv;
    }
    if (R < 0) {
        int ci = caseIndex(argv[1]);
        if (ci >= 1 && ci <= 10) R = defaults[ci - 1];
        else R = 2048;
    }

    ll m;
    if (!(nextTok(tok)) || !parseInt(tok, m)) { zero(); return 0; }
    if (m < 0 || m > n) { zero(); return 0; }

    int bits = 0;
    while (bits < 63 && (1LL << bits) <= n) ++bits;
    long long universe = 1LL << bits; // all xor results are < universe

    if (m >= 2 && (__int128)m * (m - 1) / 2 > universe) { zero(); return 0; }

    vector<char> used(n + 1, 0);
    vector<ll> val(m);
    for (ll i = 0; i < m; ++i) {
        ll v;
        if (!(nextTok(tok)) || !parseInt(tok, v)) { zero(); return 0; }
        if (v < 1 || v > n) { zero(); return 0; }
        if (used[v]) { zero(); return 0; }
        used[v] = 1;
        val[i] = v;
    }
    if (nextTok(tok)) { zero(); return 0; }

    if (m >= 2) {
        vector<unsigned long long> bs((universe + 63) / 64, 0);
        for (ll i = 0; i < m; ++i) {
            for (ll j = i + 1; j < m; ++j) {
                unsigned long long x = (unsigned long long)(val[i] ^ val[j]);
                unsigned long long &w = bs[x >> 6];
                unsigned long long bit = 1ULL << (x & 63);
                if (w & bit) { zero(); return 0; }
                w |= bit;
            }
        }
    }

    long double low = 60.0L * (long double)m / (long double)R;
    long double P;
    if (low <= 60.0L) P = low;
    else P = min((long double)100.0L, 60.0L + logl((long double)m / (long double)R));
    if (P < 0) P = 0;
    if (P > 100) P = 100;
    if (!isfinite((double)P)) P = 0;
    cout.setf(ios::fixed); cout << setprecision(12) << "POINTS " << (double)P << "\n";
    return 0;
}
