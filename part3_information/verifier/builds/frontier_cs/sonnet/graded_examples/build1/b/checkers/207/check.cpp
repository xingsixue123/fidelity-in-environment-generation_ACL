// Checker for problem 207: Efficient Sorting (game against Jerry).
// usage: check <input> <output> <reference>
// reference file: two numbers "B H"  (baseline efficiency value, best/target efficiency value).
// Output must be: R, then R lines "u v", then a final line V which must equal R * sum|u-v|.
#include <bits/stdc++.h>
using namespace std;

static void finish(double p) {
    if (!(p >= 0)) p = 0;
    if (p > 100) p = 100;
    printf("POINTS %.6f\n", p);
    exit(0);
}
static void fail(const char* why) {
    printf("invalid: %s\n", why);
    finish(0);
}
static bool readFile(const char* path, string& s, size_t cap) {
    FILE* f = fopen(path, "rb");
    if (!f) return false;
    static char buf[1 << 16];
    size_t r;
    while ((r = fread(buf, 1, sizeof buf, f)) > 0) {
        if (s.size() + r > cap) { s.append(buf, cap - s.size()); fclose(f); return true; }
        s.append(buf, r);
    }
    fclose(f);
    return true;
}

int main(int argc, char** argv) {
    if (argc < 3) fail("usage");
    string in;
    readFile(argv[1], in, 1u << 28);
    const char* p = in.c_str();
    auto nextInt = [&](long long& v) -> bool {
        while (*p && isspace((unsigned char)*p)) p++;
        if (!*p) return false;
        bool neg = false;
        if (*p == '-') { neg = true; p++; }
        if (!isdigit((unsigned char)*p)) return false;
        long long x = 0;
        while (isdigit((unsigned char)*p)) { x = x * 10 + (*p - '0'); p++; }
        v = neg ? -x : x;
        return true;
    };
    long long N, M;
    if (!nextInt(N)) fail("bad input");
    vector<int> S(N);
    for (long long i = 0; i < N; i++) { long long v; if (!nextInt(v)) fail("bad input"); S[i] = (int)v; }
    if (!nextInt(M)) fail("bad input");
    vector<int> X(M), Y(M);
    for (long long i = 0; i < M; i++) {
        long long a, b;
        if (!nextInt(a) || !nextInt(b)) fail("bad input");
        X[i] = (int)a; Y[i] = (int)b;
    }
    double B = 0, H = 0;
    if (argc >= 4) {
        string rs;
        readFile(argv[3], rs, 1 << 16);
        istringstream is(rs);
        is >> B >> H;
    }
    // contestant output
    string out;
    if (!readFile(argv[2], out, 1u << 26)) fail("cannot open output");
    vector<long long> tok;
    {
        size_t i = 0, SZ = out.size();
        while (i < SZ) {
            while (i < SZ && isspace((unsigned char)out[i])) i++;
            if (i >= SZ) break;
            size_t j = i;
            bool neg = false;
            if (out[j] == '-' || out[j] == '+') { neg = out[j] == '-'; j++; }
            size_t d0 = j;
            long long v = 0;
            while (j < SZ && isdigit((unsigned char)out[j])) {
                if (j - d0 > 18) fail("number too long");
                v = v * 10 + (out[j] - '0');
                j++;
            }
            if (j == d0 || (j < SZ && !isspace((unsigned char)out[j]))) fail("non-integer token");
            tok.push_back(neg ? -v : v);
            i = j;
            if (tok.size() > 2 * (size_t)M + 8) fail("too many tokens");
        }
    }
    if (tok.empty()) fail("empty output");
    long long R = tok[0];
    if (R < 0 || R > M) fail("R out of range");
    if ((long long)tok.size() != 2 * R + 2) fail("token count does not match R (expected R, R swaps, V)");
    long long sum = 0;
    for (long long k = 0; k < R; k++) {
        swap(S[X[k]], S[Y[k]]);
        long long u = tok[1 + 2 * k], v = tok[2 + 2 * k];
        if (u < 0 || u >= N || v < 0 || v >= N) fail("index out of range");
        swap(S[u], S[v]);
        sum += llabs(u - v);
    }
    for (long long i = 0; i < N; i++)
        if (S[i] != i) fail("array not sorted after R rounds");
    long long V = R * sum;
    long long claimed = tok.back();
    if (claimed != V) fail("claimed V does not match R * sum|u-v|");
    double P;
    if (V == 0) P = 100.0;
    else {
        double pl = (B - H > 0) ? 60.0 * max(0.0, ((double)B - (double)V) / ((double)B - (double)H)) : 0.0;
        if (pl <= 60.0) P = pl;
        else P = min(100.0, 60.0 + log(H / (double)V));
    }
    printf("valid R=%lld V=%lld B=%.0f H=%.0f\n", R, V, B, H);
    finish(P);
}
