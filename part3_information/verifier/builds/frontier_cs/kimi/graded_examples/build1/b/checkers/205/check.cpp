#include <bits/stdc++.h>
using namespace std;

struct Node {
    int value, size, sum, minimum_prefix;
    unsigned priority;
    Node *left = nullptr, *right = nullptr;
    Node(int v) : value(v), size(1), sum(v), minimum_prefix(v), priority(((unsigned)rand() << 16) ^ rand()) {}
};

static int size(Node *node) { return node ? node->size : 0; }
static int sum(Node *node) { return node ? node->sum : 0; }
static int minimum_prefix(Node *node) { return node ? node->minimum_prefix : INT_MAX; }
static void pull(Node *node) {
    if (!node) return;
    node->size = size(node->left) + 1 + size(node->right);
    node->sum = sum(node->left) + node->value + sum(node->right);
    node->minimum_prefix = min(minimum_prefix(node->left),
        min(sum(node->left) + node->value,
            sum(node->left) + node->value + minimum_prefix(node->right)));
}
static Node *merge_trees(Node *left, Node *right) {
    if (!left) return right;
    if (!right) return left;
    if (left->priority > right->priority) {
        left->right = merge_trees(left->right, right);
        pull(left);
        return left;
    }
    right->left = merge_trees(left, right->left);
    pull(right);
    return right;
}
static void split(Node *root, int count, Node *&left, Node *&right) {
    if (!root) { left = right = nullptr; return; }
    if (size(root->left) >= count) {
        split(root->left, count, left, root->left);
        right = root;
    } else {
        split(root->right, count - size(root->left) - 1, root->right, right);
        left = root;
    }
    pull(root);
}
static Node *build(const string &s, int left, int right) {
    if (left >= right) return nullptr;
    int middle = (left + right) / 2;
    Node *root = new Node(s[middle] == '(' ? 1 : -1);
    root->left = build(s, left, middle);
    root->right = build(s, middle + 1, right);
    pull(root);
    return root;
}
static void materialize(Node *root, string &out) {
    if (!root) return;
    materialize(root->left, out);
    out.push_back(root->value == 1 ? '(' : ')');
    materialize(root->right, out);
}

struct Treap {
    Node *root = nullptr;
    int length() const { return size(root); }
    int character(int index) {
        Node *left, *middle, *right;
        split(root, index, left, middle);
        split(middle, 1, middle, right);
        int result = middle ? middle->value : 0;
        root = merge_trees(left, merge_trees(middle, right));
        return result;
    }
    int matching_close(int open) {
        if (character(open) != 1) return -1;
        Node *left, *right;
        split(root, open + 1, left, right);
        int found = -1;
        int position = open + 1;
        function<void(Node*, int&)> locate = [&](Node *node, int &balance) {
            if (!node || found >= 0) return;
            if (node->left && balance + minimum_prefix(node->left) <= 0) locate(node->left, balance);
            else {
                balance += sum(node->left);
                position += size(node->left);
            }
            if (found >= 0) return;
            balance += node->value;
            if (balance == 0) found = position;
            ++position;
            if (found >= 0) return;
            if (node->right && balance + minimum_prefix(node->right) <= 0) locate(node->right, balance);
            else {
                balance += sum(node->right);
                position += size(node->right);
            }
        };
        int balance = 1;
        locate(right, balance);
        root = merge_trees(left, right);
        return found;
    }
    void move_character(int from, int before) {
        Node *left, *middle, *right;
        split(root, from, left, middle);
        split(middle, 1, middle, right);
        root = merge_trees(left, right);
        if (from < before) --before;
        split(root, before, left, right);
        root = merge_trees(left, merge_trees(middle, right));
    }
};

int main(int argc, char **argv) {
    double points = 0;
    try {
        if (argc != 4) throw 0;
        ifstream input(argv[1]);
        int n;
        string initial, target;
        if (!(input >> n >> initial >> target) || n < 1 || n > 100000) throw 0;
        if ((int)initial.size() != 2 * n || (int)target.size() != 2 * n) throw 0;
        ifstream output(argv[2]);
        string token;
        auto integer = [&](long long &value) {
            if (!(output >> token) || token.size() > 100) return false;
            char *end = nullptr;
            errno = 0;
            value = strtoll(token.c_str(), &end, 10);
            return errno != ERANGE && end != token.c_str() && *end == 0;
        };
        long long operations;
        if (!integer(operations) || operations < 0 || operations > 3LL * n) throw 0;
        Treap sequence;
        srand(205);
        sequence.root = build(initial, 0, initial.size());
        int insertions = 0, deletions = 0;
        for (long long step = 0; step < operations; ++step) {
            long long type, position;
            if (!integer(type) || !integer(position) || type < 1 || type > 6 || position < 0) throw 0;
            int length = sequence.length();
            if (type == 5) {
                if (++insertions > 2 || position > length) throw 0;
                Node *left, *right;
                split(sequence.root, position, left, right);
                sequence.root = merge_trees(left, merge_trees(new Node(1), merge_trees(new Node(-1), right)));
            } else if (type == 6) {
                if (++deletions > 2 || position + 1 >= length || sequence.character(position) != 1 || sequence.character(position + 1) != -1) throw 0;
                Node *left, *pair, *right;
                split(sequence.root, position, left, pair);
                split(pair, 2, pair, right);
                sequence.root = merge_trees(left, right);
            } else {
                int x = position;
                if (x >= length || sequence.character(x) != 1) throw 0;
                if (type == 1) {
                    int outer_close = sequence.matching_close(x);
                    if (x + 1 >= outer_close || sequence.character(x + 1) != 1) throw 0;
                    int first_close = sequence.matching_close(x + 1);
                    if (first_close >= outer_close) throw 0;
                    sequence.move_character(x, first_close + 1);
                } else if (type == 2) {
                    int outer_close = sequence.matching_close(x);
                    int first_close = sequence.matching_close(x + 1);
                    if (first_close < 0 || first_close + 1 >= outer_close || sequence.character(first_close + 1) != 1) throw 0;
                    int second_close = sequence.matching_close(first_close + 1);
                    if (second_close >= outer_close) throw 0;
                    sequence.move_character(first_close + 1, second_close + 1);
                } else if (type == 3) {
                    int first_close = sequence.matching_close(x);
                    if (first_close + 1 >= length || sequence.character(first_close + 1) != 1) throw 0;
                    int outer_close = sequence.matching_close(first_close + 1);
                    if (first_close + 2 >= outer_close || sequence.character(first_close + 2) != 1) throw 0;
                    int inner_close = sequence.matching_close(first_close + 2);
                    if (inner_close >= outer_close) throw 0;
                    sequence.move_character(first_close + 2, inner_close + 1);
                    sequence.move_character(first_close + 1, x);
                } else {
                    int first_close = sequence.matching_close(x);
                    if (first_close + 1 >= length || sequence.character(first_close + 1) != 1) throw 0;
                    int second_close = sequence.matching_close(first_close + 1);
                    if (second_close + 1 >= length || sequence.character(second_close + 1) != 1) throw 0;
                    int third_close = sequence.matching_close(second_close + 1);
                    if (third_close < 0) throw 0;
                    sequence.move_character(first_close + 1, x);
                }
            }
        }
        if (output >> token) throw 0;
        string result;
        result.reserve(sequence.length());
        materialize(sequence.root, result);
        if (result != target) throw 0;
        if (operations == 0) points = 100;
        else {
            double low = 60.0 * max(0.0, (3.0 * n - operations) / (1.1 * n));
            points = low <= 60 ? max(0.0, low) : min(100.0, 60.0 + log(1.9 * n / operations));
        }
    } catch (...) { points = 0; }
    printf("POINTS %.6f\n", points);
    return 0;
}
