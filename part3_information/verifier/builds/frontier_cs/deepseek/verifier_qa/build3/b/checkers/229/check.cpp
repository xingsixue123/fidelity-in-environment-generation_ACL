#include "common.hpp"

int main(int argc, char** argv) {
    if (argc < 3) { print_points(0); return 0; }
    long long n = 0, x = 0;
    vector<long long> t;
    {
        ifstream in(argv[1]);
        if (!(in >> n >> x)) { print_points(0); return 0; }
        if (n < 1) { print_points(0); return 0; }
        t.resize((size_t)n);
        for (long long i = 0; i < n; ++i) if (!(in >> t[(size_t)i])) { print_points(0); return 0; }
    }

    string data;
    if (!read_whole_file(argv[2], data)) { print_points(0); return 0; }
    Tokenizer tok(data);
    string tokstr;
    if (!tok.next(tokstr)) { print_points(0); return 0; }
    long long claimed;
    if (!parse_int_plain(tokstr, claimed) || claimed < 0) { print_points(0); return 0; }

    for (int k = 0; k < 10; ++k) {
        string a, b, c;
        if (!tok.next(a) || !tok.next(b) || !tok.next(c)) { print_points(0); return 0; }
        long long l, r, d;
        if (!parse_int_plain(a, l) || !parse_int_plain(b, r) || !parse_int_plain(c, d)) {
            print_points(0); return 0;
        }
        if (l < 1 || l > r || r > n) { print_points(0); return 0; }
        if (d < -x || d > x) { print_points(0); return 0; }
        for (long long i = l - 1; i < r; ++i) t[(size_t)i] += d;
    }
    string extra;
    if (tok.next(extra)) { print_points(0); return 0; }

    vector<long long> tails;
    tails.reserve((size_t)n);
    for (long long v : t) {
        auto it = lower_bound(tails.begin(), tails.end(), v);
        if (it == tails.end()) tails.push_back(v);
        else *it = v;
    }
    long long lis = (long long)tails.size();
    if (claimed != lis) { print_points(0); return 0; }

    long double len = (long double)lis;
    long double nd = (long double)n;
    long double low = 100.0L * len / nd;
    long double P;
    if (low <= 60.0L) P = max(0.0L, low);
    else P = min(100.0L, 60.0L + logl(len / (0.6L * nd)));
    print_points((double)P);
    return 0;
}
