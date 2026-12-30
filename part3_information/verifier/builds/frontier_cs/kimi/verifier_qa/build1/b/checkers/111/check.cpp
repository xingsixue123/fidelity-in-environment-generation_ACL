#include "../common.hpp"

#include <vector>

using checker::Tokens;

int main(int argc, char** argv) {
    if (argc < 4) return checker::reject("arguments");
    std::ifstream input(argv[1]);
    int n;
    if (!(input >> n) || n < 1) return checker::reject("input");
    std::ifstream referenceFile(argv[3]);
    long long reference;
    if (!(referenceFile >> reference) || reference <= 0) return checker::reject("reference");
    Tokens output(argv[2]);
    long long declared;
    if (!output.integer(declared) || declared < 0 || declared > n) return checker::reject("count");
    int bits = 0;
    while ((1LL << bits) <= n) ++bits;
    long long xorSpace = 1LL << bits;
    if (declared > 0 && declared * (declared - 1) / 2 > xorSpace)
        return checker::reject("too many pairs");
    int m = static_cast<int>(declared);
    std::vector<int> values(m);
    for (int& x : values) {
        if (!output.integer(x) || x < 1 || x > n) return checker::reject("element");
    }
    if (!output.done()) return checker::reject("trailing content");
    std::vector<int> sorted = values;
    std::sort(sorted.begin(), sorted.end());
    if (std::adjacent_find(sorted.begin(), sorted.end()) != sorted.end())
        return checker::reject("duplicate element");
    std::vector<unsigned char> seen(xorSpace, 0);
    for (int i = 0; i < m; ++i) {
        for (int j = i + 1; j < m; ++j) {
            int x = values[i] ^ values[j];
            if (seen[x]) return checker::reject("duplicate xor");
            seen[x] = 1;
        }
    }
    long double lower = 60.0L * m / reference;
    return checker::award(checker::logarithmicScore(m, reference, lower, true));
}
