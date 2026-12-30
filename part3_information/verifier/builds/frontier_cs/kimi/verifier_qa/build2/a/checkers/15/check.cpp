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
    vector<int> p(n), original(n);
    for (int &x : p) in >> x;
    original = p;
    FILE *f = fopen(argv[2], "rb");
    if (!f) return fail();
    Reader out{f};
    long long m;
    if (!out.integer(m) || m < 0 || m > 4LL * n) { fclose(f); return fail(); }
    for (long long i = 0; i < m; ++i) {
        long long x, y;
        if (!out.integer(x) || !out.integer(y) || x <= 0 || y <= 0 || x + y >= n) {
            fclose(f); return fail();
        }
        vector<int> next;
        next.reserve(n);
        next.insert(next.end(), p.end() - y, p.end());
        next.insert(next.end(), p.begin() + x, p.end() - y);
        next.insert(next.end(), p.begin(), p.begin() + x);
        p.swap(next);
    }
    if (!out.done()) { fclose(f); return fail(); }
    fclose(f);
    vector<int> target(n);
    iota(target.begin(), target.end(), 1);
    if (n == 3) {
        vector<int> reversed = original;
        reverse(reversed.begin(), reversed.end());
        target = min(original, reversed);
    }
    if (p != target) return fail();
    double low = 60 * max(0.0, (4.0 * n - m) / (2.0 * n - 1));
    double points = m == 0 ? 100 : (low <= 60 ? low : min(100.0, 60 + log((2.0 * n + 1) / m)));
    printf("POINTS %.10f\n", points);
}
