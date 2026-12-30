#include <bits/stdc++.h>
using namespace std;

static const long long MAX_BYTES = 64LL * 1024 * 1024;

static bool readAll(const string& path, string& out) {
    ifstream f(path, ios::binary);
    if (!f) return false;
    f.seekg(0, ios::end);
    long long sz = (long long)f.tellg();
    if (sz < 0 || sz > MAX_BYTES) return false;
    f.seekg(0, ios::beg);
    out.resize((size_t)sz);
    if (sz > 0) f.read(&out[0], sz);
    return (bool)f;
}

static bool isIntTok(const string& s) {
    if (s.empty()) return false;
    size_t i = 0;
    if (s[0] == '-') {
        i = 1;
        if (i == s.size()) return false;
        if (s[i] == '0') return false;
    } else if (s[0] == '0') {
        return s.size() == 1;
    }
    for (size_t j = i; j < s.size(); ++j)
        if (s[j] < '0' || s[j] > '9') return false;
    return true;
}

static bool parseInt(const string& s, long long& v) {
    if (!isIntTok(s)) return false;
    bool neg = s[0] == '-';
    size_t i = neg ? 1 : 0;
    unsigned long long x = 0;
    const unsigned long long LIM = neg ? (unsigned long long)LLONG_MAX + 1ULL : (unsigned long long)LLONG_MAX;
    for (; i < s.size(); ++i) {
        unsigned d = (unsigned)(s[i] - '0');
        if (x > (LIM - d) / 10ULL) return false;
        x = x * 10ULL + d;
    }
    if (neg) {
        if (x == (unsigned long long)LLONG_MAX + 1ULL) v = LLONG_MIN;
        else v = -(long long)x;
    } else v = (long long)x;
    return true;
}

struct U64Hash {
    size_t operator()(uint64_t x) const noexcept {
        x += 0x9e3779b97f4a7c15ULL;
        x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9ULL;
        x = (x ^ (x >> 27)) * 0x94d049bb133111ebULL;
        x = x ^ (x >> 31);
        return (size_t)x;
    }
};

static vector<string> splitWs(const string& s, size_t maxTokens) {
    vector<string> r;
    size_t i = 0, n = s.size();
    while (i < n) {
        while (i < n && (unsigned char)s[i] <= ' ') ++i;
        if (i >= n) break;
        size_t j = i;
        while (j < n && (unsigned char)s[j] > ' ') ++j;
        if (r.size() >= maxTokens) return {};
        r.emplace_back(s.substr(i, j - i));
        i = j;
    }
    return r;
}

int main(int argc, char** argv) {
    ios::sync_with_stdio(false);
    try {
        if (argc < 3) { printf("POINTS 0.0000000000\n"); return 0; }
        string inpath = argv[1], outpath = argv[2];
        string inData, outData;
        if (!readAll(inpath, inData) || !readAll(outpath, outData)) {
            printf("POINTS 0.0000000000\n"); return 0;
        }
        auto it = splitWs(inData, 64);
        if (it.size() < 2) { printf("POINTS 0.0000000000\n"); return 0; }
        long long n, m;
        if (!parseInt(it[0], n) || !parseInt(it[1], m) || n < 1 || m < 1 || n > 100000 || m > 100000 || n * m > 100000) {
            printf("POINTS 0.0000000000\n"); return 0;
        }
        auto ot = splitWs(outData, 300000);
        if (ot.empty()) { printf("POINTS 0.0000000000\n"); return 0; }
        long long k;
        if (!parseInt(ot[0], k) || k < 0 || k > n * m) {
            printf("POINTS 0.0000000000\n"); return 0;
        }
        if ((long long)ot.size() != 1 + 2 * k) {
            printf("POINTS 0.0000000000\n"); return 0;
        }
        vector<int> rr((size_t)k), cc((size_t)k);
        vector<char> seen((size_t)(n * m), 0);
        for (long long i = 0; i < k; ++i) {
            long long r, c;
            if (!parseInt(ot[1 + i * 2], r) || !parseInt(ot[2 + i * 2], c)) {
                printf("POINTS 0.0000000000\n"); return 0;
            }
            if (r < 1 || r > n || c < 1 || c > m) {
                printf("POINTS 0.0000000000\n"); return 0;
            }
            long long id = (r - 1) * m + (c - 1);
            if (seen[(size_t)id]) {
                printf("POINTS 0.0000000000\n"); return 0;
            }
            seen[(size_t)id] = 1;
            rr[(size_t)i] = (int)(r - 1);
            cc[(size_t)i] = (int)(c - 1);
        }

        // Detect an axis-parallel rectangle: two rows sharing two columns.
        // Build per-row / per-column point lists and choose the orientation with
        // fewer candidate pairs.
        vector<vector<int>> rowPts((size_t)n), colPts((size_t)m);
        for (long long i = 0; i < k; ++i) {
            rowPts[(size_t)rr[(size_t)i]].push_back(cc[(size_t)i]);
            colPts[(size_t)cc[(size_t)i]].push_back(rr[(size_t)i]);
        }
        long long sumRow = 0, sumCol = 0;
        for (auto& v : rowPts) {
            long long z = (long long)v.size();
            sumRow += z * (z - 1) / 2;
        }
        for (auto& v : colPts) {
            long long z = (long long)v.size();
            sumCol += z * (z - 1) / 2;
        }
        bool useRows = sumRow <= sumCol;
        bool valid = true;
        unordered_set<uint64_t, U64Hash> pairs;
        pairs.reserve((size_t)min<long long>(max<long long>(sumRow, sumCol), 2000000));
        auto processLine = [&](vector<int>& line) -> bool {
            int sz = (int)line.size();
            for (int a = 0; a < sz && valid; ++a) {
                for (int b = a + 1; b < sz; ++b) {
                    uint32_t x = (uint32_t)line[a];
                    uint32_t y = (uint32_t)line[b];
                    if (x > y) swap(x, y);
                    uint64_t key = ((uint64_t)x << 32) | (uint64_t)y;
                    if (!pairs.insert(key).second) return false;
                }
            }
            return true;
        };
        if (useRows) {
            for (auto& v : rowPts) if (!processLine(v)) { valid = false; break; }
        } else {
            for (auto& v : colPts) if (!processLine(v)) { valid = false; break; }
        }
        if (!valid) {
            printf("POINTS 0.0000000000\n"); return 0;
        }

        long double nn = n, mm = m;
        long double v1 = nn * sqrtl(mm) + mm;
        long double v2 = mm * sqrtl(nn) + nn;
        long double v3 = nn * mm;
        long double U = floorl(min(v1, min(v2, v3)));
        if (U <= 0) { printf("POINTS 0.0000000000\n"); return 0; }
        long double a = 0.9L * U;
        long double x = (long double)k;
        long double low = 100.0L * min((long double)1.0L, max((long double)0.0L, x / (1.5L * U)));
        long double P;
        if (low <= 60.0L) {
            P = max((long double)0.0L, low);
        } else {
            P = min((long double)100.0L, 60.0L + logl(x / a));
        }
        if (!(P >= 0.0L)) P = 0.0L;
        if (P > 100.0L) P = 100.0L;
        printf("POINTS %.10Lf\n", P);
    } catch (...) {
        printf("POINTS 0.0000000000\n");
    }
    return 0;
}
