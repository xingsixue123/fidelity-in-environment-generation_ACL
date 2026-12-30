#include "../common.hpp"

#include <cctype>
#include <vector>

using checker::Tokens;

int main(int argc, char** argv) {
    if (argc < 4) return checker::reject("arguments");
    std::ifstream input(argv[1]);
    int n;
    if (!(input >> n)) return checker::reject("input");
    std::vector<int> a(n), b(n);
    long long sumA = 0, sumB = 0;
    for (int& x : a) { input >> x; sumA += x; }
    for (int& x : b) { input >> x; sumB += x; }
    bool possible = sumA == sumB && n >= 3;
    std::ifstream referenceFile(argv[3]);
    long long reference;
    if (!(referenceFile >> reference) || reference < 0) return checker::reject("reference");
    Tokens output(argv[2]);
    std::string verdict;
    if (!output.next(verdict)) return checker::reject("verdict");
    for (char& c : verdict) c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
    if (verdict == "no") {
        if (!output.done()) return checker::reject("trailing content");
        return checker::award(possible ? 0 : 100);
    }
    if (verdict != "yes") return checker::reject("verdict");
    long long operations;
    if (!output.integer(operations) || operations < 0) return checker::reject("operation count");
    if (possible && operations > 0 && (reference == 0 || operations >= 2 * reference))
        return checker::award(0);
    for (long long k = 0; k < operations; ++k) {
        int i, j;
        if (!output.integer(i) || !output.integer(j) || i < 1 || j > n || i >= j)
            return checker::reject("operation");
        --i;
        --j;
        int oldI = a[i];
        a[i] = a[j] - 1;
        a[j] = oldI + 1;
    }
    if (!output.done()) return checker::reject("trailing content");
    if (a != b) return checker::reject("wrong result");
    if (!possible) return checker::reject("impossible instance");
    if (operations == 0) return checker::award(100);
    if (reference == 0) return checker::award(0);
    long double lower = 60 * std::max(0.0L, (2.0L * reference - operations) / reference);
    return checker::award(checker::logarithmicScore(operations, reference, lower, false));
}
