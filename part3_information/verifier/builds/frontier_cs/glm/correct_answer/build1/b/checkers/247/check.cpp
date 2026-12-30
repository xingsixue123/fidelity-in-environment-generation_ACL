#include <algorithm>
#include <cctype>
#include <cmath>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <string>
#include <vector>

using namespace std;

static bool read_answer_word(istream &in, string &word) {
    return static_cast<bool>(in >> word);
}

static string lower(string text) {
    transform(text.begin(), text.end(), text.begin(),
              [](unsigned char c) { return tolower(c); });
    return text;
}

int main(int argc, char **argv) {
    if (argc != 4) {
        cout << "POINTS 0.000000000000\n";
        return 0;
    }

    ifstream input(argv[1]), output(argv[2]), reference(argv[3]);
    int n = 0;
    if (!input || !output || !reference || !(input >> n) || n < 2 || n > 100) {
        cout << "POINTS 0.000000000000\n";
        return 0;
    }

    vector<int> initial(n), target(n);
    for (int &value : initial) {
        if (!(input >> value) || value < 1 || value > 100) {
            cout << "POINTS 0.000000000000\n";
            return 0;
        }
    }
    for (int &value : target) {
        if (!(input >> value) || value < 1 || value > 100) {
            cout << "POINTS 0.000000000000\n";
            return 0;
        }
    }

    string reference_answer;
    long long standard_operations = 0;
    bool reference_no;
    if (!read_answer_word(reference, reference_answer)) {
        cout << "POINTS 0.000000000000\n";
        return 0;
    }
    reference_answer = lower(reference_answer);
    if (reference_answer == "no") {
        reference_no = true;
    } else if (reference_answer == "yes") {
        reference_no = false;
        if (!(reference >> standard_operations)) {
            cout << "POINTS 0.000000000000\n";
            return 0;
        }
    } else {
        cout << "POINTS 0.000000000000\n";
        return 0;
    }

    string answer;
    if (!read_answer_word(output, answer)) {
        cout << "POINTS 0.000000000000\n";
        return 0;
    }
    answer = lower(answer);
    if (answer == "no") {
        output >> ws;
        double points = (reference_no && output.eof()) ? 100.0 : 0.0;
        cout << "POINTS " << fixed << setprecision(12) << points << '\n';
        return 0;
    }
    if (answer != "yes" || reference_no) {
        cout << "POINTS 0.000000000000\n";
        return 0;
    }

    long long operations = 0;
    if (!(output >> operations) || operations < 0 || operations > 1000000LL) {
        cout << "POINTS 0.000000000000\n";
        return 0;
    }

    vector<int> current = initial;
    for (long long operation = 0; operation < operations; ++operation) {
        long long i = 0, j = 0;
        if (!(output >> i >> j) || i < 1 || j <= i || j > n) {
            cout << "POINTS 0.000000000000\n";
            return 0;
        }
        int old_i = current[i - 1], old_j = current[j - 1];
        current[i - 1] = old_j - 1;
        current[j - 1] = old_i + 1;
    }
    output >> ws;
    if (!output.eof() || current != target) {
        cout << "POINTS 0.000000000000\n";
        return 0;
    }

    double points;
    if (operations == 0) {
        points = 100.0;
    } else if (standard_operations == 0) {
        points = 0.0;
    } else {
        double low = 60.0 * max(0.0, (2.0 * standard_operations - operations) /
                                     (double)standard_operations);
        if (low <= 60.0) points = low;
        else points = min(100.0, 60.0 + log((double)standard_operations / operations));
    }
    cout << "POINTS " << fixed << setprecision(12) << points << '\n';
}
