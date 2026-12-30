#include "common.hpp"

static long long icbrt_ceil(long long n) {
    long long r = (long long)cbrtl((long double)n);
    while (r > 0 && (__int128)(r - 1) * (r - 1) * (r - 1) >= n) --r;
    while ((__int128)r * r * r < n) ++r;
    return r;
}

static double round12(double x) {
    return round(x * 1e12) / 1e12;
}

int main(int argc, char** argv) {
    if (argc < 3) { print_points(0); return 0; }
    long long n = 0;
    {
        ifstream in(argv[1]);
        if (!(in >> n)) { print_points(0); return 0; }
    }
    if (n < 1) { print_points(0); return 0; }

    string data;
    if (!read_whole_file(argv[2], data)) { print_points(0); return 0; }
    Tokenizer tok(data);
    vector<double> x(n), y(n), z(n);
    string a, b, c;
    for (long long i = 0; i < n; ++i) {
        if (!tok.next(a) || !tok.next(b) || !tok.next(c)) { print_points(0); return 0; }
        double xx, yy, zz;
        if (!parse_real_decimal(a, xx) || !parse_real_decimal(b, yy) ||
            !parse_real_decimal(c, zz)) { print_points(0); return 0; }
        if (xx < -1e-12 || xx > 1.0 + 1e-12 ||
            yy < -1e-12 || yy > 1.0 + 1e-12 ||
            zz < -1e-12 || zz > 1.0 + 1e-12) { print_points(0); return 0; }
        x[i] = xx; y[i] = yy; z[i] = zz;
    }
    string extra;
    if (tok.next(extra)) { print_points(0); return 0; }

    double rho = 0.5;  // face distance can never exceed 0.5
    for (long long i = 0; i < n; ++i) {
        rho = min(rho, x[i]); rho = min(rho, 1.0 - x[i]);
        rho = min(rho, y[i]); rho = min(rho, 1.0 - y[i]);
        rho = min(rho, z[i]); rho = min(rho, 1.0 - z[i]);
    }
    for (long long i = 0; i < n; ++i) {
        for (long long j = i + 1; j < n; ++j) {
            double dx = x[i] - x[j], dy = y[i] - y[j], dz = z[i] - z[j];
            double d2 = dx * dx + dy * dy + dz * dz;
            if (d2 * 0.25 < rho * rho) rho = 0.5 * sqrt(d2);
        }
    }

    long long kc = icbrt_ceil(n);
    double B = round12(1.0 / (2.0 * (double)kc));
    double R = round12(pow(4.0 * sqrt(2.0) * (double)n, -1.0 / 3.0));

    double P;
    if (R <= B + 1e-15) {
        P = (rho + 1e-18 >= R) ? 60.0 : 0.0;
    } else {
        double low = 60.0 * max(0.0, (rho - B) / (R - B));
        if (low <= 60.0) P = low;
        else P = min(100.0, 60.0 + log(rho / R));
    }
    print_points(P);
    return 0;
}
