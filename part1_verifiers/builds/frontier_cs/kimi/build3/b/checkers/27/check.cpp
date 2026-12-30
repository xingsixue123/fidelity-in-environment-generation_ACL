#include <bits/stdc++.h>
using namespace std;

struct Scanner {
    string data;
    size_t pos = 0;
    bool bad = false;
    explicit Scanner(const string &s) : data(s) {}
    bool token(string &out) {
        while (pos < data.size() && isspace((unsigned char)data[pos])) ++pos;
        if (pos == data.size()) return false;
        size_t start = pos;
        while (pos < data.size() && !isspace((unsigned char)data[pos])) ++pos;
        if (pos - start > 1000) { bad = true; return false; }
        out.assign(data, start, pos - start);
        return true;
    }
    bool integer(long long &value) {
        string s;
        if (!token(s)) return false;
        char *end = nullptr;
        errno = 0;
        value = strtoll(s.c_str(), &end, 10);
        return !errno && end == s.c_str() + s.size() && !s.empty();
    }
    bool empty() {
        string s;
        return !token(s) && !bad;
    }
};

static double score(long long x, double U) {
    double a = .9 * U;
    double low = 100.0 * min(1.0, max(0.0, x / (1.5 * U)));
    if (low <= 60.0) return low;
    return min(100.0, 60.0 + log(x / a));
}

int main(int argc, char **argv) {
    try {
        if (argc != 4) { cout << "POINTS 0\n"; return 0; }
        ifstream in(argv[1]);
        long long n, m;
        if (!(in >> n >> m) || n <= 0 || m <= 0 || n * m > 100000) throw 1;
        ifstream file(argv[2], ios::binary | ios::ate);
        if (!file || file.tellg() < 0 || file.tellg() > 20000000) throw 1;
        string data((size_t)file.tellg(), '\0');
        file.seekg(0); file.read(data.data(), data.size());
        Scanner sc(data);
        long long k;
        if (!sc.integer(k) || k < 0 || k > n * m) throw 1;
        int rows = n < m ? (int)n : (int)m;
        int cols = n < m ? (int)m : (int)n;
        vector<vector<unsigned char>> used(rows, vector<unsigned char>(cols));
        vector<vector<int>> row_columns(rows), col_rows(cols);
        for (long long q = 0; q < k; ++q) {
            long long r, c;
            if (!sc.integer(r) || !sc.integer(c) || r < 1 || r > n || c < 1 || c > m) throw 1;
            int a = (int)(n < m ? r - 1 : c - 1);
            int b = (int)(n < m ? c - 1 : r - 1);
            if (used[a][b]) throw 1;
            used[a][b] = 1;
            for(int other_column:row_columns[a]) for(int other_row:col_rows[b])
                if(used[other_row][other_column]) throw 1;
            row_columns[a].push_back(b);
            col_rows[b].push_back(a);
        }
        if (sc.bad || !sc.empty()) throw 1;
        double U = min({(double)n * sqrt((double)m) + m,
                        (double)m * sqrt((double)n) + n, (double)n * m});
        U = floor(U);
        cout << setprecision(12) << "POINTS " << score(k, U) << '\n';
    } catch (...) {
        cout << "POINTS 0\n";
    }
    return 0;
}
