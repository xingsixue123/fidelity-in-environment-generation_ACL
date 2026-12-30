#include <bits/stdc++.h>
using namespace std;

struct FastIn {
    FILE *file;
    vector<unsigned char> buffer;
    size_t length = 0, position = 0;
    int held = -1;
    bool hasHeld = false;
    explicit FastIn(const char *path): file(fopen(path, "rb")), buffer(1 << 16) {}
    ~FastIn() { if (file) fclose(file); }
    bool ok() const { return file != nullptr; }
    int get() {
        if (hasHeld) { int value = held; hasHeld = false; return value; }
        if (position == length) {
            length = fread(buffer.data(), 1, buffer.size(), file);
            position = 0;
            if (length == 0) return -1;
        }
        return buffer[position++];
    }
    void unget(int value) { held = value; hasHeld = true; }
    bool read(long long &output) {
        int c = get();
        while (c != -1 && isspace(c)) c = get();
        if (c == -1) return false;
        bool negative = false;
        if (c == '+' || c == '-') { negative = c == '-'; c = get(); }
        if (c < '0' || c > '9') return false;
        unsigned long long value = 0;
        while (c >= '0' && c <= '9') {
            if (value > (unsigned long long)9e18) return false;
            value = value * 10 + (unsigned char)(c - '0');
            c = get();
        }
        if (c != -1 && !isspace(c)) return false;
        if (c != -1) unget(c);
        output = negative ? -(long long)value : (long long)value;
        return true;
    }
};

static void print_points(long double p) {
    p = max((long double)0.0L, min((long double)100.0L, p));
    cout << fixed << setprecision(6) << (double)p << std::endl;
    cout.flush();
}

int main(int argc, char **argv) {
    if (argc != 4) { print_points(0); return 0; }
    FastIn in(argv[1]), out(argv[2]);
    if (!in.ok() || !out.ok()) { print_points(0); return 0; }
    long long n, q;
    if (!in.read(n) || !in.read(q) || n < 1 || n > 4096 || q < 1 || q > 65536) { print_points(0); return 0; }
    vector<int> permutation(n + 1);
    vector<char> seen(n + 1, 0);
    for (int i = 1; i <= n; i++) {
        long long value;
        if (!in.read(value) || value < 1 || value > n || seen[value]++) { print_points(0); return 0; }
        permutation[i] = (int)value;
    }
    vector<int> queryL(q), queryR(q);
    for (int i = 0; i < q; i++) {
        long long l, r;
        if (!in.read(l) || !in.read(r) || l < 1 || r < l || r > n) { print_points(0); return 0; }
        queryL[i] = (int)l; queryR[i] = (int)r;
    }

    const long long maximumSets = 2200000;
    long long finalCount;
    if (!out.read(finalCount) || finalCount < n || finalCount > maximumSets) { print_points(0); return 0; }
    long long mergeCount = finalCount - n;
    vector<int> minimum(finalCount + 1), maximum(finalCount + 1), setSize(finalCount + 1, 1);
    vector<int> leftChild(finalCount + 1), rightChild(finalCount + 1);
    for (int i = 1; i <= n; i++) { minimum[i] = maximum[i] = permutation[i]; }
    for (long long i = 0; i < mergeCount; i++) {
        long long u, v, newIndex = n + i + 1;
        if (!out.read(u) || !out.read(v) || u < 1 || v < 1 || u >= newIndex || v >= newIndex) { print_points(0); return 0; }
        if (maximum[u] >= minimum[v]) { print_points(0); return 0; }
        long long size = (long long)setSize[u] + setSize[v];
        if (size > n) { print_points(0); return 0; }
        minimum[newIndex] = minimum[u]; maximum[newIndex] = maximum[v]; setSize[newIndex] = (int)size;
        leftChild[newIndex] = (int)u; rightChild[newIndex] = (int)v;
    }
    for (int i = 0; i < q; i++) {
        long long chosen;
        if (!out.read(chosen) || chosen < 1 || chosen > finalCount) { print_points(0); return 0; }
        int low = permutation[queryL[i]], high = permutation[queryL[i]];
        for (int index = queryL[i] + 1; index <= queryR[i]; index++) {
            low = min(low, permutation[index]); high = max(high, permutation[index]);
        }
        int requiredSize = queryR[i] - queryL[i] + 1;
        if (minimum[chosen] != low || maximum[chosen] != high || setSize[chosen] != requiredSize) { print_points(0); return 0; }
        for (int index = queryL[i]; index <= queryR[i]; index++) {
            int value = permutation[index], node = (int)chosen;
            while (node > n) {
                if (value < minimum[node] || value > maximum[node]) { print_points(0); return 0; }
                if (value >= minimum[leftChild[node]] && value <= maximum[leftChild[node]]) node = leftChild[node];
                else if (value >= minimum[rightChild[node]] && value <= maximum[rightChild[node]]) node = rightChild[node];
                else { print_points(0); return 0; }
            }
            if (permutation[node] != value) { print_points(0); return 0; }
        }
    }
    long long extra;
    if (out.read(extra)) { print_points(0); return 0; }

    long double lowScore = 100.0L * (1.0L - (long double)finalCount / 2200000.0L);
    long double points;
    if (lowScore <= 60.0L) points = lowScore;
    else points = min((long double)100.0L, 60.0L + logl(880000.0L / finalCount));
    print_points(points);
    return 0;
}
