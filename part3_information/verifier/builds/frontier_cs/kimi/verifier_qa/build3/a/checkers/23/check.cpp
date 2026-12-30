#include "../common.hpp"
#include <chrono>
#include <random>
#include <vector>

struct Instruction { std::string left, right; bool returns; };
struct Generated { std::string input; bool answer; };

static std::string letters(int length, std::mt19937_64 &random) {
    std::string result(length, 'a');
    for (char &character : result) character = "abc"[random() % 3];
    return result;
}
static Generated make_pair(std::string s, std::string t) {
    return {s + "S" + t, s.find(t) != std::string::npos};
}
static std::string alphabet_string(int index) {
    static const int beginnings[] = {0, 3, 12, 39, 120, 363};
    int length = 1;
    while (length < 6 && index >= beginnings[length]) ++length;
    int offset = index - beginnings[length - 1];
    std::string result(length, 'a');
    for (int position = length - 1; position >= 0; --position) { result[position] = "abc"[offset % 3]; offset /= 3; }
    return result;
}
static std::vector<Generated> generate(long long tid) {
    int family = tid % 100;
    std::mt19937_64 random(tid / 100);
    std::vector<Generated> tests;
    if (family == 0) {
        tests = {make_pair("a", "a"), make_pair("a", "b"), make_pair("abc", "bc"), make_pair("abc", "ca")};
    } else if (family == 1) {
        for (int test = 0; test < 100; ++test) {
            std::string s = letters(10, random);
            int left = random() % 10, right = left + 1 + random() % (10 - left);
            std::string t = s.substr(left, right - left);
            if (random() % 100 < 60) {
                int position = random() % t.size();
                char replacement = "abc"[random() % 2];
                if (replacement == t[position]) replacement = replacement == 'a' ? 'b' : 'a';
                t[position] = replacement;
            }
            tests.push_back(make_pair(s, t));
        }
    } else if (family == 2 || family == 3) {
        for (int test = 0; test < 100; ++test) {
            std::string s = letters(10, random), t;
            int kind = random() % 5;
            if (kind == 0) t = letters(1 + random() % 11, random) + s;
            else if (kind == 1) t = s + letters(1 + random() % 11, random);
            else {
                int length = 1 + random() % 10;
                t = family == 2 ? s.substr(10 - length) : s.substr(0, length);
            }
            tests.push_back(make_pair(s, t));
        }
    } else if (family == 4) {
        std::string s(99, 'c'); s += 'a';
        tests.push_back(make_pair(s, std::string(9, 'c') + 'b'));
        tests.push_back(make_pair(s, std::string(9, 'c') + 'a'));
    } else if (family == 5) {
        std::string periodic(599, 'c'); periodic += 'a';
        tests.push_back(make_pair(periodic, std::string(99, 'c') + 'b'));
        std::string s = letters(500, random);
        tests.push_back(make_pair(s, s.substr(125, 250)));
    } else if (family >= 10 && family <= 19) {
        const int total = 1092 * 1092;
        int block = family - 10;
        int first = static_cast<int>(static_cast<long long>(total) * block / 10);
        int last = static_cast<int>(static_cast<long long>(total) * (block + 1) / 10);
        tests.reserve(last - first);
        for (int index = first; index < last; ++index) tests.push_back(make_pair(alphabet_string(index / 1092), alphabet_string(index % 1092)));
    } else {
        // The official files use families 0..5 and 10..19. Keep unexpected Tids
        // deterministic and small rather than risking an unbounded generated test.
        for (int test = 0; test < 100; ++test) {
            std::string s = letters(10, random), t = s.substr(random() % 10);
            tests.push_back(make_pair(s, t));
        }
    }
    return tests;
}
static bool parse_program(const std::string &data, std::vector<Instruction> &program) {
    if (data.empty() || data.size() > 65536) return false;
    size_t start = 0;
    while (start < data.size()) {
        size_t end = data.find('\n', start);
        bool terminated = end != std::string::npos;
        if (!terminated) end = data.size();
        if (end == start) return false;
        std::string line = data.substr(start, end - start);
        if (!line.empty() && line.back() == '\r') line.pop_back();
        if (line.empty()) return false;
        size_t equal = line.find('=');
        if (equal == std::string::npos || line.find('=', equal + 1) != std::string::npos) return false;
        std::string left = line.substr(0, equal), right = line.substr(equal + 1);
        bool returns = false;
        if (right.rfind("(return)", 0) == 0) { returns = true; right.erase(0, 8); }
        if (left.size() > 3 || right.size() > 3) return false;
        for (unsigned char character : left + right) if (!((character >= 'a' && character <= 'z') || (character >= 'A' && character <= 'Z') || (character >= '0' && character <= '9'))) return false;
        program.push_back({left, right, returns});
        if (program.size() > 1000) return false;
        if (!terminated) break;
        start = end + 1;
        if (start == data.size()) break;
    }
    return !program.empty();
}
int main(int argc, char **argv) {
    if (argc < 3) return points(0);
    FILE *input_file = std::fopen(argv[1], "rb");
    long long tid;
    if (!input_file || std::fscanf(input_file, "%lld", &tid) != 1 || tid < 0 || tid > 2000000000LL) return points(0);
    std::fclose(input_file);
    FILE *output_file = std::fopen(argv[2], "rb");
    if (!output_file) return points(0);
    struct stat information {};
    if (fstat(fileno(output_file), &information) == 0 && information.st_size > 65536) { std::fclose(output_file); return points(0); }
    std::string data, buffer(4096, '\0');
    size_t amount;
    while ((amount = std::fread(&buffer[0], 1, buffer.size(), output_file)) != 0) data.append(buffer.data(), amount);
    std::fclose(output_file);
    std::vector<Instruction> program;
    if (!parse_program(data, program)) return points(0);
    std::vector<Generated> tests = generate(tid);
    auto started = std::chrono::steady_clock::now();
    double total_score = 0;
    for (size_t test_index = 0; test_index < tests.size(); ++test_index) {
        const Generated &test = tests[test_index];
        std::string current = test.input;
        long long executions = 0;
        int length = current.size();
        long long baseline = std::max(2LL * length * length, 50LL);
        long long limit = 2 * baseline;
        bool returned = false;
        while (executions < limit) {
            bool executed = false;
            for (const Instruction &instruction : program) {
                size_t position = current.find(instruction.left);
                if (position == std::string::npos) continue;
                ++executions;
                if (instruction.returns) { current = instruction.right; returned = true; }
                else current.replace(position, instruction.left.size(), instruction.right);
                executed = true;
                break;
            }
            if (!executed) break;
            if (current.size() > static_cast<size_t>(2 * (2 * length + 10))) return points(0);
            if (returned) break;
            if ((executions & 1023) == 0 && std::chrono::duration<double>(std::chrono::steady_clock::now() - started).count() > 8.0) return points(0);
        }
        if (executions == limit && !returned) {
            for (const Instruction &instruction : program) {
                if (current.find(instruction.left) != std::string::npos) return points(0);
            }
        }
        if ((test.answer && current != "1") || (!test.answer && current != "0")) return points(0);
        double low = 60.0 * std::max(0.0, static_cast<double>(2 * baseline - executions) / baseline);
        total_score += minimizing_score(executions, baseline, low);
        if ((test_index & 255) == 0 && std::chrono::duration<double>(std::chrono::steady_clock::now() - started).count() > 8.0) return points(0);
    }
    return points(total_score / tests.size());
}
