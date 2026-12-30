#include "../common.hpp"
#include <functional>
#include <random>

struct Instruction {
    std::string left, right;
    bool returns;
};

static std::string enumerated_string(int identifier) {
    int length = 1, offset = 0, block = 3;
    while (identifier >= offset + block) {
        offset += block;
        ++length;
        block *= 3;
    }
    int value = identifier - offset;
    std::string result(length, 'a');
    for (int index = length - 1; index >= 0; --index) {
        result[index] = static_cast<char>('a' + value % 3);
        value /= 3;
    }
    return result;
}

int main(int argc, char** argv) {
    try {
        if (argc != 4) return emit_points(0);
        std::ifstream input(argv[1]);
        long long test_identifier;
        if (!(input >> test_identifier) || test_identifier < 0 || test_identifier > 2000000000LL) return emit_points(0);
        std::vector<char> bytes;
        if (!load_output(argv[2], bytes, 1024 * 1024) || bytes.empty()) return emit_points(0);
        std::string program(bytes.begin(), bytes.end());
        if (program.back() == '\n') program.pop_back();
        std::vector<Instruction> instructions;
        std::size_t position = 0;
        while (true) {
            std::size_t end = program.find('\n', position);
            if (end == std::string::npos) end = program.size();
            std::string line = program.substr(position, end - position);
            if (!line.empty() && line.back() == '\r') line.pop_back();
            if (line.empty() || instructions.size() == 1000) return emit_points(0);
            if (std::count(line.begin(), line.end(), '=') != 1) return emit_points(0);
            const std::size_t equal = line.find('=');
            Instruction instruction;
            instruction.left = line.substr(0, equal);
            std::string right = line.substr(equal + 1);
            instruction.returns = right.rfind("(return)", 0) == 0;
            if (instruction.returns) right = right.substr(8);
            instruction.right = right;
            if (instruction.left.size() > 3 || instruction.right.size() > 3) return emit_points(0);
            auto ordinary = [](char character) { return std::isalnum(static_cast<unsigned char>(character)) != 0; };
            if (!std::all_of(instruction.left.begin(), instruction.left.end(), ordinary) ||
                !std::all_of(instruction.right.begin(), instruction.right.end(), ordinary)) return emit_points(0);
            if (!instruction.returns && line.find('(') != std::string::npos) return emit_points(0);
            if (instruction.returns && line.find("(return)") != equal + 1) return emit_points(0);
            instructions.push_back(instruction);
            if (end == program.size()) break;
            position = end + 1;
        }
        if (instructions.empty()) return emit_points(0);

        double score_sum = 0;
        long long subcases = 0;
        bool failed = false;
        auto process = [&](const std::string& source, const std::string& target) {
            if (failed) return;
            const std::string initial = source + "S" + target;
            std::string current = initial;
            const long long reference = std::max<long long>(2LL * initial.size() * initial.size(), 50);
            const long long execution_limit = 2 * reference;
            const std::size_t length_limit = 2 * (2 * initial.size() + 10);
            long long executions = 0;
            bool correct = false;
            while (executions <= execution_limit) {
                bool applied = false;
                for (const auto& instruction : instructions) {
                    const std::size_t found = current.find(instruction.left);
                    if (found == std::string::npos) continue;
                    ++executions;
                    if (instruction.returns) {
                        current = instruction.right;
                        const bool expected = source.find(target) != std::string::npos;
                        correct = current == (expected ? "1" : "0");
                    } else {
                        current.replace(found, instruction.left.size(), instruction.right);
                    }
                    applied = true;
                    break;
                }
                if (!applied) {
                    const bool expected = source.find(target) != std::string::npos;
                    correct = current == (expected ? "1" : "0");
                    break;
                }
                if (current.size() > length_limit || executions > execution_limit) break;
                if (!instructions.empty() && correct) break;
            }
            if (!correct || executions > execution_limit || current.size() > length_limit) {
                failed = true;
                return;
            }
            const double low = 60.0 * std::max(0.0, (2.0 * reference - executions) / reference);
            score_sum += minimizing_score(executions, reference, low);
            ++subcases;
        };

        const int family = test_identifier % 100;
        std::mt19937 random(static_cast<std::uint32_t>(test_identifier / 100));
        auto random_string = [&](int length) {
            std::string result(length, 'a');
            for (char& character : result) character = static_cast<char>('a' + random() % 3);
            return result;
        };
        if (family >= 0 && family <= 3) {
            static const std::pair<std::string, std::string> selected[] = {
                {"abc", "b"}, {"abc", "ac"}, {"aaa", "b"}, {std::string(99, 'a'), "a"}
            };
            process(selected[family].first, selected[family].second);
        } else if (family == 4) {
            for (int test = 0; test < 100; ++test) {
                std::string source = random_string(10);
                int left = random() % 10, right = random() % 10;
                if (left > right) std::swap(left, right);
                std::string target = source.substr(left, right - left + 1);
                if (random() % 100 < 60) {
                    const int changed = random() % target.size();
                    const char old = target[changed];
                    target[changed] = static_cast<char>('a' + random() % 3);
                    if (target[changed] == old) target[changed] = old == 'c' ? 'a' : old + 1;
                }
                process(source, target);
            }
        } else if (family == 5 || family == 6) {
            for (int test = 0; test < 100; ++test) {
                const std::string base = random_string(10);
                const int source_length = 1 + random() % 10, target_length = 1 + random() % 10;
                if (family == 5) process(base.substr(0, source_length), base.substr(10 - target_length));
                else process(base.substr(10 - source_length), base.substr(0, target_length));
            }
        } else if (family == 7) {
            process(std::string(99, 'c') + "a", std::string(9, 'c') + "b");
            process(std::string(99, 'c') + "a", std::string(9, 'c') + "a");
        } else if (family == 8) {
            process(std::string(599, 'c') + "a", std::string(99, 'c') + "b");
            const std::string source = random_string(500);
            process(source, source.substr(125, 250));
        } else if (family >= 9 && family <= 18) {
            const int block = family - 9;
            const long long string_count = 1092;
            const long long total = string_count * string_count;
            const long long begin = total * block / 10, end = total * (block + 1) / 10;
            for (long long index = begin; index < end; ++index) {
                process(enumerated_string(index / string_count), enumerated_string(index % string_count));
                if (failed) break;
            }
        } else {
            return emit_points(0);
        }
        if (failed || subcases == 0) return emit_points(0);
        return emit_points(score_sum / subcases);
    } catch (...) {
        return emit_points(0);
    }
}
