#include <bits/stdc++.h>
using namespace std;

struct Tokens {
    FILE *file;
    long long bytes = 0;
    bool bad = false;
    explicit Tokens(const char *path) : file(fopen(path, "rb")) { if (!file) bad = true; }
    ~Tokens() { if (file) fclose(file); }
    bool next(string &out) {
        out.clear();
        if (bad) return false;
        int c;
        do {
            c = fgetc(file);
            if (++bytes > 100000000) { bad = true; return false; }
        } while (c != EOF && isspace((unsigned char)c));
        if (c == EOF) return false;
        do {
            if (out.size() >= 128) { bad = true; return false; }
            out.push_back((char)c);
            c = fgetc(file);
            if (++bytes > 100000000) { bad = true; return false; }
        } while (c != EOF && !isspace((unsigned char)c));
        return true;
    }
    bool integer(long long &value) {
        string s;
        if (!next(s)) return false;
        char *end = nullptr;
        errno = 0;
        value = strtoll(s.c_str(), &end, 10);
        return errno != ERANGE && end && *end == 0 && end != s.c_str();
    }
    bool finished() {
        string s;
        return !next(s) && !bad;
    }
};

static double maximize_score(long long x, long long reference) {
    if (reference <= 0) return 0;
    double low = 60.0 * x / reference;
    if (low <= 60) return max(0.0, low);
    return min(100.0, 60.0 + log((double)x / reference));
}

int main(int argc, char **argv) {
    double points = 0;
    try {
        if (argc != 4) throw 0;
        ifstream input(argv[1]);
        long long n;
        if (!(input >> n) || n < 1 || n > 10000000) throw 0;
        ifstream reference_file(argv[3]);
        long long reference;
        if (!(reference_file >> reference)) throw 0;
        Tokens output(argv[2]);
        long long m;
        if (!output.integer(m) || m < 0 || m > n) throw 0;
        vector<int> values;
        values.reserve(m);
        unordered_set<int> distinct;
        distinct.reserve(m * 2 + 1);
        for (long long i = 0; i < m; ++i) {
            long long value;
            if (!output.integer(value) || value < 1 || value > n) throw 0;
            values.push_back((int)value);
            if (!distinct.insert((int)value).second) throw 0;
        }
        if (!output.finished()) throw 0;
        long long required = (long long)sqrt((long double)n / 2);
        while ((required + 1) * (required + 1) <= n / 2) ++required;
        while (required * required > n / 2) --required;
        if (m < required) throw 0;
        unordered_set<int> xors;
        xors.reserve((size_t)m * (m - 1) + 1);
        for (int i = 0; i < m; ++i)
            for (int j = 0; j < i; ++j)
                if (!xors.insert(values[i] ^ values[j]).second) throw 0;
        points = maximize_score(m, reference);
    } catch (...) { points = 0; }
    printf("POINTS %.6f\n", points);
    return 0;
}
