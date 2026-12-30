#include <algorithm>
#include <cmath>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <string>
#include <vector>
#include <cstdint>

using namespace std;

static void fail() {
    cout << "POINTS 0\n";
    exit(0);
}

static uint64_t splitMix64(uint64_t value) {
    value += 0x9e3779b97f4a7c15ULL;
    value = (value ^ (value >> 30)) * 0xbf58476d1ce4e5b9ULL;
    value = (value ^ (value >> 27)) * 0x94d049bb133111ebULL;
    return value ^ (value >> 31);
}

int main(int argc, char **argv) {
    if (argc != 4) fail();
    ifstream in(argv[1]), out(argv[2]);
    if (!in || !out) fail();
    int n, q;
    if (!(in >> n >> q) || n < 1 || n > 4096 || q < 1 || q > 65536) fail();
    vector<int> permutation(n), position(n + 1, 0);
    for (int i = 0; i < n; ++i) {
        if (!(in >> permutation[i]) || permutation[i] < 1 || permutation[i] > n) fail();
        position[permutation[i]] = i + 1;
    }
    vector<int> seen(n + 1, 0);
    for (int value : permutation) if (++seen[value] != 1) fail();
    vector<pair<int,int>> requirements(q);
    for (auto &requirement : requirements) {
        if (!(in >> requirement.first >> requirement.second) || requirement.first < 1 ||
            requirement.second > n || requirement.first > requirement.second) fail();
    }
    string extra;
    if (in >> extra) fail();

    long long declaredCount;
    if (!(out >> declaredCount) || declaredCount < n || declaredCount > 2200000LL) fail();
    vector<int> low(n + 1), high(n + 1);
    vector<uint64_t> hash1(n + 1, 0), hash2(n + 1, 0), prefix1(n + 1, 0), prefix2(n + 1, 0);
    for (int i = 1; i <= n; ++i) {
        low[i] = high[i] = permutation[i - 1];
        hash1[i] = splitMix64(permutation[i - 1] * 2 + 1);
        hash2[i] = splitMix64(permutation[i - 1] * 2 + 2);
        prefix1[i] = prefix1[i - 1] + hash1[i];
        prefix2[i] = prefix2[i - 1] + hash2[i];
    }
    long long currentCount = n;
    for (long long operation = n + 1; operation <= declaredCount; ++operation) {
        long long u, v;
        if (!(out >> u >> v) || u < 1 || v < 1 || u >= currentCount || v >= currentCount) fail();
        ++currentCount;
        if (currentCount != operation) fail();
        low.push_back(min(low[u], low[v]));
        high.push_back(max(high[u], high[v]));
        if (high[u] >= low[v]) fail();
        hash1.push_back(hash1[u] + hash1[v]);
        hash2.push_back(hash2[u] + hash2[v]);
    }
    for (int i = 0; i < q; ++i) {
        long long setId;
        if (!(out >> setId) || setId < 1 || setId > declaredCount) fail();
        int valueLow = n + 1, valueHigh = 0;
        uint64_t required1 = 0, required2 = 0;
        for (int positionIndex = requirements[i].first; positionIndex <= requirements[i].second; ++positionIndex) {
            valueLow = min(valueLow, permutation[positionIndex - 1]);
            valueHigh = max(valueHigh, permutation[positionIndex - 1]);
        }
        required1 = prefix1[requirements[i].second] - prefix1[requirements[i].first - 1];
        required2 = prefix2[requirements[i].second] - prefix2[requirements[i].first - 1];
        if (low[setId] != valueLow || high[setId] != valueHigh) fail();
        if (hash1[setId] != required1 || hash2[setId] != required2) fail();
    }
    string trailing;
    if (out >> trailing) fail();

    double count = declaredCount, reference = 880000.0;
    double lowScore = 100.0 * (1.0 - count / 2200000.0);
    double points;
    if (count == 0) points = 100.0;
    else if (lowScore <= 60.0) points = max(0.0, lowScore);
    else points = min(100.0, 60.0 + log(reference / count));
    cout << "POINTS " << fixed << setprecision(10) << max(0.0, min(100.0, points)) << '\n';
}
