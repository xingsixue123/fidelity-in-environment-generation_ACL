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

static bool parseReal(const string &s, double &out) {
    if (s.empty()) return false;
    size_t i = 0, n = s.size();
    if (s[i] == '+' || s[i] == '-') ++i;
    int digits = 0, dots = 0;
    while (i < n) {
        char c = s[i];
        if (c >= '0' && c <= '9') { ++digits; ++i; }
        else if (c == '.') { if (++dots > 1) return false; ++i; }
        else break;
    }
    if (digits == 0) return false;
    if (i < n && (s[i] == 'e' || s[i] == 'E')) {
        ++i;
        if (i < n && (s[i] == '+' || s[i] == '-')) ++i;
        int ed = 0;
        while (i < n) {
            if (s[i] < '0' || s[i] > '9') return false;
            ++ed; ++i;
        }
        if (ed == 0) return false;
    }
    if (i != n) return false;
    char *endp = nullptr;
    double v = strtod(s.c_str(), &endp);
    if (endp != s.c_str() + s.size()) return false;
    if (!isfinite(v)) return false;
    out = v;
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
    if (n < 2 || n > 1000000) { zero(); return 0; }

    vector<array<double,3>> c(n);
    for (ll i = 0; i < n; ++i) {
        double x, y, z;
        if (!(nextTok(tok)) || !parseReal(tok, x)) { zero(); return 0; }
        if (!(nextTok(tok)) || !parseReal(tok, y)) { zero(); return 0; }
        if (!(nextTok(tok)) || !parseReal(tok, z)) { zero(); return 0; }
        const double T = 1e-12;
        if (x < -T || x > 1.0 + T || y < -T || y > 1.0 + T || z < -T || z > 1.0 + T) { zero(); return 0; }
        c[i] = {x, y, z};
    }
    if (nextTok(tok)) { zero(); return 0; }

    double minD2 = numeric_limits<double>::infinity();
    for (ll i = 0; i < n; ++i) {
        for (ll j = i + 1; j < n; ++j) {
            double dx = c[i][0] - c[j][0];
            double dy = c[i][1] - c[j][1];
            double dz = c[i][2] - c[j][2];
            double d2 = dx*dx + dy*dy + dz*dz;
            if (d2 < minD2) minD2 = d2;
        }
    }
    double rho = 0.5 * sqrt(minD2);
    for (ll i = 0; i < n; ++i) {
        double face = min({c[i][0], 1.0 - c[i][0], c[i][1], 1.0 - c[i][1], c[i][2], 1.0 - c[i][2]});
        if (face < rho) rho = face;
    }

    // Integer ceil(cuberoot(n))
    ll cc = 0;
    {
        ll lo = 0, hi = 200;
        while (lo < hi) {
            ll mid = (lo + hi) / 2;
            if ((__int128)mid * mid * mid >= n) hi = mid;
            else lo = mid + 1;
        }
        cc = lo;
    }
    long double B = 1.0L / (2.0L * (long double)cc);
    B = roundl(B * 1e12L) / 1e12L;
    long double R = 1.0L / cbrtl(4.0L * sqrtl(2.0L) * (long double)n);
    R = roundl(R * 1e12L) / 1e12L;

    long double x = (long double)rho;
    long double P;
    if (R <= B + 1e-15L) {
        P = (x + 1e-18L >= R) ? 60.0L : 0.0L;
    } else {
        long double low = 60.0L * max((long double)0.0L, (x - B) / (R - B));
        if (low <= 60.0L) P = low;
        else P = min((long double)100.0L, 60.0L + logl(x / R));
    }
    if (P < 0) P = 0;
    if (P > 100) P = 100;
    if (!isfinite((double)P)) P = 0;
    cout.setf(ios::fixed); cout << setprecision(12) << "POINTS " << (double)P << "\n";
    return 0;
}
