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

    string tok; ll N, M;
    if (!(fin >> tok) || !parseInt(tok, N)) { zero(); return 0; }
    if (!(fin >> tok) || !parseInt(tok, M)) { zero(); return 0; }
    if (N < 1 || N > 10000 || M < 0 || M > 500000) { zero(); return 0; }
    vector<pair<int,int>> edges(M);
    for (ll i = 0; i < M; ++i) {
        ll u, v;
        if (!(fin >> tok) || !parseInt(tok, u)) { zero(); return 0; }
        if (!(fin >> tok) || !parseInt(tok, v)) { zero(); return 0; }
        edges[i] = {(int)u, (int)v};
    }

    static const long long defaults[10] = {4200,4200,4154,4154,3000,1830,1599,3475,3512,3512};
    ll R = -1;
    if (argc >= 4) {
        ifstream fref(argv[3]);
        string rt; ll rv;
        if (fref && (fref >> rt) && parseInt(rt, rv) && rv > 0) R = rv;
    }
    if (R < 0) {
        int ci = caseIndex(argv[1]);
        if (ci >= 1 && ci <= 10) R = defaults[ci - 1];
        else R = 1;
    }

    vector<char> sel(N + 1, 0);
    ll K = 0;
    for (ll i = 1; i <= N; ++i) {
        ll v;
        if (!(nextTok(tok)) || !parseInt(tok, v)) { zero(); return 0; }
        if (v != 0 && v != 1) { zero(); return 0; }
        sel[i] = (char)v;
        K += v;
    }
    if (nextTok(tok)) { zero(); return 0; }

    for (auto &e : edges) {
        int u = e.first, v = e.second;
        if (u >= 1 && u <= N && v >= 1 && v <= N && sel[u] && sel[v]) { zero(); return 0; }
    }

    long double low = 60.0L * (long double)K / (long double)R;
    long double P;
    if (low <= 60.0L) P = low;
    else P = min((long double)100.0L, 60.0L + logl((long double)K / (long double)R));
    if (P < 0) P = 0;
    if (P > 100) P = 100;
    if (!isfinite((double)P)) P = 0;
    cout.setf(ios::fixed); cout << setprecision(12) << "POINTS " << (double)P << "\n";
    return 0;
}
