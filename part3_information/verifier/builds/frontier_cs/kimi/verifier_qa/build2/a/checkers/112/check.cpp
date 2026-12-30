#include <bits/stdc++.h>
using namespace std;

int main(int argc, char **argv) {
    auto fail = [] { puts("POINTS 0"); return 0; };
    if (argc < 4) return fail();
    ifstream in(argv[1]);
    int n;
    if (!(in >> n)) return fail();
    ifstream ref(argv[4-1]);
    double reference;
    if (!(ref >> reference) || !isfinite(reference) || reference <= 0) {
        fprintf(stderr, "Grader failure: missing or invalid stored sphere reference\n");
        puts("POINTS 0");
        return 2;
    }
    FILE *f = fopen(argv[2], "rb");
    if (!f) return fail();
    auto real = [&](double &x) {
        string s;
        int c;
        do { c = fgetc(f); if (c == EOF) return false; } while (isspace(c));
        do {
            if (s.size() >= 1000) return false;
            s += char(c);
            c = fgetc(f);
        } while (c != EOF && !isspace(c));
        char *e;
        errno = 0;
        x = strtod(s.c_str(), &e);
        return e != s.c_str() && *e == 0 && isfinite(x);
    };
    double claimed;
    if (!real(claimed) || claimed < 0) { fclose(f); return fail(); }
    vector<array<double,3>> p(n);
    for (auto &point : p) {
        for (double &x : point) if (!real(x)) { fclose(f); return fail(); }
        double norm = point[0]*point[0] + point[1]*point[1] + point[2]*point[2];
        if (!isfinite(norm) || norm - 1 > 1e-9 * max(1.0, fabs(norm))) { fclose(f); return fail(); }
    }
    int c;
    do c = fgetc(f); while (c != EOF && isspace(c));
    fclose(f);
    if (c != EOF) return fail();
    double actual = numeric_limits<double>::infinity();
    for (int i = 0; i < n; ++i) for (int j = 0; j < i; ++j) {
        double dx = p[i][0]-p[j][0], dy = p[i][1]-p[j][1], dz = p[i][2]-p[j][2];
        actual = min(actual, sqrt(dx*dx + dy*dy + dz*dz));
    }
    double tolerance = 1e-6 * max(1.0, fabs(actual));
    if (!isfinite(actual) || fabs(claimed - actual) > tolerance) return fail();
    double low = 60 * claimed / reference;
    double points = low <= 60 ? max(0.0, low) : min(100.0, 60 + log(claimed / reference));
    printf("POINTS %.10f\n", points);
}
