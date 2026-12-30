#include <bits/stdc++.h>
using namespace std;

struct Reader {
    FILE *f;
    bool integer(long long &x) {
        string s;
        int c;
        do { c = fgetc(f); if (c == EOF) return false; } while (isspace(c));
        do {
            if (s.size() >= 19) return false;
            s += char(c);
            c = fgetc(f);
        } while (c != EOF && !isspace(c));
        char *e;
        errno = 0;
        x = strtoll(s.c_str(), &e, 10);
        return !errno && *e == 0;
    }
    bool done() {
        int c;
        do c = fgetc(f); while (c != EOF && isspace(c));
        return c == EOF;
    }
};

int main(int argc, char **argv) {
    auto fail = [] { puts("POINTS 0"); return 0; };
    if (argc < 3) return fail();
    ifstream in(argv[1]);
    int n;
    if (!(in >> n)) return fail();
    vector<int> a(n);
    for (int &x : a) in >> x;
    FILE *f = fopen(argv[2], "rb");
    if (!f) return fail();
    Reader out{f};
    long long x, m;
        if (!out.integer(x) || !out.integer(m) || x < 1 || x > n || m < 0 || m > 230LL * n) {
        fclose(f); return fail();
    }
    for (long long i = 0; i < m; ++i) {
        long long l, r, d;
        if (!out.integer(l) || !out.integer(r) || !out.integer(d) || l < 1 || r > n ||
            r - l + 1 != x || (d != 0 && d != 1)) { fclose(f); return fail(); }
        if (x > 1) {
            if (d == 0) rotate(a.begin() + l - 1, a.begin() + l, a.begin() + r);
            else rotate(a.begin() + l - 1, a.begin() + r - 1, a.begin() + r);
        }
    }
    if (!out.done()) { fclose(f); return fail(); }
    fclose(f);
    for (int i = 0; i < n; ++i) if (a[i] != i + 1) return fail();
    double low = 60 * max(0.0, (230.0 * n - m) / (207.0 * n));
    double points = m == 0 ? 100 : (low <= 60 ? low : min(100.0, 60 + log(23.0 * n / m)));
    printf("POINTS %.10f\n", points);
}
