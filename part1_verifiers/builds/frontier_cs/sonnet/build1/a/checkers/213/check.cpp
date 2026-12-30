// Checker for 213 "Sequence Shift": sort a permutation using cyclic shifts (by 1) of windows of one fixed length x.
// usage: check <input> <output> <reference>   (reference unused)
#include <bits/stdc++.h>
using namespace std;

static void finish(double pts, const string& msg) {
    if (!(pts >= 0)) pts = 0;
    if (pts > 100) pts = 100;
    printf("%s\nPOINTS %.6f\n", msg.c_str(), pts);
    exit(0);
}
static bool readAll(const char* path, string& s, size_t cap) {
    FILE* f = fopen(path, "rb");
    if (!f) return false;
    char buf[1 << 16];
    size_t k;
    while ((k = fread(buf, 1, sizeof buf, f)) > 0) {
        if (s.size() + k > cap) { s.append(buf, min(k, cap + 1 - s.size())); fclose(f); return true; }
        s.append(buf, k);
    }
    fclose(f);
    return true;
}
static bool parseInts(const string& s, vector<long long>& v, bool& tooMany, size_t maxTok) {
    size_t i = 0, n = s.size();
    tooMany = false;
    while (i < n) {
        while (i < n && isspace((unsigned char)s[i])) i++;
        if (i >= n) break;
        size_t j = i;
        bool neg = false;
        if (s[j] == '-') { neg = true; j++; }
        else if (s[j] == '+') j++;
        size_t d0 = j;
        long long val = 0;
        while (j < n && s[j] >= '0' && s[j] <= '9') {
            if (val < (long long)4e17) val = val * 10 + (s[j] - '0');
            j++;
        }
        if (j == d0 || (j < n && !isspace((unsigned char)s[j]))) return false;
        v.push_back(neg ? -val : val);
        if (v.size() > maxTok) { tooMany = true; return true; }
        i = j;
    }
    return true;
}

int main(int argc, char** argv) {
    if (argc < 3) { printf("POINTS 0\n"); return 0; }
    string in, out;
    readAll(argv[1], in, 1 << 24);
    vector<long long> iv; bool tm;
    parseInts(in, iv, tm, 10000000);
    if (iv.empty()) finish(0, "bad input");
    int n = (int)iv[0];
    if ((int)iv.size() < 1 + n) finish(0, "bad input");
    vector<int> a(n);
    for (int i = 0; i < n; i++) a[i] = (int)iv[1 + i];

    if (!readAll(argv[2], out, 64u << 20) || out.size() > (64u << 20)) finish(0, "unreadable or too large output");
    vector<long long> ov;
    if (!parseInts(out, ov, tm, 1 + 1 + 3 * (size_t)(230LL * n) + 8)) finish(0, "non-integer token in output");
    if (tm) finish(0, "output too long");
    if (ov.size() < 2) finish(0, "output too short");
    long long x = ov[0], m = ov[1];
    if (m < 0 || m > 230LL * n) finish(0, "operation count out of range (limit 230n)");
    if ((long long)ov.size() != 2 + 3 * m) finish(0, "token count does not match the operation count");
    if (m > 0 && (x < 1 || x > n)) finish(0, "invalid window length x");
    for (long long i = 0; i < m; i++) {
        long long l = ov[2 + 3 * i], r = ov[3 + 3 * i], d = ov[4 + 3 * i];
        if (l < 1 || r > n || l > r || r - l + 1 != x) finish(0, "invalid interval in operation #" + to_string(i + 1));
        if (d != 0 && d != 1) finish(0, "invalid direction in operation #" + to_string(i + 1));
        if (d == 0) rotate(a.begin() + (l - 1), a.begin() + l, a.begin() + r);          // leftmost goes to the right end
        else rotate(a.begin() + (l - 1), a.begin() + (r - 1), a.begin() + r);           // rightmost goes to the left end
    }
    for (int i = 0; i < n; i++)
        if (a[i] != i + 1) finish(0, "sequence is not sorted at the end");
    double T = (double)m, P;
    if (m == 0) P = 100;
    else {
        double PL = 60.0 * max(0.0, (230.0 * n - T) / (207.0 * n));
        if (PL <= 60.0) P = PL;
        else P = min(100.0, 60.0 + log(23.0 * n / T));
    }
    char msg[100];
    snprintf(msg, sizeof msg, "ops=%lld n=%d", m, n);
    finish(P, msg);
}
