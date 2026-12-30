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

static string lowerstr(string s) {
    for (char &c : s) c = (char)tolower((unsigned char)c);
    return s;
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

    string tok; ll N;
    if (!(fin >> tok) || !parseInt(tok, N)) { zero(); return 0; }
    if (N < 2 || N > 200) { zero(); return 0; }
    vector<ll> A(N), Bv(N);
    __int128 sumA = 0, sumB = 0;
    for (ll i = 0; i < N; ++i) {
        if (!(fin >> tok) || !parseInt(tok, A[i])) { zero(); return 0; }
        sumA += A[i];
    }
    for (ll i = 0; i < N; ++i) {
        if (!(fin >> tok) || !parseInt(tok, Bv[i])) { zero(); return 0; }
        sumB += Bv[i];
    }

    // reference: test index defaults. -1 means impossible (answer No).
    static const long long defaults[20] = {
        649, 913, 1074, 1255, 1228, 1105, 805, 1024, 1104, 982,
        -1, -1, -1, -1, -1,
        147, 503, 18, 43, 2944
    };
    ll mstd = LLONG_MIN;
    if (argc >= 4) {
        ifstream fref(argv[3]);
        string rt; ll rv;
        if (fref && (fref >> rt) && parseInt(rt, rv)) mstd = rv;
    }
    if (mstd == LLONG_MIN) {
        int ci = caseIndex(argv[1]);
        if (ci >= 1 && ci <= 20) mstd = defaults[ci - 1];
        else mstd = (sumA == sumB ? 0 : -1);
    }

    string ans;
    if (!(nextTok(ans))) { zero(); return 0; }
    string la = lowerstr(ans);
    if (la == "no") {
        if (nextTok(tok)) { zero(); return 0; } // trailing content
        if (mstd < 0 || (sumA != sumB)) {
            cout.setf(ios::fixed); cout << setprecision(12) << "POINTS " << 100.0 << "\n";
        } else {
            zero();
        }
        return 0;
    }
    if (la != "yes") { zero(); return 0; }

    if (mstd < 0) { zero(); return 0; } // Yes on an impossible instance

    ll M;
    if (!(nextTok(tok)) || !parseInt(tok, M)) { zero(); return 0; }
    if (M < 0) { zero(); return 0; }
    if (mstd == 0) {
        if (M != 0) { zero(); return 0; }
    } else if (M > 2 * mstd) {
        // Score is zero regardless of validity; behave safely on huge outputs.
        zero(); return 0;
    }

    __int128 sumDist = 0;
    vector<ll> cur = A;
    for (ll k = 0; k < M; ++k) {
        ll i, j;
        if (!(nextTok(tok)) || !parseInt(tok, i)) { zero(); return 0; }
        if (!(nextTok(tok)) || !parseInt(tok, j)) { zero(); return 0; }
        if (i < 1 || j < 1 || i > N || j > N || i >= j) { zero(); return 0; }
        ll ai = cur[i - 1];
        ll aj = cur[j - 1];
        cur[j - 1] = ai + 1;
        cur[i - 1] = aj - 1;
        sumDist += (j - i);
    }
    ll V;
    if (!(nextTok(tok)) || !parseInt(tok, V)) { zero(); return 0; }
    if (nextTok(tok)) { zero(); return 0; }
    if (V < 0) { zero(); return 0; }

    for (ll i = 0; i < N; ++i) if (cur[i] != Bv[i]) { zero(); return 0; }

    __int128 actual = (__int128)M * sumDist;
    if (actual != (__int128)V) { zero(); return 0; }

    long double P;
    if (actual == 0) P = 100.0L;
    else if (mstd == 0) P = 0.0L;
    else {
        long double m = (long double)M;
        long double ms = (long double)mstd;
        long double low = 60.0L * max((long double)0.0L, (2.0L * ms - m) / ms);
        if (low <= 60.0L) P = low;
        else P = min((long double)100.0L, 60.0L + logl(ms / m));
    }
    if (P < 0) P = 0;
    if (P > 100) P = 100;
    if (!isfinite((double)P)) P = 0;
    cout.setf(ios::fixed); cout << setprecision(12) << "POINTS " << (double)P << "\n";
    return 0;
}
