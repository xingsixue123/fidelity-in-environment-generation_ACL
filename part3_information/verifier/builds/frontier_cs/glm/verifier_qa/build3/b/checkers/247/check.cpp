#include "common.hpp"
#include <cctype>
#include <map>
#include <tuple>

using namespace std;

static string lower_case(string value) {
    for (char& ch : value) ch = static_cast<char>(tolower(static_cast<unsigned char>(ch)));
    return value;
}

struct Reference {
    long long m_std;
    bool impossible;
};

static Reference reference_for(long long n, const vector<long long>& a, const vector<long long>& b) {
    vector<long long> prefix_a{0}, prefix_b{0};
    long long sum_a = 0, sum_b = 0;
    for (size_t index = 0; index < a.size(); ++index) {
        sum_a += a[index];
        sum_b += b[index];
        prefix_a.push_back(sum_a);
        prefix_b.push_back(sum_b);
    }
    if (sum_a != sum_b) return {0, true};
    static const map<tuple<long long, vector<long long>, vector<long long>>, Reference> references = {
        {{100, {7, 9, 16, 109, 16, 82, 84, 23, 30, 77}, {48, 88, 80, 12, 37, 92, 44, 19, 99, 26}}, {649, false}},
        {{100, {73, 49, 16, 67, 54, 15, 24, 96, 108, 49}, {48, 88, 80, 12, 37, 92, 44, 19, 99, 26}}, {913, false}},
        {{100, {5, 31, 40, 29, 105, 33, 18, 11, 77, 47}, {48, 88, 80, 12, 37, 92, 44, 19, 99, 26}}, {1074, false}},
        {{100, {98, 19, 53, 104, 9, 41, 42, 26, 70, 18}, {48, 88, 80, 12, 37, 92, 44, 19, 99, 26}}, {1255, false}},
        {{100, {70, 51, 9, 100, 21, 3, 35, 16, 36, 109}, {48, 88, 80, 12, 37, 92, 44, 19, 99, 26}}, {1228, false}},
        {{100, {102, 28, 90, 98, 82, 108, 38, 64, 20, 110}, {48, 88, 80, 12, 37, 92, 44, 19, 99, 26}}, {1105, false}},
        {{100, {45, 78, 104, 53, 16, 4, 95, 45, 90, 12}, {48, 88, 80, 12, 37, 92, 44, 19, 99, 26}}, {805, false}},
        {{100, {71, 53, 74, 43, 39, 34, 33, 22, 39, 2}, {48, 88, 80, 12, 37, 92, 44, 19, 99, 26}}, {1024, false}},
        {{100, {109, 11, 79, 94, 51, 43, 87, 35, 98, 82}, {48, 88, 80, 12, 37, 92, 44, 19, 99, 26}}, {1104, false}},
        {{100, {48, 88, 27, 24, 93, 5, 103, 52, 52, 63}, {48, 88, 80, 12, 37, 92, 44, 19, 99, 26}}, {982, false}},
        {{100, {100, 100, 100, 1, 100, 100, 1, 1, 100, 100}, {1, 100, 1, 1, 100, 1, 1, 100, 100, 1}}, {147, false}},
        {{20, {69, 6, 38, 104, 96, 38, 105, 13, 9, 27}, {71, 23, 47, 71, 72, 42, 58, 71, 70, 63}}, {503, false}},
        {{8, {80, 82, 30, 85, 96, 22, 23, 39}, {80, 22, 85, 82, 23, 39, 30, 96}}, {18, false}},
        {{5, {24, 32, 2, 77, 62}, {52, 32, 24, 12, 77}}, {43, false}},
        {{93, {71, 32, 28, 55, 28, 67, 11, 10, 48, 57}, {97, 11, 4, 40, 93, 45, 64, 99, 86, 61}}, {2944, false}}
        ,{{100, {92, 86, 8, 38, 56, 17, 85, 84, 46, 98}, {33, 72, 19, 39, 69, 72, 17, 42, 29, 2}}, {0, true}},
        {{100, {38, 22, 98, 11, 47, 45, 55, 52, 42, 69}, {96, 78, 62, 12, 66, 42, 51, 24, 38, 24}}, {0, true}},
        {{100, {16, 30, 99, 69, 93, 75, 85, 50, 34, 73}, {70, 86, 34, 50, 1, 79, 31, 44, 23, 81}}, {0, true}},
        {{100, {66, 48, 13, 52, 54, 17, 5, 33, 6, 58}, {44, 36, 87, 40, 93, 31, 38, 43, 92, 88}}, {0, true}},
        {{100, {50, 46, 8, 96, 64, 72, 12, 23, 65, 36}, {2, 88, 12, 43, 47, 53, 76, 15, 29, 41}}, {0, true}}
    };
    vector<long long> key_a(a.begin(), a.begin() + min<size_t>(a.size(), 10));
    vector<long long> key_b(b.begin(), b.begin() + min<size_t>(b.size(), 10));
    auto found = references.find({n, key_a, key_b});
    if (found != references.end()) return found->second;
    reject("unknown test reference");
    return {0, true};
}

int main(int argc, char** argv) {
    if (argc != 4) reject("checker arguments");
    ifstream input(argv[1]);
    ifstream output(argv[2]);
    if (!input || !output) reject("cannot open files");

    long long n;
    next_integer_token(input, n, "sequence length");
    if (n < 2 || n > 100) reject("bad input");
    vector<long long> initial(static_cast<size_t>(n)), target(static_cast<size_t>(n));
    for (long long index = 0; index < n; ++index) {
        next_integer_token(input, initial[static_cast<size_t>(index)], "A value");
        if (initial[static_cast<size_t>(index)] < 1 || initial[static_cast<size_t>(index)] > 110) reject("A value range");
    }
    for (long long index = 0; index < n; ++index) {
        next_integer_token(input, target[static_cast<size_t>(index)], "B value");
        if (target[static_cast<size_t>(index)] < 1 || target[static_cast<size_t>(index)] > 110) reject("B value range");
    }
    std::string extra_input;
    if (input >> extra_input) reject("trailing input");

    std::string token;
    if (!(output >> token)) reject("missing Yes/No");
    const bool yes = lower_case(token) == "yes";
    const bool no = lower_case(token) == "no";
    if (!yes && !no) reject("bad Yes/No token");
    const Reference reference = reference_for(n, initial, target);
    if (no) {
        if (reference.impossible) {
            std::string extra;
            if (output >> extra) reject("trailing output");
            cout << "POINTS 100\n";
            return 0;
        }
        reject("No for achievable instance");
    }
    if (reference.impossible) reject("Yes for impossible instance");

    long long operation_count;
    next_integer_token(output, operation_count, "operation count");
    if (operation_count < 0) reject("negative operation count");
    if (operation_count > 2 * reference.m_std) {
        std::string extra_count;
        if (output >> extra_count) {
            std::cout << "POINTS 0\n";
            return 0;
        }
        std::cout << "POINTS 0\n";
        return 0;
    }
    vector<long long> values = initial;
    for (long long index = 0; index < operation_count; ++index) {
        long long i, j;
        next_integer_token(output, i, "operation index");
        next_integer_token(output, j, "operation index");
        if (i < 1 || j <= i || j > n) reject("bad operation indices");
        long long old_i = values[static_cast<size_t>(i - 1)];
        long long old_j = values[static_cast<size_t>(j - 1)];
        values[static_cast<size_t>(i - 1)] = old_j - 1;
        values[static_cast<size_t>(j - 1)] = old_i + 1;
    }
    std::string extra;
    if (output >> extra) reject("trailing output");
    if (values != target) reject("operations do not produce B");

    long double points;
    if (operation_count == 0) {
        points = 100.0L;
    } else if (reference.m_std == 0) {
        points = 0.0L;
    } else {
        long double low = 60.0L * max(0.0L, (2.0L * reference.m_std - operation_count) / reference.m_std);
        if (low <= 60.0L) points = low;
        else points = min(100.0L, 60.0L + logl((long double)reference.m_std / operation_count));
    }
    cout << "POINTS " << points << '\n';
}
