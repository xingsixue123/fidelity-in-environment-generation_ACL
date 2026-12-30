#include "common.hpp"

int main(int argc, char** argv) {
    if (argc < 3) { print_points(0); return 0; }
    long long N = 0, M = 0;
    vector<int> S;
    vector<pair<int,int>> jerry;
    {
        ifstream in(argv[1]);
        if (!(in >> N)) { print_points(0); return 0; }
        if (N < 1) { print_points(0); return 0; }
        S.resize((size_t)N);
        for (long long i = 0; i < N; ++i) if (!(in >> S[(size_t)i])) { print_points(0); return 0; }
        if (!(in >> M) || M < 0) { print_points(0); return 0; }
        jerry.resize((size_t)M);
        for (long long i = 0; i < M; ++i)
            if (!(in >> jerry[(size_t)i].first >> jerry[(size_t)i].second)) { print_points(0); return 0; }
    }

    string data;
    if (!read_whole_file(argv[2], data)) { print_points(0); return 0; }
    Tokenizer tok(data);
    string t;
    if (!tok.next(t)) { print_points(0); return 0; }
    long long R;
    if (!parse_int_plain(t, R) || R < 0 || R > M) { print_points(0); return 0; }

    __int128 sumdist = 0;
    for (long long k = 0; k < R; ++k) {
        long long u, v;
        string a, b;
        if (!tok.next(a) || !tok.next(b)) { print_points(0); return 0; }
        if (!parse_int_plain(a, u) || !parse_int_plain(b, v)) { print_points(0); return 0; }
        if (u < 0 || u >= N || v < 0 || v >= N) { print_points(0); return 0; }

        int x = jerry[(size_t)k].first, y = jerry[(size_t)k].second;
        if (x < 0 || x >= N || y < 0 || y >= N) { print_points(0); return 0; }
        swap(S[(size_t)x], S[(size_t)y]);
        swap(S[(size_t)u], S[(size_t)v]);
        sumdist += llabs(u - v);
    }
    string vt;
    if (!tok.next(vt)) { print_points(0); return 0; }
    long long V;
    if (!parse_int_plain(vt, V) || V < 0) { print_points(0); return 0; }
    string extra;
    if (tok.next(extra)) { print_points(0); return 0; }

    for (long long i = 0; i < N; ++i)
        if (S[(size_t)i] != (int)i) { print_points(0); return 0; }

    __int128 want = (__int128)R * sumdist;
    if (want != (__int128)V) { print_points(0); return 0; }

    long double B = 3.3e15L;
    long double H = 1e13L;
    long double Vd = (long double)V;
    long double P;
    if (V == 0) P = 100.0L;
    else {
        long double low = 60.0L * max(0.0L, (B - Vd) / (B - H));
        if (low <= 60.0L) P = low;
        else P = min(100.0L, 60.0L + logl(H / Vd));
    }
    print_points((double)P);
    return 0;
}
