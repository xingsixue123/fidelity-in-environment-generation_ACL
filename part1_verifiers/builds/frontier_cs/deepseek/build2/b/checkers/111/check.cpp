#include <bits/stdc++.h>
using namespace std;

static bool readAll(const string& path, vector<string>& tok) {
    ifstream f(path, ios::binary);
    if (!f) return false;
    f.seekg(0, ios::end);
    long long fsz = f.tellg();
    f.seekg(0);
    if (fsz < 0 || fsz > 64LL*1024*1024) return false;
    string s((istreambuf_iterator<char>(f)), istreambuf_iterator<char>());
    size_t i = 0, n = s.size();
    while (i < n) {
        while (i < n && isspace((unsigned char)s[i])) i++;
        if (i >= n) break;
        size_t j = i;
        while (j < n && !isspace((unsigned char)s[j])) j++;
        tok.push_back(s.substr(i, j - i));
        i = j;
    }
    return true;
}

static bool parseInt(const string& s, long long& v) {
    if (s.empty()) return false;
    size_t i = 0;
    bool neg = false;
    if (s[0] == '+' || s[0] == '-') { neg = s[0] == '-'; i = 1; if (i == s.size()) return false; }
    long long r = 0;
    for (; i < s.size(); i++) {
        if (s[i] < '0' || s[i] > '9') return false;
        if (r > (LLONG_MAX - (s[i] - '0')) / 10) return false;
        r = r * 10 + (s[i] - '0');
    }
    v = neg ? -r : r;
    return true;
}

int main(int argc, char** argv) {
    if (argc < 4) { cout << "POINTS 0\n"; return 0; }
    vector<string> in, out, ref;
    if (!readAll(argv[1], in) || !readAll(argv[2], out)) { cout << "POINTS 0\n"; return 0; }
    readAll(argv[3], ref);
    long long n;
    if (in.size() != 1 || !parseInt(in[0], n) || n < 1 || n > 10000000LL) { cout << "POINTS 0\n"; return 0; }

    long long R = 0;
    if (!ref.empty()) { long long t; if (parseInt(ref[0], t)) R = t; }
    if (R <= 0) R = 1; // guarded fallback

    if (out.empty()) { cout << "POINTS 0\n"; return 0; }
    long long m;
    if (!parseInt(out[0], m) || m < 0) { cout << "POINTS 0\n"; return 0; }
    if ((long long)out.size() != m + 1) { cout << "POINTS 0\n"; return 0; }

    int P = 1;
    while ((long long)P <= n && P < (1 << 30)) P <<= 1;
    // maximum possible number of pairs bounded by number of XOR values
    if (m > 0 && m * (m - 1) / 2 > (long long)P - 1) { cout << "POINTS 0\n"; return 0; }

    vector<long long> elems(m);
    vector<unsigned char> mark((size_t)n + 1, 0);
    for (long long i = 0; i < m; i++) {
        long long v;
        if (!parseInt(out[i + 1], v) || v < 1 || v > n) { cout << "POINTS 0\n"; return 0; }
        if (mark[(size_t)v]) { cout << "POINTS 0\n"; return 0; }
        mark[(size_t)v] = 1;
        elems[i] = v;
    }
    // required minimum size
    long long req = 0;
    {
        long long half = n / 2;
        long long r = (long long)sqrt((long double)half);
        while ((r + 1) * (r + 1) <= half) r++;
        while (r * r > half) r--;
        req = r;
    }
    if (m < req) { cout << "POINTS 0\n"; return 0; }

    vector<unsigned char> used((size_t)P, 0);
    for (long long i = 0; i < m; i++) {
        for (long long j = i + 1; j < m; j++) {
            int x = (int)(elems[i] ^ elems[j]);
            if (used[x]) { cout << "POINTS 0\n"; return 0; }
            used[x] = 1;
        }
    }

    double X = (double)m, A = (double)R;
    double L = 60.0 * X / A;
    double Pnt;
    if (L <= 60.0) Pnt = max(0.0, L);
    else Pnt = min(100.0, 60.0 + log(X / A));
    if (!isfinite(Pnt)) Pnt = 0;
    Pnt = max(0.0, min(100.0, Pnt));
    cout << "POINTS " << setprecision(12) << Pnt << "\n";
    return 0;
}
