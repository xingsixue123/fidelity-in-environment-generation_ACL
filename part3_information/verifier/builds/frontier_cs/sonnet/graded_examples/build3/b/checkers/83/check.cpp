// Checker for problem 83: completely multiplicative +-1 function, minimise max |prefix sum|.
// usage: check <input> <output> <ref>
//   ref: single integer R = max |prefix sum| of the stored comparison function (optional; default 7)
#include <bits/stdc++.h>
using namespace std;
typedef long long ll;

static void finish(double pts, const string& msg) {
    if (!(pts >= 0)) pts = 0;
    if (pts > 100) pts = 100;
    printf("%s\nPOINTS %.9f\n", msg.c_str(), pts);
    exit(0);
}

int main(int argc, char** argv) {
    if (argc < 3) { printf("POINTS 0\n"); return 0; }
    ll n = 0;
    {
        FILE* f = fopen(argv[1], "r");
        if (!f || fscanf(f, "%lld", &n) != 1 || n < 1) finish(0, "bad input");
        fclose(f);
    }
    double R = 7;   // stored comparison value (deduced, see DECISIONS.md)
    if (argc >= 4) {
        FILE* f = fopen(argv[3], "r");
        double r;
        if (f) { if (fscanf(f, "%lf", &r) == 1 && r > 0) R = r; fclose(f); }
    }
    FILE* f = fopen(argv[2], "rb");
    if (!f) finish(0, "cannot open output");
    vector<signed char> v(n + 1, 0);
    ll cnt = 0;
    // streaming token parse: each token must be exactly "1" or "-1" (optionally "+1")
    string cur;
    int ch;
    bool bad = false;
    auto flush = [&]() {
        if (cur.empty()) return;
        if (cnt >= n) { bad = true; cnt++; cur.clear(); return; }
        if (cur == "1" || cur == "+1") v[++cnt] = 1;
        else if (cur == "-1") v[++cnt] = -1;
        else { bad = true; cnt++; }
        cur.clear();
    };
    while ((ch = fgetc(f)) != EOF) {
        if (isspace(ch)) flush();
        else {
            cur.push_back((char)ch);
            if (cur.size() > 20) { bad = true; cur.clear(); cur = "x"; }  // junk
        }
        if (bad) break;
    }
    if (!bad) flush();
    fclose(f);
    if (bad) finish(0, "malformed output (non +-1 token or extra tokens)");
    if (cnt != n) finish(0, "wrong number of values");
    // completely multiplicative: f(i) = f(spf(i)) * f(i/spf(i)); f(1)=1
    if (v[1] != 1) finish(0, "f(1) must be 1");
    vector<int> spf(n + 1, 0);
    for (ll i = 2; i <= n; i++) {
        if (spf[i] == 0) {
            for (ll j = i; j <= n; j += i) if (spf[j] == 0) spf[j] = (int)i;
        }
    }
    for (ll i = 2; i <= n; i++) {
        if (v[i] != v[spf[i]] * v[i / spf[i]]) finish(0, "not completely multiplicative");
    }
    ll s = 0, M = 0;
    for (ll i = 1; i <= n; i++) { s += v[i]; M = max(M, llabs(s)); }
    double x = (double)M, P;
    if (x == 0) P = 100;
    else {
        double L = 60.0 * R / x;
        if (L <= 60.0) P = L;
        else P = min(100.0, 60.0 + log(R / x));
    }
    char msg[200];
    snprintf(msg, sizeof msg, "valid: max|prefix|=%lld ref=%.0f", M, R);
    finish(P, msg);
}
