// Sort a permutation of 1..n with cyclic shifts of a window of length x.
// With x = 2 a right shift of [i, i+1] is an adjacent swap, so bubble sort works with one operation
// per inversion. This is valid within 230*n operations while the inversion count is <= 230*n
// (about n <= 460); larger inputs exceed the operation limit (heuristic only).
#include <bits/stdc++.h>
using namespace std;

int main() {
    int n;
    if (scanf("%d", &n) != 1) return 0;
    vector<int> a(n);
    for (auto &v : a) if (scanf("%d", &v) != 1) return 0;
    vector<array<int, 3>> ops;
    // insertion-style bubble sort: each adjacent swap of an inversion is one operation
    bool changed = true;
    while (changed) {
        changed = false;
        for (int i = 0; i + 1 < n; i++) {
            if (a[i] > a[i + 1]) {
                swap(a[i], a[i + 1]);
                ops.push_back({i + 1, i + 2, 1});  // 1-indexed window [i+1, i+2], right shift
                changed = true;
            }
        }
    }
    string out = "2\n" + to_string(ops.size()) + "\n";
    for (auto &o : ops) out += to_string(o[0]) + " " + to_string(o[1]) + " " + to_string(o[2]) + "\n";
    fputs(out.c_str(), stdout);
    return 0;
}
