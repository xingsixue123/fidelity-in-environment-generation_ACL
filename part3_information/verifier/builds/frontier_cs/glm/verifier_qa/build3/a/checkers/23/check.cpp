#include "../scoring.hpp"
#include <array>
#include <fstream>
#include <random>
#include <string>
#include <vector>

using namespace std;

struct Instruction {
    string lhs, rhs;
    bool is_return;
};

static bool allowed_char(unsigned char ch) {
    return (ch >= 'a' && ch <= 'z') || (ch >= 'A' && ch <= 'Z') ||
           (ch >= '0' && ch <= '9') || ch == '=' || ch == '(' || ch == ')';
}

static vector<Instruction> parse_program(const string& data) {
    vector<string> lines;
    size_t start = 0;
    while (start <= data.size()) {
        size_t end = data.find('\n', start);
        if (end == string::npos) {
            lines.push_back(data.substr(start));
            break;
        }
        lines.push_back(data.substr(start, end - start));
        start = end + 1;
        if (start == data.size()) break;
    }
    if (lines.empty()) throw OutputError("empty program");
    vector<Instruction> result;
    for (const string& raw : lines) {
        string line = raw;
        if (!line.empty() && line.back() == '\r') line.pop_back();
        if (line.size() > 15) throw OutputError("instruction too long");
        for (unsigned char ch : line) if (!allowed_char(ch)) throw OutputError("bad instruction character");
        if (line.empty()) throw OutputError("blank instruction");
        size_t eq = line.find('=');
        if (eq == string::npos || line.find('=', eq + 1) != string::npos) throw OutputError("bad equal signs");
        string lhs = line.substr(0, eq), rhs = line.substr(eq + 1);
        if (lhs.size() > 3 || rhs.size() > 3) throw OutputError("instruction string too long");
        bool is_return = false;
        if (rhs.size() >= 8 && rhs.compare(0, 8, "(return)") == 0) {
            is_return = true;
            rhs = rhs.substr(8);
        }
        if (rhs.size() > 3) throw OutputError("instruction string too long");
        result.push_back({lhs, rhs, is_return});
    }
    if (result.size() > 1000) throw OutputError("too many instructions");
    return result;
}

static vector<string> generate_strings(unsigned long long tid, vector<long long>& lengths) {
    vector<string> strings;
    mt19937_64 rng((tid / 100) * 0x9e3779b97f4a7c15ULL + tid);
    auto random_char = [&]() { return char('a' + rng() % 3); };
    auto random_string = [&](int length) {
        string value;
        for (int i = 0; i < length; i++) value.push_back(random_char());
        return value;
    };
    auto add = [&](const string& s, const string& t) {
        strings.push_back(s + "S" + t);
        lengths.push_back((long long)s.size() + 1 + (long long)t.size());
    };
    add("abc", "abc"); add("abc", "acb"); add("abccba", "cba"); add("aabbcc", "abc");
    for (int i = 0; i < 100; i++) {
        string s = random_string(10);
        int left = rng() % 10, right = left + 1 + rng() % (10 - left);
        string t = s.substr(left, right - left);
        for (char& ch : t) if (rng() % 100 < 60) ch = random_char();
        add(s, t);
    }
    for (int i = 0; i < 100; i++) {
        string base = random_string(10);
        int sl = 1 + rng() % 6, tl = sl + (int)(rng() % 5);
        tl = min(tl, 10);
        add(base.substr(10 - sl), base.substr(10 - tl));
        base = random_string(10);
        sl = 1 + rng() % 6; tl = sl + (int)(rng() % 5); tl = min(tl, 10);
        add(base.substr(0, sl), base.substr(0, tl));
    }
    auto repeated = [&](char ch, int count) { return string(count, ch); };
    add(repeated('c', 750) + "a", repeated('c', 700) + "b");
    add(repeated('c', 100) + "a", repeated('c', 100) + "a");
    int family = (int)(tid % 100);
    if (family >= 90) {
        vector<string> pieces = {"a", "b", "c"};
        vector<string> words;
        for (int length = 1; length <= 6; length++) {
            vector<string> next;
            if (words.empty()) {
                for (const string& ch : pieces) next.push_back(ch);
            } else {
                for (const string& word : words) {
                    for (const string& ch : pieces) next.push_back(word + ch);
                }
            }
            words.swap(next);
        }
        unsigned long long total = words.size() * words.size();
        int block = family - 90;
        unsigned long long block_size = (total + 9) / 10;
        unsigned long long first = block * block_size;
        unsigned long long last = min(total, first + block_size);
        for (unsigned long long index = first; index < last; index++) {
            unsigned long long si = index / words.size(), ti = index % words.size();
            add(words[si], words[ti]);
        }
    }
    return strings;
}

static long long execute(const vector<Instruction>& program, const string& input_string, bool& correct, bool& feasible) {
    string value = input_string;
    long long initial_length = (long long)value.size();
    long long execution_limit = 2 * max(2LL * initial_length * initial_length, 50LL);
    long long length_limit = 2 * (2 * initial_length + 10);
    long long executions = 0;
    feasible = true;
    correct = false;
    while (executions < execution_limit) {
        const Instruction* chosen = nullptr;
        size_t position = 0;
        for (const Instruction& instruction : program) {
            size_t found = value.find(instruction.lhs);
            if (found != string::npos) {
                chosen = &instruction;
                position = found;
                break;
            }
        }
        if (!chosen) break;
        executions++;
        if (chosen->is_return) {
            value = chosen->rhs;
            break;
        }
        value.replace(position, chosen->lhs.size(), chosen->rhs);
        if ((long long)value.size() > length_limit) {
            feasible = false;
            break;
        }
    }
    if ((long long)value.size() > length_limit) feasible = false;
    correct = feasible && executions <= execution_limit && value == "1";
    return executions;
}

int main(int argc, char** argv) {
    try {
        if (argc != 4) throw GraderError("checker arguments");
        ifstream input(argv[1]), output(argv[2]);
        if (!input || !output) throw GraderError("cannot open input/output");
        Reader in(input, 1 << 10);
        unsigned long long tid = in.next_ll(0, 2000000000);
        string data;
        char buffer[65536];
        size_t bytes = 0;
        while (output.read(buffer, sizeof(buffer)) || output.gcount()) {
            data.append(buffer, output.gcount());
            bytes += output.gcount();
            if (bytes > (1 << 20)) throw OutputError("program too large");
            if (!output) break;
        }
        vector<Instruction> program = parse_program(data);
        vector<long long> lengths;
        vector<string> cases = generate_strings(tid, lengths);
        double total = 0;
        for (size_t i = 0; i < cases.size(); i++) {
            bool correct, feasible;
            long long executions = execute(program, cases[i], correct, feasible);
            if (!correct) {
                print_points(0);
                return 0;
            }
            long long c = max(2LL * lengths[i] * lengths[i], 50LL);
            if (executions == 0) {
                total += 100;
            } else {
                double low = 60.0 * max(0.0, 2.0 - (double)executions / c);
                if (low <= 60) total += low;
                else total += min(100.0, 60.0 + log((double)c / executions));
            }
        }
        print_points(total / (double)cases.size());
    } catch (const OutputError& e) {
        print_points(0);
    } catch (const exception& e) {
        cerr << "grader error: " << e.what() << '\n';
        return 2;
    }
}
