// Checker for problem 229: LIS after ten range additions.
// usage: check <input> <output> <ref>
#include <bits/stdc++.h>
using namespace std;
typedef long long ll;

static void finish(double pts, const string& msg) {
    if (!(pts >= 0)) pts = 0;
    if (pts > 100) pts = 100;
    printf("%s\nPOINTS %.9f\n", msg.c_str(), pts);
    exit(0);
}
static bool readAll(const char* path, string& s, size_t limit) {
    FILE* f = fopen(path, "rb");
    if (!f) return false;
    char buf[1 << 16];
    size_t k;
    while ((k = fread(buf, 1, sizeof buf, f)) > 0) {
        s.append(buf, k);
        if (s.size() > limit) { fclose(f); return false; }
    }
    fclose(f);
    return true;
}
static bool parseInt(const string& t, ll& v) {
    if (t.empty() || t.size() > 18) return false;
    size_t i = 0; bool neg = false;
    if (t[0] == '-' || t[0] == '+') { neg = t[0] == '-'; i = 1; }
    if (i >= t.size()) return false;
    ll r = 0;
    for (; i < t.size(); i++) {
        if (t[i] < '0' || t[i] > '9') return false;
        r = r * 10 + (t[i] - '0');
    }
    v = neg ? -r : r;
    return true;
}

int main(int argc, char** argv) {
    if (argc < 3) { printf("POINTS 0\n"); return 0; }
    ll n, x;
    vector<ll> t;
    {
        string in;
        if (!readAll(argv[1], in, 64u << 20)) finish(0, "cannot read input");
        istringstream is(in);
        if (!(is >> n >> x) || n < 1) finish(0, "bad input");
        t.resize(n);
        for (auto& v : t) if (!(is >> v)) finish(0, "bad input");
    }
    string out;
    if (!readAll(argv[2], out, 1 << 20)) finish(0, "output unreadable or too large");
    vector<string> tok;
    {
        size_t i = 0, L = out.size();
        while (i < L) {
            while (i < L && isspace((unsigned char)out[i])) i++;
            if (i >= L) break;
            size_t j = i;
            while (j < L && !isspace((unsigned char)out[j])) j++;
            tok.push_back(out.substr(i, j - i));
            i = j;
            if (tok.size() > 100) finish(0, "too many tokens");
        }
    }
    if (tok.size() != 31) finish(0, "expected 1 + 10*3 integers");
    ll claimed;
    if (!parseInt(tok[0], claimed)) finish(0, "bad claimed length");
    vector<ll> diff(n + 2, 0);
    for (int k = 0; k < 10; k++) {
        ll l, r, d;
        if (!parseInt(tok[1 + 3 * k], l) || !parseInt(tok[2 + 3 * k], r) || !parseInt(tok[3 + 3 * k], d))
            finish(0, "bad integer in operation");
        if (l < 1 || r < l || r > n) finish(0, "bad interval");
        if (d < -x || d > x) finish(0, "bad delta");
        diff[l] += d;
        diff[r + 1] -= d;
    }
    ll cur = 0;
    vector<ll> tails;
    tails.reserve(n);
    for (ll i = 1; i <= n; i++) {
        cur += diff[i];
        ll v = t[i - 1] + cur;
        auto it = lower_bound(tails.begin(), tails.end(), v);   // strictly increasing
        if (it == tails.end()) tails.push_back(v);
        else *it = v;
    }
    ll len = tails.size();
    if (claimed != len) {
        char msg[200];
        snprintf(msg, sizeof msg, "claimed LIS %lld != actual %lld", claimed, len);
        finish(0, msg);
    }
    double X = (double)len, P;
    double Plow = 100.0 * X / (double)n;
    if (Plow <= 60.0) P = Plow;
    else P = min(100.0, 60.0 + log(X / (0.6 * (double)n)));
    char msg[200];
    snprintf(msg, sizeof msg, "valid: LIS=%lld n=%lld", len, n);
    finish(P, msg);
}
