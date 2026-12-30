// Checker for problem 205: sequence transformation with bracket operations.
// usage: check <input> <output> <ref>      (ref unused: the reference is 1.9*n)
#include <bits/stdc++.h>
#include "sim.h"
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
    ll n;
    string s1, s2;
    {
        string in;
        if (!readAll(argv[1], in, 64u << 20)) finish(0, "cannot read input");
        istringstream is(in);
        if (!(is >> n >> s1 >> s2) || n < 1) finish(0, "bad input");
        if ((ll)s1.size() != 2 * n || (ll)s2.size() != 2 * n) finish(0, "bad input lengths");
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
            if ((ll)tok.size() > 6 * n + 10) finish(0, "too many tokens");
        }
    }
    if (tok.empty()) finish(0, "empty output");
    ll Q;
    if (!parseInt(tok[0], Q) || Q < 0) finish(0, "bad Q");
    if (Q > 3 * n) finish(0, "Q exceeds 3n");
    if ((ll)tok.size() != 2 * Q + 1) finish(0, "token count does not match Q");
    BracketSeq seq;
    seq.build(s1);
    int c5 = 0, c6 = 0;
    for (ll k = 0; k < Q; k++) {
        ll op, x;
        if (!parseInt(tok[1 + 2 * k], op) || !parseInt(tok[2 + 2 * k], x)) finish(0, "bad integer in operation");
        if (op < 1 || op > 6) finish(0, "bad operation id");
        if (op == 5 && ++c5 > 2) finish(0, "operation 5 used more than twice");
        if (op == 6 && ++c6 > 2) finish(0, "operation 6 used more than twice");
        if (!seq.apply((int)op, x)) {
            char msg[120];
            snprintf(msg, sizeof msg, "operation %lld (op %lld at %lld) is not applicable", k + 1, op, x);
            finish(0, msg);
        }
    }
    if (seq.str() != s2) finish(0, "final sequence differs from s2");
    double P;
    if (Q == 0) P = 100;
    else {
        double nn = (double)n, q = (double)Q;
        double Pl = 60.0 * max(0.0, (3 * nn - q) / (1.1 * nn));
        if (Pl <= 60.0) P = Pl;
        else P = min(100.0, 60.0 + log(1.9 * nn / q));
    }
    char msg[200];
    snprintf(msg, sizeof msg, "valid: Q=%lld n=%lld", Q, n);
    finish(P, msg);
}
