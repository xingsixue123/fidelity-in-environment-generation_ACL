#include <cmath>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <random>
#include <string>
#include <vector>

using namespace std;

struct Node {
    char value;
    int size;
    int total;
    int minimum_prefix;
    int maximum_prefix;
    unsigned priority;
    Node *left = nullptr;
    Node *right = nullptr;
};

static mt19937 generator(0x5eed);

static unsigned next_priority() {
    return generator();
}

static void update(Node *node) {
    if (!node) return;
    const int left_size = node->left ? node->left->size : 0;
    node->size = left_size + 1 + (node->right ? node->right->size : 0);
    const int own = node->value == '(' ? 1 : -1;
    node->total = own + (node->left ? node->left->total : 0) +
                  (node->right ? node->right->total : 0);
    int minimum = own;
    int maximum = own;
    if (node->left) {
        minimum = node->left->minimum_prefix;
        maximum = node->left->maximum_prefix;
    }
    const int after_left = own + (node->left ? node->left->total : 0);
    minimum = min(minimum, after_left);
    maximum = max(maximum, after_left);
    if (node->right) {
        minimum = min(minimum, after_left + node->right->minimum_prefix);
        maximum = max(maximum, after_left + node->right->maximum_prefix);
    }
    node->minimum_prefix = minimum;
    node->maximum_prefix = maximum;
}

static string tree_string(Node *node) {
    if (!node) return "";
    string left = tree_string(node->left);
    string right = tree_string(node->right);
    string result = left;
    if (node->value == '(' || node->value == ')') result.push_back(node->value);
    result += right;
    return result;
}

static void inorder(Node *node, string &result) {
    if (!node) return;
    inorder(node->left, result);
    if (node->value == '(' || node->value == ')') result.push_back(node->value);
    inorder(node->right, result);
}

static Node *merge_nodes(Node *left, Node *right) {
    if (!left) return right;
    if (!right) return left;
    if (left->priority > right->priority) {
        left->right = merge_nodes(left->right, right);
        update(left);
        return left;
    }
    right->left = merge_nodes(left, right->left);
    update(right);
    return right;
}

static void split_nodes(Node *node, int position, Node *&left, Node *&right) {
    if (!node) {
        left = right = nullptr;
        return;
    }
    const int left_size = node->left ? node->left->size : 0;
    if (position <= left_size) {
        Node *left_remainder = nullptr;
        split_nodes(node->left, position, left_remainder, node->left);
        left = left_remainder;
        right = node;
        update(node);
    } else {
        Node *right_remainder = nullptr;
        split_nodes(node->right, position - left_size - 1, node->right, right_remainder);
        right = right_remainder;
        left = node;
        update(node);
    }
}

static char char_at(Node *node, int position) {
    while (node) {
        const int left_size = node->left ? node->left->size : 0;
        if (position < left_size) {
            node = node->left;
        } else if (position == left_size) {
            return node->value;
        } else {
            position -= left_size + 1;
            node = node->right;
        }
    }
    return '\0';
}

static int find_prefix_sum(Node *node, int target) {
    if (!node) return -1;
    if (target < node->minimum_prefix || target > node->maximum_prefix) return -1;
    if (node->size == 1) return node->total == target ? 1 : -1;
    static int debug_depth = 0;
    bool debug_top = false;
#ifdef DEBUG205
    if (debug_depth == 0) {
        debug_top = true;
        ++debug_depth;
        cerr << "fps target=" << target << " node=" << tree_string(node)
             << " size=" << node->size << " min=" << node->minimum_prefix
             << " max=" << node->maximum_prefix << " total=" << node->total << '\n';
    }
#endif
    const int left_size = node->left ? node->left->size : 0;
    if (node->left) {
        const int left_result = find_prefix_sum(node->left, target);
        if (left_result >= 0) return left_result;
    }
    const int after_left = target - (node->left ? node->left->total : 0);
    if (after_left == 0) return left_size + 1;
    if (node->right) {
        const int right_result = find_prefix_sum(node->right, after_left);
        if (right_result >= 0) return left_size + 1 + right_result;
    }
    return -1;
}

static int matching_close(Node *&root, int position) {
    if (position < 0 || position >= root->size || char_at(root, position) != '(') return -1;
#ifdef DEBUG205
    cerr << "prematch pos=" << position << " root=" << tree_string(root) << " size=" << root->size << '\n';
    if (position == 4) {
        Node *test_left=nullptr,*test_right=nullptr;
        split_nodes(root,4,test_left,test_right);
        cerr << "pos4 test left=" << tree_string(test_left) << " right=" << tree_string(test_right)
             << " sizes=" << (test_left?test_left->size:-1) << ',' << (test_right?test_right->size:-1) << '\n';
        root=merge_nodes(test_left,test_right);
    }
#endif
    Node *before = nullptr, *suffix = nullptr;
    split_nodes(root, position, before, suffix);
    const int split_size_before = before ? before->size : 0;
    const int split_size_suffix = suffix ? suffix->size : 0;
    const int relative = suffix ? find_prefix_sum(suffix, 0) : -1;
#ifdef DEBUG205
    {
        Node *tmp_before=nullptr,*tmp_suffix=nullptr;
        split_nodes(root, position, tmp_before, tmp_suffix);
        string dbg = tree_string(tmp_suffix);
        string dbg_before = tree_string(tmp_before);
        cerr << "match dbg pos=" << position << " before=" << dbg_before << " suffix=" << dbg << " rel=" << relative << '\n';
        cerr << "split sizes=" << split_size_before << ',' << split_size_suffix << '\n';
    }
#endif
    root = merge_nodes(before, suffix);
#ifdef DEBUG205
    if (relative < 0) cerr << "match fail at " << position << '\n';
    cerr << "after match pos=" << position << " root=" << tree_string(root) << " size=" << root->size << '\n';
#endif
    return relative < 0 ? -1 : position + relative;
}

static Node *build_from(const string &text, int left, int right) {
    if (left == right) return nullptr;
    if (right - left == 1) {
        Node *node = new Node();
        node->value = text[left];
        node->priority = next_priority();
        update(node);
        return node;
    }
    const int middle = (left + right) / 2;
    Node *left_node = build_from(text, left, middle);
    Node *right_node = build_from(text, middle, right);
    Node *node = merge_nodes(left_node, right_node);
    update(node);
    return node;
}


static bool valid_parentheses(const string &text) {
    int balance = 0;
    for (char value : text) {
        if (value == '(') ++balance;
        else if (value == ')') --balance;
        else return false;
        if (balance < 0) return false;
    }
    return balance == 0;
}

int main(int argc, char **argv) {
    if (argc != 4) {
        cout << "POINTS 0.000000000000\n";
        return 0;
    }

    ifstream input(argv[1]), output(argv[2]), reference(argv[3]);
    long long n = 0;
    if (!input || !output || !(input >> n) || n < 1 || n > 100000LL) {
        cout << "POINTS 0.000000000000\n";
        return 0;
    }
    string source, target;
    if (!(input >> source >> target) || (long long)source.size() != 2 * n ||
        (long long)target.size() != 2 * n || !valid_parentheses(source) ||
        !valid_parentheses(target)) {
        cout << "POINTS 0.000000000000\n";
        return 0;
    }

#ifdef DEBUG205
    {
        Node *debug_root = build_from(source, 0, (int)source.size());
        string debug;
        inorder(debug_root, debug);
        cerr << "initial=" << debug << " size=" << debug_root->size << '\n';
    }
#endif
    Node *root = build_from(source, 0, (int)source.size());
#ifdef DEBUG205
    {
        Node *left_part=nullptr,*right_part=nullptr;
        split_nodes(root,4,left_part,right_part);
        update(left_part);
        update(right_part);
        cerr << "split4 left=" << tree_string(left_part) << " right=" << tree_string(right_part)
             << " sizes=" << left_part->size << ',' << right_part->size << '\n';
        root = merge_nodes(left_part,right_part);
        cerr << "rem root=" << tree_string(root) << " size=" << root->size << '\n';
    }
#endif
    long long operation_count = 0;
    if (!(output >> operation_count) || operation_count < 0 ||
        operation_count > 3 * n) {
        cout << "POINTS 0.000000000000\n";
        return 0;
    }

    int insertions = 0, removals = 0;
    for (long long operation_index = 0; operation_index < operation_count; ++operation_index) {
        long long operation = 0, x = 0;
        if (!(output >> operation >> x)) {
            cout << "POINTS 0.000000000000\n";
            return 0;
        }
        const int length = root->size;
        if (operation == 5) {
            if (++insertions > 2 || x < 0 || x > length) {
                cout << "POINTS 0.000000000000\n";
                return 0;
            }
            Node *left = nullptr, *right = nullptr, *pair_node;
            split_nodes(root, (int)x, left, right);
            pair_node = new Node();
            pair_node->value = '(';
            pair_node->priority = next_priority();
            update(pair_node);
            Node *close = new Node();
            close->value = ')';
            close->priority = next_priority();
            update(close);
            root = merge_nodes(left, merge_nodes(pair_node, merge_nodes(close, right)));
            continue;
        }
        if (operation == 6) {
            if (++removals > 2 || x < 0 || x + 1 >= length ||
                char_at(root, (int)x) != '(' || char_at(root, (int)x + 1) != ')') {
                cout << "POINTS 0.000000000000\n";
                return 0;
            }
            Node *left = nullptr, *pair_node = nullptr, *right = nullptr;
            split_nodes(root, (int)x, left, pair_node);
            split_nodes(pair_node, 2, pair_node, right);
            root = merge_nodes(left, right);
            continue;
        }
        if (operation < 1 || operation > 4 || x < 0 || x >= length) {
            cout << "POINTS 0.000000000000\n";
            return 0;
        }
#ifdef DEBUG205
        cerr << "op=" << operation << " x=" << x << '\n';
#endif
        const int position = (int)x;
        if (operation == 1) {
            if (position + 2 >= length) {
                cout << "POINTS 0.000000000000\n";
                return 0;
            }
            const int outer_close = matching_close(root, position);
            const int inner_close = matching_close(root, position + 1);
            const int a_close = matching_close(root, position + 2);
            if (outer_close < 0 || inner_close < 0 || a_close < 0 ||
                inner_close >= outer_close || a_close >= inner_close) {
                cout << "POINTS 0.000000000000\n";
                return 0;
            }
            Node *prefix, *outer_open, *inner_open, *a_open, *a, *a_close_node;
            Node *b, *inner_close_node, *c, *outer_close_node, *suffix;
            split_nodes(root, position, prefix, suffix);
            split_nodes(suffix, 1, outer_open, suffix);
            split_nodes(suffix, 1, inner_open, suffix);
            split_nodes(suffix, 1, a_open, suffix);
            split_nodes(suffix, a_close - (position + 3), a, suffix);
            split_nodes(suffix, 1, a_close_node, suffix);
            split_nodes(suffix, inner_close - (a_close + 1), b, suffix);
            split_nodes(suffix, 1, inner_close_node, suffix);
            split_nodes(suffix, outer_close - (inner_close + 1), c, suffix);
            split_nodes(suffix, 1, outer_close_node, suffix);
            root = prefix;
            root = merge_nodes(root, outer_open);
            root = merge_nodes(root, inner_open);
            root = merge_nodes(root, a);
            root = merge_nodes(root, a_close_node);
            root = merge_nodes(root, b);
            root = merge_nodes(root, inner_close_node);
            root = merge_nodes(root, a_open);
            root = merge_nodes(root, c);
            root = merge_nodes(root, outer_close_node);
            root = merge_nodes(root, suffix);
#ifdef DEBUG205
            { string debug; inorder(root, debug); cerr << "cur=" << debug << '\n'; }
#endif
        } else if (operation == 2) {
            if (position + 1 >= length) {
                cout << "POINTS 0.000000000000\n";
                return 0;
            }
            const int outer_close = matching_close(root, position);
            const int a_close = matching_close(root, position + 1);
            const int b_close = matching_close(root, a_close + 1);
            if (outer_close < 0 || a_close < 0 || b_close < 0 ||
                a_close >= outer_close || b_close >= outer_close) {
                cout << "POINTS 0.000000000000\n";
                return 0;
            }
            Node *prefix, *outer_open, *a_unit, *b_open, *b, *b_close_node, *c, *outer_close_node, *suffix;
            split_nodes(root, position, prefix, suffix);
            split_nodes(suffix, 1, outer_open, suffix);
            split_nodes(suffix, a_close - position, a_unit, suffix);
            split_nodes(suffix, 1, b_open, suffix);
            split_nodes(suffix, b_close - (a_close + 2), b, suffix);
            split_nodes(suffix, 1, b_close_node, suffix);
            split_nodes(suffix, outer_close - (b_close + 1), c, suffix);
            split_nodes(suffix, 1, outer_close_node, suffix);
            root = prefix;
            root = merge_nodes(root, outer_open);
            root = merge_nodes(root, a_unit);
            root = merge_nodes(root, b);
            root = merge_nodes(root, b_close_node);
            root = merge_nodes(root, b_open);
            root = merge_nodes(root, c);
            root = merge_nodes(root, outer_close_node);
            root = merge_nodes(root, suffix);
#ifdef DEBUG205
            { string debug; inorder(root, debug); cerr << "cur=" << debug << '\n'; }
#endif
        } else if (operation == 3) {
            if (position + 1 >= length) {
                cout << "POINTS 0.000000000000\n";
                return 0;
            }
            const int a_close = matching_close(root, position);
            const int outer_close = matching_close(root, a_close + 1);
            const int b_close = matching_close(root, a_close + 2);
            if (a_close < 0 || outer_close < 0 || b_close < 0 ||
                a_close + 1 >= outer_close || b_close >= outer_close) {
                cout << "POINTS 0.000000000000\n";
                return 0;
            }
            Node *prefix, *a_unit, *outer_open, *b_open, *b, *b_close_node, *c, *outer_close_node, *suffix;
            split_nodes(root, position, prefix, suffix);
            split_nodes(suffix, a_close + 1 - position, a_unit, suffix);
            split_nodes(suffix, 1, outer_open, suffix);
            split_nodes(suffix, 1, b_open, suffix);
            split_nodes(suffix, b_close - (a_close + 3), b, suffix);
            split_nodes(suffix, 1, b_close_node, suffix);
            split_nodes(suffix, outer_close - (b_close + 1), c, suffix);
            split_nodes(suffix, 1, outer_close_node, suffix);
            root = prefix;
            root = merge_nodes(root, outer_open);
            root = merge_nodes(root, a_unit);
            root = merge_nodes(root, b);
            root = merge_nodes(root, b_close_node);
            root = merge_nodes(root, b_open);
            root = merge_nodes(root, c);
            root = merge_nodes(root, outer_close_node);
            root = merge_nodes(root, suffix);
#ifdef DEBUG205
            { string debug; inorder(root, debug); cerr << "cur=" << debug << '\n'; }
#endif
        } else {
            if (position + 2 >= length) {
                cout << "POINTS 0.000000000000\n";
                return 0;
            }
            const int a_close = matching_close(root, position);
            const int b_close = matching_close(root, a_close + 1);
            const int c_close = matching_close(root, b_close + 1);
#ifdef DEBUG205
            cerr << "op4 closes " << a_close << ' ' << b_close << ' ' << c_close << '\n';
#endif
            if (a_close < 0 || b_close < 0 || c_close < 0) {
                cout << "POINTS 0.000000000000\n";
                return 0;
            }
            Node *prefix, *a_unit, *b_open, *b, *b_close_node, *c_unit, *suffix;
            split_nodes(root, position, prefix, suffix);
            split_nodes(suffix, a_close + 1 - position, a_unit, suffix);
            split_nodes(suffix, 1, b_open, suffix);
            split_nodes(suffix, b_close - (a_close + 2), b, suffix);
            split_nodes(suffix, 1, b_close_node, suffix);
            split_nodes(suffix, c_close + 1 - (b_close + 1), c_unit, suffix);
            root = prefix;
            root = merge_nodes(root, a_unit);
            root = merge_nodes(root, b);
            root = merge_nodes(root, b_close_node);
            root = merge_nodes(root, b_open);
            root = merge_nodes(root, c_unit);
            root = merge_nodes(root, suffix);
#ifdef DEBUG205
            { string debug; inorder(root, debug); cerr << "cur=" << debug << '\n'; }
#endif
        }
    }

    output >> ws;
    string current;
    current.reserve(root ? root->size : 0);
    inorder(root, current);
#ifdef DEBUG205
    cerr << "current=" << current << '\n';
#endif
    if (!output.eof() || current != target) {
        cout << "POINTS 0.000000000000\n";
        return 0;
    }

    double low = 60.0 * max(0.0, (3.0 * n - operation_count) / (1.1 * n));
    double points;
    if (operation_count == 0) points = 100.0;
    else if (low <= 60.0) points = low;
    else points = min(100.0, 60.0 + log(1.9 * n / operation_count));
    cout << "POINTS " << fixed << setprecision(12) << points << '\n';
}
