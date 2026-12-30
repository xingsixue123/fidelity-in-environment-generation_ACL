#include <bits/stdc++.h>
using namespace std;
struct Reader {
    FILE *f; Reader(const char *p) { f = fopen(p, "rb"); }
    bool token(string &s) {
        s.clear(); if (!f) return false; int c;
        do c = fgetc(f); while (c != EOF && isspace(c));
        if (c == EOF) return false;
        do { if (s.size() >= 1048576) return true; s += char(c); c = fgetc(f); } while (c != EOF && !isspace(c));
        return true;
    }
};
bool realnum(Reader &in, double &v) {
    string s; if (!in.token(s)) return false;
    size_t i = 0; if (i < s.size() && (s[i] == '+' || s[i] == '-')) ++i;
    bool digit = false, dot = false;
    while (i < s.size() && (isdigit((unsigned char)s[i]) || s[i] == '.')) {
        if (s[i] == '.') { if (dot) return false; dot = true; } else digit = true;
        ++i;
    }
    if (!digit) return false;
    if (i < s.size() && (s[i] == 'e' || s[i] == 'E')) {
        ++i; if (i < s.size() && (s[i] == '+' || s[i] == '-')) ++i;
        size_t start = i; while (i < s.size() && isdigit((unsigned char)s[i])) ++i;
        if (i == start) return false;
    }
    if (i != s.size()) return false;
    char *end; v = strtod(s.c_str(), &end);
    return *end == 0 && isfinite(v);
}
int main(int argc, char **argv) {
    if (argc < 4) { puts("POINTS 0"); return 0; }
    Reader in(argv[1]), out(argv[2]), ref(argv[3]);
    double nd, B, R; if (!realnum(in, nd) || !realnum(ref, B) || !realnum(ref, R)) { puts("POINTS 0"); return 0; }
    int n = (int)nd;
    vector<array<double,3>> p(n);
    double radius = 1.0;
    for (int i = 0; i < n; ++i) {
        for (int d = 0; d < 3; ++d) if (!realnum(out, p[i][d])) { puts("POINTS 0"); return 0; }
        for (int d = 0; d < 3; ++d) {
            double x = p[i][d];
            if (!isfinite(x) || x < -1e-12 || x > 1 + 1e-12) { puts("POINTS 0"); return 0; }
            radius = min(radius, min(x, 1 - x));
        }
    }
    string extra; if (out.token(extra)) { puts("POINTS 0"); return 0; }
    for (int i = 0; i < n; ++i) for (int j = 0; j < i; ++j) {
        double dx=p[i][0]-p[j][0], dy=p[i][1]-p[j][1], dz=p[i][2]-p[j][2];
        radius = min(radius, 0.5 * sqrt(dx*dx + dy*dy + dz*dz));
    }
    double points;
    if (R <= B + 1e-15) points = radius + 1e-18 >= R ? 60 : 0;
    else {
        double low = 60 * max(0.0, (radius - B) / (R - B));
        points = low <= 60 ? low : min(100.0, 60 + log(radius / R));
    }
    printf("POINTS %.10f\n", points);
}
