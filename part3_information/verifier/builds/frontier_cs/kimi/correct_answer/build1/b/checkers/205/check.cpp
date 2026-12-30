#include "../checker_common.h"
#include <cstdint>

using namespace std;
using checker::Input;

struct Node {
    char value;
    uint32_t priority;
    int size = 1, balance, minimum;
    Node *left = nullptr, *right = nullptr;
};

static int size_of(Node *node) { return node ? node->size : 0; }

static void pull(Node *node) {
    if (!node) return;
    int own = node->value == '(' ? 1 : -1;
    int left_balance = node->left ? node->left->balance : 0;
    int left_minimum = node->left ? node->left->minimum : 0;
    int right_balance = node->right ? node->right->balance : 0;
    int right_minimum = node->right ? node->right->minimum : 0;
    node->size = 1 + size_of(node->left) + size_of(node->right);
    node->balance = left_balance + own + right_balance;
    node->minimum = min(left_minimum, left_balance + own + min(0, right_minimum));
}

static Node *merge_nodes(Node *left, Node *right) {
    if (!left) return right;
    if (!right) return left;
    if (left->priority < right->priority) {
        left->right = merge_nodes(left->right, right);
        pull(left);
        return left;
    }
    right->left = merge_nodes(left, right->left);
    pull(right);
    return right;
}

static pair<Node *, Node *> split(Node *root, int count) {
    if (!root) return {nullptr, nullptr};
    if (size_of(root->left) >= count) {
        auto [left, middle] = split(root->left, count);
        root->left = middle;
        pull(root);
        return {left, root};
    }
    auto [middle, right] = split(root->right, count - size_of(root->left) - 1);
    root->right = middle;
    pull(root);
    return {root, right};
}

struct Sequence {
    vector<Node> nodes;
    Node *root = nullptr;
    uint64_t random_state = 0x9e3779b97f4a7c15ULL;

    explicit Sequence(const string &text) {
        nodes.reserve(text.size() + 4);
        for (char value : text) root = merge_nodes(root, make_node(value));
    }

    Node *make_node(char value) {
        random_state += 0x9e3779b97f4a7c15ULL;
        uint64_t z = random_state;
        z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
        z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
        z ^= z >> 31;
        nodes.push_back(Node{value, static_cast<uint32_t>(z), 1,
                             value == '(' ? 1 : -1, value == '(' ? 0 : -1});
        return &nodes.back();
    }

    int length() const { return size_of(root); }

    char at(int position) const {
        Node *node = root;
        while (true) {
            int left_size = size_of(node->left);
            if (position < left_size) node = node->left;
            else if (position == left_size) return node->value;
            else {
                position -= left_size + 1;
                node = node->right;
            }
        }
    }

    int balance_before(int position) const {
        int balance = 0;
        Node *node = root;
        while (node && position > 0) {
            int left_size = size_of(node->left);
            if (position <= left_size) node = node->left;
            else {
                if (node->left) balance += node->left->balance;
                balance += node->value == '(' ? 1 : -1;
                position -= left_size + 1;
                node = node->right;
            }
        }
        return balance;
    }

    int first_hit(Node *node, int start, int from, int before, int target) const {
        if (!node || start + node->size <= from) return -1;
        if (start >= from && before + node->minimum > target) return -1;
        int left_size = size_of(node->left);
        int middle = start + left_size;
        int found = first_hit(node->left, start, from, before, target);
        if (found != -1) return found;
        int before_node = before + (node->left ? node->left->balance : 0);
        int after_node = before_node + (node->value == '(' ? 1 : -1);
        if (middle >= from && after_node == target) return middle;
        return first_hit(node->right, middle + 1, from, after_node, target);
    }

    int matching(int position) const {
        if (position < 0 || position >= length() || at(position) != '(') return -1;
        int target = balance_before(position);
        return first_hit(root, 0, position + 1, 0, target);
    }

    Node *erase(int position) {
        auto [left, rest] = split(root, position);
        auto [node, right] = split(rest, 1);
        root = merge_nodes(left, right);
        node->left = node->right = nullptr;
        pull(node);
        return node;
    }

    void insert_node(int position, Node *node) {
        auto [left, right] = split(root, position);
        root = merge_nodes(merge_nodes(left, node), right);
    }

    void move_before(int from, int original_destination) {
        if (from == original_destination) return;
        Node *node = erase(from);
        int destination = from < original_destination ? original_destination - 1 : original_destination;
        insert_node(destination, node);
    }

    void insert_pair(int position) {
        Node *open = make_node('('), *close = make_node(')');
        insert_node(position, open);
        insert_node(position + 1, close);
    }

    void erase_pair(int position) {
        Node *first = erase(position);
        Node *second = erase(position);
        (void)first;
        (void)second;
    }

    string str() const {
        string result;
        result.reserve(length());
        function<void(Node *)> traverse = [&](Node *node) {
            if (!node) return;
            traverse(node->left);
            result.push_back(node->value);
            traverse(node->right);
        };
        traverse(root);
        return result;
    }
};

int main(int argc, char **argv) {
    if (argc != 4) return checker::result(0, "bad checker invocation");
    ifstream raw(argv[1]);
    int n;
    string initial, target;
    if (!(raw >> n >> initial >> target) || n < 1 ||
        initial.size() != static_cast<size_t>(2 * n) || target.size() != initial.size())
        return checker::result(0, "bad input");
    Input output(argv[2]);
    long long operations;
    if (!output.integer(operations) || operations < 0 || operations > 3LL * n)
        return checker::result(0, "bad operation count");
    Sequence sequence(initial);
    int insertions = 0, removals = 0;
    for (long long step = 0; step < operations; ++step) {
        int type, x;
        if (!output.integer(type) || !output.integer(x) || type < 1 || type > 6 || x < 0)
            return checker::result(0, "bad operation");
        int length = sequence.length();
        if (type == 5) {
            if (++insertions > 2 || x > length) return checker::result(0, "bad insertion");
            sequence.insert_pair(x);
            continue;
        }
        if (type == 6) {
            if (++removals > 2 || x + 1 >= length || sequence.at(x) != '(' || sequence.at(x + 1) != ')')
                return checker::result(0, "bad removal");
            sequence.erase_pair(x);
            continue;
        }
        if (x >= length || sequence.at(x) != '(') return checker::result(0, "bad operation position");
        if (type == 1) {
            if (x + 2 >= length || sequence.at(x + 1) != '(' || sequence.at(x + 2) != '(')
                return checker::result(0, "operation 1 pattern mismatch");
            int a_close = sequence.matching(x + 2);
            int middle_close = sequence.matching(x + 1);
            int outer_close = sequence.matching(x);
            if (a_close < 0 || middle_close <= a_close || outer_close <= middle_close)
                return checker::result(0, "operation 1 pattern mismatch");
            sequence.move_before(x + 1, middle_close + 1);
        } else if (type == 2) {
            if (x + 1 >= length || sequence.at(x + 1) != '(')
                return checker::result(0, "operation 2 pattern mismatch");
            int a_close = sequence.matching(x + 1);
            int b = a_close + 1;
            if (b >= length || sequence.at(b) != '(')
                return checker::result(0, "operation 2 pattern mismatch");
            int b_close = sequence.matching(b);
            int outer_close = sequence.matching(x);
            if (b_close < 0 || outer_close <= b_close)
                return checker::result(0, "operation 2 pattern mismatch");
            sequence.move_before(b, b_close + 1);
        } else if (type == 3) {
            int a_close = sequence.matching(x);
            int outer = a_close + 1;
            if (outer + 1 >= length || sequence.at(outer) != '(' || sequence.at(outer + 1) != '(')
                return checker::result(0, "operation 3 pattern mismatch");
            int b = outer + 1;
            int b_close = sequence.matching(b);
            int outer_close = sequence.matching(outer);
            if (b_close < 0 || outer_close <= b_close)
                return checker::result(0, "operation 3 pattern mismatch");
            sequence.move_before(outer, x);
            sequence.move_before(b, b_close + 1);
        } else {
            int a_close = sequence.matching(x);
            int b = a_close + 1;
            if (b >= length || sequence.at(b) != '(')
                return checker::result(0, "operation 4 pattern mismatch");
            int b_close = sequence.matching(b);
            int c = b_close + 1;
            if (c >= length || sequence.at(c) != '(')
                return checker::result(0, "operation 4 pattern mismatch");
            sequence.move_before(b, x);
        }
    }
    if (!output.done() || sequence.str() != target)
        return checker::result(0, "wrong final sequence or extra output");
    if (operations == 0) return checker::result(100);
    double low = 60.0 * max(0.0, (3.0 * n - operations) / (1.1 * n));
    return checker::result(checker::logarithmic_score(low, 1.9 * n / operations));
}
