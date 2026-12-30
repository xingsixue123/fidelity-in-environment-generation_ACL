#include "common.hpp"

static const int FB[10] = {2048,2048,2048,2048,2404,2048,2048,2048,2048,2294};

int main(int argc, char** argv) {
    if (argc < 3) { print_points(0); return 0; }
    long long n = 0;
    {
        ifstream in(argv[1]);
        if (!(in >> n)) { print_points(0); return 0; }
    }
    if (n < 1 || n > 10000000LL) { print_points(0); return 0; }

    long long R = 0;
    if (!read_reference_int(argc >= 4 ? argv[3] : "", R)) {
        int c = case_number_from_path(argv[1]);
        if (c >= 1 && c <= 10) R = FB[c - 1];
    }
    if (R <= 0) { print_points(0); return 0; }

    string data;
    if (!read_whole_file(argv[2], data)) { print_points(0); return 0; }
    Tokenizer tok(data);
    string t;
    if (!tok.next(t)) { print_points(0); return 0; }
    long long m;
    if (!parse_int_plain(t, m) || m < 0) { print_points(0); return 0; }

    // All pairwise XORs of an m-element set are distinct non-zero values
    // in a universe of size 2^b, where 2^b > n.  Hence C(m,2) <= 2^b-1.
    int b = 0;
    while ((1LL << b) <= n) ++b;
    __int128 pairs = (__int128)m * (m - 1) / 2;
    __int128 universe = ((__int128)1 << b) - 1;
    if (m > n || pairs > universe) { print_points(0); return 0; }

    vector<unsigned char> seen(n + 1, 0);
    vector<int> v((size_t)m);
    for (long long i = 0; i < m; ++i) {
        if (!tok.next(t)) { print_points(0); return 0; }
        long long x;
        if (!parse_int_plain(t, x) || x < 1 || x > n) { print_points(0); return 0; }
        if (seen[(size_t)x]) { print_points(0); return 0; }
        seen[(size_t)x] = 1;
        v[(size_t)i] = (int)x;
    }
    string extra;
    if (tok.next(extra)) { print_points(0); return 0; }

    vector<unsigned char> xorSeen((size_t)1 << b, 0);
    for (long long i = 0; i < m; ++i) {
        for (long long j = i + 1; j < m; ++j) {
            int z = v[(size_t)i] ^ v[(size_t)j];
            if (xorSeen[(size_t)z]) { print_points(0); return 0; }
            xorSeen[(size_t)z] = 1;
        }
    }

    long double X = (long double)m;
    long double RR = (long double)R;
    long double low = 60.0L * X / RR;
    long double P;
    if (low <= 60.0L) P = low;
    else P = min(100.0L, 60.0L + logl(X / RR));
    print_points((double)P);
    return 0;
}
