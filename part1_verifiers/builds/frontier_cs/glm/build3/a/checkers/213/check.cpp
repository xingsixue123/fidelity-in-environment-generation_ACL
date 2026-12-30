#include <bits/stdc++.h>
using namespace std;

struct FastIn {
    FILE *file;
    vector<unsigned char> buf;
    size_t len = 0, pos = 0;
    explicit FastIn(const char *path): file(fopen(path, "rb")), buf(1 << 16) {}
    ~FastIn() { if (file) fclose(file); }
    bool ok() const { return file != nullptr; }
    int get() {
        if (pos == len) {
            len = fread(buf.data(), 1, buf.size(), file);
            pos = 0;
            if (len == 0) return -1;
        }
        return buf[pos++];
    }
    bool read(long long &value) {
        int c = get();
        while (c != -1 && isspace(c)) c = get();
        if (c == -1) return false;
        bool negative = false;
        if (c == '+' || c == '-') { negative = c == '-'; c = get(); }
        if (c < '0' || c > '9') return false;
        unsigned long long result = 0;
        while (c >= '0' && c <= '9') {
            if (result > (unsigned long long)9e18) return false;
            result = result * 10 + (unsigned char)(c - '0');
            c = get();
        }
        value = negative ? -(long long)result : (long long)result;
        return true;
    }
    bool hasMore() {
        int c = get();
        if (c == -1) return false;
        if (isspace(c)) return hasMore();
        return true;
    }
};

static void print_points(double p) {
    p = max(0.0, min(100.0, p));
    cout << fixed << setprecision(6) << p << std::endl;
    cout.flush();
}

int main(int argc, char **argv) {
    if (argc != 4) { print_points(0); return 0; }
    FastIn in(argv[1]), out(argv[2]);
    if (!in.ok() || !out.ok()) { print_points(0); return 0; }
    long long n;
    if (!in.read(n) || n < 1 || n > 1000) { print_points(0); return 0; }
    vector<int> values(n);
    vector<char> seen(n + 1, 0);
    for (int i = 0; i < n; i++) {
        long long value;
        if (!in.read(value) || value < 1 || value > n || seen[value]++) { print_points(0); return 0; }
        values[i] = (int)value;
    }

    long long x, operations;
    if (!out.read(x) || x < 1 || x > n) { print_points(0); return 0; }
    if (!out.read(operations) || operations < 0 || operations > 230 * n) { print_points(0); return 0; }
    for (long long i = 0; i < operations; i++) {
        long long l, r, direction;
        if (!out.read(l) || !out.read(r) || !out.read(direction) ||
            l < 1 || r < l || r > n || r - l + 1 != x || (direction != 0 && direction != 1)) { print_points(0); return 0; }
        int left = (int)l - 1, right = (int)r - 1, length = right - left + 1;
        int first = direction == 0 ? values[left + 1] : values[right];
        if (direction == 0) {
            for (int j = left; j < right; j++) values[j] = values[j + 1];
        } else {
            for (int j = right; j > left; j--) values[j] = values[j - 1];
        }
        values[direction == 0 ? right : left] = first;
    }
    if (out.hasMore()) { print_points(0); return 0; }
    for (int i = 0; i < n; i++) if (values[i] != i + 1) { print_points(0); return 0; }

    double points;
    if (operations == 0) points = 100.0;
    else {
        double low = 60.0 * max(0.0, (230.0 * n - operations) / (207.0 * n));
        if (low <= 60.0) points = low;
        else points = min(100.0, 60.0 + log(23.0 * n / operations));
    }
    print_points(points);
    return 0;
}
