#include "common.hpp"

static const int FB[10] = {4200,4200,4154,4154,3000,1830,1599,3475,3512,3512};

int main(int argc, char** argv) {
    if (argc < 3) { print_points(0); return 0; }
    long long N = 0, M = 0;
    vector<pair<int,int>> edges;
    {
        ifstream in(argv[1]);
        if (!(in >> N >> M)) { print_points(0); return 0; }
        if (N < 1 || M < 0) { print_points(0); return 0; }
        edges.reserve((size_t)M);
        for (long long i = 0; i < M; ++i) {
            int u, v;
            if (!(in >> u >> v)) { print_points(0); return 0; }
            edges.emplace_back(u, v);
        }
    }

    long long R = 0;
    if (!read_reference_int(argc >= 4 ? argv[3] : "", R)) {
        int c = case_number_from_path(argv[1]);
        if (c >= 1 && c <= 10) R = FB[c - 1];
    }
    if (R <= 0) { print_points(0); return 0; }

    string data;
    if (!read_whole_file(argv[2], data)) { print_points(0); return 0; }
    Tokenizer tok(data);
    vector<unsigned char> sel((size_t)N, 0);
    string t;
    long long K = 0;
    for (long long i = 0; i < N; ++i) {
        if (!tok.next(t)) { print_points(0); return 0; }
        long long v;
        if (!parse_int_plain(t, v) || (v != 0 && v != 1)) { print_points(0); return 0; }
        sel[(size_t)i] = (unsigned char)v;
        K += v;
    }
    string extra;
    if (tok.next(extra)) { print_points(0); return 0; }

    for (auto& e : edges) {
        int u = e.first, v = e.second;
        if (u < 1 || u > N || v < 1 || v > N) continue;
        if (sel[(size_t)(u - 1)] && sel[(size_t)(v - 1)]) { print_points(0); return 0; }
    }

    long double low = 60.0L * (long double)K / (long double)R;
    long double P;
    if (low <= 60.0L) P = max(0.0L, low);
    else P = min(100.0L, 60.0L + logl((long double)K / (long double)R));
    print_points((double)P);
    return 0;
}
