#include "common.hpp"

int main(int argc, char** argv) {
    if (argc < 3) { print_points(0); return 0; }
    long long nll = 0;
    {
        ifstream in(argv[1]);
        if (!(in >> nll)) { print_points(0); return 0; }
    }
    if (nll < 1 || nll > 5000000) { print_points(0); return 0; }
    int n = (int)nll;

    string data;
    if (!read_whole_file(argv[2], data)) { print_points(0); return 0; }
    Tokenizer tok(data);
    vector<signed char> f(n + 1);
    string t;
    for (int i = 1; i <= n; ++i) {
        if (!tok.next(t)) { print_points(0); return 0; }
        long long v;
        if (!parse_int_plain(t, v) || (v != 1 && v != -1)) { print_points(0); return 0; }
        f[i] = (signed char)v;
    }
    string extra;
    if (tok.next(extra)) { print_points(0); return 0; }
    if (f[1] != 1) { print_points(0); return 0; }

    vector<int> spf(n + 1, 0);
    for (int i = 2; i <= n; ++i) {
        if (spf[i] != 0) continue;
        spf[i] = i;
        if ((long long)i * i <= n) {
            for (long long j = (long long)i * i; j <= n; j += i)
                if (spf[(int)j] == 0) spf[(int)j] = i;
        }
    }
    for (int i = 2; i <= n; ++i) {
        int p = spf[i];
        int k = i / p;
        int want = (int)f[p] * (int)f[k];
        if ((int)f[i] != want) { print_points(0); return 0; }
    }

    long long pref = 0, M = 0;
    for (int i = 1; i <= n; ++i) {
        pref += (int)f[i];
        M = max(M, llabs(pref));
    }
    long double R = 7.0L;
    long double x = (long double)M;
    long double low = 60.0L * R / x;
    long double P;
    if (low <= 60.0L) P = low;
    else P = min(100.0L, 60.0L + logl(R / x));
    print_points((double)P);
    return 0;
}
