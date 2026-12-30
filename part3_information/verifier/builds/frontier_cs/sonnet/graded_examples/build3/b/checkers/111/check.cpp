// Checker for problem 111: Distinct Pairwise XOR Set.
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

// size of the reference set (explicit construction, see DECISIONS.md):
//  j-bit field GF(2^j): S_j = { (x<<j | x^3) } is a Sidon set for XOR of size 2^j inside [0,4^j).
//  * if 4^j <= n: all 2^j elements (xor-translated by 1 so that 0 is not used) fit in [1,n].
//  * else the elements with x in [0, n>>j) fit (they are < (n>>j)<<j <= n), translated by 1 in the low bits.
static ll referenceSize(ll n) {
    ll best = 1;
    for (int j = 1; j <= 13; j++) {
        ll full = 1LL << j;
        ll cnt;
        if ((1LL << (2 * j)) <= n) cnt = full;
        else cnt = min(full, n >> j);
        best = max(best, cnt);
    }
    return best;
}

int main(int argc, char** argv) {
    if (argc < 3) { printf("POINTS 0\n"); return 0; }
    ll n = 0;
    {
        string in;
        if (!readAll(argv[1], in, 1 << 20)) finish(0, "cannot read input");
        istringstream is(in);
        if (!(is >> n) || n < 1) finish(0, "bad input");
    }
    string out;
    if (!readAll(argv[2], out, 64u << 20)) finish(0, "output unreadable or too large");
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
            if (tok.size() > 200000) finish(0, "too many tokens");
        }
    }
    if (tok.empty()) finish(0, "empty output");
    ll m;
    if (!parseInt(tok[0], m)) finish(0, "bad m");
    if (m < 0) finish(0, "negative m");
    if ((ll)tok.size() != m + 1) finish(0, "token count does not match m");
    // upper bound on a valid set size: m(m-1)/2 distinct xor values in [1, 2^24)
    if (m > 6000) finish(0, "m too large to be valid");
    vector<ll> a(m);
    for (ll i = 0; i < m; i++) {
        if (!parseInt(tok[i + 1], a[i])) finish(0, "bad integer");
        if (a[i] < 1 || a[i] > n) finish(0, "element out of range");
    }
    ll need = 0;
    while (2 * (need + 1) * (need + 1) <= n) need++;   // floor(sqrt(n/2))
    {
        vector<ll> b = a;
        sort(b.begin(), b.end());
        for (size_t i = 1; i < b.size(); i++)
            if (b[i] == b[i - 1]) finish(0, "duplicate element");
    }
    int bits = 1;
    while ((1LL << bits) <= n) bits++;
    vector<bool> seen((size_t)1 << bits, false);
    for (ll i = 0; i < m; i++)
        for (ll j = 0; j < i; j++) {
            ll v = a[i] ^ a[j];
            if (seen[v]) finish(0, "repeated pairwise xor");
            seen[v] = true;
        }
    if (m < need) finish(0, "set smaller than floor(sqrt(n/2))");
    ll R = referenceSize(n);
    // the constructive bound floor(sqrt(n/2)) is also a (valid) lower value of the reference
    if (R < need) R = need;
    if (R < 1) R = 1;
    double X = (double)m, P;
    double L = 60.0 * X / (double)R;
    if (L <= 60.0) P = L;
    else P = min(100.0, 60.0 + log(X / (double)R));
    char msg[200];
    snprintf(msg, sizeof msg, "valid: m=%lld ref=%lld", m, R);
    finish(P, msg);
}
