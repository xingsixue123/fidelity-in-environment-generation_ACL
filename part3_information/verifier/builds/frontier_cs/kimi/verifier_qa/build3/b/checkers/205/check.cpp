#include "../common.hpp"
#include <cstdint>

using checker::Tokens;

struct Node {
    int left = 0, right = 0;
    int value = 0, sum = 0, minimum = 0;
    std::uint32_t priority = 0;
    int size = 0;
};

struct Treap {
    std::vector<Node> nodes;
    std::uint32_t randomState = 0x9e3779b9U;

    int make(int value) {
        Node node;
        node.value = value;
        node.sum = value;
        node.minimum = std::min(0, value);
        node.size = 1;
        randomState ^= randomState << 13;
        randomState ^= randomState >> 17;
        randomState ^= randomState << 5;
        node.priority = randomState;
        nodes.push_back(node);
        return static_cast<int>(nodes.size()) - 1;
    }

    void pull(int root) {
        Node &node = nodes[root];
        int left = node.left, right = node.right;
        int leftSum = left ? nodes[left].sum : 0;
        node.size = 1 + (left ? nodes[left].size : 0) + (right ? nodes[right].size : 0);
        node.sum = leftSum + node.value + (right ? nodes[right].sum : 0);
        node.minimum = std::min(left ? nodes[left].minimum : 0, leftSum + node.value + (right ? nodes[right].minimum : 0));
    }

    int merge(int left, int right) {
        if (!left || !right) return left ? left : right;
        if (nodes[left].priority > nodes[right].priority) {
            nodes[left].right = merge(nodes[left].right, right);
            pull(left);
            return left;
        }
        nodes[right].left = merge(left, nodes[right].left);
        pull(right);
        return right;
    }

    void split(int root, int count, int &left, int &right) {
        if (!root) {
            left = right = 0;
            return;
        }
        int leftSize = nodes[root].left ? nodes[nodes[root].left].size : 0;
        if (count <= leftSize) {
            split(nodes[root].left, count, left, nodes[root].left);
            pull(root);
            right = root;
        } else {
            split(nodes[root].right, count - leftSize - 1, nodes[root].right, right);
            pull(root);
            left = root;
        }
    }

    int at(int root, int position) const {
        while (true) {
            int left = nodes[root].left;
            int leftSize = left ? nodes[left].size : 0;
            if (position < leftSize) root = left;
            else if (position == leftSize) return nodes[root].value;
            else {
                position -= leftSize + 1;
                root = nodes[root].right;
            }
        }
    }

    int firstHit(int root, int base, int target) const {
        int position = 0;
        while (root) {
            int left = nodes[root].left;
            if (left && base + nodes[left].minimum <= target) {
                root = left;
                continue;
            }
            if (left) {
                position += nodes[left].size;
                base += nodes[left].sum;
            }
            if (base + nodes[root].value <= target) return position;
            ++position;
            base += nodes[root].value;
            root = nodes[root].right;
        }
        return -1;
    }

    int matchingClose(int &root, int open) {
        if (open < 0 || open >= nodes[root].size || at(root, open) != 1) return -1;
        int left, right;
        split(root, open + 1, left, right);
        int target = nodes[left].sum - 1;
        int local = firstHit(right, target + 1, target);
        root = merge(left, right);
        return local < 0 ? -1 : open + 1 + local;
    }
};

bool applyOrdinary(Treap &treap, int &root, int operation, int x) {
    int length = treap.nodes[root].size;
    if (x < 0 || x >= length || treap.at(root, x) != 1) return false;
    int closeOuter = treap.matchingClose(root, x);
    if (closeOuter < 0) return false;
    std::vector<int> componentLengths;
    std::vector<int> order;

    if (operation == 1) {
        if (x + 2 >= closeOuter || treap.at(root, x + 1) != 1 || treap.at(root, x + 2) != 1) return false;
        int closeA = treap.matchingClose(root, x + 2);
        int closeB = treap.matchingClose(root, x + 1);
        if (closeA < 0 || closeB < 0 || closeA >= closeB || closeB >= closeOuter) return false;
        int a = closeA - (x + 2) - 1;
        int b = closeB - closeA - 1;
        int c = closeOuter - closeB - 1;
        componentLengths = {1, 1, 1, a, 1, b, 1, c, 1};
        order = {0, 1, 3, 4, 5, 6, 2, 7, 8};
    } else if (operation == 2) {
        if (x + 1 >= closeOuter || treap.at(root, x + 1) != 1) return false;
        int closeA = treap.matchingClose(root, x + 1);
        if (closeA < 0 || closeA + 1 >= closeOuter || treap.at(root, closeA + 1) != 1) return false;
        int closeB = treap.matchingClose(root, closeA + 1);
        if (closeB < 0 || closeB >= closeOuter) return false;
        int a = closeA - (x + 1) - 1;
        int b = closeB - (closeA + 1) - 1;
        int c = closeOuter - closeB - 1;
        componentLengths = {1, 1, a, 1, 1, b, 1, c, 1};
        order = {0, 1, 2, 3, 5, 6, 4, 7, 8};
    } else if (operation == 3) {
        int closeA = closeOuter;
        if (closeA + 2 >= length || treap.at(root, closeA + 1) != 1 || treap.at(root, closeA + 2) != 1) return false;
        closeOuter = treap.matchingClose(root, closeA + 1);
        int closeB = treap.matchingClose(root, closeA + 2);
        if (closeOuter < 0 || closeB < 0 || closeB >= closeOuter) return false;
        int a = closeA - x - 1;
        int b = closeB - (closeA + 2) - 1;
        int c = closeOuter - closeB - 1;
        componentLengths = {1, a, 1, 1, 1, b, 1, c, 1};
        order = {0, 3, 1, 2, 5, 6, 4, 7, 8};
    } else {
        int closeA = closeOuter;
        if (closeA + 1 >= length || treap.at(root, closeA + 1) != 1) return false;
        int closeB = treap.matchingClose(root, closeA + 1);
        if (closeB < 0 || closeB + 1 >= length || treap.at(root, closeB + 1) != 1) return false;
        closeOuter = treap.matchingClose(root, closeB + 1);
        if (closeOuter < 0) return false;
        int a = closeA - x - 1;
        int b = closeB - (closeA + 1) - 1;
        int c = closeOuter - (closeB + 1) - 1;
        componentLengths = {1, a, 1, 1, b, 1, 1, c, 1};
        order = {0, 3, 1, 2, 4, 5, 6, 7, 8};
    }

    int patternLength = closeOuter - x + 1;
    int prefix, rest, pattern, suffix;
    treap.split(root, x, prefix, rest);
    treap.split(rest, patternLength, pattern, suffix);
    std::vector<int> parts(9);
    int current = pattern;
    for (int i = 0; i < 9; ++i) {
        int right;
        treap.split(current, componentLengths[i], parts[i], right);
        current = right;
    }
    if (current != 0) return false;
    pattern = 0;
    for (int index : order) pattern = treap.merge(pattern, parts[index]);
    root = treap.merge(prefix, treap.merge(pattern, suffix));
    return true;
}

double run(const char *inputPath, const char *outputPath, const char *) {
    std::ifstream input(inputPath);
    long long n;
    std::string initial, target;
    if (!(input >> n >> initial >> target)) return 0;
    Treap treap;
    treap.nodes.reserve(initial.size() + 5);
    treap.nodes.push_back(Node());
    int root = 0;
    for (char c : initial) root = treap.merge(root, treap.make(c == '(' ? 1 : -1));

    Tokens output(outputPath);
    long long count;
    if (!output.integerIn(count, 0, 3 * n)) return 0;
    int insertions = 0, removals = 0;
    for (long long step = 0; step < count; ++step) {
        long long operation, x;
        if (!output.integerIn(operation, 1, 6) || !output.integer(x)) return 0;
        int length = treap.nodes[root].size;
        if (operation <= 4) {
            if (x > std::numeric_limits<int>::max() || !applyOrdinary(treap, root, operation, static_cast<int>(x))) return 0;
        } else if (operation == 5) {
            if (++insertions > 2 || x < 0 || x > length) return 0;
            int left, right;
            treap.split(root, x, left, right);
            int pair = treap.merge(treap.make(1), treap.make(-1));
            root = treap.merge(left, treap.merge(pair, right));
        } else {
            if (++removals > 2 || x < 0 || x + 1 >= length || treap.at(root, x) != 1 || treap.at(root, x + 1) != -1) return 0;
            int left, rest, pair, right;
            treap.split(root, x, left, rest);
            treap.split(rest, 2, pair, right);
            root = treap.merge(left, right);
        }
    }
    if (!output.done() || treap.nodes[root].size != static_cast<int>(target.size())) return 0;
    for (int i = 0; i < treap.nodes[root].size; ++i) {
        if (treap.at(root, i) != (target[i] == '(' ? 1 : -1)) return 0;
    }
    if (count == 0) return 100;
    double low = 60.0 * std::max(0.0, (3.0 * n - count) / (1.1 * n));
    if (low <= 60.0) return low;
    return std::min(100.0, 60.0 + std::log(1.9 * n / count));
}

int main(int argc, char **argv) { return checker::entry(argc, argv, run); }
