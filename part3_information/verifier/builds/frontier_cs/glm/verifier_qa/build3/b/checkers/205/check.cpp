#include "common.hpp"
#include <csignal>
#include <unistd.h>

using namespace std;

static void timeout_handler(int) {
    const char message[] = "POINTS 0\n";
    ssize_t ignored = write(STDOUT_FILENO, message, sizeof(message) - 1);
    (void)ignored;
    _exit(0);
}

static bool is_balanced_parentheses(const string& value, long long expected_half) {
    if (value.size() != static_cast<size_t>(expected_half) * 2) return false;
    long long depth = 0;
    for (char ch : value) {
        if (ch == '(') ++depth;
        else if (ch == ')') --depth;
        else return false;
        if (depth < 0) return false;
    }
    return depth == 0;
}

static long long matching_close(const string& value, long long open) {
    if (open < 0 || open >= static_cast<long long>(value.size()) || value[open] != '(') return -1;
    long long depth = 0;
    for (long long index = open; index < static_cast<long long>(value.size()); ++index) {
        if (value[index] == '(') ++depth;
        else if (value[index] == ')') --depth;
        else return -1;
        if (depth == 0) return index;
    }
    return -1;
}

static string build_result(const string& value, long long a_first, long long a_last,
                           long long b_first, long long b_last,
                           long long c_first, long long c_last) {
    string result = "((";
    result += value.substr(static_cast<size_t>(a_first), static_cast<size_t>(a_last - a_first + 1));
    result += ")";
    result += value.substr(static_cast<size_t>(b_first), static_cast<size_t>(b_last - b_first + 1));
    result += ")(";
    result += value.substr(static_cast<size_t>(c_first), static_cast<size_t>(c_last - c_first + 1));
    result += ")";
    return result;
}

int main(int argc, char** argv) {
    std::signal(SIGALRM, timeout_handler);
    alarm(8);
    if (argc != 4) reject("checker arguments");
    ifstream input(argv[1]);
    ifstream output(argv[2]);
    if (!input || !output) reject("cannot open files");

    long long n;
    string source, target;
    next_integer_token(input, n, "sequence half length");
    if (!(input >> source) || !(input >> target)) reject("missing sequence");
    std::string extra_input;
    if (input >> extra_input) reject("trailing input");
    if (n < 1 || n > 100000 || !is_balanced_parentheses(source, n) || !is_balanced_parentheses(target, n)) {
        reject("bad input");
    }

    long long operation_count;
    next_integer_token(output, operation_count, "operation count");
    if (operation_count < 0 || operation_count > 3 * n) reject("operation count out of range");
    int insertions = 0, removals = 0;
    for (long long index = 0; index < operation_count; ++index) {
        long long operation, position;
        next_integer_token(output, operation, "operation number");
        next_integer_token(output, position, "operation position");
        if (operation < 1 || operation > 6) reject("bad operation number");
        const long long length = static_cast<long long>(source.size());
        if (operation == 5) {
            if (++insertions > 2 || position < 0 || position > length) reject("bad insertion");
            source.insert(static_cast<size_t>(position), "()");
            continue;
        }
        if (operation == 6) {
            if (++removals > 2 || position < 0 || position + 1 >= length ||
                source[static_cast<size_t>(position)] != '(' ||
                source[static_cast<size_t>(position + 1)] != ')') {
                reject("bad removal");
            }
            source.erase(static_cast<size_t>(position), 2);
            continue;
        }
        if (position < 0 || position >= length || source[static_cast<size_t>(position)] != '(') {
            reject("bad operation position");
        }
        long long first_close = matching_close(source, position);
        if (first_close < 0) reject("unbalanced operation pattern");
        if (operation == 1) {
            long long inner_open = position + 1;
            long long inner_close = matching_close(source, inner_open);
            if (inner_close < 0 || inner_close >= first_close) reject("bad op 1 pattern");
            long long a_open = inner_open + 1;
            long long a_close = matching_close(source, a_open);
            if (a_close < 0 || a_close >= inner_close) reject("bad op 1 pattern");
            string replacement = build_result(source, a_open + 1, a_close - 1,
                                              a_close + 1, inner_close - 1,
                                              inner_close + 1, first_close - 1);
            source.replace(static_cast<size_t>(position), static_cast<size_t>(first_close - position + 1),
                           replacement);
        } else if (operation == 2) {
            long long a_open = position + 1;
            long long a_close = matching_close(source, a_open);
            if (a_close < 0 || a_close + 1 >= first_close) reject("bad op 2 pattern");
            long long b_open = a_close + 1;
            long long b_close = matching_close(source, b_open);
            if (b_close < 0 || b_close >= first_close) reject("bad op 2 pattern");
            string replacement = build_result(source, a_open + 1, a_close - 1,
                                              b_open + 1, b_close - 1,
                                              b_close + 1, first_close - 1);
            source.replace(static_cast<size_t>(position), static_cast<size_t>(first_close - position + 1),
                           replacement);
        } else if (operation == 3) {
            if (first_close + 1 >= length) reject("bad op 3 pattern");
            long long outer_open = first_close + 1;
            long long outer_close = matching_close(source, outer_open);
            if (outer_close < 0) reject("bad op 3 pattern");
            long long b_open = outer_open + 1;
            long long b_close = matching_close(source, b_open);
            if (b_close < 0 || b_close >= outer_close) reject("bad op 3 pattern");
            string replacement = build_result(source, position + 1, first_close - 1,
                                              b_open + 1, b_close - 1,
                                              b_close + 1, outer_close - 1);
            source.replace(static_cast<size_t>(position), static_cast<size_t>(outer_close - position + 1),
                           replacement);
        } else {
            if (first_close + 1 >= length) reject("bad op 4 pattern");
            long long b_open = first_close + 1;
            long long b_close = matching_close(source, b_open);
            if (b_close < 0 || b_close + 1 >= length) reject("bad op 4 pattern");
            long long c_open = b_close + 1;
            long long c_close = matching_close(source, c_open);
            if (c_close < 0) reject("bad op 4 pattern");
            string replacement = build_result(source, position + 1, first_close - 1,
                                              b_open + 1, b_close - 1,
                                              c_open + 1, c_close - 1);
            source.replace(static_cast<size_t>(position), static_cast<size_t>(c_close - position + 1),
                           replacement);
        }
    }
    std::string extra_output;
    if (output >> extra_output) reject("trailing output");
    if (source != target) reject("operations do not produce target");

    long double points;
    if (operation_count == 0) {
        points = 100.0L;
    } else {
        long double low = 60.0L * max(0.0L, (3.0L * n - operation_count) / (1.1L * n));
        if (low <= 60.0L) points = low;
        else points = min(100.0L, 60.0L + logl(1.9L * n / operation_count));
    }
    cout << "POINTS " << points << '\n';
}
