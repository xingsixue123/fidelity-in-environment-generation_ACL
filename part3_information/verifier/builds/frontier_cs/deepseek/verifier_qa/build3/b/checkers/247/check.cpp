#include "common.hpp"

static const long long FB[20] = {
    649, 913, 1074, 1255, 1228, 1105, 805, 1024, 1104, 982,
    -1, -1, -1, -1, -1,
    147, 503, 18, 43, 2944
};

static string lowered(string s) {
    for (char& c : s) c = (char)tolower((unsigned char)c);
    return s;
}

int main(int argc, char** argv) {
    if (argc < 3) { print_points(0); return 0; }
    long long N = 0;
    vector<long long> A, B;
    {
        ifstream in(argv[1]);
        if (!(in >> N)) { print_points(0); return 0; }
        if (N < 2) { print_points(0); return 0; }
        A.resize((size_t)N);
        B.resize((size_t)N);
        for (long long i = 0; i < N; ++i) if (!(in >> A[(size_t)i])) { print_points(0); return 0; }
        for (long long i = 0; i < N; ++i) if (!(in >> B[(size_t)i])) { print_points(0); return 0; }
    }

    bool solvable;
    if (N == 2) {
        solvable = (A == B);
        if (!solvable) {
            vector<long long> T(2);
            T[0] = A[1] - 1;
            T[1] = A[0] + 1;
            solvable = (T == B);
        }
    } else {
        __int128 sa = 0, sb = 0;
        for (long long v : A) sa += v;
        for (long long v : B) sb += v;
        solvable = (sa == sb);
    }

    long long mstd = -1;
    if (!read_reference_int(argc >= 4 ? argv[3] : "", mstd)) {
        int c = case_number_from_path(argv[1]);
        if (c >= 1 && c <= 20) mstd = FB[c - 1];
    }

    string data;
    if (!read_whole_file(argv[2], data)) { print_points(0); return 0; }
    Tokenizer tok(data);
    string first;
    if (!tok.next(first)) { print_points(0); return 0; }
    string f = lowered(first);

    if (f == "no") {
        string extra;
        if (tok.next(extra)) { print_points(0); return 0; }
        print_points(solvable ? 0.0 : 100.0);
        return 0;
    }
    if (f != "yes") { print_points(0); return 0; }
    if (!solvable) { print_points(0); return 0; }

    string mt;
    if (!tok.next(mt)) { print_points(0); return 0; }
    long long M;
    if (!parse_int_plain(mt, M) || M < 0) { print_points(0); return 0; }

    vector<long long> cur = A;
    for (long long k = 0; k < M; ++k) {
        string a, b;
        if (!tok.next(a) || !tok.next(b)) { print_points(0); return 0; }
        long long i, j;
        if (!parse_int_plain(a, i) || !parse_int_plain(b, j)) { print_points(0); return 0; }
        if (i < 1 || j > N || i >= j) { print_points(0); return 0; }
        long long ai = cur[(size_t)(i - 1)];
        long long aj = cur[(size_t)(j - 1)];
        cur[(size_t)(i - 1)] = aj - 1;
        cur[(size_t)(j - 1)] = ai + 1;
    }
    string extra;
    if (tok.next(extra)) { print_points(0); return 0; }
    if (cur != B) { print_points(0); return 0; }

    if (mstd < 0) { print_points(0); return 0; }
    long double P;
    if (mstd == 0) {
        P = (M == 0) ? 100.0L : 0.0L;
    } else if (M == 0) {
        P = 100.0L;
    } else {
        long double low = 60.0L * max(0.0L, (2.0L * (long double)mstd - (long double)M) / (long double)mstd);
        if (low <= 60.0L) P = low;
        else P = min(100.0L, 60.0L + logl((long double)mstd / (long double)M));
    }
    print_points((double)P);
    return 0;
}
