// Checker for problem 48: n congruent spheres in the unit cube, maximise the common radius.
// usage: check <input> <output> <reference>
// reference file: "B R" = baseline radius and comparison radius stored with the test.
// If the reference is missing, B = 1/(2*ceil(n^(1/3))) (simple cubic lattice) and R = (1/(4*sqrt(2)*n))^(1/3)
// (density of the face-centred cubic packing) are used.
#include <bits/stdc++.h>
using namespace std;

static void finish(double p) {
    if (!(p >= 0)) p = 0;
    if (p > 100) p = 100;
    printf("POINTS %.9f\n", p);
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
    readFile(argv[1], in, 1 << 20);
    long long n;
    {
        istringstream is(in);
        if (!(is >> n) || n < 1) { printf("bad input\n"); finish(0); }
    }
    double B = -1, R = -1;
    if (argc >= 4) {
        string rs;
        readFile(argv[3], rs, 1 << 16);
        istringstream is(rs);
        if (!(is >> B >> R)) { B = -1; R = -1; }
    }
    if (!(B > 0) || !(R > 0)) {
        long long k = 1;
        while (k * k * k < n) k++;
        B = 1.0 / (2.0 * k);
        R = cbrt(1.0 / (4.0 * sqrt(2.0) * (double)n));
    }
    string out;
    if (!readFile(argv[2], out, 1u << 27)) fail("cannot open output");
    vector<double> v;
    v.reserve(3 * n + 2);
    {
        size_t i = 0, SZ = out.size();
        while (i < SZ) {
            while (i < SZ && isspace((unsigned char)out[i])) i++;
            if (i >= SZ) break;
            size_t j = i;
            while (j < SZ && !isspace((unsigned char)out[j])) j++;
            if (j - i > 80) fail("token too long");
            for (size_t k = i; k < j; k++) {
                char ch = out[k];
                if (!(isdigit((unsigned char)ch) || ch == '+' || ch == '-' || ch == '.' || ch == 'e' || ch == 'E'))
                    fail("non-numeric token");
            }
            string t = out.substr(i, j - i);
            char* endp = nullptr;
            double d = strtod(t.c_str(), &endp);
            if (endp != t.c_str() + t.size()) fail("malformed number");
            if (!std::isfinite(d)) fail("non-finite number");
            v.push_back(d);
            i = j;
            if ((long long)v.size() > 3 * n) fail("too many numbers");
        }
    }
    if ((long long)v.size() != 3 * n) fail("expected exactly 3n numbers");
    for (double d : v)
        if (d < -1e-12 || d > 1.0 + 1e-12) fail("coordinate outside [0,1]");
    // wall distance
    double wall = 1e18;
    for (long long i = 0; i < n; i++)
        for (int c = 0; c < 3; c++) {
            double x = v[3 * i + c];
            wall = min(wall, min(x, 1.0 - x));
        }
    // minimum pairwise distance: sweep over points sorted by x
    vector<int> ord(n);
    iota(ord.begin(), ord.end(), 0);
    sort(ord.begin(), ord.end(), [&](int a, int b) { return v[3 * a] < v[3 * b]; });
    double best2 = 1e18;
    for (long long ii = 0; ii < n; ii++) {
        int a = ord[ii];
        for (long long jj = ii + 1; jj < n; jj++) {
            int b = ord[jj];
            double dx = v[3 * b] - v[3 * a];
            if (dx * dx >= best2) break;
            double dy = v[3 * b + 1] - v[3 * a + 1], dz = v[3 * b + 2] - v[3 * a + 2];
            double d2 = dx * dx + dy * dy + dz * dz;
            if (d2 < best2) best2 = d2;
        }
    }
    double rho = wall;
    if (n >= 2) rho = min(sqrt(best2) / 2.0, wall);
    double P;
    if (R <= B + 1e-15) {
        P = (rho + 1e-18 >= R) ? 60.0 : 0.0;
    } else {
        double Lx = 60.0 * max(0.0, (rho - B) / (R - B));
        if (Lx <= 60.0) P = Lx;
        else P = min(100.0, 60.0 + log(rho / R));
    }
    printf("valid rho=%.12f B=%.9f R=%.9f\n", rho, B, R);
    finish(P);
}
