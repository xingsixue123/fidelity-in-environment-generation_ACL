#include "../common.hpp"

#include <cstdint>
#include <vector>

using checker::Tokens;

int main(int argc, char** argv) {
    if (argc < 3) return checker::reject("arguments");
    std::ifstream input(argv[1]);
    int n, m;
    if (!(input >> n >> m)) return checker::reject("input");
    Tokens output(argv[2]);
    long long declared;
    if (!output.integer(declared) || declared < 0 || declared > 1LL * n * m)
        return checker::reject("count");
    int k = static_cast<int>(declared);
    std::vector<std::vector<int>> rows(n);
    for (int i = 0; i < k; ++i) {
        int r, c;
        if (!output.integer(r) || !output.integer(c) || r < 1 || r > n || c < 1 || c > m)
            return checker::reject("coordinate");
        rows[r - 1].push_back(c - 1);
    }
    if (!output.done()) return checker::reject("trailing content");
    for (auto& row : rows) {
        std::sort(row.begin(), row.end());
        if (std::adjacent_find(row.begin(), row.end()) != row.end())
            return checker::reject("duplicate point");
    }
    if (n > 1 && m > 1) {
        long double pairWork = static_cast<long double>(m) * (m - 1) / 2;
        long double bitsetWork = static_cast<long double>(n) * (n - 1) / 2 * ((m + 63) / 64);
        if (pairWork <= 5000000 && pairWork <= bitsetWork) {
            std::size_t pairCount = static_cast<std::size_t>(m) * (m - 1) / 2;
            std::vector<unsigned char> seen(pairCount, 0);
            for (const auto& row : rows) {
                for (std::size_t i = 0; i < row.size(); ++i) {
                    for (std::size_t j = i + 1; j < row.size(); ++j) {
                        long long a = row[i], b = row[j];
                        std::size_t id = static_cast<std::size_t>(a * (2LL * m - a - 1) / 2 + b - a - 1);
                        if (seen[id]) return checker::reject("rectangle");
                        seen[id] = 1;
                    }
                }
            }
        } else {
            int words = (m + 63) / 64;
            std::vector<std::uint64_t> bits(static_cast<std::size_t>(n) * words, 0);
            for (int r = 0; r < n; ++r) {
                for (int c : rows[r]) bits[static_cast<std::size_t>(r) * words + c / 64] |= 1ULL << (c % 64);
            }
            for (int a = 0; a < n; ++a) {
                for (int b = a + 1; b < n; ++b) {
                    int common = 0;
                    for (int w = 0; w < words; ++w) {
                        common += __builtin_popcountll(bits[static_cast<std::size_t>(a) * words + w] &
                                                       bits[static_cast<std::size_t>(b) * words + w]);
                        if (common > 1) return checker::reject("rectangle");
                    }
                }
            }
        }
    }
    long double nl = n, ml = m;
    long double bound = std::min({nl * std::sqrt(ml) + ml, ml * std::sqrt(nl) + nl, nl * ml});
    long long u = static_cast<long long>(std::floor(bound));
    long double lower = 100 * std::min(1.0L, std::max(0.0L, k / (1.5L * u)));
    long double reference = 0.9L * u;
    return checker::award(checker::logarithmicScore(k, reference, lower, true));
}
